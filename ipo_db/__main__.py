import argparse
import json
import sqlite3
from pathlib import Path

from . import (
    build_database, fetch_ipos, fetch_lockin, get_ipo, import_lockin_inputs, read_audit,
    upgrade_database,
)
from .lockin import EVENTS

VOLUME_NOTE = (
    "Each result includes listing_day_volume: the vendor-reported listing-day volume in shares. "
    "It is null when the vendor supplied none. The source does not say which exchange it covers."
)


def add_ipo_filters(command):
    command.add_argument("--company")
    command.add_argument("--lead-manager")
    command.add_argument("--category")
    command.add_argument("--year", type=int)
    command.add_argument("--date-basis", choices=["opening", "listing"], default="opening")
    command.add_argument("--min-issue-size", type=float, help="INR crore.")
    command.add_argument("--min-closing-gain", type=float, help="Percentage points.")
    command.add_argument("--include-incomplete", action="store_true")


def main():
    parser = argparse.ArgumentParser(description="Build or query an offline IPO database.")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="Build a database from the complete source manifest.")
    build.add_argument("--manifest", required=True, type=Path)
    build.add_argument("--replace", action="store_true", help="Refresh an existing IPO database.")
    query = commands.add_parser("fetch", help="Fetch IPOs as JSON.", description=VOLUME_NOTE)
    add_ipo_filters(query)
    detail = commands.add_parser("detail", help="Get IPO data and source rows by issue ID.")
    detail.add_argument("--issue-id", required=True)
    stats = commands.add_parser("stats", help="Show the import audit.")
    upgrade = commands.add_parser(
        "upgrade", help="Copy an older database to --out and upgrade the copy.",
        description="Reads --db without modifying it and writes an upgraded copy to --out.",
    )
    upgrade.add_argument("--out", required=True, type=Path, help="New file; must not exist.")
    importer = commands.add_parser(
        "import-lockin", help="Import lock-in expiries, daily prices and exchange sessions.",
    )
    importer.add_argument("--manifest", required=True, type=Path)
    importer.add_argument(
        "--replace", action="store_true",
        help="Swap the rows of inputs whose file content changed under the same manifest ID.",
    )
    lockin = commands.add_parser(
        "lockin", help="Compare prices and volumes around anchor lock-in expiries.",
        description="Last session before each confirmed expiry versus the first session on or "
                    "after it, per exchange and price basis. " + VOLUME_NOTE,
    )
    add_ipo_filters(lockin)
    lockin.add_argument("--event", choices=EVENTS)
    lockin.add_argument(
        "--confirmed-only", action="store_true",
        help="Leave out events whose expiry is unknown or not applicable.",
    )
    for command in (build, query, detail, stats, upgrade, importer, lockin):
        command.add_argument("--db", required=True, type=Path)
    args = vars(parser.parse_args())
    operation = args.pop("command")
    db_path = args.pop("db")
    try:
        if operation == "build":
            result = build_database(db_path=db_path, **args)
        elif operation == "fetch":
            result = fetch_ipos(db_path, **args)
        elif operation == "detail":
            result = get_ipo(db_path, **args)
        elif operation == "upgrade":
            result = upgrade_database(db_path, args["out"])
        elif operation == "import-lockin":
            result = import_lockin_inputs(args["manifest"], db_path, replace=args["replace"])
        elif operation == "lockin":
            result = fetch_lockin(db_path, **args)
        else:
            result = read_audit(db_path)
    except (ValueError, KeyError, OSError, sqlite3.Error, ImportError) as error:
        parser.exit(1, f"Error: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
