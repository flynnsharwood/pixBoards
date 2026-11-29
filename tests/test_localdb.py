import hashlib
import logging
import sqlite3

import pixBoards.cli as cli
import pixBoards.imgchest as ic
from pixBoards.cli import main
from pixBoards.db import DatabaseUnavailable
from pixBoards.imgchest import process_images
from pixBoards.localdb import DB_FILE, LocalDB


def md5(path):
    return hashlib.md5(path.read_bytes()).hexdigest()


def site(tmp_path, extra=""):
    out = tmp_path / "out" / "site"
    (tmp_path / "config.yml").write_text(
        f"masterDir: {out}\n"
        f"directories: [{tmp_path / 'pics'}]\n"
        f"cache_file: {tmp_path / 'cache.sqlite3'}\n" + extra
    )
    return out


def test_build_records_files_without_local_paths(tmp_path, make_image, monkeypatch):
    a = make_image(tmp_path / "pics" / "a.jpg", size=(40, 30))
    b = make_image(tmp_path / "pics" / "sub" / "b.png", size=(20, 50))
    out = site(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert main([]) == 0
    with sqlite3.connect(out / DB_FILE) as db:
        rows = db.execute("SELECT hash, size, width, height, filename FROM files").fetchall()
        assert db.execute("SELECT COUNT(*) FROM links").fetchone()[0] == 0  # local build
        dump = "\n".join(db.iterdump())
    assert sorted(rows) == sorted(
        [
            (md5(a), a.stat().st_size, 40, 30, "a.jpg"),
            (md5(b), b.stat().st_size, 20, 50, "b.png"),
        ]
    )
    assert str(tmp_path) not in dump  # file names only, safe to publish

    assert main([]) == 0  # a second build updates the same rows
    with sqlite3.connect(out / DB_FILE) as db:
        assert db.execute("SELECT COUNT(*) FROM files").fetchone()[0] == 2


def test_local_db_can_be_turned_off(tmp_path, make_image, monkeypatch):
    make_image(tmp_path / "pics" / "a.jpg")
    out = site(tmp_path, "local_db: false\n")
    monkeypatch.chdir(tmp_path)
    assert main([]) == 0
    assert not (out / DB_FILE).exists()


def test_save_link_keeps_the_first_link(tmp_path):
    with LocalDB(tmp_path / "db.sqlite3") as db:
        db.save_link("h1", "http://a/1", "one.jpg")
        db.save_link("h1", "http://b/1", None, account="alt")
        assert db.lookup_links(["h1", "h2"]) == {"h1": "http://a/1"}
        row = db.conn.execute("SELECT filename, account FROM links").fetchone()
    assert row == ("one.jpg", "alt")  # missing fields are filled in, the link stays


def test_use_saved_without_postgres_uses_local_links(tmp_path, make_image, cache):
    paths = [make_image(tmp_path / f"{n}.jpg", size=(10 + i, 10)) for i, n in enumerate("ab")]
    hashes = cache.hashes(paths)
    with LocalDB(tmp_path / "db.sqlite3") as db:
        db.save_link(hashes[paths[0]], "http://local/a", "a.jpg")
        items = process_images(
            paths,
            None,  # no PostgreSQL connection
            "t",
            cache,
            use_saved=True,
            uploader=lambda p: (_ for _ in ()).throw(AssertionError("no uploads")),
            local_db=db,
            skipped_log_file=str(tmp_path / "skipped.log"),
        )
    assert [(i.path.name, i.src) for i in items] == [("a.jpg", "http://local/a")]


def test_local_links_fill_gaps_in_postgres(tmp_path, make_image, cache, monkeypatch):
    paths = [make_image(tmp_path / f"{n}.jpg", size=(10 + i, 10)) for i, n in enumerate("ab")]
    hashes = cache.hashes(paths)
    pg = {hashes[paths[1]]: "http://pg/b"}
    monkeypatch.setattr(ic, "lookup_links", lambda c, t, hs: {h: pg[h] for h in hs if h in pg})
    monkeypatch.setattr(
        ic,
        "save_link",
        lambda c, t, h, link, f, keep_existing_link=True, account=None: pg.setdefault(h, link),
    )
    monkeypatch.setattr(ic, "backfill_filenames", lambda *a: None)

    class Conn:
        def commit(self):
            pass

        def rollback(self):
            pass

    with LocalDB(tmp_path / "db.sqlite3") as db:
        db.save_link(hashes[paths[0]], "http://local/a", "a.jpg")
        db.save_link(hashes[paths[1]], "http://local/b", "b.jpg")  # PostgreSQL's link wins
        items = process_images(
            paths,
            Conn(),
            "t",
            cache,
            use_saved=True,
            local_db=db,
            skipped_log_file=str(tmp_path / "skipped.log"),
        )
    assert [i.src for i in items] == ["http://local/a", "http://pg/b"]
    assert pg[hashes[paths[0]]] == "http://local/a"  # copied into PostgreSQL


def test_upload_build_records_links_and_rebuilds_without_postgres(
    tmp_path, make_image, monkeypatch, caplog
):
    make_image(tmp_path / "pics" / "a.jpg")
    site(tmp_path)
    monkeypatch.chdir(tmp_path)
    links = {}

    monkeypatch.setattr(ic, "ensure_cache_table", lambda *a: None)
    monkeypatch.setattr(
        ic, "lookup_links", lambda c, t, hs: {h: links[h] for h in hs if h in links}
    )
    monkeypatch.setattr(
        ic,
        "save_link",
        lambda c, t, h, link, f, keep_existing_link=True, account=None: links.setdefault(h, link),
    )
    monkeypatch.setattr(ic, "backfill_filenames", lambda *a: None)

    class Commits:
        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    monkeypatch.setattr(cli, "create_conn", lambda config: Commits())
    monkeypatch.setattr(ic.Uploader, "__call__", lambda self, p: f"http://host/{p.name}")
    with caplog.at_level(logging.INFO, logger="pixBoards"):
        assert main(["--upload"]) == 0
    assert "uploaded 1/1 a.jpg" in caplog.text  # progress is shown
    db_file = tmp_path / "out" / "site" / DB_FILE  # in the masterDir, not site_upload
    with sqlite3.connect(db_file) as db:
        assert db.execute("SELECT link FROM links").fetchall() == [("http://host/a.jpg",)]

    make_image(tmp_path / "pics" / "b.jpg", size=(41, 30))  # never linked (--useSaved)

    def unreachable(config):
        raise DatabaseUnavailable("could not connect to localhost")

    monkeypatch.setattr(cli, "create_conn", unreachable)
    assert main(["--upload", "--useSaved"]) == 0
    page = (tmp_path / "out" / "site_upload" / "pics_001.html").read_text()
    assert "http://host/a.jpg" in page
    with sqlite3.connect(db_file) as db:  # unlinked files are recorded too
        assert db.execute("SELECT COUNT(*) FROM files").fetchone()[0] == 2
    assert main(["--upload"]) == 1  # uploading still needs PostgreSQL
