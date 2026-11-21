"""Build and query a local IPO research database."""

import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = 2
# Version 1 snapshots stay readable by fetch, detail and stats. Lock-in commands need version 2.
READABLE_VERSIONS = {1, 2}
VENDOR_TABLES = (
    "source_files", "companies", "issues", "source_rows", "organisations",
    "issue_organisations", "financials", "subscriptions", "performance",
    "quality_items", "manual_mappings", "dataset_state",
)
LOCKIN_TABLES = (
    "input_files", "lockin_events", "daily_prices", "exchange_sessions", "session_coverage",
)

SELECT_IPOS = """
SELECT i.*, c.name AS company, f.period_end, f.revenue, f.pat, f.roe,
       f.roce, f.debt_equity, s.total AS subscription, s.qib, s.nii, s.retail,
       p.listing_open, p.listing_close, p.opening_gain, p.closing_gain,
       p.market_gain, p.market_as_of,
       -- Vendor "Listing Day Volume" in shares. The vendor does not state which exchange it covers.
       p.volume AS listing_day_volume,
       (SELECT group_concat(name, ' | ') FROM (
           SELECT o.name FROM issue_organisations l
           JOIN organisations o ON o.id = l.organisation_id
           WHERE l.issue_id = i.id AND l.role = 'lead_manager'
           ORDER BY o.name
       )) AS lead_managers
FROM issues i
JOIN companies c ON c.id = i.company_id
LEFT JOIN financials f ON f.id = i.id
LEFT JOIN subscriptions s ON s.id = i.id
LEFT JOIN performance p ON p.id = i.id
"""


