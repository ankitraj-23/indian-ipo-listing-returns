# IPO Research Offline

Build a local SQLite database from IPO spreadsheets and query it from Python. The database links IPO terms, lead managers, financials, subscription figures and listing performance, including vendor-reported listing-day volume. Results retain references to the workbook, sheet and row they came from.

An optional lock-in workflow compares prices and volumes around confirmed 30-day and 90-day anchor lock-in expiries. It uses expiry dates, exchange calendars and daily prices that you import from local files.

## Set up the project

Install Python 3.10 or newer. On systems that use `python3`, substitute it for `python` in the commands below.

After accepting access to the private repository, clone it using your GitHub account. You can also download and extract the repository ZIP while signed in.

```bash
git clone https://github.com/ankitraj-23/ipo-research-offline.git
cd ipo-research-offline
python --version
python -m pip install -r requirements.txt
```

Run the remaining terminal commands from the repository root, the folder containing this README, `requirements.txt` and the `ipo_db` folder. Run each command on its own line.

## Get the research database

Request the populated `ipo.sqlite3` file from the project maintainer. It is distributed separately to people authorized to use the vendor data.

1. Create a folder named `data` next to this README.
2. Download `ipo.sqlite3` and put it inside that folder.
3. Check that the resulting path is `data/ipo.sqlite3`.

The repository's ignore rules exclude the database and vendor workbooks from Git. Creating the folder and placing the database there is part of local setup.

Check that Python can read the file.

```bash
python -m ipo_db stats --db data/ipo.sqlite3
```

For the original 30-workbook snapshot, the output contains 2,422 core IPOs, 9 incomplete records and 2,431 issues in total. Counts can change when the dataset is updated.

## Search the database

To find IPOs where Axis Capital was a lead manager, run this command in the terminal.

```bash
python -m ipo_db fetch --db data/ipo.sqlite3 --lead-manager "Axis Capital"
```

To search company names, use `--company`.

```bash
python -m ipo_db fetch --db data/ipo.sqlite3 --company "ICICI Prudential"
```

Company and lead-manager searches accept partial names and ignore letter case. Results are printed as JSON. Each result represents one IPO and includes an `id` for looking up its details.

Combine filters as needed. This example finds Axis Capital's Mainboard IPOs that opened in 2025, had an issue size of at least ₹500 crore and closed at least 10% above the issue price on listing day.

```bash
python -m ipo_db fetch --db data/ipo.sqlite3 --lead-manager "Axis Capital" --category Mainboard --year 2025 --min-issue-size 500 --min-closing-gain 10
```

All supplied filters must match. Numeric filters exclude missing values. Core records are included by default.

### Listing-day volume

Every `fetch` result includes `listing_day_volume`: the vendor's "Listing Day Volume", a count of shares traded on the listing day. It is `null` when the vendor supplied no value. The vendor does not say which exchange the figure covers. For an IPO listed on both NSE and BSE, it might be one exchange or both combined, so treat its exchange attribution as unknown. The `detail` command shows the same figure as `performance.volume`.

In the original snapshot, 2,418 of the 2,422 core IPOs have a listing-day volume. To check the count against your copy, run this command.

```bash
python -c "from ipo_db import fetch_ipos; rows = fetch_ipos('data/ipo.sqlite3'); print(len(rows), sum(r['listing_day_volume'] is not None for r in rows))"
```

It prints `2422 2418`. To show the volume alongside the other fields for specific IPOs, use any `fetch` command, for example:

```bash
python -m ipo_db fetch --db data/ipo.sqlite3 --lead-manager "Axis Capital" --category Mainboard --year 2025 --min-issue-size 500 --min-closing-gain 10
```

### Available fetch flags

| Flag                   | Meaning                                                                    | Example                                    |
| ---------------------- | -------------------------------------------------------------------------- | ------------------------------------------ |
| `--db`                 | SQLite file to query. Supply this for compatibility with the original CLI. | `--db data/ipo.sqlite3`                    |
| `--company`            | Partial or full company name                                               | `--company "ICICI"`                        |
| `--lead-manager`       | Partial or full lead-manager name                                          | `--lead-manager "Axis Capital"`            |
| `--category`           | IPO category                                                               | `--category Mainboard` or `--category SME` |
| `--year`               | Calendar year, using the opening date by default                           | `--year 2025`                              |
| `--date-basis`         | Date used by the year filter. Accepts `opening` or `listing`.              | `--date-basis listing`                     |
| `--min-issue-size`     | Minimum issue size in ₹ crore                                              | `--min-issue-size 500`                     |
| `--min-closing-gain`   | Minimum listing-day closing gain in percentage points                      | `--min-closing-gain 10`                    |
| `--include-incomplete` | Include incomplete records alongside core records                          | `--include-incomplete`                     |
| `--help` or `-h`       | Show the options supported by the installed version                        | `--help`                                   |

