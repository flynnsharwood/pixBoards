import argparse

from pixBoards.config_loader import PALETTES


def build_parser():
    parser = argparse.ArgumentParser(description="Generate HTML for media directories.")
    parser.add_argument(
        "--random",
        type=int,
        help="add a 'randomised_set' board with N random images from all boards; "
        "-1 (or more than the total) shuffles everything; 0 turns off random_board "
        "from the config",
    )
    parser.add_argument(
        "--recent",
        "--desc",
        type=int,
        help="add a 'recent imgs' board, newest first (EXIF date, else file time), "
        "keeping the newest N; -1 keeps all; 0 turns off recent_board from the config",
    )
    parser.add_argument(
        "--thumbnails",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="make thumbnails of big local images (overrides 'thumbnails' in the config)",
    )
    parser.add_argument(
        "--palette",
        choices=PALETTES,
        help="color palette of the pages (overrides 'palette' in the config)",
    )
    parser.add_argument("--dir", type=str, help="Directory to use for the images")
    parser.add_argument("--useLists", action="store_true", help="Use list files from config")
    parser.add_argument("--imageLists", nargs="+", help="List of imagelist files to use.")
    parser.add_argument("--col", type=int, help="Number of columns to default to")
    parser.add_argument("--margin", type=int, help="Margin in px")
    parser.add_argument(
        "--sidecar",
        action="store_true",
        default=False,
        help="deprecated: with --upload, use links from <image>.<ext>.txt sidecar files "
        "(still works; see docs/tasks.md)",
    )
    parser.add_argument(
        "--includeLocal",
        action="store_true",
        default=False,
        help="include local files if using lists",
    )
    parser.add_argument(
        "--makeConfig",
        action="store_true",
        default=False,
        help="write a template config.yml to the current directory and exit",
    )
    parser.add_argument(
        "--upload",
        action="store_true",
        default=False,
        help="Upload images to Imgchest",
    )
    parser.add_argument("--config", type=str, default=None, help="config file to use")
    parser.add_argument(
        "--saveBoards", action="store_true", help="Save generated boards to PostgreSQL"
    )
    parser.add_argument(
        "--gitPush", action="store_true", help="Push outputDir to existing Git repo"
    )
    parser.add_argument("--useSaved", action="store_true", help="use only saved images")
    parser.add_argument(
        "--account",
        action="append",
        metavar="NAME",
        help="imgchest account(s) to upload with, in order (IMG_CHEST_API_KEY_<NAME> in .env); "
        "repeat or comma-separate",
    )
    parser.add_argument(
        "--reddit",
        action="store_true",
        help="with --recent: sort by the reddit post id at the start of the file "
        "name (base 36) instead of by date",
    )
    parser.add_argument("--pageSize", type=int, help="edit page size")
    parser.add_argument("--height", type=int, help="row height in px for the justified layout")
    return parser


def parse_args(argv=None):
    return build_parser().parse_args(argv)