def build_database(manifest, db_path, *, replace=False):
    """Build a snapshot from the complete manifest. Refresh only with replace=True."""
    from .importer import build_dataset

    path = Path(db_path)
    if path.exists() and not replace:
        raise ValueError(f"{path} exists. Choose a new path or use --replace.")
    dataset, audit = build_dataset(manifest)
    if not dataset["issues"]:
        raise ValueError("The manifest produced no IPO issues. Include issue-level exports.")
    dataset["dataset_state"] = [
        {"id": "revision", "value": audit["revision"]},
        {"id": "audit", "value": json.dumps(audit)},
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN IMMEDIATE")
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        existing = conn.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
        if existing:
            if version != SCHEMA_VERSION:
                raise ValueError(
                    f"{path} uses schema version {version}. Build to a fresh path, or create an "
                    "upgraded copy with python -m ipo_db upgrade and refresh that copy."
                )
            if not replace:
                raise ValueError("Use a fresh path or refresh a compatible IPO database explicitly.")
            # Keep reviewed mappings. Orphans make the complete refresh roll back.
            conn.execute("PRAGMA defer_foreign_keys = ON")
            for table in reversed(dataset):
                conn.execute(f"DELETE FROM {table}")
        else:
            run_sql_script(conn, (ROOT / "database/schema.sql").read_text(encoding="utf-8"))
            apply_migrations(conn, 1)
        for table, rows in dataset.items():
            if not rows:
                continue
            columns = ", ".join(f'"{column}"' for column in rows[0])
            values = ", ".join(f":{column}" for column in rows[0])
            conn.executemany(f"INSERT INTO {table} ({columns}) VALUES ({values})", rows)
        if conn.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Refresh would leave an invalid link. Check source rows and mappings.")
    return audit


def run_sql_script(conn, script):
    """Execute a schema script one statement at a time inside the caller's transaction."""
    statement = ""
    for line in script.splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            conn.execute(statement)
            statement = ""


def apply_migrations(conn, from_version):
    """Apply database/migrations/NNN_*.sql scripts newer than from_version, in order."""
    for script in sorted((ROOT / "database/migrations").glob("[0-9][0-9][0-9]_*.sql")):
        if int(script.name[:3]) > from_version:
            run_sql_script(conn, script.read_text(encoding="utf-8"))
    if conn.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
        raise ValueError(f"Migrations did not reach schema version {SCHEMA_VERSION}.")


def connect_readonly(db_path):
    """Open a read-only sqlite3 connection. The caller closes it."""
    path = Path(db_path)
    if not path.is_file():
        raise ValueError(f"{path} does not exist. Check the --db path.")
    uri = path.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    if schema_version(conn) not in READABLE_VERSIONS:
        conn.close()
        raise ValueError("This is not a compatible IPO database. Build it with python -m ipo_db.")
    conn.row_factory = sqlite3.Row
    return conn


def schema_version(conn):
    return conn.execute("PRAGMA user_version").fetchone()[0]


def upgrade_database(db_path, out_path):
    """Copy an older IPO database to out_path and upgrade the copy. The source is opened read-only."""
    source, out = Path(db_path), Path(out_path)
    if out.exists():
        raise ValueError(f"{out} exists. Choose a new output path; the source is never modified.")
    partial = out.with_name(out.name + "-partial")
    with closing(connect_readonly(source)) as src:
        version = schema_version(src)
        if version == SCHEMA_VERSION:
            raise ValueError(f"{source} already uses schema version {SCHEMA_VERSION}.")
        counts = {t: src.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in VENDOR_TABLES}
        revision = src.execute("SELECT value FROM dataset_state WHERE id = 'revision'").fetchone()
        out.parent.mkdir(parents=True, exist_ok=True)
        partial.unlink(missing_ok=True)
        with closing(sqlite3.connect(partial)) as dst:
            src.backup(dst)
    try:
        with closing(sqlite3.connect(partial)) as conn, conn:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("BEGIN IMMEDIATE")
            apply_migrations(conn, version)
            copied = {t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in VENDOR_TABLES}
            if copied != counts:
                raise ValueError("The upgraded copy does not match the source row counts.")
            if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("The upgraded copy failed SQLite's integrity check.")
            if conn.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("The upgraded copy has invalid links.")
        os.replace(partial, out)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    return {
        "source": str(source), "output": str(out), "from_version": version,
        "to_version": SCHEMA_VERSION, "revision": revision[0] if revision else None,
        "counts": counts,
    }


def ipo_filters(
    *, company=None, lead_manager=None, category=None,
    year=None, date_basis="opening", min_issue_size=None,
    min_closing_gain=None, include_incomplete=False,
):
    """Return the WHERE clause and values shared by fetch_ipos and fetch_lockin."""
    if date_basis not in {"opening", "listing"}:
        raise ValueError("date_basis must be opening or listing")
    if year is not None and (type(year) is not int or not 1 <= year <= 9998):
        raise ValueError("year must be a calendar year between 1 and 9998")

    clauses = []
    values = []
    if not include_incomplete:
        clauses.append("i.status = 'core'")
    if company and company.strip():
        clauses.append("instr(lower(c.name), lower(?)) > 0")
        values.append(company.strip())
    if lead_manager and lead_manager.strip():
        clauses.append("""
            EXISTS (SELECT 1 FROM issue_organisations l
                    JOIN organisations o ON o.id = l.organisation_id
                    WHERE l.issue_id = i.id AND l.role = 'lead_manager'
                      AND instr(lower(o.name), lower(?)) > 0)
        """)
        values.append(lead_manager.strip())
    if year is not None:
        date_column = "i.listing_date" if date_basis == "listing" else "i.opening_date"
        clauses.append(f"{date_column} >= ? AND {date_column} < ?")
        values.extend([f"{year:04}-01-01", f"{year + 1:04}-01-01"])
    for clause, value in [
        ("i.category = ? COLLATE NOCASE", category),
        ("i.issue_size >= ?", min_issue_size),
        ("p.closing_gain >= ?", min_closing_gain),
    ]:
        if value is not None:
            clauses.append(clause)
            values.append(value)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    return where, values


IPO_ORDER = " ORDER BY i.opening_date DESC, c.name, i.id"


def fetch_ipos(db_path, **filters):
    """Return one dictionary per IPO. Company and lead manager use substring matching.

    Filters: company, lead_manager, category, year, date_basis ("opening" or "listing"),
    min_issue_size, min_closing_gain and include_incomplete. Each result includes
    listing_day_volume, the vendor-reported listing-day volume in shares (None when missing;
    the exchange it covers is not attributed by the source).
    """
    where, values = ipo_filters(**filters)
    with closing(connect_readonly(db_path)) as conn:
        return [dict(row) for row in conn.execute(SELECT_IPOS + where + IPO_ORDER, values)]


def get_ipo(db_path, issue_id):
    """Return one IPO, its related records and its linked source rows."""
    with closing(connect_readonly(db_path)) as conn:
        conn.execute("BEGIN")
        issue = conn.execute(SELECT_IPOS + " WHERE i.id = ?", (issue_id,)).fetchone()
        if issue is None:
            return None
        result = {"issue": dict(issue)}
        for table in ("financials", "subscriptions", "performance"):
            row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (issue_id,)).fetchone()
            result[table] = dict(row) if row is not None else None
        result["sources"] = [dict(row) for row in conn.execute("""
            SELECT r.*, f.name AS workbook, f.sha256
            FROM source_rows r JOIN source_files f ON f.id = r.source_id
            WHERE r.issue_id = ?
            ORDER BY f.name, r.sheet, r.row_number
        """, (issue_id,))]
        return result


def read_audit(db_path):
    with closing(connect_readonly(db_path)) as conn:
        row = conn.execute("SELECT value FROM dataset_state WHERE id = 'audit'").fetchone()
        audit = json.loads(row["value"])
        if schema_version(conn) >= 2:
            audit["schema_version"] = schema_version(conn)
            audit["lockin_inputs"] = {
                t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in LOCKIN_TABLES
            }
        return audit


# Imported last: the lock-in module uses the helpers defined above.
from .lockin import fetch_lockin, import_lockin_inputs  # noqa: E402