To see the flags in the terminal, run this command.

```bash
python -m ipo_db fetch --help
```

### Inspect one IPO

Replace `ISSUE_ID` below with the `id` from a search result. This returns the IPO's related financial, subscription and performance records along with its linked source rows.

```bash
python -m ipo_db detail --db data/ipo.sqlite3 --issue-id "ISSUE_ID"
```

## Write a query in Python

Save the following Python code as `query.py` next to this README.

```python
from ipo_db import fetch_ipos

rows = fetch_ipos(
    "data/ipo.sqlite3",
    lead_manager="Axis Capital",
    category="Mainboard",
    year=2025,
    min_issue_size=500,
    min_closing_gain=10,
)

print("Matching IPOs", len(rows))
for row in rows:
    print(row["company"], row["issue_size"], row["closing_gain"], row["listing_day_volume"])
```

Run the saved file from the repository root.

```bash
python query.py
```

For the original snapshot, this prints `Matching IPOs 10`, followed by the matching records. These counts check the imported snapshot and query behavior. Source values still need review for research use.

For custom joins and filters, see the SQL example in the [update and fetch guide](docs/UPDATE_AND_FETCH.md). See the [data dictionary](docs/DATA_DICTIONARY.md) for tables, units and research limits.

## Analyse anchor lock-in expiries

The vendor snapshot has no daily price history, no allotment dates and no anchor lock-in expiry dates. The lock-in analysis therefore runs only on inputs you import from local CSV files:

| Input | What it supplies |
|---|---|
| Lock-in events | Confirmed `anchor_30d` and `anchor_90d` expiry dates, or `not_applicable`, per IPO, with a source |
| Daily prices | Trade date, closing price, volume, exchange and price basis per IPO, with a source |
| Exchange sessions and coverage | Trading days per exchange, plus the date ranges where that list is complete |

