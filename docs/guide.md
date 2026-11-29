# pixBoards user guide

This guide explains everything pixBoards can do, starting from zero. You don't need to know
Python, databases or web hosting to follow the first half; the later sections (uploading,
publishing, databases) explain the extra pieces they need as they go.

**Contents**

1. [What pixBoards is](#1-what-pixboards-is)
2. [Words used in this guide](#2-words-used-in-this-guide)
3. [Installing](#3-installing)
4. [Your first site in five minutes](#4-your-first-site-in-five-minutes)
5. [How folders become boards](#5-how-folders-become-boards)
6. [Using the site](#6-using-the-site)
7. [The config file](#7-the-config-file)
8. [Command-line options](#8-command-line-options)
9. [Extra kinds of boards](#9-extra-kinds-of-boards)
10. [Thumbnails](#10-thumbnails)
11. [Color palettes](#11-color-palettes)
12. [Caches and databases](#12-caches-and-databases)
13. [Putting the site online](#13-putting-the-site-online)
14. [Pinterest boards downloaded with gallery-dl](#14-pinterest-boards-downloaded-with-gallery-dl)
15. [Files pixBoards creates](#15-files-pixboards-creates)
16. [Helper scripts](#16-helper-scripts)
17. [Troubleshooting](#17-troubleshooting)

---

## 1. What pixBoards is

pixBoards is a command-line program that turns folders of pictures and videos into a small
website for browsing them, in the style of Pinterest:

- every folder becomes a **board**, a page of pictures laid out in a tidy grid;
- folders inside folders become boards inside boards;
- an **index page** shows all boards as a folder tree and as cards with preview pictures.

The website is **static**: just HTML files plus one stylesheet and one script. There is no
server and nothing to keep running. You open `index.html` in a browser straight from your disk.

There are two ways to use it:

| | Offline site (default) | Online site (`--upload`) |
|---|---|---|
| Pictures come from | your disk (`file://` links) | an image host, [imgchest](https://imgchest.com) |
| Works on | the computer that has the files | any device, once published |
| Needs | nothing extra | an imgchest account, PostgreSQL, optionally GitHub Pages |

A [live example](https://flynnsharwood.github.io/exampleBoard/index.html) shows an online site.

## 2. Words used in this guide

| Word | Meaning |
|---|---|
| **board** | One gallery: the pictures from one folder (or one list of links). |
| **page** | Boards with many pictures are split into pages (`page_size` pictures each). |
| **nested board** | A board for a folder inside another board's folder. |
| **index** | `index.html`: the start page listing every board. |
| **config** | `config.yml`, a text file with your settings (which folders, which output folder, layout...). |
| **masterDir** | The output folder named in the config, where the site is written. |
| **output folder** | Where a run writes the site. Usually the masterDir; see [section 15](#15-files-pixboards-creates). |
| **build / run** | Running `pixboards` once, which (re)writes the whole site. |
| **hash (MD5)** | A fingerprint computed from a file's contents. Two identical files have the same hash, whatever their names. pixBoards uses it to recognise files it has seen before. |
| **link** | A web address (`https://...`) of an uploaded picture. |

## 3. Installing

pixBoards needs **Python 3.10 or newer** and runs on Linux (other systems may work but aren't
tested).

```sh
pipx install pixboards          # recommended: installs the `pixboards` command on its own
# or
pip install pixboards
```

That's enough for offline sites. For uploading and the PostgreSQL features, install the extras:

```sh
pipx install "pixboards[upload]"
```

This adds `psycopg2` (PostgreSQL), `requests` (talking to imgchest) and `python-dotenv` (reading
keys from a `.env` file).

Check it works:

```sh
pixboards --help
```

## 4. Your first site in five minutes

1. **Make a working folder** and go into it. pixBoards writes its log files to `logs/` in
   whatever folder you run it from.

   ```sh
   mkdir ~/boards-work && cd ~/boards-work
   ```

2. **Create a config file.** This writes a commented `config.yml` (it never overwrites an
   existing one):

   ```sh
   pixboards --makeConfig
   ```

3. **Edit two lines** in `config.yml`:

   ```yaml
   masterDir: "~/pixboards/boards"   # where the site is written
   directories:
     - "~/Pictures"                  # the folder(s) to turn into boards
   ```

4. **Build:**

   ```sh
   pixboards
   ```

   The first run reads every file once (to measure sizes and dates); later runs only read new or
   changed files and take a fraction of a second.

5. **Open the site:** open `~/pixboards/boards/index.html` in your browser. The last line pixBoards
   prints (`browse boards at - ...`) tells you the folder.

Run `pixboards` again whenever you add pictures; the site is rewritten from scratch each time,
which is quick.

## 5. How folders become boards

Say your config lists `~/Pictures`, which looks like this:

```
Pictures/
├── cat.jpg
├── holiday/
│   ├── beach.jpg
│   └── 2024/
│       └── sunset.png
└── drawings/
    └── sketches/
        └── owl.webp
```

pixBoards makes these boards:

| Board | Shows | Page file |
|---|---|---|
| `Pictures` | `cat.jpg` | `Pictures_001.html` |
| `Pictures › holiday` | `beach.jpg` | `Pictures_~holiday_001.html` |
| `Pictures › holiday › 2024` | `sunset.png` | `Pictures_~holiday_~2024_001.html` |
| `Pictures › drawings` | *(no files of its own)* | `Pictures_~drawings_001.html` |
| `Pictures › drawings › sketches` | `owl.webp` | `Pictures_~drawings_~sketches_001.html` |

Rules:

- **Every folder is a board**, including the top folder you listed.
- **Nesting follows the folders.** In file names, `_~` separates the levels (`parent_~child`).
- **A board shows only its own folder's files.** Pictures in sub-folders appear on the
  sub-boards, not on the parent board. Counts on the index include everything below.
- **A folder with no files of its own** (like `drawings` above) gets a small index page of its
  sub-boards instead of a gallery.
- **Files are sorted by name.** Folders are visited in alphabetical order.
- **Supported files:**
  - images: `.jpg`, `.jpeg`, `.png`, `.gif`, `.bmp`, `.webp`, `.heic`
  - videos: `.mp4`, `.webm`, `.mov`, `.avi` (shown with player controls)

  Everything else is ignored. (Whether `.heic` and `.avi` actually display depends on the
  browser.)
- **Several folders** can be listed under `directories`; each becomes its own top-level board.
- **Pages:** a board with more pictures than `page_size` is split into pages
  `_001.html`, `_002.html`, ... The three digits are the `padding` setting.

## 6. Using the site

### The index page

![Index page](https://raw.githubusercontent.com/flynnsharwood/pixBoards/main/docs/screenshots/index.jpg)

The index is split in two:

- **Left, the folder tree** (two fifths of the width). Every board with its picture count in
  brackets: `[120]` means 120 pictures on that board and all boards below it. Folders fold open
  and closed. Clicking a folder shows its boards on the right; clicking a board opens it.
- **Right, the board cards.** Each card has a cover made of up to three pictures from the board
  (or, for folders, one from each sub-board in turn), its name, "*x* images · *n* boards", and a
  small grey **location** line saying which folder it is in.
  - Cards are grouped by depth: **Level 1** (the top boards), then after a divider **Level 2**
    (boards one folder deeper), and so on.
  - A card marked **folder** is a board with sub-boards. Clicking it shows its sub-boards
    instead of leaving the page; the **↑** button goes back up, and **Open "*name*"** opens that
    folder's own page.
  - The address bar remembers the folder you are in (`index.html#board=...`), so the back
    button and bookmarks work.
- **Filter boards…** (search box) narrows both sides to boards whose name contains what you
  type.

On phones the tree and the cards are stacked instead of side by side.

### A board page

![Masonry board page](https://raw.githubusercontent.com/flynnsharwood/pixBoards/main/docs/screenshots/board-masonry.jpg)

From top to bottom:

- the board name, and a **breadcrumb trail** (`index » Pictures » holiday`) to go back up;
- the **toolbar**, which stays at the top while you scroll:
  - **Page *x* / *y***;
  - **Switch layout** (or press **J**) between the two layouts:
    - **masonry**: columns of pictures, each at its natural height (like Pinterest);
    - **justified**: rows of equal height that fill the width exactly, like Google Photos.
      Pictures are never cropped;
  - **Columns** (masonry) or **Row height** slider (justified);
  - **Pinterest links**: only on boards of gallery-dl Pinterest downloads; see
    [section 14](#14-pinterest-boards-downloaded-with-gallery-dl);
- the picture counts ("Images on this page - 50, on this board - 230");
- **Random Page**: jumps to a random page of the same board (or press **R**);
- the pictures;
- **pagination**: page numbers, previous/next, and a box to jump to a page number;
- a footer with the pixBoards version, the build time and a reminder of the keys;
- a **↑** button (bottom right) to go back to the top.

The background is a blurred, darkened copy of a random picture from the page.

Your choice of layout, columns, row height and the Pinterest links toggle is **remembered by
your browser** for all boards (in the browser's local storage, or a cookie when that's not
available). The config only sets the starting values for someone who has never changed them.

### The lightbox

![Lightbox](https://raw.githubusercontent.com/flynnsharwood/pixBoards/main/docs/screenshots/lightbox.jpg)

Clicking a picture opens it large, over the page:

- **← / →** (or the arrows on screen) for the previous/next picture on the page;
- **Esc** or clicking the dark area closes it;
- **open** opens the original file in a new tab;
- **copy link** copies the picture's address (on upload builds it copies the picture's MD5
  hash, which identifies the file in the databases);
- **open on Pinterest** / **P**: when Pinterest links are on.

The lightbox and **open** always use the original file, even when the grid shows a thumbnail.

Other mouse shortcuts on the grid:

- **Shift+click** a picture: copy its link without opening it;
- **Ctrl+click** / middle click: open the file in a new tab (the browser's normal behaviour).

### All keyboard shortcuts

| Key | Where | Does |
|---|---|---|
| ← / → | board page | previous / next page |
| ← / → | lightbox | previous / next picture |
| R | board page | random page |
| J | board page | switch layout |
| P | lightbox | open the Pinterest pin (when Pinterest links are on) |
| Esc | lightbox | close |

## 7. The config file

The config is a [YAML](https://yaml.org) file: `key: value` lines, `#` starts a comment, lists
are lines starting with `- `. Paths may use `~` (your home folder) and `$VARIABLES`.

By default pixBoards reads `config.yml` from the folder you run it in; `--config FILE` picks
another one. `pixboards --makeConfig` writes the commented template, the same as
[`config_example.yml`](../config_example.yml).

Every key, with its default when the key is missing:

### Where things are

| Key | Default | Meaning |
|---|---|---|
| `masterDir` | *(required)* | Output folder. See [section 15](#15-files-pixboards-creates) for how the final folder name is chosen. |
| `directories` | `[]` | Folders to turn into boards. |
| `imageLists` | `[]` | Text files of image links, used with `--useLists` ([section 9](#9-extra-kinds-of-boards)). |
| `cache_file` | `~/.cache/pixboards/media.sqlite3` | Where the media cache lives ([section 12](#12-caches-and-databases)). |

### Look and layout

| Key | Default | Meaning |
|---|---|---|
| `palette` | `pixboards` | Color palette ([section 11](#11-color-palettes)). |
| `default_layout` | `masonry` | Layout a new visitor sees first: `masonry` or `justified`. |
| `col_count` | `5` | Masonry columns to start with. |
| `row_height` | `240` | Justified row height in pixels to start with. (Old name: `height`.) |
| `margin` | `20` | Space between pictures, in pixels. |
| `source_links` | `false` | Start with the Pinterest links shown. |

### Pages

| Key | Default | Meaning |
|---|---|---|
| `paginate` | `true` | Split boards into pages. `false` puts each board on one page. |
| `page_size` | `100000` (template: `50`) | Pictures per page. |
| `padding` | `3` | Digits in page numbers (`_001`). Changing it changes every page's file name, which breaks old links. |
| `lazy_loading` | `true` | Let the browser load pictures only as you scroll near them. Leave on for big boards. (Old name: `lazy-loading`.) |

### Extra boards

| Key | Default | Meaning |
|---|---|---|
| `random_board` | `0` | Add a board of this many random pictures from all boards. `-1` = all of them, shuffled. `0` = no board. |
| `recent_board` | `0` | Add a board of the newest pictures. `-1` = all, newest first. `0` = no board. |

### Thumbnails

| Key | Default | Meaning |
|---|---|---|
| `thumbnails` | `false` | Make small copies of big pictures ([section 10](#10-thumbnails)). |
| `thumb_min_kb` | `1024` | Only files bigger than this (in KB) get a thumbnail. |
| `thumb_size` | `600` | Thumbnail size: the shorter side, in pixels. |

### File database

| Key | Default | Meaning |
|---|---|---|
| `local_db` | `true` | Keep `pixboards.sqlite3` in the masterDir ([section 12](#12-caches-and-databases)). |
| `local_db_file` | *(masterDir)* | Keep it somewhere else instead. |

### Other

| Key | Default | Meaning |
|---|---|---|
| `json_dump` | `false` | Also write `dump.json`: every board with each file's path and link. |

### Publishing ([section 13](#13-putting-the-site-online))

| Key | Default | Meaning |
|---|---|---|
| `remote_url` | — | GitHub repository to push the site to with `--gitPush`. |
| `gitUsername` | — | GitHub user name for the push. |
| `imgchest_accounts` | all, `default` first | Which imgchest accounts to upload with, in order. |
| `host` | `localhost` | PostgreSQL server. |
| `server_port` | `5432` | PostgreSQL port. |
| `user` | `postgres` | PostgreSQL user. |
| `password` | — | PostgreSQL password. Leave it out to use `PGPASSWORD` or `~/.pgpass` instead of writing it in the config. |
| `dbname` | `boards` | PostgreSQL database. |
| `tableName` | `image_cache` | Table of uploaded links. |
| `sslmode` | — | PostgreSQL SSL mode (for example `require` for a hosted database). |

## 8. Command-line options

```
pixboards [options]
```

Options given on the command line win over the config for that one run.

| Option | Does |
|---|---|
| `--makeConfig` | Write a template `config.yml` here and stop. Never overwrites. |
| `--config FILE` | Use this config instead of `config.yml`. The output folder is named after the file ([section 15](#15-files-pixboards-creates)). |
| `--dir DIR` | Build only this folder instead of the config's `directories`. The output folder is named after it. |
| `--col N` | Masonry columns. |
| `--height N` | Justified row height in pixels. |
| `--margin N` | Space between pictures in pixels. |
| `--pageSize N` | Pictures per page. |
| `--palette NAME` | Color palette. |
| `--recent N` | Add the "recent imgs" board (`-1` all, `0` none). Also spelled `--desc`. |
| `--reddit` | With `--recent`: order by reddit post id instead of date. |
| `--random N` | Add the "randomised_set" board (`-1` all shuffled, `0` none). |
| `--thumbnails` / `--no-thumbnails` | Turn thumbnails on or off for this run. |
| `--useLists` | Build boards from the config's `imageLists` (instead of folders, unless `--includeLocal`). |
| `--imageLists FILE...` | Build boards from these link lists. |
| `--includeLocal` | With lists: also build the folder boards. |
| `--upload` | Make an online site: use hosted links, uploading new files. |
| `--useSaved` | With `--upload`: only use links that already exist, upload nothing. |
| `--sidecar` | **Deprecated.** With `--upload`: take links from sidecar text files. |
| `--account NAME` | With `--upload`: imgchest account(s) to use, in order. Repeat it or separate names with commas. |
| `--saveBoards` | Record the boards in PostgreSQL. |
| `--gitPush` | Push the output folder to `remote_url` after building. |

Examples:

```sh
pixboards                                   # build with config.yml
pixboards --dir ~/Downloads/memes           # one-off site for one folder
pixboards --recent 100 --random 200         # add the two extra boards
pixboards --config configs/art.yml --palette nord --thumbnails
pixboards --upload --gitPush                # online site, published to GitHub Pages
```

## 9. Extra kinds of boards

### Recent board

`recent_board: N` (or `--recent N`) adds a board named **recent imgs** with the newest `N`
pictures from all boards (`-1` for all). "Newest" means the date the photo was taken (EXIF
`DateTimeOriginal`) when the file has one, otherwise the file's modified time. Pictures that are
only links (no local file) go last.

With `--reddit`, the order is by reddit post id instead: files downloaded from reddit usually
start with the post id (for example `1abcxyz Some title.jpg`), and higher ids are newer posts.

### Random board

`random_board: N` (or `--random N`) adds a board named **randomised_set** with `N` random
pictures from all boards (`-1` shuffles all of them). It is drawn again on every build. The
same picture is never included twice.

### Boards from lists of links

A link list is a text file with one picture address per line:

```
https://picsum.photos/id/10/600/400.jpg
https://picsum.photos/id/11/400/600.jpg
```

List the files under `imageLists` in the config and build with `--useLists`, or name them
directly with `--imageLists a.txt b.txt`. Each file becomes a board named after it (`a.txt` →
board `a`). By default only the lists are built; add `--includeLocal` to build your folders too.
(`scripts/picsum_generator.py` writes a list of random test pictures.)

### Sidecar links (deprecated)

> `--sidecar` is deprecated since 2.4.0 and prints a warning. It still works, but a sidecar
> link replaces the stored link on the page without updating the database, so pages built with
> and without it can disagree. It will be reworked or removed; avoid it in new setups.

With `--upload --sidecar`, a text file next to a picture, named after it with `.txt` added
(`beach.jpg.txt`), whose first line is an `http(s)` link, gives that picture's link without
uploading it. Useful when you already host your pictures somewhere.

## 10. Thumbnails

Large photos (several megabytes each) make board pages slow: the browser downloads every full
file just to show a small square of it. With thumbnails turned on, pixBoards makes a small copy
of each **big** picture and shows that in the grid and on the index cards. The lightbox, **open**
and **copy link** still use the original.

```yaml
thumbnails: true
thumb_min_kb: 1024    # only files over 1 MB...
thumb_size: 600       # ...whose shorter side is over 600 px
```

- Small files are used as they are; a thumbnail of a small file would save nothing.
- Thumbnails are WebP files, saved in `thumbnails/` in the output folder and named by the file's
  hash, so renaming or moving a picture reuses its thumbnail. They are made once and reused on
  later builds; the first build with thumbnails on takes a while for a big library.
- Photo rotation is applied, and transparency is kept.
- Not thumbnailed: GIFs (they'd lose their animation), HEIC files and videos.
- Old thumbnails are never deleted automatically. Delete the `thumbnails` folder to clear them.

## 11. Color palettes

![The index page in each color palette](https://raw.githubusercontent.com/flynnsharwood/pixBoards/main/docs/screenshots/palettes.jpg)

```yaml
palette: nord
```

| Name | Look |
|---|---|
| `pixboards` (default) | the original: charcoal grey, magenta and purple |
| `dracula` | dark blue-grey with pink and lavender ([Dracula](https://draculatheme.com)) |
| `synthwave` | neon pink and cyan on deep violet |
| `catppuccin` | soft pastel pink and mauve ([Catppuccin Mocha](https://catppuccin.com)) |
| `nord` | cool arctic blues ([Nord](https://www.nordtheme.com)) |
| `gruvbox` | warm retro orange and yellow on brown-black |
| `tokyo-night` | navy with blue and violet |
| `solarized-dark` | deep teal with cyan and yellow ([Solarized](https://ethanschoonover.com/solarized/)) |
| `rose-pine` | muted rose and iris on dark purple ([Rosé Pine](https://rosepinetheme.com)) |
| `everforest` | soft greens and sand on grey-green ([Everforest](https://github.com/sainnhe/everforest)) |
| `kanagawa` | ink blue with old-paper text and gold, after Hokusai's *Great Wave* ([Kanagawa](https://github.com/rebelot/kanagawa.nvim)) |
| `monokai` | hot pink and lime on olive-black (Monokai) |
| `one-dark` | slate with blue and purple (Atom's One Dark) |
| `mono` | plain greys, so nothing competes with the pictures |
| **light** | |
| `solarized-light` | cream background, magenta and blue ([Solarized](https://ethanschoonover.com/solarized/)) |
| `github-light` | white with GitHub blue |
| `paper` | sepia, like an old book |

![The index page in the palettes added in 2.4.0](https://raw.githubusercontent.com/flynnsharwood/pixBoards/main/docs/screenshots/palettes-more.jpg)

The palette is chosen when the site is built; visitors can't switch it. The lightbox and the
labels drawn over pictures stay dark in every palette.

## 12. Caches and databases

pixBoards keeps up to four stores of information. Only the first two matter for offline sites,
and both look after themselves.

### The media cache (always)

`~/.cache/pixboards/media.sqlite3` (or `cache_file`). For every file it has seen: its hash,
width and height, and the date it was taken. An entry is trusted while the file's size and
modified time are unchanged, so edited files are read again automatically. This is what makes
re-runs fast: with about 5,000 pictures, a rebuild with nothing new takes well under a second.

It's safe to delete; the next build just reads everything again. It contains full file paths,
so it stays on your computer.

### The file database (on by default)

`pixboards.sqlite3` in the masterDir. A small record of every file (hash, size, width, height,
file name) and every uploaded link (hash, link, file name, account, upload time). It contains
**no folder paths**, only file names (which the pages show anyway), so it's safe to publish along
with the site. It takes a few hundred bytes per picture.

What it's for:

- the site folder carries its own "which file has which link" list, so an online site can be
  rebuilt with `--upload --useSaved` even without the PostgreSQL server;
- links found there but missing from PostgreSQL are copied into PostgreSQL.

Turn it off with `local_db: false`, or move it with `local_db_file`.

### PostgreSQL (only for `--upload` and `--saveBoards`)

[PostgreSQL](https://www.postgresql.org) is a database server. pixBoards uses it to remember
uploaded links across computers and tools:

- **`image_cache`** (`tableName`): one row per uploaded file, keyed by hash: `hash`, `link`,
  `filename`, `uploaded_at`, `account`. Because the key is the content hash, a file is never
  uploaded twice, even after being renamed or moved. pixBoards creates the table if needed. The
  companion bulk uploader [imguploader](https://github.com/flynnsharwood/imgUploader) fills the
  same table.
- **`imgchest_accounts`**: which imgchest accounts are full (shared with imguploader).
- **`savedBoards`** (only with `--saveBoards`): one row per board per run: name, output folder,
  sub-boards, number of pictures, time.

Connection settings are `host`, `server_port`, `user`, `password`, `dbname` in the config.

## 13. Putting the site online

An offline site links to files on your disk, so it only works on your computer. To view boards
anywhere, the pictures need to be on the internet (uploaded to an image host) and the HTML files
need to be hosted somewhere (GitHub Pages, free).

### Step 1: what you need

1. `pip install "pixboards[upload]"` (see [Installing](#3-installing)).
2. A PostgreSQL server pixBoards can reach (a local install is fine). Put its details in the
   config.
3. An [imgchest](https://imgchest.com) account and its API key (from the imgchest settings).
4. A `.env` file in the folder you run pixBoards from:

   ```sh
   IMG_CHEST_API_KEY=your-key-here
   ```

   Keep `.env` private: never commit it or share it.

### Step 2: build an online site

```sh
pixboards --upload
```

For every file, pixBoards looks for a link in this order:

1. a sidecar file (only with the deprecated `--sidecar`, [section 9](#9-extra-kinds-of-boards));
2. PostgreSQL's `image_cache`, by hash;
3. the masterDir's file database, by hash;
4. otherwise it uploads the file to imgchest (unless `--useSaved`) and saves the new link to
   both databases straight away, so an interrupted run loses nothing.

The output goes to the masterDir's name plus `_upload` (for example `boards_upload`), next to the
offline site, so you can have both.

While it runs it reports progress: how many files and folders, then per folder how many are
already linked and how many will be uploaded, and one line per upload (file, size, time,
account).

Files that end up without a link (unreadable, upload failed, or not linked yet with
`--useSaved`) are left off the boards and listed in `logs/skipped_images.log`.

**Limits:** imgchest allows roughly 250 uploads an hour. When it says "too many requests"
(HTTP 429), pixBoards stops uploading for the rest of the run and builds the boards with the
links it has; run it again later to continue. For a first upload of thousands of files,
[imguploader](https://github.com/flynnsharwood/imgUploader) is better suited: it uploads in
bulk, resumes after interruptions and fills the same table.

**Rebuild without uploading:** `pixboards --upload --useSaved` only uses existing links. It
also works when the PostgreSQL server can't be reached, using the file database alone.

### Several imgchest accounts

Each account has its own key, one line each in `.env`:

```sh
IMG_CHEST_API_KEY=...            # the account named "default"
IMG_CHEST_API_KEY_MAIN=...       # an account named "main"
IMG_CHEST_API_KEY_2=...          # an account named "2"
IMG_CHEST_ACCOUNTS=main,default  # optional: the order to try them in
```

- The order can also come from `imgchest_accounts` in the config or `--account main,2`.
- If imgchest refuses a key, the next account takes over and the file is retried.
- When an account runs out of storage, it is marked **full** in the `imgchest_accounts` table
  and skipped on later runs.
- The hourly limit applies to your whole connection, so hitting it stops uploads instead of
  switching accounts.
- Each link records the account it was uploaded with.

### Step 3: publish to GitHub Pages

[GitHub Pages](https://pages.github.com) serves the files of a GitHub repository as a website.

1. Create an empty repository on GitHub (for example `my-boards`) and turn on Pages for its
   `main` branch in the repository settings.
2. Create a GitHub personal access token that can push to it, and add it to `.env`:

   ```sh
   GITHUB_PAT=your-token
   ```

3. In the config:

   ```yaml
   remote_url: https://github.com/you/my-boards.git
   gitUsername: you
   ```

4. Build and push in one go:

   ```sh
   pixboards --upload --gitPush
   ```

pixBoards makes the output folder a git repository (if it isn't one), commits everything and
pushes it to `main`. The token is handed to git privately and never appears in the repository,
the remote address or the logs. After a minute the site is at
`https://you.github.io/my-boards/`.

`--gitPush` also works for offline builds, but their pictures are `file://` links that only work
on your computer, so they'd show up broken online (unless the pictures are inside the published
folder with relative links, as the [example site](https://github.com/flynnsharwood/exampleBoard)
does).

## 14. Pinterest boards downloaded with gallery-dl

[gallery-dl](https://github.com/mikf/gallery-dl) can download your Pinterest boards:

```sh
gallery-dl --cookies cookies.txt https://www.pinterest.com/<your-user>/
```

It saves each pin as `pinterest_<pinId>.jpg` (or `pinterest_<pinId>_<n>.jpg`), one folder per
board and section. Add the download folder to `directories` and build: each Pinterest board
becomes a pixBoards board, and each section a nested board.

pixBoards recognises those file names and links every picture back to its pin
(`https://www.pinterest.com/pin/<pinId>/`). On boards that have such files, the toolbar gets a
**Pinterest links** checkbox (start value: `source_links` in the config):

- each picture gets a **↗ Pinterest** badge when you hover over it (always shown on touch
  screens);
- the lightbox gets an **open on Pinterest** link, and **P** opens it.

![Pinterest links turned on](https://raw.githubusercontent.com/flynnsharwood/pixBoards/main/docs/screenshots/pinterest-links.jpg)

Only the file name is used, so keep gallery-dl's default naming; renamed files simply get no
link. It also works for uploaded boards and link lists.

## 15. Files pixBoards creates

### The output folder's name

The site goes to the folder **next to** `masterDir`, named:

| You run | Output folder (with `masterDir: ~/sites/boards`) |
|---|---|
| `pixboards` | `~/sites/boards` |
| `pixboards --config art.yml` | `~/sites/art` (named after the config file) |
| `pixboards --dir ~/Downloads/memes` | `~/sites/memes` (named after the folder) |
| any of the above `--upload` | the same name plus `_upload`, e.g. `~/sites/art_upload` |

So several configs can share one `masterDir` line and still get separate sites, and the offline
and online versions of a site sit side by side.

### What's inside

```
boards/
├── index.html                       the start page
├── Pictures_001.html                board pages (one per page of each board)
├── Pictures_~holiday_001.html
├── ...
├── styles.css, script.js            shared by every page
├── favicon.png
├── thumbnails/                      only with thumbnails on
├── pixboards.sqlite3                the file database (masterDir only)
└── dump.json                        only with json_dump: true
```

Board pages and the index are rewritten on every build. Pages of boards that no longer exist
(a folder you deleted or renamed) are **not** removed; delete the output folder now and then for
a clean slate (keep `thumbnails/` and `pixboards.sqlite3` if you want to reuse them).

### Elsewhere

| File | What |
|---|---|
| `./logs/<date>.log` | Detailed log of every run that day (in the folder you run from). |
| `./logs/skipped_images.log` | Files left out of upload builds, and why. |
| `~/.cache/pixboards/media.sqlite3` | The media cache. |

## 16. Helper scripts

These live in `scripts/` in the [source repository](https://github.com/flynnsharwood/pixBoards)
(they aren't installed with the package).

| Script | Does |
|---|---|
| `publish.sh` | Builds named "profiles" (a config plus flags) and, with `-u`, their upload versions, then pushes them to their GitHub Pages repositories. Profiles go in `scripts/publish.conf`; start from `publish.conf.example`. `publish.sh -h` lists the options (`-d` runs a download step first, `-n` is a dry run, `all` builds every profile). |
| `example_site.py` | Rebuilds the public example site: public-domain art from the Art Institute of Chicago, in nested folders. |
| `screenshots.py` | Builds a small demo site and takes the README screenshots with Playwright. |
| `picsum_generator.py` | Writes a list of random [Lorem Picsum](https://picsum.photos) picture links, for testing link-list boards. |
| `sync_online.py` | Copies the local `image_cache` links to a hosted PostgreSQL database (connection details from `AIVEN_*` variables in `.env`). |
| `release.sh` | For maintainers: builds, checks and publishes a release to PyPI. |

## 17. Troubleshooting

**"config.yml not found"**: run pixBoards from the folder that has your config, pass
`--config path/to/config.yml`, or create one with `pixboards --makeConfig`.

**"has no masterDir set"**: add a `masterDir:` line to the config.

**Pictures don't show on the site.** Offline sites link to the files where they are: if you
moved the pictures or the drive isn't mounted, rebuild (or mount it). An offline site copied to
another computer won't find the pictures; use an online site for that.

**A folder is missing from the index.** Check it is inside one of the `directories` and contains
supported files (or sub-folders that do). Folder names are case-sensitive on Linux.

**The first build is slow.** The first run reads every file once; later builds only read new or
changed files. With thumbnails on, making them takes a while the first time too. Progress is
printed for long steps.

**`--upload` says it can't connect to the database.** Check that PostgreSQL is running and the
config's `host`, `server_port`, `user`, `dbname` and password are right. To rebuild an online
site without the server, use `--upload --useSaved` (it uses the file database).

**Uploads stop with "429" / "refused".** You hit imgchest's hourly limit; wait an hour and run
again. Everything uploaded so far is saved. A "403" about storage means that account is full;
add another account's key.

**"Missing remote_url / gitUsername ... or GITHUB_PAT"**: `--gitPush` needs all three; see
[Step 3](#step-3-publish-to-github-pages).

**My layout settings don't stick.** They're stored by the browser for each site address. Private
windows forget them, and a site opened from disk and the same site online count as different
sites.

**Something else went wrong.** Look in `logs/<today's date>.log`: it has much more detail than
the screen.
