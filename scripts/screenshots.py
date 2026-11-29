"""Take README screenshots of a built pixBoards site with Playwright.

Usage:
    python scripts/screenshots.py [--site ~/Desktop/pinterest] [--out ~/Desktop/pixboards_screenshots]

Needs `pip install playwright` and `playwright install chromium`. Writes full-size PNGs;
the README uses JPEG copies in docs/screenshots/ (see `--readme`).
"""

import argparse
from pathlib import Path
from urllib.parse import quote

PREFIX = "pinterest_~coerciasink_~"
WIZARDS = PREFIX + "wizards_001.html"
GOOD_DES = PREFIX + "good des_001.html"

# Published name -> PNG taken below.
README_SHOTS = {
    "board-masonry.jpg": "02-wizards-masonry.png",
    "board-justified.jpg": "03-gooddes-justified.png",
    "lightbox.jpg": "04-gooddes-lightbox.png",
    "pinterest-links.jpg": "05-wizards-pinterest-links.png",
}


def settle(page):
    """Wait until the page and its images have loaded."""
    page.wait_for_load_state("load")
    page.evaluate(
        """() => Promise.all([...document.images].map(i => i.complete ? 0 :
           new Promise(r => { i.onload = i.onerror = r; setTimeout(r, 8000); })))"""
    )
    page.wait_for_timeout(600)


def use_layout(page, want):
    # The button names the layout it switches to.
    if want in page.inner_text("#toggleLayout").lower():
        page.click("#toggleLayout")
        page.wait_for_timeout(500)
        settle(page)


def take(site, out):
    from playwright.sync_api import sync_playwright

    def url(name):
        return "file://" + quote(str(site / name))

    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        desk = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
        page = desk.new_page()

        page.goto(url("index.html"))
        settle(page)
        page.screenshot(path=out / "01-index.png")
        page.fill("input[type=search], input[placeholder*=ilter]", "wizards")
        page.wait_for_timeout(400)
        page.screenshot(path=out / "01b-index-search-wizards.png")

        page.goto(url(WIZARDS))
        settle(page)
        use_layout(page, "masonry")
        page.screenshot(path=out / "02-wizards-masonry.png")

        page.goto(url(GOOD_DES))
        settle(page)
        use_layout(page, "justified")
        page.screenshot(path=out / "03-gooddes-justified.png")

        page.click(".item > a.media >> nth=0")
        page.wait_for_timeout(900)
        page.screenshot(path=out / "04-gooddes-lightbox.png")
        page.keyboard.press("Escape")

        page.goto(url(WIZARDS))
        settle(page)
        page.check("#sourceLinksInput")
        page.wait_for_timeout(400)
        page.locator(".item").nth(1).hover()
        page.wait_for_timeout(300)
        page.screenshot(path=out / "05-wizards-pinterest-links.png")
        page.uncheck("#sourceLinksInput")  # settings persist; leave the default

        phone = browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=3,
            is_mobile=True,
            has_touch=True,
        )
        mobile = phone.new_page()
        mobile.goto(url(WIZARDS))
        settle(mobile)
        mobile.screenshot(path=out / "06-wizards-phone.png")
        mobile.goto(url("index.html"))
        settle(mobile)
        mobile.screenshot(path=out / "07-index-phone.png")
        browser.close()


def export_readme(out, dest, width=1440):
    """Write smaller JPEG copies of the README screenshots to `dest`."""
    from PIL import Image

    dest.mkdir(parents=True, exist_ok=True)
    for name, png in README_SHOTS.items():
        with Image.open(out / png) as img:
            img = img.convert("RGB")
            img.thumbnail((width, width))
            img.save(dest / name, quality=82, optimize=True, progressive=True)
        print(dest / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--site", type=Path, default=Path.home() / "Desktop/pinterest")
    parser.add_argument("--out", type=Path, default=Path.home() / "Desktop/pixboards_screenshots")
    parser.add_argument(
        "--readme",
        type=Path,
        metavar="DIR",
        help="also write the README JPEGs to DIR (docs/screenshots)",
    )
    args = parser.parse_args()
    take(args.site.expanduser(), args.out.expanduser())
    if args.readme:
        export_readme(args.out.expanduser(), args.readme)


if __name__ == "__main__":
    main()
