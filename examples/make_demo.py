"""Create synthetic Excel and CSV inputs in data/demo for the offline quick start.

Everything written here is fictional demo data, including the lock-in expiries, exchange
calendars and daily prices under data/demo/lockin. Do not mix it with the research database.
"""

import argparse
import csv
import datetime as dt
import json
from pathlib import Path

from openpyxl import Workbook

SYNTHETIC = "SYNTHETIC demo data - not a real filing, exchange calendar or price record"
SOLAR, TOOLS = "DEMO00000001", "DEMO00000002"
# A fictional market holiday on the Monday after the Sunday 90-day expiry.
DEMO_HOLIDAYS = {"2025-04-14"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--updated", action="store_true", help="Generate a revised fixture.")
    args = parser.parse_args()
    folder = Path("data/demo-updated" if args.updated else "data/demo")
    print(write_demo(folder, updated=args.updated))
    print(write_lockin_demo(folder))


def write_demo(folder, *, updated=False):
    """Write the three structured vendor-style workbooks and their manifest."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    identities = ["Company", "ISIN", "Opening Date", "Issue Type"]
    first = ["Demo Solar Ltd", SOLAR, "2025-01-06", "IPO"]
    second = ["Demo Tools Ltd", TOOLS, "2025-04-04", "IPO"]
    price = 105 if updated else 100
    reports = {
        "Issue_Details": (
            ["Issue Category", "Issue Price (Rs.)", "Issue Amount (Rs.Cr.)",
             "Lead Manager(S)", "Period Ended", "Revenue (Rs.Cr.)", "Listing Date"],
            [first + ["Mainboard", price, 600, "Demo Capital, Sample Advisors", "2024-03-31", 800, "2025-01-13"],
             second + ["SME", 40, 25, "Demo Capital", "2024-03-31", 50, "2025-04-11"]],
        ),
        "Issue_Subscription": (
            ["Total (X)", "Retail (X)"],
            [first + [12.5, 5.0], second + [3.5, 2.0]],
        ),
        "Listing_Post_Listing_Performance": (
            ["Open Price On Listing (Rs.)", "Close Price On Listing (Rs.)", "Listing Date",
             "Listing Day Volume"],
            [first + [112, 120, "2025-01-13", 1250000], second + [41, 39, "2025-04-11", 96000]],
        ),
    }
    manifest = []
    for kind, (headers, rows) in reports.items():
        filename = f"{kind}.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Preview"
        sheet.append(identities + headers)
        for row in rows:
            sheet.append(row)
        workbook.save(folder / filename)
        manifest.append({
            "id": f"demo-{kind.lower()}", "kind": kind, "period": "2025",
            "name": filename, "path": filename,
        })
    path = folder / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return path


def weekdays(start, end):
    day = dt.date.fromisoformat(start)
    while day <= dt.date.fromisoformat(end):
        if day.weekday() < 5:
            yield day.isoformat()
        day += dt.timedelta(days=1)


def write_csv(path, headers, rows):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(rows)


def write_lockin_demo(folder):
    """Write synthetic lock-in inputs covering the comparison cases docs/DATABASE_GUIDE.md describes.

    - Demo Solar anchor_30d expires Wednesday 2025-02-12: a normal weekday expiry (NSE and BSE).
    - Demo Solar anchor_90d expires Sunday 2025-04-13 and the next Monday is a demo holiday,
      so NSE compares Friday 2025-04-11 with Tuesday 2025-04-15. The BSE calendar stops at
      2025-03-31, so that exchange reports calendar_coverage_missing.
    - Demo Tools anchor_30d expires Monday 2025-05-12, but the company has no row for the
      prior session, Friday 2025-05-09, so it reports missing_observation.
    - Demo Tools anchor_90d is marked not_applicable by the (synthetic) source.
    """
    out = Path(folder) / "lockin"
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "lockin_events.csv", ["isin", "event", "status", "expiry_date", "source"], [
        [SOLAR, "anchor_30d", "confirmed", "2025-02-12", SYNTHETIC],
        [SOLAR, "anchor_90d", "confirmed", "2025-04-13", SYNTHETIC],
        [TOOLS, "anchor_30d", "confirmed", "2025-05-12", SYNTHETIC],
        [TOOLS, "anchor_90d", "not_applicable", "", SYNTHETIC],
    ])
    calendars = {
        "NSE": [d for d in weekdays("2025-01-01", "2025-06-30") if d not in DEMO_HOLIDAYS],
        "BSE": list(weekdays("2025-01-01", "2025-03-31")),
    }
    write_csv(out / "exchange_sessions.csv", ["exchange", "session_date", "source"],
              [[ex, day, SYNTHETIC] for ex, days in calendars.items() for day in days])
    write_csv(out / "session_coverage.csv", ["exchange", "start_date", "end_date", "source"], [
        ["NSE", "2025-01-01", "2025-06-30", SYNTHETIC],
        ["BSE", "2025-01-01", "2025-03-31", SYNTHETIC],
    ])
    # Round numbers on the comparison sessions make the expected results easy to check.
    fixed = {
        (SOLAR, "NSE", "2025-02-11"): (130.00, 400000), (SOLAR, "NSE", "2025-02-12"): (124.80, 1000000),
        (SOLAR, "BSE", "2025-02-11"): (130.10, 50000), (SOLAR, "BSE", "2025-02-12"): (124.70, 90000),
        (SOLAR, "NSE", "2025-04-11"): (140.00, 300000), (SOLAR, "NSE", "2025-04-15"): (133.00, 450000),
        (TOOLS, "NSE", "2025-05-12"): (45.00, 30000),
    }
    series = [(SOLAR, "NSE", "2025-01-13", 120.0, 600000), (SOLAR, "BSE", "2025-01-13", 120.0, 80000),
              (TOOLS, "NSE", "2025-04-11", 39.0, 60000)]
    missing = {(TOOLS, "NSE", "2025-05-09")}
    prices = []
    for isin, exchange, first_day, start_price, start_volume in series:
        days = [d for d in calendars[exchange] if d >= first_day]
        for n, day in enumerate(days):
            if (isin, exchange, day) in missing:
                continue
            close, volume = fixed.get((isin, exchange, day),
                                      (round(start_price * (1 + 0.002 * n), 2), start_volume + 1000 * n))
            prices.append([isin, exchange, day, "unadjusted", f"{close:.2f}", volume, SYNTHETIC])
    write_csv(out / "daily_prices.csv",
              ["isin", "exchange", "trade_date", "price_basis", "close", "volume", "source"], prices)
    manifest = [
        {"id": "demo-lockin-events", "kind": "lockin_events", "path": "lockin_events.csv"},
        {"id": "demo-exchange-sessions", "kind": "exchange_sessions", "path": "exchange_sessions.csv"},
        {"id": "demo-session-coverage", "kind": "session_coverage", "path": "session_coverage.csv"},
        {"id": "demo-daily-prices", "kind": "daily_prices", "path": "daily_prices.csv"},
    ]
    path = out / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return path


if __name__ == "__main__":
    main()
