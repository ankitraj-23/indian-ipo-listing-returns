# Updating and querying the IPO database

## Update a snapshot

1. Keep a copy of the current source folder, manifest and database so you can reproduce past results. Prepare the new manifest with **all** files you want included. For a new period or report, add an entry. For a correction, update the relevant entry to point at its replacement file. Paths are relative to the manifest. Keep the ID stable for a correction to the same logical workbook.
2. Build to a new file first. Check the issue counts, quality items and a few known queries. Compare against the previous snapshot before sharing. Then use the new file for analysis, or run the explicit refresh below to update a compatible existing database.
3. Give researchers the new SQLite file and its revision if they only need to run queries. Give them the authorized workbook set and manifest if they also need to build and update their own copy.

```bash
python -m ipo_db build --manifest data/sources/manifest.json --db data/ipo-next.sqlite3
python -m ipo_db stats --db data/ipo-next.sqlite3
python -m ipo_db fetch --db data/ipo-next.sqlite3 --lead-manager "Axis Capital"
```

After review, an optional in-place refresh is available.

```bash
python -m ipo_db build --manifest data/sources/manifest.json --db data/ipo.sqlite3 --replace
```

`--replace` refreshes the research tables from the complete manifest in one SQLite transaction. Rows absent from the active exports are dropped from that snapshot. Rebuilding the same unchanged source set does not duplicate records. Any saved manual mapping whose source row or issue would disappear aborts an in-place refresh. Manual mappings are reserved for reviewed links and are not automatically applied to search results. Use one updater per database and keep old snapshots when you need historical versions.

Imported lock-in inputs are kept across a refresh. Issue IDs are stable, so they stay linked. If an issue they reference would disappear, the refresh aborts, just as it does for manual mappings.

## Upgrade a schema-version-1 database

