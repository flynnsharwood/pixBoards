# Contributing to pixBoards

This document explains how pixBoards works inside: what each module does, how they fit
together, the rules the code follows, and step-by-step recipes for common changes. It assumes
you have read the [user guide](guide.md) and know what boards, the index, the config and the
caches are from a user's point of view. The test suite has its own document,
[testing.md](testing.md).

**Contents**

1. [Setting up](#1-setting-up)
2. [Repository map](#2-repository-map)
3. [One build, step by step](#3-one-build-step-by-step)
4. [The modules](#4-the-modules)
5. [Templates, CSS and JavaScript](#5-templates-css-and-javascript)
6. [Data stores and their schemas](#6-data-stores-and-their-schemas)
7. [Rules the code follows](#7-rules-the-code-follows)
8. [Recipes for common changes](#8-recipes-for-common-changes)
9. [Before you commit](#9-before-you-commit)
10. [Releasing](#10-releasing)

---

## 1. Setting up

```sh
git clone https://github.com/flynnsharwood/pixBoards.git && cd pixBoards
python -m venv .venv && . .venv/bin/activate
pip install -e ".[upload,test]" ruff
pytest -q
ruff check pixBoards tests scripts && ruff format --check pixBoards tests scripts
```

`-e` (editable) means the `pixboards` command runs your checkout, so changes take effect without
reinstalling. `python -m pixBoards ...` does the same as `pixboards ...`.

For a quick manual check, build a site from any folder of pictures into a scratch folder:

```sh
mkdir -p /tmp/pb && cd /tmp/pb && python -m pixBoards --makeConfig
# set masterDir: /tmp/pb/site and directories: [~/Pictures] in config.yml
python -m pixBoards && xdg-open site/index.html
```

You don't need PostgreSQL or an imgchest account to work on anything except the upload path,
and the tests replace both with fakes.

## 2. Repository map

```
pixBoards/                  the package (everything that ships to PyPI)
├── __init__.py             __version__ (the only place it lives) and TEMPLATES_DIR
├── __main__.py             `python -m pixBoards` → cli.main()
├── cli.py                  entry point: wires everything together
├── arguments.py            command-line flags
├── config_loader.py        config file → validated config dict
├── media.py                file types and MediaItem (one record per picture)
├── mediacache.py           SQLite cache of hash / size / date per file
├── boardmakers.py          folders, uploads, link lists → Board objects; random/recent boards
├── classes.py              Board and Page
├── nest_boards.py          links boards into a tree
├── thumbnails.py           optional WebP thumbnails
├── localdb.py              the file database in the masterDir
├── imgchest.py             imgchest uploads, accounts, and the PostgreSQL link cache SQL
├── db.py                   PostgreSQL connection and the savedBoards table
├── create.py               rendering: Jinja templates → HTML files
├── git.py                  --gitPush
├── log_utils.py            logging setup
└── templates/
    ├── template.html       a board page
    ├── index_template.html the index (and folder sub-indexes)
    ├── template.css        → styles.css in the output
    ├── template.js         → script.js in the output
    ├── configTemplate.yml  what --makeConfig writes
    └── favicon.png
tests/                      pytest suite (see testing.md)
scripts/                    helper scripts, not packaged (see the user guide, section 16)
docs/                       guide, this file, testing, tasks, changelog-style reports, screenshots
config_example.yml          must be identical to templates/configTemplate.yml
CHANGELOG.md                user-facing changes per version
.github/workflows/          tests.yml (lint, tests, build), publish.yml (PyPI on release)
```

`archive/`, `configs/`, `logs/`, `.env`, `scripts/publish.conf` and `CLAUDE.md` are git-ignored
personal files; don't add them.

## 3. One build, step by step

Everything starts in `cli.main(argv)`. A normal build:

```mermaid
flowchart TD
    A[parse_args] --> B[build_config]
    B --> C[open LocalDB<br/>if local_db]
    C --> D[create_conn<br/>only --upload / --saveBoards]
    D --> E[MediaCache]
    E --> F[build_boards]
    F --> G[add_thumbnails<br/>if thumbnails]
    G --> H[local_db.record]
    H --> I[assign_nested_boards]
    I --> J[write_output]
    J --> K[dump_json / save_boards<br/>optional]
    K --> L[push_output<br/>--gitPush]
```

1. **Arguments and config.** `parse_args` returns an `argparse.Namespace`; `build_config(args)`
   loads the YAML, applies defaults and command-line overrides, validates, and adds the derived
   keys `masterDir` and `outputDir`. Any problem raises `ConfigError`, which `main` turns into
   a logged error and exit code 1.
2. **Stores.** The file database (`LocalDB`) opens if `local_db` is on. A PostgreSQL connection
   opens only for `--upload` / `--saveBoards`; if it fails, `--upload --useSaved` carries on
   without it (links come from the file database), anything else stops with exit code 1.
3. **Boards.** Inside `with MediaCache(...)`, `build_boards` makes a flat list of `Board`
   objects:
   - from link lists (`boardsForImglist`) if `--useLists` / `--imageLists`;
   - from folders: `standardBoards` (offline) or `uploadBoards` (online);
   - then the random and recent boards, built from the boards above;
   - then every board is paginated.
4. **Thumbnails** (optional) set `MediaItem.thumb` on big local images.
5. **File database:** `record` stores every file's hash/size/dimensions and every hosted link.
6. **Nesting.** `assign_nested_boards` attaches each board to its parent (by name) and returns
   the top-level boards.
7. **Rendering.** `write_output` writes every page, the index, a sub-index for each folder
   without files of its own, and the static files.
8. **Extras:** `dump.json`, `savedBoards` rows, then `--gitPush`.

`main` returns an exit code (0 ok, 1 error) instead of calling `sys.exit`, so tests can call it
directly with an argument list.

## 4. The modules

### `cli.py`

The only module that parses arguments, reads the config, sets up logging, opens connections and
caches, and touches the network. Everything else receives what it needs as parameters.

- `main(argv=None) -> int`: the pipeline above. Cleans up the connection and file database in a
  `finally`.
- `build_boards(args, config, conn, cache, local_db=None)`: picks the board makers from the
  flags. Note the rule "link lists replace folders unless `--includeLocal`".
- Deprecation warnings for flags (currently `--sidecar`) are logged here, near the top of
  `main`.

### `arguments.py`

`build_parser()` defines the flags, `parse_args(argv)` parses them. Conventions:

- A flag that overrides a config key defaults to `None`, so `config_loader._override` can tell
  "not given" from "given as 0 / False". Booleans use `argparse.BooleanOptionalAction`
  (`--thumbnails` / `--no-thumbnails`).
- Flags with a fixed set of values use `choices=` (`--palette` takes `config_loader.PALETTES`).
- Old spellings stay as aliases (`--recent` / `--desc`).

### `config_loader.py`

- `load_config(path)`: YAML → dict; missing file, bad YAML or a non-mapping raise `ConfigError`.
- `make_config(path)`: copies `templates/configTemplate.yml`; opens with mode `"x"` so it never
  overwrites.
- `build_config(args)`: the single place where defaults live. It also:
  - accepts old key names (`height` → `row_height`, `lazy-loading` → `lazy_loading`) via
    `_first`;
  - applies command-line overrides via `_override(args, name, value, default)` (command line,
    then config, then default) or `args.x or config.get(...)` for older keys;
  - validates enumerations (`default_layout` in `LAYOUTS`, `palette` in `PALETTES`);
  - expands `~` and `$VARS` in paths;
  - derives the output folder: `<dirname(masterDir)>/<config file name>` with `--config`,
    `<dirname(masterDir)>/<folder name>` with `--dir`, plus `_upload` with `--upload`.
    `masterDir` in the returned config is already this derived folder.

`build_config` must stay importable and side-effect free: `scripts/publish.sh` imports it to find
output folders.

### `media.py`

- Extension lists: `IMAGE_EXTENSIONS`, `VIDEO_MIME_TYPES` / `VIDEO_EXTENSIONS`,
  `MEDIA_EXTENSIONS`; `is_media(name)` decides what the scanner picks up.
- `MediaItem` (dataclass), one per picture or video:
  - `src`: what pages link to (`file://` URI offline, `https://` online or from lists);
  - `path`: the local file, if any (upload boards keep it too, for sizes and dates);
  - `hash`: MD5, set on upload boards;
  - `width`, `height`, `timestamp`: from the media cache;
  - `thumb`: relative path of the thumbnail, if any;
  - properties: `preview` (`thumb or src`), `name`, `ext`, `is_video`, `mime`, `aspect`, and
    `source` (the Pinterest pin URL parsed from gallery-dl file names).

Boards hold lists of `MediaItem`s. Never keep parallel lists (links in one, paths in another):
that is how links used to end up on the wrong pictures.

### `mediacache.py`

`MediaCache` is an SQLite table `media(path, size, mtime_ns, md5, width, height, taken)`.

- An entry is trusted only while the file's size and `mtime_ns` match (`_load`); otherwise its
  fields count as missing.
- `hashes(paths)` fills missing MD5s; `info(paths)` fills missing (width, height, taken). Both
  only compute what's missing, in a thread pool (`_map`), and log progress for 50+ files.
- `read_image_info` reads only the header with Pillow. It swaps width and height for EXIF
  orientations 5–8, because browsers and thumbnails show those photos rotated. The date is EXIF
  `DateTimeOriginal`, else `DateTime`, else the file's mtime.
- `PRAGMA user_version` versions the cache (`CACHE_VERSION`). When the meaning of a cached
  value changes, bump it and clear the affected columns in `__init__` (see recipe
  [8.8](#88-change-what-the-media-cache-stores)).

### `boardmakers.py`

- `scan_directories(directories)`: walks each folder (sorted), yields `(board name, media
  files)` for every folder, including ones without files. Names are the path relative to the
  top folder's parent, with `os.sep` replaced by `_~`. Each top folder is resolved once; paths
  under it are joined, not resolved (a big speed-up on large trees).
- `standardBoards`: `MediaItem(src=file URI, path=...)` per file, sizes and dates from the cache,
  `dummy=True` for folders without files.
- `uploadBoards`: one `Uploader` per run; per folder, `imgchest.process_images` turns files into
  hosted `MediaItem`s. A database error in one folder skips that folder and continues. Logs
  totals and per-account counts at the end.
- `boardsForImglist`: one board per text file, one `MediaItem(src=line)` per non-empty line.
- `randomBoard`, `descBoard` (recent), `reddit_sort_key`: built from all items of the other
  boards, de-duplicated by `src` (`_all_items`).
- `dump_json`.

### `classes.py` and `nest_boards.py`

- `Board(name, output_dir, items, dummy=False, from_list=False)`. `clean_name` is the last part
  of the name, `parent` the rest. `paginate(per_page, padding, paginate)` builds `Page`
  objects; `page_filename(n, padding)` is `<name>_<n padded>.html`.
- `total_imgs` counts nested boards too; `cover_images(n)` takes the board's own non-video
  items first, then one from each nested board in turn; `first_image()` is `cover_images(1)`.
- `NEST_SEPARATOR = "_~"` is the only link between a board and its parent: `assign_nested_boards`
  attaches each board to its closest existing ancestor by name and returns the roots. It is
  also used in page file names, so changing it changes every URL.

### `thumbnails.py`

- `wants_thumbnail(item, min_bytes, size)`: local, not a video/GIF/HEIC, file over `min_bytes`,
  shorter side over `size` (skipped when the size is unknown; `make_thumbnail` decides then).
- `make_thumbnail(src, dest, size)`: Pillow `draft()` for fast JPEG decoding, `exif_transpose`,
  resize so the shorter side is `size`, WebP quality 80, keeps alpha; writes to a temporary file
  and renames, so a crash never leaves half a thumbnail.
- `add_thumbnails(boards, config, cache)`: names thumbnails `<md5>.webp` in
  `<outputDir>/thumbnails`, makes missing ones in 4 threads, sets `item.thumb` to the relative
  path. Returns counts (for logs and tests). Never deletes old thumbnails.

Thumbnails only change `preview`. Anything that should open or copy the real file uses `src`.

### `localdb.py`

`LocalDB(path)`: SQLite at `db_path(config)` (`local_db_file`, else `<masterDir>/pixboards.sqlite3`;
the masterDir is shared by the offline and `_upload` builds of a config).

- Tables `files(hash PK, size, width, height, filename, seen_at)` and
  `links(hash PK, link, filename, account, uploaded_at)` (the same columns as `image_cache`).
- `lookup_links(hashes)` (chunks of 500, under SQLite's variable limit), `save_link(...)` (an
  existing row keeps its link; missing filename/account are filled in), `record_files(paths,
  cache)`, `record(boards, cache)`.
- It must never store local paths: it gets published with `--gitPush`. A test checks that the
  database dump contains no temp-folder path.

### `imgchest.py`

The upload side: API keys, uploads, and all SQL for the PostgreSQL link cache.

- **Keys:** `load_keys()` reads every `IMG_CHEST_API_KEY[_NAME]` variable (from the environment,
  after loading `.env` from the working directory) into `ApiKey(var, account, token)`. Order:
  `--account` / `imgchest_accounts` / `IMG_CHEST_ACCOUNTS`, then `default`, then natural sort.
  `ApiKey.fingerprint` (a hash of the token) identifies an account in the database without
  storing the token.
- **`upload_image(path, token)`:** one imgchest post per file, then a second request for the
  direct link. 401/403/429 raise `UploadsBlocked`, other failures `UploadError`.
- **`Uploader`:** one per run, callable as `uploader(path) -> link`.
  - 401/403: that account is retired for the run, and the same file is retried with the next.
    A 403 mentioning storage also calls `flag_full` (table `imgchest_accounts`, shared with
    imguploader); accounts flagged full are skipped from the start.
  - 429: the whole run stops uploading (`blocked`); later calls fail at once. Never retry or
    rotate on 429: the limit is per connection, and hammering it makes it worse.
  - Counts `uploaded` and `per_account` for the summary.
- **SQL helpers:** `ensure_cache_table` (creates `image_cache`; adds `ADDED_COLUMNS` only when
  missing, because `ALTER TABLE` takes a lock that deadlocked against a running imguploader),
  `lookup_links`, `save_link`, `backfill_filenames`, `full_accounts`, `flag_full`. Table names
  always go through `psycopg2.sql.Identifier` (`_table`); values are always parameters.
- **`process_images(paths, conn, table, cache, ...)`:** for a folder's files, in order: hash all
  (and record them in the file database), look up PostgreSQL then the file database, then per
  file: sidecar link (deprecated), cached link, or upload. Each new link is saved and
  committed immediately (an interrupted run keeps its uploads). Files without a link are
  skipped and appended to `logs/skipped_images.log`. Returns `MediaItem`s in input order.
  Database errors roll back and propagate (the caller skips the folder).

### `db.py`

- `create_conn(config)`: imports psycopg2 lazily; connection errors become
  `DatabaseUnavailable` (also raised when psycopg2 isn't installed). No password in the config
  means libpq's `PGPASSWORD` / `~/.pgpass`.
- `create_boards_table`, `save_boards`: the `savedBoards` table (`--saveBoards`), one
  transaction per run.

### `create.py`

Rendering. `ENV` is a Jinja `Environment` with **autoescape on** (file names can contain
quotes and `<`; a test feeds it a malicious name).

- `render_page(page, config, timestamp)`: one board page. The context is built by small
  helpers: `breadcrumb`, `pagination` (a window of `PAGE_WINDOW` links each side), `_item`
  (per `MediaItem`: `src`, `preview`, `name`, `copy_text`, `is_video`, `mime`, `ar` aspect
  ratio, `source`), `_settings` (layout, columns, row height, margin, lazy, source links,
  palette).
- `render_index(boards, config, timestamp, board=None)`: the index, or a folder's sub-index
  when `board` is given. `_tree` turns boards into nested dicts (id, parent, depth, location,
  name, href, count, own, sub_count, covers, children); `_flatten` and `_levels` turn that
  into the card list grouped by depth.
- `write_output(root_boards, boards, config)`: writes everything and copies `STATIC_FILES`
  (`template.css` → `styles.css`, `template.js` → `script.js`, favicon). Pages of boards that
  no longer exist are not deleted.

### `git.py`

`push_output(config)` reads `remote_url`, `gitUsername` and `GITHUB_PAT`, then
`git_push_repo` inits the output folder as a repo if needed, commits everything on `main`, sets
`origin` to the plain URL and pushes. The token goes to git through an inline credential helper
that reads environment variables, so it never appears in the URL, `.git/config`, the process
list or the logs.

### `log_utils.py`

`setup_logging()` attaches a file handler (`logs/<date>.log`, DEBUG) and a console handler
(INFO) to the `pixBoards` package logger, once. Modules use
`logger = logging.getLogger(__name__)` and never configure logging themselves. INFO is for what
a user wants to see during a run (progress, totals, warnings); details go to DEBUG.

## 5. Templates, CSS and JavaScript

The output is static, so the browser side is three files shared by every page: the HTML from
the templates, `styles.css` and `script.js`. Per-page values reach CSS and JS through `data-*`
attributes and CSS variables on `<html>` / `<body>`, never through generated JS.

### `template.html` (board page)

- `<html data-palette>`; `<body class="board-page" data-layout data-cols data-row-height
  data-source-links style="--margin; --cols">`.
- Each picture: `<div class="item" data-ar data-source>` containing `<a class="media"
  href="{{ src }}" data-copy>` with `<img src="{{ preview }}">` (or a `<video>`), and the
  Pinterest badge link. **JS selects `.item > a.media`**; the badge is another link, so don't
  loosen that selector.
- `data-ar` (aspect ratio from Python) lets the justified layout size boxes before images
  load: no layout shift.

### `index_template.html`

`main.index-split` holds `nav.board-tree` (nested `<ul>`, `<details>` for folders, links with
`data-id` and `data-folder`) and `section.board-cards` (`data-root`, a head with the up link,
title and "Open" link, and `.levels` with one `.cards-level` per depth). Each card is
`a.card[.folder]` with `data-id data-parent data-depth data-order data-name`, a `.cover.cover-N`
collage, title, meta and location. The server renders the groups for the page's root so it
works without JS; JS regroups them.

### `template.css`

- **Tokens first:** every color is a variable on `:root` (`--bg`, `--fg`, `--accent`,
  `--heading`, `--strong`, `--panel`, `--overlay`, `--line`, `--surface`, `--item-border`,
  `--control-*`, `--focus`). The `:root` values are the default palette, `pixboards`.
- **Palettes** are `:root[data-palette="name"]` blocks redefining those variables. Overlays on
  pictures (badges, toast, lightbox) use fixed dark colors on purpose.
- Layout classes: `.masonry-container` (CSS columns, `--cols`), `.justified-container` (flex;
  JS sets each box's size). The justified layout must never crop: boxes take the image's
  aspect ratio and images use `object-fit: contain`.
- The index split uses `--tree-width: 40%`; below 700 px everything stacks.

### `template.js`

Plain JS, no build step, no dependencies; `"use strict"`, functions initialised on
`DOMContentLoaded`.

- Settings: `setSetting` / `getSetting` use localStorage with a cookie fallback (some browsers
  have no localStorage on `file://`). Keys: `layout`, `columns`, `rowHeight`, `sourceLinks`.
- `initBoardPage`: applies the saved layout, wires the controls, re-justifies on resize
  (`ResizeObserver`) and when an image without `data-ar` loads, pagination jump form, random
  page, keyboard shortcuts.
- `justifyGallery(container, rowHeight)`: fills rows to the container width, choosing per row
  between adding one more image (shrink) and stopping (grow, at most `MAX_SCALE`). The last row
  keeps the target height.
- `initLightbox`, `initSourceLinks`, `initBackToTop`, `initIndexSearch`, `initIndexCards`
  (folder navigation by `#board=<id>`, level regrouping, search).

There are no JS unit tests; check changes in a browser (and see testing.md for the HTML-level
tests that pin the structure JS relies on).

## 6. Data stores and their schemas

| Store | Where | Owner module | Schema |
|---|---|---|---|
| media cache | `~/.cache/pixboards/media.sqlite3` | `mediacache.py` | `media(path PK, size, mtime_ns, md5, width, height, taken)`; `user_version` = `CACHE_VERSION` |
| file database | `<masterDir>/pixboards.sqlite3` | `localdb.py` | `files(hash PK, size, width, height, filename, seen_at)`, `links(hash PK, link, filename, account, uploaded_at)` |
| link cache | PostgreSQL `image_cache` (`tableName`) | `imgchest.py` | `hash PK, link, filename, uploaded_at, account` |
| full accounts | PostgreSQL `imgchest_accounts` | `imgchest.py` | `key_id PK` (key fingerprint), `account`, `reason`, `flagged_at`; created by `flag_full` |
| saved boards | PostgreSQL `savedBoards` | `db.py` | `id, title, output_path, subfolders[], num_images, created_at` |

`image_cache` and `imgchest_accounts` are shared with
[imguploader](https://github.com/flynnsharwood/imgUploader): keep their schemas identical in both
repositories, and never make pixBoards create or alter imguploader's other tables (such as
`image_mirrors`).

## 7. Rules the code follows

- **No work at import time.** No argument parsing, config reading, connections, `load_dotenv()`
  or `exit()` at module level. Pass `config` and flags as parameters.
- **Optional dependencies are imported inside functions.** psycopg2, requests and python-dotenv
  are only in the `[upload]` extra; the base install is Jinja2, Pillow and PyYAML.
- **Logging:** `logger = logging.getLogger(__name__)`; only `cli.main` calls `setup_logging()`.
- **Never log or print secrets** (API keys, tokens, database passwords).
- **HTML lives in templates,** not in Python strings.
- **Jinja context keys must not be dict method names** (`items`, `keys`, `values`, `get`,
  `update`, `pop`, `copy`): `x.items` in a template finds the method first. That's why the
  context uses `cards`, `levels`, `preview`, `copy_text`.
- **One `MediaItem` per file;** no parallel lists.
- **SQL:** identifiers via `psycopg2.sql.Identifier`, values as parameters, batch lookups.
  Schema upgrades go in `ADDED_COLUMNS` and only run when the column is missing.
- **imgchest:** stop on 429, fail over on 401/403. Don't add retry loops for 429.
- **The version lives only in `pixBoards/__init__.py`** (`pyproject.toml` reads it).
- **`config_example.yml` is a copy of `templates/configTemplate.yml`** (a test checks).
- **Pinterest:** pages always carry `data-source`; the toggle only changes visibility.
- **Linux paths.** Windows drives are reached as `/mnt/c` etc.
- **Style:** ruff (line length 100; rules E9, F, B, E722, I). Prefer small functions with
  docstrings that say *why*; comments explain decisions, not syntax.
- **Git:** no AI attribution trailers in commit messages.

## 8. Recipes for common changes

Each recipe lists every place to touch. After any of them: run the tests and ruff, update
`CHANGELOG.md`, and update the [user guide](guide.md) when users see the change.

### 8.1 Add a config key

1. `config_loader.build_config`: set the key with its default (and validate it, raising
   `ConfigError` with a clear message). If a flag can override it, use `_override`.
2. `templates/configTemplate.yml`: add it with a comment; copy the file to
   `config_example.yml` (`cp pixBoards/templates/configTemplate.yml config_example.yml`).
3. Read it where it's used, from the `config` dict passed in (never re-read the file).
4. Tests: a default and an override case in `tests/test_config.py`; a bad value in
   `test_bad_configs` if validated.
5. User guide, section 7 (the key tables).

### 8.2 Add a command-line flag

1. `arguments.build_parser`: default `None` if it overrides a config key; `choices=` for fixed
   values; `BooleanOptionalAction` for on/off.
2. Use it in `cli.py` (or through `build_config` if it's a config override).
3. Tests: through `main([...])` or `config_for(path, "--flag")`.
4. README usage table and user guide section 8.

To **deprecate** a flag (as with `--sidecar`): keep it working, add "deprecated" to its help,
log a warning in `cli.main`, add a task to `docs/tasks.md`, mark it in README / guide /
CHANGELOG, and add a test that it still works and warns.

### 8.3 Add a color palette

1. `templates/template.css`: copy an existing `:root[data-palette="..."]` block and set every
   variable (all of them: a missing one silently falls back to the default palette). Check
   contrast for `--fg` on `--bg` and `--control-fg` on `--control-bg`.
2. `config_loader.PALETTES`: add the name (lower case, hyphens).
3. `configTemplate.yml` (+ `config_example.yml`): add it to the `palette` comment.
4. `tests/test_config.py::test_every_palette_has_css` checks that steps 1 and 2 match.
5. Look at it on a real site (index and a board page). User guide section 11.

### 8.4 Add a new kind of board

1. Write a function in `boardmakers.py` returning `Board`s (or one `Board`) of `MediaItem`s.
   Use `_all_items(boards)` if it's built from other boards. Fill local sizes/dates with
   `add_local_info(items, cache)` when items have paths.
2. Call it from `cli.build_boards` before pagination, behind a config key / flag (8.1, 8.2).
3. Tests in `tests/test_boards.py` (the function) and `tests/test_cli.py` (a full run).

### 8.5 Change a board page or the index

1. Markup: `templates/template.html` / `index_template.html`. New values come from the context
   built in `create.py` (`_item`, `_settings`, `_tree`, ...); add them there, not as logic in
   the template.
2. Style: `template.css`, using the color variables (no new hard-coded colors).
3. Behaviour: `template.js`. Keep the selectors other code relies on (`.item > a.media`,
   `#gallery`, `data-*` names) or update every use.
4. Tests in `tests/test_render.py` parse the HTML and check structure; extend them for new
   attributes. Check the page in a browser, at desktop and phone width.
5. If the change is visible in the README screenshots, retake them
   (`scripts/screenshots.py --readme docs/screenshots`).

### 8.6 Support a new file type

1. `media.py`: add the extension to `IMAGE_EXTENSIONS`, or to `VIDEO_MIME_TYPES` with its MIME
   type.
2. If Pillow can't read it or a thumbnail would break it, add it to
   `thumbnails.NO_THUMB_EXTENSIONS`.
3. Test in `tests/test_boards.py` (scanning) and, if needed, `test_thumbnails.py`.

### 8.7 Add a column to `image_cache`

1. Append `(name, SQL type)` to `imgchest.ADDED_COLUMNS` (existing tables get it on the next
   run; new tables too, since `ensure_cache_table` runs the same loop).
2. Write it in `save_link` (and keep the `ON CONFLICT` rules sensible).
3. Mirror it in `localdb.py`'s `links` table if it belongs there.
4. Make the same change in imguploader.

### 8.8 Change what the media cache stores

If cached values stay valid, just add the column (with a migration in `MediaCache.__init__`).
If existing values become wrong (as in 2.3.1, when sizes started to apply EXIF rotation):

1. Bump `CACHE_VERSION`.
2. In `__init__`, for `user_version < CACHE_VERSION`, set the affected columns to `NULL`
   (keep `md5`: hashing is the expensive part), then store the new version.
3. Add a test that builds an "old" cache (set `user_version` back and plant wrong values) and
   checks they're re-read (see `test_old_cache_sizes_are_read_again`).

### 8.9 Add log output

Use the module's `logger`. INFO for progress a user waits on (follow `MediaCache._map`: only for
long jobs, and at most every few seconds), WARNING for something the user should fix, ERROR for
failures; everything else DEBUG. Never log secrets.

## 9. Before you commit

```sh
pytest -q
ruff check pixBoards tests scripts && ruff format --check pixBoards tests scripts
```

- `CHANGELOG.md`: a line under the next version for anything a user would notice.
- Bump `__version__` in `pixBoards/__init__.py` when a change is released: patch for fixes,
  minor for features, major for breaking changes (renamed files, removed flags).
- `docs/guide.md` for user-visible behaviour, this file for internal changes, `docs/tasks.md`
  for anything left to do.
- One topic per commit, with a message that says what changed and why.

CI (`.github/workflows/tests.yml`) runs the same lint and tests on Python 3.10 and 3.13 and
checks that the package builds.

## 10. Releasing

Two ways, both reading the version from `pixBoards/__init__.py`:

- **GitHub release:** publishing a release runs `.github/workflows/publish.yml`, which builds
  and uploads to PyPI with trusted publishing (pixBoards must be registered as a trusted
  publisher on PyPI; see `docs/tasks.md`).
- **By hand:** `scripts/release.sh` builds, runs `twine check`, asks, uploads with twine and
  tags `v<version>`. `scripts/release.sh -n` only builds and checks.
