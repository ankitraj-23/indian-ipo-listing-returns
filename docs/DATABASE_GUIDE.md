# Database guide

The `ipo_db` package imports vendor IPO workbooks into SQLite and queries the result. It needs only Python 3.10 or newer and `requirements.txt`. The research and PDF dependencies are separate.

- Table and column definitions: [data dictionary](DATA_DICTIONARY.md)
- Manifests, refreshes and lock-in file formats: [update guide](UPDATE_AND_FETCH.md)

Run all commands from the repository root. Substitute `python3` if your system uses that name.

## Synthetic demo

The demo uses two fictional IPOs and synthetic lock-in records.

```bash
python -m pip install -r requirements.txt
python examples/make_demo.py
python -m ipo_db build --manifest data/demo/manifest.json --db data/demo.sqlite3
python -m ipo_db import-lockin --db data/demo.sqlite3 --manifest data/demo/lockin/manifest.json
python -m examples.query
```

The build refuses to overwrite `data/demo.sqlite3`, so delete that file before repeating it. The query prints `Demo Solar Ltd 600.0 20.0 1250000` (issue size in ₹ crore, closing gain in percent, listing-day volume in shares), then three source locations and the lock-in table:

```text
SYNTHETIC lock-in demo: company event exchange status pre post close% volume%
Demo Tools Ltd anchor_30d NSE missing_observation 2025-05-09 2025-05-12 - -
Demo Tools Ltd anchor_90d - not_applicable - - - -
Demo Solar Ltd anchor_30d BSE ok 2025-02-11 2025-02-12 -4.15 80.00
Demo Solar Ltd anchor_30d NSE ok 2025-02-11 2025-02-12 -4.00 150.00
Demo Solar Ltd anchor_90d BSE calendar_coverage_missing - - - -
Demo Solar Ltd anchor_90d NSE ok 2025-04-11 2025-04-15 -5.00 50.00
```

- **Normal expiry:** Wednesday 2025-02-12, compared on both NSE and BSE.
- **Non-trading-day expiry:** Sunday 2025-04-13, followed by a demo holiday on Monday, so NSE compares Friday with Tuesday.
- **Calendar gap:** the BSE calendar coverage ends on 2025-03-31.
- **Missing observation:** Demo Tools has no NSE price for Friday 2025-05-09.
- **Not applicable:** an event the source marks as not applying.

## Build a database from workbooks

Authorised users keep the vendor workbooks and their `manifest.json` together under the ignored `data/` directory.

```bash
python -m ipo_db build --manifest data/sources/manifest.json --db data/ipo-next.sqlite3
python -m ipo_db stats --db data/ipo-next.sqlite3
```

Structured rows come from three report types: issue details, subscription, and listing performance. Every source row is also stored in full with its workbook, sheet and row number. The [update guide](UPDATE_AND_FETCH.md) describes the manifest, in-place refreshes and conflict handling.

## Schema

`issues` holds one row per IPO event. `financials`, `subscriptions` and `performance` each link to it by `issue_id`. `companies` and `organisations` hold names, and `issue_organisations` records lead managers and other roles. `source_files` and `source_rows` hold the provenance. Schema version 2 adds five tables for lock-in inputs, defined in [`002_lockin.sql`](../database/migrations/002_lockin.sql). The full definition is in [`schema.sql`](../database/schema.sql).

## Query from the command line

```bash
python -m ipo_db fetch --db data/ipo.sqlite3 --lead-manager "Axis Capital" --category Mainboard --year 2025 --min-issue-size 500 --min-closing-gain 10
python -m ipo_db detail --db data/ipo.sqlite3 --issue-id "ISSUE_ID"
```

`fetch` prints one JSON object per IPO. All supplied filters must match, and numeric filters exclude missing values. `detail` takes the `id` from a search result and returns the linked records and source rows.

| Flag                   | Meaning                                                                    | Example                                    |
| ---------------------- | -------------------------------------------------------------------------- | ------------------------------------------ |
| `--db`                 | SQLite file to query. Supply this for compatibility with the original CLI. | `--db data/ipo.sqlite3`                    |
| `--company`            | Partial or full company name                                               | `--company "Bank"`                         |
| `--lead-manager`       | Partial or full lead-manager name                                          | `--lead-manager "Axis Capital"`            |
| `--category`           | IPO category                                                               | `--category Mainboard` or `--category SME` |
| `--year`               | Calendar year, using the opening date by default                           | `--year 2025`                              |
| `--date-basis`         | Date used by the year filter. Accepts `opening` or `listing`.              | `--date-basis listing`                     |
| `--min-issue-size`     | Minimum issue size in ₹ crore                                              | `--min-issue-size 500`                     |
| `--min-closing-gain`   | Minimum listing-day closing gain in percentage points                      | `--min-closing-gain 10`                    |
| `--include-incomplete` | Include incomplete records alongside core records                          | `--include-incomplete`                     |
| `--help` or `-h`       | Show the options supported by the installed version                        | `--help`                                   |

