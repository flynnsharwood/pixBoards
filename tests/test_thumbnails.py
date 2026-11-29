import os
from pathlib import Path

from PIL import Image

from pixBoards.boardmakers import standardBoards
from pixBoards.cli import main
from pixBoards.thumbnails import THUMB_DIR, add_thumbnails

CONFIG = {"thumb_min_kb": 50, "thumb_size": 400}


def noise(path, size):
    """A PNG that doesn't compress, so its file size grows with its pixel count."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.frombytes("RGB", size, os.urandom(size[0] * size[1] * 3)).save(path)
    return path


def test_only_big_images_get_thumbnails(tmp_path, cache):
    pics = tmp_path / "pics"
    noise(pics / "big.png", (1200, 800))  # big file, big image
    noise(pics / "tiny.png", (100, 100))  # under thumb_min_kb
    noise(pics / "square.png", (350, 350))  # big file, but already smaller than a thumbnail
    out = tmp_path / "out"
    boards = standardBoards([pics], out, cache)
    items = {i.name: i for i in boards[0].items}

    stats = add_thumbnails(boards, {**CONFIG, "outputDir": out}, cache)
    assert (stats["made"], stats["small"]) == (1, 2)
    assert items["tiny.png"].thumb is None and items["square.png"].thumb is None
    thumb = items["big.png"].thumb
    assert thumb.startswith(f"{THUMB_DIR}/") and thumb.endswith(".webp")
    assert items["big.png"].preview == thumb and items["tiny.png"].preview == items["tiny.png"].src
    with Image.open(out / thumb) as img:
        assert img.size == (600, 400)  # shorter side = thumb_size, aspect kept

    # a second run reuses the file
    boards = standardBoards([pics], out, cache)
    stats = add_thumbnails(boards, {**CONFIG, "outputDir": out}, cache)
    assert (stats["made"], stats["reused"]) == (0, 1)


def test_thumbnail_follows_exif_rotation(tmp_path, cache):
    path = tmp_path / "pics" / "rotated.jpg"
    path.parent.mkdir(parents=True)
    exif = Image.Exif()
    exif[0x0112] = 6  # Orientation: rotate 90° clockwise to display
    Image.frombytes("RGB", (1200, 800), os.urandom(1200 * 800 * 3)).save(
        path, exif=exif, quality=95
    )
    boards = standardBoards([path.parent], tmp_path / "out", cache)
    add_thumbnails(boards, {**CONFIG, "outputDir": tmp_path / "out"}, cache)
    with Image.open(tmp_path / "out" / boards[0].items[0].thumb) as img:
        assert img.size == (400, 600)  # upright, as browsers show the original


def test_pages_show_thumbnails_and_link_originals(tmp_path, monkeypatch):
    noise(tmp_path / "pics" / "big.png", (1200, 800))
    out = tmp_path / "out" / "site"
    (tmp_path / "config.yml").write_text(
        f"masterDir: {out}\n"
        f"directories: [{tmp_path / 'pics'}]\n"
        f"cache_file: {tmp_path / 'cache.sqlite3'}\n"
        "thumbnails: true\nthumb_min_kb: 50\nthumb_size: 400\nrandom_board: -1\n"
    )
    monkeypatch.chdir(tmp_path)
    assert main([]) == 0
    thumbs = list((out / THUMB_DIR).glob("*.webp"))
    assert len(thumbs) == 1
    page = (out / "pics_001.html").read_text()
    original = (tmp_path / "pics" / "big.png").as_uri()
    assert f'href="{original}"' in page  # lightbox and "open" use the original
    assert f'<img src="{THUMB_DIR}/{thumbs[0].name}"' in page
    assert f"{THUMB_DIR}/{thumbs[0].name}" in (out / "index.html").read_text()  # card cover
    assert (out / "randomised_set_001.html").exists()  # random_board from the config

    assert main(["--no-thumbnails", "--random", "0"]) == 0
    page = (out / "pics_001.html").read_text()
    assert f'<img src="{original}"' in page
