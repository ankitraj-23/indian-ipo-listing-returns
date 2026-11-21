"""Run from the repo root with python -m examples.query. Uses the synthetic demo database."""

from ipo_db import fetch_ipos, fetch_lockin, get_ipo

db = "data/demo.sqlite3"
rows = fetch_ipos(
    db, lead_manager="Demo Capital", category="Mainboard", year=2025,
    min_issue_size=500, min_closing_gain=10,
)
for row in rows:
    print(row["company"], row["issue_size"], round(row["closing_gain"], 2), row["listing_day_volume"])

if rows:
    detail = get_ipo(db, rows[0]["id"])
    for source in detail["sources"]:
        print(source["workbook"], source["sheet"], source["row_number"])


def show(value):
    return "-" if value is None else f"{value:.2f}" if isinstance(value, float) else str(value)


print("SYNTHETIC lock-in demo: company event exchange status pre post close% volume%")
for result in fetch_lockin(db):
    print(*(show(result[k]) for k in (
        "company", "event", "exchange", "status", "pre_session_date", "post_session_date",
        "close_return_pct", "volume_change_pct",
    )))
