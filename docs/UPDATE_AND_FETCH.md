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