`listing_day_volume` is the vendor's count of shares traded on the listing day, or `null` when missing. The vendor does not state which exchange it covers.

## Query from Python

```python
from ipo_db import fetch_ipos

rows = fetch_ipos("data/ipo.sqlite3", category="Mainboard", year=2025, min_issue_size=500)
for row in rows:
    print(row["company"], row["issue_size"], row["closing_gain"], row["listing_day_volume"])
```

`fetch_ipos` returns core IPOs unless `include_incomplete=True`. The year refers to the opening date unless `date_basis="listing"`. For other joins, open the file read-only and use SQL:

```python
from contextlib import closing
from ipo_db import connect_readonly

with closing(connect_readonly("data/ipo.sqlite3")) as conn:
    rows = conn.execute(
        """
        SELECT c.name AS company, i.issue_size, p.closing_gain
        FROM issues i
        JOIN companies c ON c.id = i.company_id
        LEFT JOIN performance p ON p.issue_id = i.id
        WHERE i.status = 'core' AND i.issue_size >= ?
        ORDER BY i.issue_size DESC
        """,
        (500,),
    ).fetchall()
    print([dict(row) for row in rows[:5]])
```

## Lock-in comparison (optional)

This tool compares price and volume around confirmed 30-day and 90-day anchor lock-in expiries. The vendor snapshot contains no expiry dates or daily prices, so it runs only on files you supply. It has been exercised on synthetic data, and no lock-in results are reported in this project. It never infers an expiry date from the listing date.

A version 1 database needs an upgraded copy first. The original file is not modified.

```bash
python -m ipo_db upgrade --db data/ipo.sqlite3 --out data/ipo-v2.sqlite3
python -m ipo_db import-lockin --db data/ipo-v2.sqlite3 --manifest data/lockin/manifest.json
python -m ipo_db lockin --db data/ipo-v2.sqlite3 --confirmed-only
```

The import is a single transaction. Re-running it with unchanged files does nothing, and a changed file under the same ID is rejected unless you add `--replace`. Input columns and validation rules are in the [update guide](UPDATE_AND_FETCH.md#lock-in-input-files).

`lockin` accepts the `fetch` filters plus `--event anchor_30d|anchor_90d` and `--confirmed-only`. For expiry date E on an exchange, **pre** is the last session before E and **post** is the first session on or after E. Both must come from the same exchange and price basis.

- `close_return_pct` = 100 × (post close ÷ pre close − 1)
- `volume_change_pct` = 100 × (post volume ÷ pre volume − 1), or `null` when pre volume is zero

| `status` | Meaning |
|---|---|
| `ok` | Both sessions were established and both observations exist |
| `expiry_unknown` | No confirmed expiry row has been imported for this event |
| `not_applicable` | The input source marks this event as not applying to the IPO |
| `no_price_data` | The expiry is confirmed, but no daily prices are imported for this IPO |
| `calendar_coverage_missing` | The imported calendar and its coverage cannot establish the pre or post session on this exchange |
| `missing_observation` | Both sessions are known, but the IPO has no daily row on one or both. The tool does not move to a later date. `status_detail` names the missing dates. |

```python
from ipo_db import fetch_lockin

for r in fetch_lockin("data/ipo-v2.sqlite3", event="anchor_90d", category="Mainboard", confirmed_only=True):
    print(r["company"], r["isin"], r["listing_date"], r["listing_day_volume"], r["exchange"], r["status"],
          r["pre_session_date"], r["pre_close"], r["post_session_date"], r["post_close"],
          r["close_return_pct"], r["volume_change_pct"])
```

## Common errors

| Error or symptom                                       | What to check                                                                                                     |
| ------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| `python` is unrecognized                               | Install Python and check that your terminal can run it. Try `python3` if that is the command used on your system. |
| `No module named ipo_db`                               | Open the terminal in the folder containing `README.md` and the `ipo_db` directory.                                |
| Database file missing or unable to open database       | Confirm that `data/ipo.sqlite3` exists and that the terminal is in the repository root.                           |
| `ModuleNotFoundError` for `openpyxl`                   | Run `python -m pip install -r requirements.txt` using the same Python interpreter.                                |
| An existing-file error during build                    | Use a new database filename, or follow the explicit refresh procedure in the update guide.                        |
| `uses schema version 1 and has no lock-in tables`      | Run `python -m ipo_db upgrade --db data/ipo.sqlite3 --out data/ipo-v2.sqlite3` and use the new file for lock-in commands. |
| No results for `Demo Capital` in the research database | Use the demo database for fictional names, and names from the vendor dataset for research queries.                |
