# IPO Research Offline

Build a local SQLite database from IPO spreadsheets and query it from Python. The database links IPO terms, lead managers, financials, subscription figures and listing performance. Results retain references to the workbook, sheet and row they came from.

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
    print(row["company"], row["issue_size"], row["closing_gain"])
```

Run the saved file from the repository root.

```bash
python query.py
```

For the original snapshot, this prints `Matching IPOs 10`, followed by the matching records. These counts check the imported snapshot and query behavior. Source values still need review for research use.

For custom joins and filters, see the SQL example in the [update and fetch guide](docs/UPDATE_AND_FETCH.md). See the [data dictionary](docs/DATA_DICTIONARY.md) for tables, units and research limits.

## Try the workflow with sample data

The included generator creates synthetic spreadsheets for two fictional IPOs. Anyone with the code can run this demo.

```bash
python examples/make_demo.py
python -m ipo_db build --manifest data/demo/manifest.json --db data/demo.sqlite3
python -m examples.query
```

The generator creates the `data` folder if needed. The query should print `Demo Solar Ltd 600.0 20.0`, followed by three source locations. The two numbers are the issue size in ₹ crore and the listing-day closing gain in percent.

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
| No results for `Demo Capital` in the research database | Use the demo database for fictional names, and names from the vendor dataset for research queries.                |
