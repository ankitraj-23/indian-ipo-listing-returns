"""Run from the repo root with python -m examples.query."""

from ipo_db import fetch_ipos, get_ipo

db = "data/demo.sqlite3"
rows = fetch_ipos(
    db, lead_manager="Demo Capital", category="Mainboard", year=2025,
    min_issue_size=500, min_closing_gain=10,
)
for row in rows:
    print(row["company"], row["issue_size"], round(row["closing_gain"], 2))

if rows:
    detail = get_ipo(db, rows[0]["id"])
    for source in detail["sources"]:
        print(source["workbook"], source["sheet"], source["row_number"])
