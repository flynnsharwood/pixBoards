"""Build the example site (github.com/flynnsharwood/exampleBoard) with nested boards.

Usage:
    python scripts/example_site.py [--site ../exampleBoard] [--pinterest ~/gallery-dl/pinterest]

Downloads public-domain (CC0) artworks from the Art Institute of Chicago API into
<site>/media/public domain art/..., copies the PINTEREST_BOARDS from a gallery-dl download,
builds the site with this checkout's pixBoards, makes the image links relative (the site is
served from GitHub Pages) and writes CREDITS.md. Downloads are kept, so re-runs only fetch
what is missing. It doesn't commit or push.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.artic.edu/api/v1/artworks/search"
IIIF = "https://www.artic.edu/iiif/2/{}/full/600,/0/default.jpg"
HEADERS = {"AIC-User-Agent": "pixboards-example-builder", "User-Agent": "pixboards-example-builder"}
PER_BOARD = 18
TOP = "public domain art"

# board path under TOP -> (search text, artwork type)
BOARDS = {
    "paintings": ("Claude Monet", "Painting"),  # a folder with images of its own
    "paintings/landscapes": ("landscape", "Painting"),
    "paintings/portraits": ("portrait", "Painting"),
    "paintings/still life": ("still life", "Painting"),
    "paintings/seascapes": ("sea boats coast", "Painting"),
    "prints and drawings/japanese prints/hokusai": ("Katsushika Hokusai", "Print"),
    "prints and drawings/japanese prints/hiroshige": ("Utagawa Hiroshige", "Print"),
    "prints and drawings/birds": ("birds", "Print"),
    "prints and drawings/flowers": ("flowers botanical", "Drawing and Watercolor"),
    "photographs/architecture": ("architecture building", "Photograph"),
    "photographs/city streets": ("street city", "Photograph"),
}
PINTEREST_BOARDS = ["coerciasink/wizards", "coerciasink/deZine"]


def get_json(url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {**HEADERS, "Content-Type": "application/json"} if data else HEADERS
    with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=60) as r:
        return json.load(r)


def search(text, kind, limit):
    body = {
        "q": text,
        "query": {
            "bool": {
                "must": [
                    {"term": {"is_public_domain": True}},
                    {"term": {"artwork_type_title.keyword": kind}},
                    {"exists": {"field": "image_id"}},
                ]
            }
        },
        "fields": ["id", "title", "artist_title", "date_display", "image_id"],
        "limit": limit,
    }
    return [a for a in get_json(API, body)["data"] if a.get("image_id")]


def download(url, dest):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)


def fetch_artworks(media, credits):
    seen = set()  # one artwork appears on one board only
    for board, (text, kind) in BOARDS.items():
        folder = media / TOP / board
        folder.mkdir(parents=True, exist_ok=True)
        picked = [a for a in search(text, kind, PER_BOARD * 2) if a["id"] not in seen][:PER_BOARD]
        print(f"{board}: {len(picked)} artworks")
        for art in picked:
            seen.add(art["id"])
            dest = folder / f"aic_{art['id']}.jpg"
            if not dest.exists():
                try:
                    download(IIIF.format(art["image_id"]), dest)
                except OSError as e:
                    print(f"  skipped {art['id']}: {e}")
                    dest.unlink(missing_ok=True)
                    continue
                time.sleep(1)  # be polite to the API
            credits.append((board, art))


def copy_pinterest(source, media):
    for board in PINTEREST_BOARDS:
        dest = media / "pinterest" / Path(board).name
        if not dest.exists():
            shutil.copytree(source / board, dest)


def build(site):
    work = site / ".build"
    work.mkdir(exist_ok=True)
    media = site / "media"
    # pixBoards names the output folder after the config file: <dirname(masterDir)>/<name>.
    config = work / f"{site.name}.yml"
    config.write_text(
        f"masterDir: {str(site)!r}\n"
        "directories:\n"
        f"  - {str(media / TOP)!r}\n"
        f"  - {str(media / 'pinterest')!r}\n"
        f"cache_file: {str(work / 'media.sqlite3')!r}\n",
        encoding="utf-8",
    )
    for old in site.glob("*.html"):  # pages of boards that no longer exist
        old.unlink()
    repo = Path(__file__).resolve().parent.parent
    pythonpath = [str(repo), os.environ.get("PYTHONPATH", "")]
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, pythonpath))}
    cmd = [sys.executable, "-m", "pixBoards", "--config", str(config)]
    subprocess.run(cmd, cwd=work, env=env, check=True)

    # Local boards link to file:// URIs; GitHub Pages needs paths relative to the site.
    prefix = re.compile(re.escape(site.resolve().as_uri() + "/"))
    for page in site.glob("*.html"):
        text = page.read_text(encoding="utf-8")
        page.write_text(prefix.sub("", text), encoding="utf-8")
        if "file://" in page.read_text(encoding="utf-8"):
            raise SystemExit(f"{page.name} still has file:// links")


def write_credits(site, credits):
    lines = [
        "# Credits",
        "",
        f"Images under `media/{TOP}/` are public-domain works from the",
        "[Art Institute of Chicago](https://www.artic.edu/open-access), released under",
        "[CC0](https://creativecommons.org/publicdomain/zero/1.0/).",
        "",
        "Images under `media/pinterest/` are saves from a personal Pinterest account and are",
        "shown only as an example of pixBoards' Pinterest links; they belong to their owners.",
        "",
    ]
    for board in BOARDS:
        lines += [f"## {board}", ""]
        for b, art in credits:
            if b == board:
                artist = art.get("artist_title") or "Unknown artist"
                date = f", {art['date_display']}" if art.get("date_display") else ""
                url = f"https://www.artic.edu/artworks/{art['id']}"
                lines.append(f"- [{art['title']}]({url}), {artist}{date}")
        lines.append("")
    (site / "CREDITS.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    here = Path(__file__).resolve().parent.parent
    parser.add_argument("--site", type=Path, default=here.parent / "exampleBoard")
    parser.add_argument("--pinterest", type=Path, default=Path.home() / "gallery-dl/pinterest")
    args = parser.parse_args()
    site = args.site.expanduser().resolve()
    media = site / "media"
    # boards from older versions of the example site
    for old in ("wizards", "deZine"):
        if (media / old).is_dir():
            shutil.rmtree(media / old)
    credits = []
    fetch_artworks(media, credits)
    copy_pinterest(args.pinterest.expanduser(), media)
    build(site)
    write_credits(site, credits)
    print(f"built {site}")


if __name__ == "__main__":
    main()
