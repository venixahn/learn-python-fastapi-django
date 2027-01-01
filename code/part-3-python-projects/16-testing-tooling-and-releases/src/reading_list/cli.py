import argparse
import logging
import sqlite3
from collections.abc import Sequence
from importlib.metadata import version
from pathlib import Path

from reading_list.importer import ImportFailure, import_books


logger = logging.getLogger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import a reading list into SQLite.")
    parser.add_argument("--version", action="version", version=version("reading-list-course"))
    parser.add_argument("source", type=Path, help="UTF-8 JSON Lines file")
    parser.add_argument("database", type=Path, help="path to the SQLite database")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        count = import_books(args.source, args.database)
    except (ImportFailure, OSError, UnicodeError, sqlite3.Error) as error:
        logger.error("Import failed: %s", error)
        return 1

    print(f"Imported {count} books.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
