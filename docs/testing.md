# The pixBoards test suite

How the tests are organised, what each file covers, the fakes that stand in for PostgreSQL and
imgchest, and how to write new tests. Read [contributing.md](contributing.md) first for how the
modules work; this document refers to them by name.

**Contents**

1. [Running the tests](#1-running-the-tests)
2. [How the suite is built](#2-how-the-suite-is-built)
3. [Shared fixtures](#3-shared-fixtures-conftestpy)
4. [What each test file covers](#4-what-each-test-file-covers)
5. [Fakes for PostgreSQL and imgchest](#5-fakes-for-postgresql-and-imgchest)
6. [Writing a new test](#6-writing-a-new-test)
7. [What is not tested automatically](#7-what-is-not-tested-automatically)
8. [Continuous integration](#8-continuous-integration)

---

## 1. Running the tests

```sh
pip install -e ".[upload,test]"     # pytest and the optional dependencies
pytest -q                           # everything (about 70 tests, under 2 seconds)
pytest tests/test_render.py         # one file
pytest -k palette                   # tests whose name contains "palette"
pytest -x --lf                      # stop at the first failure; rerun only last failures
pytest -vv tests/test_cli.py::test_full_run   # one test, verbose
```

The `[upload]` extra is needed because some tests import `requests`. Nothing needs a network
connection, a PostgreSQL server, an imgchest key or a browser.

Lint and format checks belong to the same "done" bar:

```sh
ruff check pixBoards tests scripts && ruff format --check pixBoards tests scripts
```

## 2. How the suite is built

- **pytest, plain functions.** No test classes, no unittest. A test's name says the behaviour
  it pins down (`test_links_stay_aligned_with_files`), so a failure reads like a sentence.
- **Real files, temporary folders.** Tests create small images with Pillow in pytest's
  `tmp_path` and run the real code on them: real scanning, real hashing, a real SQLite media
  cache, real Jinja rendering. Only the outside world (PostgreSQL, imgchest's HTTP API) is
  replaced.
- **Through the front door where possible.** Many tests call `cli.main([...])` with a config
  written into `tmp_path` and then inspect the output folder, exactly as a user would run the
  program. This is possible because nothing happens at import time and `main` returns an exit
  code instead of exiting (see contributing.md, section 7).
- **Isolation.** Every test gets its own `tmp_path`. Tests that run `main` call
  `monkeypatch.chdir(tmp_path)` so `config.yml` and `logs/` are looked up and written there,
  and set `cache_file` in the config so your real `~/.cache/pixboards` is never touched.
- **HTML is parsed, not string-matched,** when structure matters: `tests/test_render.py` uses
  small `html.parser.HTMLParser` subclasses to collect tags and attributes.

## 3. Shared fixtures (`conftest.py`)

| Fixture | Gives you |
|---|---|
| `make_image` | `make_image(path, size=(40, 30), mtime=None, taken=None) -> Path`: writes a solid-color image (format from the extension), creating folders. `mtime` sets the file time; `taken` (`"YYYY:MM:DD HH:MM:SS"`) writes an EXIF `DateTimeOriginal`. Images of different sizes have different hashes, which tests use to tell files apart. |
| `cache` | A `MediaCache` in `tmp_path/cache.sqlite3` with 2 worker threads, closed after the test. |
| `write_config` | `write_config(text, name="config.yml") -> Path`: writes YAML text into `tmp_path`. |

pytest's own fixtures used throughout: `tmp_path`, `monkeypatch` (replace functions, set
environment variables, change directory) and `caplog` (capture log output).

## 4. What each test file covers

### `test_config.py`: `config_loader`, `arguments`

The helper `config_for(path, *argv)` runs `build_config(parse_args(["--config", path, *argv]))`.

| Test | Pins down |
|---|---|
| `test_example_config_matches_template` | `config_example.yml` is byte-for-byte `templates/configTemplate.yml`. |
| `test_template_config_loads` | The template `--makeConfig` writes is a valid config. |
| `test_defaults_and_derived_dirs` | Defaults for a minimal config; output folder named after the config, `--dir`, `_upload`; `~` expansion; database defaults. |
| `test_cli_overrides_and_old_key_names` | Old keys (`height`, `lazy-loading`) still work; `--height`, `--col`, `--pageSize` override. |
| `test_extra_boards_and_thumbnails_from_config_or_cli` | `random_board`, `recent_board`, `thumbnails`, `thumb_*` defaults, config values, and overrides including `0` and `--no-thumbnails`. |
| `test_palette_from_config_or_cli` | Default palette, case-insensitive config value, `--palette` override. |
| `test_every_palette_has_css` | Every name in `PALETTES` (except the default) has exactly one `[data-palette="..."]` block in `template.css`, and vice versa. |
| `test_bad_configs` (parametrised) | Empty file, a list instead of a mapping, no `masterDir`, bad `default_layout`, broken YAML, unknown `palette` each raise `ConfigError` with a helpful message. |
| `test_missing_config` | A missing file says "not found". |
| `test_make_config_never_overwrites` | `--makeConfig` refuses to replace an existing file. |

### `test_mediacache.py`: `mediacache`

| Test | Pins down |
|---|---|
| `test_hashes_are_cached_until_the_file_changes` | Counts calls to `compute_md5`: a second cache object on the same file doesn't hash again; changing the file (size/mtime) does. |
| `test_info_sizes_timestamps_and_unreadable_files` | Width/height/date for an image; a non-image gets `(None, None, mtime)`; a missing file is left out. |
| `test_info_and_hash_share_rows` | Hashing after reading info doesn't erase the info (both write the same row). |
| `test_info_applies_exif_rotation` | A JPEG stored 60×20 with EXIF orientation 6 reports 20×60. |
| `test_old_cache_sizes_are_read_again` | A cache from before `CACHE_VERSION` 1 (wrong sizes planted, `user_version` 0) gets its sizes re-read and keeps its hashes. |

### `test_boards.py`: `classes`, `nest_boards`, `boardmakers`, `media`

| Test | Pins down |
|---|---|
| `test_paginate_pages_and_filenames` | Page count, items per page, `_001` file names with padding. |
| `test_paginate_disabled_and_empty` | `paginate=False` gives one page; an empty board gives no pages. |
| `test_board_names` | `clean_name` and `parent` from `_~` names. |
| `test_assign_nested_boards_uses_closest_existing_ancestor` | A board whose direct parent doesn't exist attaches to the nearest one that does. |
| `test_first_image_skips_videos_and_descends` | Covers never use videos, and fall back to nested boards. |
| `test_scan_directories` | Board names relative to the top folder's parent, sorted absolute paths, empty folders included, non-media files and missing folders skipped. |
| `test_standard_boards_have_uris_sizes_and_dummies` | `file://` sources (spaces encoded), sizes and `aspect` from the cache, `dummy` for folders without files. |
| `test_all_items_dedupes_by_link` | The same link on two boards appears once in random/recent boards. |
| `test_random_board_counts` | `N`, `-1` and more-than-total behave as documented. |
| `test_desc_board_sorts_by_timestamp_and_truncates` | Newest first, `count` limit, items without dates last. |
| `test_desc_board_uses_exif_date_over_mtime` | The EXIF date wins over the file time. |
| `test_reddit_sort_key` | Base-36 post id prefixes (with spaces or `%20`), `-1` for other names. |
| `test_media_item_properties` | `is_video` and `mime` (upper-case extensions, query strings), `name` of a local file. |
| `test_pinterest_source_detection` | gallery-dl names (`pinterest_<id>.jpg`, `pinterest_<id>_<n>.png`) map to pin URLs, also for uploaded files (from the local file name); other names don't. |

### `test_render.py`: `create`, templates

Renders with a small `CONFIG` dict and parses the result.

| Test | Pins down |
|---|---|
| `test_breadcrumb` | Labels and links for nested boards, `index` first, current board unlinked. |
| `test_pagination_window_and_links` | The page window around the current page, first/last, prev/next. |
| `test_page_escapes_names_and_has_random_button` | A file name containing `"`, `onerror=` and `<b>` is escaped (autoescape on); `data-ar`, `data-copy`, video `<source>`; the `data-palette` attribute (default and a chosen one); the random-page button. |
| `test_single_page_has_no_random_button` | No random-page button with one page. |
| `test_index_tree` | Tree links to page 1, `data-folder` on folders, counts including nested boards, no thumbnails in the tree; folder vs board cards with `data-parent` / `data-depth`; a folder's cover from its child. |
| `test_index_cards_grouped_by_level` | One `.cards-level` per depth with "Level n" labels; the location line. |
| `test_sub_index_shows_its_children` | A folder's sub-index lists only boards below it. |
| `test_cover_images_and_total` / `test_folder_cover_takes_one_image_per_board_in_turn` | Card covers: own images first, then one per sub-board in turn; totals. |
| `test_index_card_counts_are_pluralised` | "1 image", "2 images", "1 board". |
| `test_pinterest_source_links` / `test_no_pinterest_toggle_without_pins` | `data-source`, the badge and the toolbar toggle appear only for pages with pins; `source_links` sets the start state. |

### `test_thumbnails.py`: `thumbnails`

Uses `noise(path, size)`, which writes random pixels so the PNG doesn't compress and its file
size grows with its dimensions (a solid-color image would be tiny on disk at any size).

| Test | Pins down |
|---|---|
| `test_only_big_images_get_thumbnails` | Only a big file over `thumb_size` gets a thumbnail; a small file and a big-but-small-dimension file don't. Thumbnail size (shorter side = `thumb_size`), `preview` vs `src`, and reuse on a second run. |
| `test_thumbnail_follows_exif_rotation` | A sideways-stored JPEG gives an upright thumbnail. |
| `test_pages_show_thumbnails_and_link_originals` | Full `main` run: the grid `<img>` and index cover use the thumbnail, the link (lightbox, "open") uses the original; `--no-thumbnails` switches back; `random_board` from the config. |

### `test_upload.py`: `imgchest`

Uses the `db` fixture and `FakeConn` (section 5) and a `run(paths, cache, tmp_path, **kw)`
helper around `process_images`.

| Test | Pins down |
|---|---|
| `test_links_stay_aligned_with_files` | The regression that motivated `MediaItem`: with a cached file in the middle and a failing upload, every returned link belongs to the right file, in input order, and the failure is logged as skipped. |
| `test_use_saved_never_uploads` | `--useSaved` only uses cached links. |
| `test_sidecar_link_wins` / `test_sidecar_parsing` | The (deprecated) sidecar behaviour: first line, must be http(s), wins over upload. |
| `test_db_error_rolls_back_and_propagates` | A database error rolls back and is re-raised. |
| `test_uploads_stop_after_imgchest_refuses` | After a refusal with no other account, nothing else is sent; the rest are logged as skipped. |
| `test_api_error_message` | imgchest's error text is used when present. |
| `test_rate_limit_blocks_uploads` | HTTP 429 raises `UploadsBlocked` (with `requests.post` replaced). |
| `test_load_keys` | Every `IMG_CHEST_API_KEY[_NAME]` is an account; blank keys ignored; ordering by `IMG_CHEST_ACCOUNTS`, default first, natural order; `--account` filtering and unknown names. |
| `test_uploader_fails_over_and_flags_full_accounts` | 401/403 switch to the next account and retry the same file; a storage 403 calls `flag_full`; flagged accounts are skipped from the start. |
| `test_uploader_rate_limit_does_not_switch` | 429 stops the run instead of trying other accounts. |
| `test_uploader_without_keys` | No keys: a clear "not set" error and no uploads. |

### `test_localdb.py`: `localdb` and its use in builds

| Test | Pins down |
|---|---|
| `test_build_records_files_without_local_paths` | A build records hash, size, dimensions and name for every file, and the database dump contains **no folder paths**; rebuilding updates rows instead of duplicating them. |
| `test_local_db_can_be_turned_off` | `local_db: false` creates no file. |
| `test_save_link_keeps_the_first_link` | An existing link isn't replaced; missing filename/account are filled in. |
| `test_use_saved_without_postgres_uses_local_links` | `process_images` with `conn=None` takes links from the file database. |
| `test_local_links_fill_gaps_in_postgres` | PostgreSQL's link wins; a link only in the file database is used and copied into PostgreSQL. |
| `test_upload_build_records_links_and_rebuilds_without_postgres` | End to end: `--upload` (fake host and database) shows progress and records links in the masterDir's database; then `--upload --useSaved` with an unreachable PostgreSQL still builds with that link and records unlinked files; plain `--upload` without PostgreSQL fails (exit 1). |

### `test_cli.py`: whole runs

| Test | Pins down |
|---|---|
| `test_full_run` | A real build with nested and empty folders, `page_size: 2`, `json_dump`, `--recent 3 --random -1`: every expected file exists, page counts are right, `logs/` is created, the recent board is newest first. |
| `test_exit_codes` | No config → 1; `--makeConfig` → 0, then 1 when the file exists. |
| `test_sidecar_is_deprecated` | `--sidecar` is still accepted and logs a deprecation warning. |

## 5. Fakes for PostgreSQL and imgchest

pixBoards' SQL lives in a few small functions in `imgchest.py` (`lookup_links`, `save_link`,
`backfill_filenames`, `ensure_cache_table`), and uploads go through one callable. That makes
both easy to replace:

- **`FakeConn`** (`test_upload.py`) only has `commit()` and `rollback()`, counting calls. Code
  under test never touches a cursor directly when the SQL helpers are replaced.
- **The `db` fixture** monkeypatches the SQL helpers so the link cache becomes a plain dict
  (`hash -> link`) that the test can pre-fill and inspect. `save_link` uses `setdefault`, like
  the real one keeps an existing link.
- **Uploads:** `process_images(..., uploader=fake)` takes any `callable(path) -> link`. To test
  account handling, build a real `Uploader(upload=fake, keys=[ApiKey(...)])` with a fake
  `upload(path, token)` that returns links or raises `UploadsBlocked("...", status)`.
- **Whole-run upload tests** (`test_localdb.py`) also replace `cli.create_conn` (with an
  object that has `commit`/`rollback`/`close`, or a function raising `DatabaseUnavailable`)
  and `Uploader.__call__`.
- **HTTP:** `test_rate_limit_blocks_uploads` replaces `requests.post` to check status handling
  in `upload_image` without a network.

Because the real SQL is never executed in tests, changes to SQL text need a manual check
against a real PostgreSQL (section 7).

## 6. Writing a new test

1. **Pick the file by module** (table above). A new module gets a new `tests/test_<module>.py`.
2. **Name it after the behaviour**, not the function: `test_old_thumbnails_are_kept`, not
   `test_add_thumbnails_2`.
3. **Use real files** via `make_image` (or `noise` when file size matters). Give images
   different sizes when they must have different hashes.
4. **Prefer one end-to-end check plus focused unit checks.** For a feature with a config key,
   usually: a config test (default/override), a unit test of the function, and one `main([...])`
   run that checks the output folder.
5. **For whole runs**, follow the pattern:

   ```python
   def test_something(tmp_path, make_image, monkeypatch):
       make_image(tmp_path / "pics" / "a.jpg")
       out = tmp_path / "out" / "site"
       (tmp_path / "config.yml").write_text(
           f"masterDir: {out}\n"
           f"directories: [{tmp_path / 'pics'}]\n"
           f"cache_file: {tmp_path / 'cache.sqlite3'}\n"   # never the real cache
       )
       monkeypatch.chdir(tmp_path)                           # logs/ and config.yml here
       assert main([]) == 0
       page = (out / "pics_001.html").read_text()
       ...
   ```

6. **For a bug fix, write the failing test first,** then fix. Keep the test's comment short and
   about the scenario (`# stored 60x20, shown 20x60 (phone portrait photo)`).
7. **Check logs with `caplog`** using the package logger:
   `with caplog.at_level(logging.INFO, logger="pixBoards"): ...`.
8. **Keep tests fast** (the whole suite runs in about a second): small images, no sleeps, no
   network.

## 7. What is not tested automatically

| Area | Why | How to check by hand |
|---|---|---|
| `template.js` (layouts, lightbox, keyboard, index navigation) | No browser in the test suite. Tests only pin the HTML it relies on. | Build a site and click through it in a desktop browser and at phone width. `scripts/screenshots.py` drives Chromium with Playwright and is a good starting point for automated browser checks. |
| CSS and palettes | Visual. `test_every_palette_has_css` only checks the blocks exist. | Look at the index and a board page in each changed palette. |
| Real SQL against PostgreSQL | The SQL helpers are replaced by fakes. | Run `--upload --useSaved` (and a small `--upload`) against a local PostgreSQL. |
| Real imgchest uploads | Needs keys and costs quota. | Upload a couple of files with a test account. |
| `--gitPush` | Needs a remote repository and a token. | Push to a throwaway GitHub repo. |
| `scripts/` | Helper scripts, not part of the package. | Run them (`publish.sh -n` is a dry run). |

`docs/tasks.md` lists open manual checks.

## 8. Continuous integration

`.github/workflows/tests.yml` runs on every push and pull request, on Python 3.10 (the oldest
supported) and 3.13:

1. `pip install -e ".[upload,test]" ruff`
2. `ruff check` and `ruff format --check` on `pixBoards`, `tests` and `scripts`
3. `pytest -q`
4. `python -m build` (the package builds and includes its templates)

A pull request should be green on both versions. If something only fails on 3.10, check for
newer syntax or standard-library functions (the code targets 3.10, `target-version = "py310"`).
