import logging
import os
import sys
import time
from datetime import date

from pixBoards.arguments import parse_args
from pixBoards.boardmakers import (
    boardsForImglist,
    descBoard,
    dump_json,
    randomBoard,
    standardBoards,
    uploadBoards,
)
from pixBoards.config_loader import ConfigError, build_config, make_config
from pixBoards.create import write_output
from pixBoards.db import DatabaseUnavailable, create_boards_table, create_conn, save_boards
from pixBoards.localdb import LocalDB, db_path
from pixBoards.log_utils import setup_logging
from pixBoards.mediacache import MediaCache
from pixBoards.nest_boards import assign_nested_boards
from pixBoards.thumbnails import add_thumbnails

logger = logging.getLogger(__name__)


def print_board_tree(boards, depth=0):
    for b in boards:
        print("  " * depth + f"- {b.clean_name}")
        print_board_tree(b.nested_boards, depth + 1)


def build_boards(args, config, conn, cache, local_db=None):
    output_dir = config["outputDir"]
    boards = []

    using_lists = False
    if args.useLists or args.imageLists:
        using_lists = not args.includeLocal
        list_files = args.imageLists or config.get("imageLists") or []
        boards.extend(boardsForImglist(list_files, output_dir))

    if args.dir:
        directories = [args.dir]
        logger.debug("Using --dir → %s", directories)
    else:
        directories = config["directories"]
        logger.debug("Using config.directories → %s", directories)

    if directories and not using_lists:
        if args.upload:
            logger.info("Upload case")
            boards.extend(
                uploadBoards(
                    directories,
                    output_dir,
                    conn,
                    config,
                    cache,
                    use_sidecar=args.sidecar,
                    use_saved=args.useSaved,
                    local_db=local_db,
                )
            )
        else:
            boards.extend(standardBoards(directories, output_dir, cache))

    source_boards = list(boards)
    if config["random_board"]:
        boards.append(randomBoard(source_boards, config["random_board"], output_dir))
    if config["recent_board"]:
        boards.append(
            descBoard(source_boards, config["recent_board"], output_dir, reddit=args.reddit)
        )

    for b in boards:
        b.paginate(config["page_size"], config["padding"], paginate=config["paginate"] is True)
    return boards


def main(argv=None):
    args = parse_args(argv)
    setup_logging()

    if args.makeConfig:
        return 0 if make_config() else 1

    try:
        config = build_config(args)
    except ConfigError as e:
        logger.error(e)
        return 1

    if args.sidecar:
        logger.warning(
            "--sidecar is deprecated: it still works for now, but sidecar links override the "
            "database without updating it and will be reworked or removed (see docs/tasks.md)"
        )

    start_time = time.time()
    logger.info(f"Today is {date.today()}, Starting ...")

    conn = None
    local_db = None
    try:
        if config["local_db"]:
            local_db = LocalDB(db_path(config))
        if args.upload or args.saveBoards:
            try:
                conn = create_conn(config)
            except DatabaseUnavailable as e:
                # --useSaved only reads links, which the masterDir's file database also has
                if not (args.upload and args.useSaved and local_db and not args.saveBoards):
                    raise
                logger.warning(f"{e}; using links from {local_db.path} only")
        if args.saveBoards:
            create_boards_table(conn)

        with MediaCache(config.get("cache_file")) as cache:
            boards = build_boards(args, config, conn, cache, local_db=local_db)
            if config["thumbnails"]:
                add_thumbnails(boards, config, cache)
            if local_db is not None:
                local_db.record(boards, cache)

        root_boards = assign_nested_boards(boards)
        logger.info(f"Total boards to generate HTML for: {len(boards)}")
        write_output(root_boards, boards, config)
        if config["json_dump"]:
            dump_json(boards, os.path.join(config["outputDir"], "dump.json"))
        if args.saveBoards:
            save_boards(conn, boards)
    except DatabaseUnavailable as e:
        logger.error(e)
        return 1
    finally:
        if conn is not None:
            conn.close()
        if local_db is not None:
            local_db.close()

    print("Boards structure - ")
    print_board_tree(root_boards)
    print(f"browse boards at - {config['outputDir']}")

    if args.gitPush:
        from pixBoards.git import push_output

        if not push_output(config):
            return 1

    logger.info(f"Finished in {time.time() - start_time:.2f} seconds.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