The tool never calculates an expiry from the listing or closing date. It never estimates prices from `market_gain` or other snapshots, and it never assumes every IPO has both events. File columns and validation rules are in the [update guide](docs/UPDATE_AND_FETCH.md#lock-in-input-files).

### 1. Create an upgraded copy of the database

The lock-in tables need schema version 2. The original `data/ipo.sqlite3` uses version 1. It stays readable by `fetch`, `detail` and `stats`, and the upgrade never modifies it. This command copies it to a new file and adds the empty lock-in tables. The vendor workbooks are not needed.

```bash
python -m ipo_db upgrade --db data/ipo.sqlite3 --out data/ipo-v2.sqlite3
```

The copy has the same vendor rows and revision as the original. New builds from workbooks already use version 2.

### 2. Import the lock-in inputs

Put the CSV files and a manifest in a folder of your choice, for example `data/lockin/`, then import them.

```bash
python -m ipo_db import-lockin --db data/ipo-v2.sqlite3 --manifest data/lockin/manifest.json
```

The import runs in one transaction, so a rejected file leaves the database unchanged. Re-running it with unchanged files does nothing. If a file changes under the same manifest ID, the import stops unless you add `--replace`.

### 3. Run the comparison

```bash
python -m ipo_db lockin --db data/ipo-v2.sqlite3 --confirmed-only
```

`lockin` accepts the same IPO filters as `fetch`, plus `--event anchor_30d|anchor_90d` and `--confirmed-only`. Each result is one IPO, event, exchange and price basis.

For a confirmed expiry date E on an exchange, the tool compares two sessions from that exchange's imported calendar:

- **pre**: the last session strictly before E.
- **post**: the first session on or after E. If E is a weekend or holiday, this is the next trading day.

Both observations come from the same exchange and price basis.

- `close_return_pct` = 100 × (post close ÷ pre close − 1)
- `volume_change_pct` = 100 × (post volume ÷ pre volume − 1). It is `null` when pre volume is zero.

Results also carry the expiry source and the input file and row behind each price (`pre_input`, `post_input`). All imported daily rows stay in the `daily_prices` table, so you can reproduce or widen the window later.

| `status` | Meaning |
|---|---|
| `ok` | Both sessions were established and both observations exist |
| `expiry_unknown` | No confirmed expiry row has been imported for this event |
| `not_applicable` | The input source marks this event as not applying to the IPO |
| `no_price_data` | The expiry is confirmed, but no daily prices are imported for this IPO |
| `calendar_coverage_missing` | The imported calendar and its coverage cannot establish the pre or post session on this exchange |
| `missing_observation` | Both sessions are known, but the IPO has no daily row on one or both. The tool does not move to a later date. `status_detail` names the missing dates. |

With only the vendor snapshot imported, every event on `data/ipo-v2.sqlite3` reports `expiry_unknown`, and `--confirmed-only` returns `[]`.

### Python example

```python
from ipo_db import fetch_lockin

for r in fetch_lockin("data/ipo-v2.sqlite3", event="anchor_90d", category="Mainboard", confirmed_only=True):
    print(r["company"], r["isin"], r["listing_date"], r["listing_day_volume"], r["exchange"], r["status"],
          r["pre_session_date"], r["pre_close"], r["post_session_date"], r["post_close"],
          r["close_return_pct"], r["volume_change_pct"])
```

## Try the workflow with sample data

The included generator creates synthetic spreadsheets for two fictional IPOs. It also writes synthetic lock-in inputs under `data/demo/lockin/`. Every value is fictional and labelled `SYNTHETIC` in its source column. The demo database `data/demo.sqlite3` is separate from the research database. Anyone with the code can run this demo.

```bash
python examples/make_demo.py
python -m ipo_db build --manifest data/demo/manifest.json --db data/demo.sqlite3
python -m ipo_db import-lockin --db data/demo.sqlite3 --manifest data/demo/lockin/manifest.json
python -m examples.query
```

If `data/demo.sqlite3` already exists from an earlier run, delete it first, or the build stops. The generator creates the `data` folder if needed. The query should print `Demo Solar Ltd 600.0 20.0 1250000`, followed by three source locations. The numbers are the issue size in ₹ crore, the listing-day closing gain in percent and the listing-day volume in shares. The lock-in table follows:

```text
SYNTHETIC lock-in demo: company event exchange status pre post close% volume%
Demo Tools Ltd anchor_30d NSE missing_observation 2025-05-09 2025-05-12 - -
Demo Tools Ltd anchor_90d - not_applicable - - - -
Demo Solar Ltd anchor_30d BSE ok 2025-02-11 2025-02-12 -4.15 80.00
Demo Solar Ltd anchor_30d NSE ok 2025-02-11 2025-02-12 -4.00 150.00
Demo Solar Ltd anchor_90d BSE calendar_coverage_missing - - - -
Demo Solar Ltd anchor_90d NSE ok 2025-04-11 2025-04-15 -5.00 50.00
```

The rows show each case:

- **Normal expiry:** Wednesday 2025-02-12, compared on both NSE and BSE.
- **Non-trading-day expiry:** Sunday 2025-04-13, followed by a demo holiday on Monday, so NSE compares Friday with Tuesday.
- **Calendar gap:** the BSE calendar coverage ends on 2025-03-31.
- **Missing observation:** Demo Tools has no NSE price for Friday 2025-05-09.
- **Not applicable:** an event the source marks as not applying.

Running the import a second time reports every input as `unchanged`. To see full JSON, run `python -m ipo_db lockin --db data/demo.sqlite3`. To run the automated checks, use `python -m unittest discover -s tests`.

To search the demo database directly, run this command.

```bash
python -m ipo_db fetch --db data/demo.sqlite3 --company "Demo Solar"
```

## Build or update the research database

To build it yourself, obtain the authorized Excel workbooks and their `manifest.json` from the maintainer. Keep them together under `data/sources/`, following the paths listed in the manifest.

```bash
python -m ipo_db build --manifest data/sources/manifest.json --db data/ipo-next.sqlite3
python -m ipo_db stats --db data/ipo-next.sqlite3
```

The importer expects the supported vendor layouts described in the [manifest guide](docs/UPDATE_AND_FETCH.md#manifest-format). It reads original workbooks and writes a SQLite file.

For an update, revise the complete manifest to include all files for the new snapshot. Build to a new filename, check the audit and sample queries, then use that file for analysis. Keep previous snapshots when you need to reproduce older results. The [update guide](docs/UPDATE_AND_FETCH.md) also explains explicit in-place refreshes and conflict handling.

## Common setup errors

| Error or symptom                                       | What to check                                                                                                     |
| ------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| `python` is unrecognized                               | Install Python and check that your terminal can run it. Try `python3` if that is the command used on your system. |
| `No module named ipo_db`                               | Open the terminal in the folder containing `README.md` and the `ipo_db` directory.                                |
| Database file missing or unable to open database       | Confirm that `data/ipo.sqlite3` exists and that the terminal is in the repository root.                           |
| `ModuleNotFoundError` for `openpyxl`                   | Run `python -m pip install -r requirements.txt` using the same Python interpreter.                                |
| An existing-file error during build                    | Use a new database filename, or follow the explicit refresh procedure in the update guide.                        |
| `uses schema version 1 and has no lock-in tables`      | Run `python -m ipo_db upgrade --db data/ipo.sqlite3 --out data/ipo-v2.sqlite3` and use the new file for lock-in commands. |
| No results for `Demo Capital` in the research database | Use the demo database for fictional names, and names from the vendor dataset for research queries.                |