Builds now create schema version 2, which adds the lock-in tables described in the [data dictionary](DATA_DICTIONARY.md#lock-in-tables). A version-1 file, such as the distributed `data/ipo.sqlite3`, still works with `fetch`, `detail` and `stats`. The `lockin` and `import-lockin` commands and `build --replace` need version 2. To create an upgraded copy without the vendor workbooks, run:

```bash
python -m ipo_db upgrade --db data/ipo.sqlite3 --out data/ipo-v2.sqlite3
```

The source is opened read-only. The command copies it with SQLite's backup API, applies `database/migrations/002_lockin.sql` to the copy, and checks that every vendor table has the same row count. It also runs SQLite's integrity and foreign-key checks before renaming the copy into place. It refuses an existing output path. The copy keeps the original revision and audit.

## Manifest format

```json
[
  {
    "id": "issue-details-2025",
    "kind": "Issue_Details",
    "name": "Issue_Details_2025.xlsx",
    "path": "Issue_Details_2025.xlsx",
    "period": "2025"
  }
]
```

Use one entry per workbook with a unique ID. The original workbench manifest also works. Its report types are inferred from vendor filenames and its numeric period codes retain their original meanings. A source URL is optional.

Structured report types are `Issue_Details`, `Issue_Subscription` and `Listing_Post_Listing_Performance`. They use the existing vendor column names and a sheet named `Preview`. Other report kinds in the original manifest are retained as source evidence. Where two files of the same structured kind contain differing rows for the same issue, the build stops and identifies both rows. Reconcile the active exports before importing. An unfamiliar vendor layout needs an explicit importer change and a test against a sample.

## Lock-in input files

Lock-in inputs are UTF-8 CSV files with a header row, listed in a JSON manifest. Manifest paths are relative to the manifest.

```json
[
  {"id": "anchor-expiries-2025", "kind": "lockin_events", "path": "lockin_events.csv"},
  {"id": "nse-calendar-2025", "kind": "exchange_sessions", "path": "nse_sessions.csv"},
  {"id": "nse-calendar-2025-coverage", "kind": "session_coverage", "path": "nse_coverage.csv"},
  {"id": "nse-daily-2025", "kind": "daily_prices", "path": "nse_daily.csv"}
]
```

```bash
python -m ipo_db import-lockin --db data/ipo-v2.sqlite3 --manifest data/lockin/manifest.json
```

The `name` field is optional and defaults to the file name. Column names must match exactly. Extra columns are allowed. They are not stored, and the import result lists them under `ignored_columns`. Dates use `YYYY-MM-DD`. Exchange codes are case-insensitive and stored in upper case. Daily prices and sessions must use the same code, for example `NSE` or `BSE`. Every row needs a non-empty `source`, such as a document reference or provider name.

### Issue identifiers (lock-in events and daily prices)

Each row gives at least one of `issue_id`, `isin`, `nse_symbol` or `bse_code`.

- `issue_id` is the `id` returned by `fetch` and is the safest choice.
- Every identifier supplied must match the same single issue. ISINs and NSE symbols are compared in upper case.
- A row is rejected if an identifier is unknown or the identifiers point to different issues.
- A row is also rejected if the identifiers match more than one issue. In the original snapshot, one ISIN is shared by two issue records. Supply `issue_id` for those.

### `lockin_events`

| Column | Rule |
|---|---|
| identifier columns | See above |
| `event` | `anchor_30d` or `anchor_90d` |
| `status` | `confirmed` or `not_applicable`. Leave out the row when the expiry is unknown. |
| `expiry_date` | Required and after the listing date when `confirmed`. Blank when `not_applicable`. |
| `source` | Evidence for the date or the inapplicability |

One row per issue and event. Use the confirmed expiry date stated by the source. Do not use listing date + 30/90 days or an estimate from the issue closing date.

### `daily_prices`

| Column | Rule |
|---|---|
| identifier columns | See above. The supplied ISIN, NSE symbol and BSE code are stored with the row. |
| `exchange` | Exchange the observation comes from |
| `trade_date` | Not before the issue's listing date |
| `price_basis` | Label such as `unadjusted` or `adjusted`. Comparisons never mix bases. |
| `close` | Plain positive number, for example `123.45` |
| `volume` | Whole number of shares, without separators |
| `source` | Provider or file reference |

One row per issue, exchange, price basis and trade date.

### `exchange_sessions` and `session_coverage`

`exchange_sessions` has columns `exchange`, `session_date` and `source`, with one row per trading session. `session_coverage` has columns `exchange`, `start_date`, `end_date` and `source`. Each coverage row states that the session list for that exchange is complete over the inclusive date range. Days inside the coverage without a session row are treated as closed. Outside coverage, the tool cannot tell, so it reports `calendar_coverage_missing` and does not guess.

### Validation, retries and corrections

- **Validation:** every row of every listed file is checked before anything is committed. The import stops on invalid dates, prices, volumes or event values, and on unknown or ambiguous identifiers. It also stops on duplicate keys within a file or against rows already imported from another file. Errors name the file and CSV row (the header is row 1). The whole manifest is one SQLite transaction, so a rejected run leaves the database unchanged.
- **Retries:** a file already imported under the same manifest ID with the same SHA-256 is reported as `unchanged` and skipped. Re-running an import is therefore safe.
- **Corrections:** a corrected file under the same ID is rejected unless you add `--replace`, which removes that ID's earlier rows and imports the new ones in the same transaction. To add data, use a new ID that does not overlap existing keys.

## Query with SQL from Python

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

Core IPOs are the default for `fetch_ipos()`. Set `include_incomplete=True` to include the rest. The year filter defaults to the opening date. Set `date_basis="listing"` to use the listing date. Issue size is in INR crore, closing gain is in percentage points, and missing values come back as `None` in Python. See the [data dictionary](DATA_DICTIONARY.md) for the joins, units and research limits.

## Try an update with synthetic data

After following the demo in the README, run these commands from the repo root.

```bash
python examples/make_demo.py --updated
python -m ipo_db build --manifest data/demo-updated/manifest.json --db data/demo.sqlite3 --replace
python -m examples.query
```

The same IPO ID stays in place while the issue price changes from ₹100 to ₹105. With the same closing price of ₹120, the calculated gain becomes 14.29%. There are still two IPOs.
