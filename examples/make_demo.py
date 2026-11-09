"""Create synthetic Excel inputs in data/demo for the offline quick start."""

import argparse
import json
from pathlib import Path

from openpyxl import Workbook


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--updated", action="store_true", help="Generate a revised fixture.")
    args = parser.parse_args()
    folder = Path("data/demo-updated" if args.updated else "data/demo")
    folder.mkdir(parents=True, exist_ok=True)
    identities = ["Company", "ISIN", "Opening Date", "Issue Type"]
    first = ["Demo Solar Ltd", "DEMO00000001", "2025-01-06", "IPO"]
    second = ["Demo Tools Ltd", "DEMO00000002", "2025-04-04", "IPO"]
    price = 105 if args.updated else 100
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
            ["Open Price On Listing (Rs.)", "Close Price On Listing (Rs.)", "Listing Date"],
            [first + [112, 120, "2025-01-13"], second + [41, 39, "2025-04-11"]],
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
    print(path)


if __name__ == "__main__":
    main()
