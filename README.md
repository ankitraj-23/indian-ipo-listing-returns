# IPO Research Offline

Build a SQLite database from IPO spreadsheets and query it from Python. The database links IPO terms, lead managers, financials, subscription figures and listing performance. You can trace a result back to the workbook, sheet and row it came from.

## Try it with sample data

From the repository root, run these commands with Python 3.10 or newer. Use `python3` if that's how Python is installed on your machine.

```bash
python -m pip install -r requirements.txt
python examples/make_demo.py
python -m ipo_db build --manifest data/demo/manifest.json --db data/demo.sqlite3
python -m examples.query
```

The demo creates three small spreadsheets for two fictional IPOs. The query should print `Demo Solar Ltd 600.0 20.0`, followed by three source locations. The two numbers are the issue size in ₹ crore and the listing-day closing gain in percent.

## Query it from Python

```python
from ipo_db import fetch_ipos

rows = fetch_ipos(
    "data/demo.sqlite3",
    lead_manager="Demo Capital",
    category="Mainboard",
    year=2025,
)
for row in rows:
    print(row["company"], row["issue_size"], row["closing_gain"])
```

Use `get_ipo(db_path, issue_id)` to see the related records and source rows for a single IPO. The issue ID is the `id` field in each result. The [query guide](docs/UPDATE_AND_FETCH.md) also has a SQL example.

## Use your own data

If you have compatible Excel exports, put them and their manifest under `data/sources/`. See the [manifest format](docs/UPDATE_AND_FETCH.md#manifest-format) for the supported report types and how to list your files.

```bash
python -m ipo_db build --manifest data/sources/manifest.json --db data/ipo.sqlite3
python -m ipo_db stats --db data/ipo.sqlite3
```

To update the database, revise the manifest, build to a new filename and check the audit before using the new copy. If you already have a database built by this project, point `fetch_ipos()` at that file. Reading a built database uses Python's standard library.

The sample data is synthetic. Vendor workbooks and populated databases are kept under the ignored `data/` directory.

See the [data dictionary](docs/DATA_DICTIONARY.md) for the tables, field units and research limits.
