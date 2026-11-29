"""Optional thumbnails: small WebP copies of big local images.

Board grids and index covers show the thumbnail; the lightbox, "open" and copy link keep the
original. Only images that are big on disk (``thumb_min_kb``) *and* bigger than the thumbnail
would be get one, so small files are used as they are. Thumbnails are named by the file's
MD5 (from the media cache), so renamed or moved files reuse theirs, and live in
``<outputDir>/thumbnails`` (the masterDir for local builds), which pages link relatively.
"""

from __future__ import annotations

import logging
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List

from pixBoards.media import MediaItem

logger = logging.getLogger(__name__)

THUMB_DIR = "thumbnails"
# GIFs would lose their animation; HEIC and videos can't be read by Pillow.
NO_THUMB_EXTENSIONS = (".gif", ".heic")


def wants_thumbnail(item: MediaItem, min_bytes: int, size: int) -> bool:
    """True for a local image that is big on disk and bigger than its thumbnail would be."""
    if item.path is None or item.is_video or item.ext in NO_THUMB_EXTENSIONS:
        return False
    try:
        if item.path.stat().st_size < min_bytes:
            return False
    except OSError:
        return False
    # Sizes come from the media cache; without one, let make_thumbnail decide.
    if item.width and item.height and min(item.width, item.height) <= size:
        return False
    return True


def make_thumbnail(src: Path, dest: Path, size: int) -> bool:
    """Write a WebP copy of ``src`` whose shorter side is ``size`` px.

    Returns False (and writes nothing) when the image is already that small. EXIF rotation
    is applied, because the thumbnail carries no EXIF and browsers rotate the original.
    """
    from PIL import Image, ImageOps

    with Image.open(src) as img:
        w, h = img.size
        if min(w, h) <= size:
            return False
        scale = size / min(w, h)
        # JPEG: decode at a reduced scale straight away (much faster for big photos)
        img.draft("RGB", (math.ceil(w * scale), math.ceil(h * scale)))
        img = ImageOps.exif_transpose(img)
        w, h = img.size
        scale = size / min(w, h)
        if scale < 1:
            img.thumbnail((max(1, round(w * scale)), max(1, round(h * scale))))
        has_alpha = img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info
        img = img.convert("RGBA" if has_alpha else "RGB")
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".tmp")
        img.save(tmp, "WEBP", quality=80, method=4)
    tmp.replace(dest)
    return True


def add_thumbnails(boards, config, cache, workers: int = 4) -> Dict[str, int]:
    """Give every big local image of ``boards`` a thumbnail (``item.thumb``).

    Existing thumbnails are reused. Returns counts for the log line and tests.
    """
    min_bytes = int(config.get("thumb_min_kb", 1024)) * 1024
    size = int(config.get("thumb_size", 600))
    out = Path(config["outputDir"]) / THUMB_DIR

    by_path: Dict[Path, List[MediaItem]] = {}
    for board in boards:
        for item in board.items:
            if item.path is not None:
                by_path.setdefault(item.path, []).append(item)
    candidates = [p for p, items in by_path.items() if wants_thumbnail(items[0], min_bytes, size)]
    hashes = cache.hashes(candidates)
    todo = [(p, out / f"{h}.webp") for p, h in hashes.items() if not (out / f"{h}.webp").exists()]

    def work(job):
        src, dest = job
        try:
            return make_thumbnail(src, dest, size)
        except Exception as e:  # unreadable or too large for Pillow: keep the original
            logger.warning(f"no thumbnail for {src}: {e}")
            return False

    if todo:
        logger.info(f"thumbnails: making {len(todo)} (big images only; reused on later runs)")
    made = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for n, ok in enumerate(pool.map(work, todo), 1):
            made += ok
            if n % 50 == 0 and n < len(todo):
                logger.info(f"thumbnails: {n}/{len(todo)}")

    used = 0
    for path, digest in hashes.items():
        if (out / f"{digest}.webp").exists():
            used += 1
            for item in by_path[path]:
                item.thumb = f"{THUMB_DIR}/{digest}.webp"
    stats = {
        "images": len(by_path),
        "small": len(by_path) - len(candidates),
        "made": made,
        "reused": used - made,
    }
    logger.info(
        f"thumbnails: {made} new, {stats['reused']} reused, "
        f"{stats['small']} small images used as they are"
    )
    return stats
