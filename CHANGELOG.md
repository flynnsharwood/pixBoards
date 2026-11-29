# Changelog

## 2.4.0
- Eight more color palettes: `solarized-dark`, `rose-pine`, `everforest`, `kanagawa`,
  `monokai`, `one-dark`, and two light ones, `github-light` and `paper` (sepia).
- `--sidecar` is deprecated. It still works, but prints a warning: a sidecar link overrides the
  cached link on the page without updating the database. It will be reworked or removed
  (see `docs/tasks.md`).
- New contributor docs: `docs/contributing.md` (how each module works and how to make common
  changes) and `docs/testing.md` (the test suite).

## 2.3.1
- Justified layout: photos stored sideways with an EXIF rotation (most phone photos) got
  landscape boxes for portrait pictures, leaving wide empty boxes (thumbnailed or not). Image
  sizes now apply the EXIF rotation, like browsers and thumbnails do. The media cache re-reads
  the sizes of all files once (hashes are kept).

## 2.3.0
- Color palettes: `palette` in the config (or `--palette`) picks one of `pixboards` (the
  original grey, magenta and purple, the default), `dracula`, `synthwave`, `catppuccin`, `nord`,
  `gruvbox`, `tokyo-night`, `solarized-light` and `mono`. Every color in `styles.css` is now a
  CSS variable, and each palette is a block of them on `<html data-palette>`.

## 2.2.0
- File database in the masterDir (`pixboards.sqlite3`, on by default; `local_db: false` turns it
  off, `local_db_file` moves it). Every build records each file's MD5, size, dimensions and file
  name, and every hosted link (same columns as `image_cache`). It stores no local paths, so it
  is safe to publish with `--gitPush`, and takes about 160 bytes per file. Local and `--upload`
  builds of a config share it.
- `--upload` uses links from the file database when PostgreSQL has none (and copies them into
  PostgreSQL), and `--upload --useSaved` works when the PostgreSQL server can't be reached.
- `--upload` shows its progress: the number of files and folders, then for each folder how many
  files are already linked and how many will be uploaded, and a line for every upload (size,
  time, account). Hashing or reading many new files, and making thumbnails, also log progress.

## 2.1.0
- Optional thumbnails (`thumbnails: true` in the config, or `--thumbnails`): big local images
  get a small WebP copy for the board grid and the index covers, while the lightbox, "open" and
  copy link keep the original. Only files over `thumb_min_kb` (default 1 MB) that are bigger
  than the thumbnail (`thumb_size`, the shorter side, default 600 px) are thumbnailed; smaller
  files are used as they are. Thumbnails go to `thumbnails/` in the output folder (the masterDir
  for local builds), are named by content hash and are reused on later runs.
- The random and recent boards can be turned on in the config (`random_board`,
  `recent_board`); `--random` / `--recent` still override them, and `0` turns them off.

## 2.0.0
- Several imgchest accounts, one key each (`IMG_CHEST_API_KEY_<NAME>`). A refused key fails over
  to the next account. `--account` or `imgchest_accounts` picks which to use. Links record
  their account.
- Accounts that run out of storage are flagged in the database (`imgchest_accounts`, shared with
  imguploader) and skipped on later runs.
- imgchest's hourly limit (HTTP 429) stops uploads for the run.
- `--upload` works with configs that have no database keys.
- Schema upgrades lock `image_cache` only when a column is actually missing, so pixBoards can run
  while imguploader uploads.
- New index page: the folder tree (no thumbnails) on the left two fifths; on the right, every board
  below the selected folder as Pinterest-style cards (a three-image cover, name, image and board
  counts, location), its own boards first and each deeper level after a break. Clicking a folder
  switches without a page load; the URL hash keeps the folder for back/forward, and the search box
  filters both sides. The two sides stack on phones.
- Folders in the index count the images of their nested boards (they showed `[0]`).

## 1.0.1

- Big internal refactor: nothing runs at import time, and `pixboards` / `python -m pixBoards`
  return proper exit codes.
- Justified layout rewritten:
  - rows fill the width edge to edge;
  - nothing is cropped;
  - the last row isn't stretched;
  - image sizes are known before the images load.
- Board pages:
  - sticky toolbar;
  - lightbox: click an image to open it; Shift+click copies its link;
  - keyboard shortcuts: ←/→ change page, R opens a random page, J switches the layout;
  - row-height slider, back-to-top button and a working jump-to-page box;
  - a "Random Page" button above the grid.
- Index: thumbnails, collapsible folders, a search box.
- Optional "open on Pinterest" links for gallery-dl downloads (`pinterest_<pinId>` file names):
  - a toolbar toggle, a hover badge, a lightbox link and the P key;
  - off by default; `source_links: true` turns it on.
- Much faster re-runs: hashes, image sizes and dates are cached in `~/.cache/pixboards`, so only
  new or changed files are read. A warm run over about 5,000 images takes about 0.3 s.
- Uploads:
  - links always line up with their files;
  - each upload is saved immediately;
  - database errors roll back;
  - requests time out;
  - files are sent with their real MIME types.
- Flags:
  - `--recent N` keeps the newest N images (EXIF date, else file time);
  - `--reddit` sorts by reddit post id;
  - `--gitPush` works and never exposes the token.
- New config keys: `default_layout`, `row_height` (was `height`), `lazy_loading`, `source_links`,
  `json_dump`, `cache_file`. `~` and `$VARS` work in paths.
- Packaging:
  - `pyproject.toml`; Python 3.10 or newer is required;
  - database and upload dependencies are optional (`pip install "pixboards[upload]"`);
  - pytest suite and GitHub Actions CI.
- The repo is Linux-first: `scripts/publish.sh` and `scripts/release.sh` replace the Windows batch
  files, and `gui.py` and `main.py` are gone.
- More detail in [docs/1.0.1-report.md](docs/1.0.1-report.md).

## 0.2.33
- Recent boards sort by image metadata properly.
- Layout and column settings work on local HTML files too; they are saved in both a cookie and
  localStorage.

## 0.2.31
- Several bug fixes.
- The input folder is no longer cluttered with JSON dumps.

## 0.2.30
- Fixed `default_layout` not working.

## 0.2.29
- Row height for the justified layout can be set.

## 0.2.26
- The page background is a random image from the page.
- The title and heading use the board name, and there is a favicon (in the templates folder).
- Works without a running PostgreSQL server.
- The repository moved to https://github.com/flynnsharwood/pixBoards.
