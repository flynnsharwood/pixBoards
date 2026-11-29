"""A small SQLite database of file hashes and links, kept in the masterDir.

Every build records each local file (MD5, size, width, height, file name) and each hosted link
(same columns as PostgreSQL's ``image_cache``: hash, link, filename, account, uploaded_at).
The site folder then carries its own hash -> link map: ``--upload --useSaved`` can rebuild
without a PostgreSQL server, and links found only here are copied back into PostgreSQL.

No local paths are stored (only file names, which the pages show anyway), so the file is safe
to publish with ``--gitPush``. Rows of deleted files are kept; the file stays small (a few
hundred bytes per image). On by default; ``local_db: false`` in the config turns it off.
"""

from __future__ import annotations

import logging
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, Optional

logger = logging.getLogger(__name__)

DB_FILE = "pixboards.sqlite3"


def db_path(config) -> Path:
    """``local_db_file`` if set, else ``<masterDir>/pixboards.sqlite3`` (shared by local and
    ``--upload`` builds of the same config)."""
    if config.get("local_db_file"):
        return Path(config["local_db_file"])
    return Path(config["masterDir"]) / DB_FILE


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class LocalDB:
    """``with LocalDB(path) as db: db.lookup_links(hashes); db.save_link(...); db.record(...)``"""

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS files (
                hash TEXT PRIMARY KEY,
                size INTEGER,
                width INTEGER,
                height INTEGER,
                filename TEXT,
                seen_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS links (
                hash TEXT PRIMARY KEY,
                link TEXT NOT NULL,
                filename TEXT,
                account TEXT,
                uploaded_at TEXT NOT NULL
            );
            """
        )

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        if self.conn is not None:
            self.conn.commit()
            self.conn.close()
            self.conn = None

    def lookup_links(self, hashes: Iterable[str]) -> Dict[str, str]:
        hashes = list(set(hashes))
        found = {}
        for i in range(0, len(hashes), 500):  # stay under SQLite's variable limit
            chunk = hashes[i : i + 500]
            marks = ",".join("?" * len(chunk))
            rows = self.conn.execute(
                f"SELECT hash, link FROM links WHERE hash IN ({marks})", chunk
            ).fetchall()
            found.update(rows)
        return found

    def save_link(
        self, hash_val: str, link: str, filename: Optional[str] = None, account=None
    ) -> None:
        """Insert a link; an existing row keeps its link and gains a missing filename/account."""
        self.conn.execute(
            """INSERT INTO links (hash, link, filename, account, uploaded_at)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT (hash) DO UPDATE SET
                   filename = COALESCE(links.filename, excluded.filename),
                   account = COALESCE(links.account, excluded.account)""",
            (hash_val, link, filename, account, _now()),
        )

    def record_files(self, paths, cache) -> Dict[Path, str]:
        """Record local files (hash, size, dimensions, name). Returns path -> hash."""
        paths = list(dict.fromkeys(paths))
        hashes = cache.hashes(paths)
        info = cache.info(list(hashes))
        now = _now()
        rows = []
        for path, digest in hashes.items():
            width, height, _ = info.get(path, (None, None, None))
            try:
                size = os.stat(path).st_size
            except OSError:
                size = None
            rows.append((digest, size, width, height, path.name, now))
        self.conn.executemany(
            """INSERT INTO files (hash, size, width, height, filename, seen_at)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT (hash) DO UPDATE SET
                   size = excluded.size, width = excluded.width, height = excluded.height,
                   filename = excluded.filename, seen_at = excluded.seen_at""",
            rows,
        )
        self.conn.commit()
        return hashes

    def record(self, boards, cache) -> Dict[str, int]:
        """Record every local file of ``boards`` and every hosted link. Returns counts."""
        items = {}
        for board in boards:
            for item in board.items:
                if item.path is not None:
                    items.setdefault(item.path, item)
        hashes = self.record_files(items, cache)
        links = 0
        for path, digest in hashes.items():
            src = items[path].src
            if src.startswith(("http://", "https://")):
                self.save_link(digest, src, path.name)
                links += 1
        self.conn.commit()
        files = self.conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
        total_links = self.conn.execute("SELECT COUNT(*) FROM links").fetchone()[0]
        logger.info(
            f"file database {self.path}: {files} files and {total_links} links "
            f"({len(hashes)} files and {links} links on these boards)"
        )
        return {"files": len(hashes), "links": links, "total_links": total_links}
