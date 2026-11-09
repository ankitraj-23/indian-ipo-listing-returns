import argparse
import json
import sqlite3
from pathlib import Path

from . import build_database, fetch_ipos, get_ipo, read_audit


def main():
    parser = argparse.ArgumentParser(description="Build or query an offline IPO database.")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="Build a database from the complete source manifest.")
    build.add_argument("--manifest", required=True, type=Path)
    build.add_argument("--replace", action="store_true", help="Refresh an existing IPO database.")
    query = commands.add_parser("fetch", help="Fetch IPOs as JSON.")
    query.add_argument("--company")
    query.add_argument("--lead-manager")
    query.add_argument("--category")
    query.add_argument("--year", type=int)
    query.add_argument("--date-basis", choices=["opening", "listing"], default="opening")
    query.add_argument("--min-issue-size", type=float, help="INR crore.")
    query.add_argument("--min-closing-gain", type=float, help="Percentage points.")
    query.add_argument("--include-incomplete", action="store_true")
    detail = commands.add_parser("detail", help="Get IPO data and source rows by issue ID.")
    detail.add_argument("--issue-id", required=True)
    stats = commands.add_parser("stats", help="Show the import audit.")
    for command in (build, query, detail, stats):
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
        else:
            result = read_audit(db_path)
    except (ValueError, KeyError, OSError, sqlite3.Error, ImportError) as error:
        parser.exit(1, f"Error: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
