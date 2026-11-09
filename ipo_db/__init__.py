"""Build and query a local IPO research database."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = 1

SELECT_IPOS = """
SELECT i.*, c.name AS company, f.period_end, f.revenue, f.pat, f.roe,
       f.roce, f.debt_equity, s.total AS subscription, s.qib, s.nii, s.retail,
       p.listing_open, p.listing_close, p.opening_gain, p.closing_gain,
       p.market_gain, p.market_as_of,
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
            if version != SCHEMA_VERSION or not replace:
                raise ValueError("Use a fresh path or refresh a compatible IPO database explicitly.")
            # Keep reviewed mappings. Orphans make the complete refresh roll back.
            conn.execute("PRAGMA defer_foreign_keys = ON")
            for table in reversed(dataset):
                conn.execute(f"DELETE FROM {table}")
        else:
            schema = (ROOT / "database/schema.sql").read_text(encoding="utf-8")
            statement = ""
            for line in schema.splitlines(keepends=True):
                statement += line
                if sqlite3.complete_statement(statement):
                    conn.execute(statement)
                    statement = ""
        for table, rows in dataset.items():
            if not rows:
                continue
            columns = ", ".join(f'"{column}"' for column in rows[0])
            values = ", ".join(f":{column}" for column in rows[0])
            conn.executemany(f"INSERT INTO {table} ({columns}) VALUES ({values})", rows)
        if conn.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Refresh would leave an invalid link. Check source rows and mappings.")
    return audit


def connect_readonly(db_path):
    """Open a read-only sqlite3 connection. The caller closes it."""
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    if conn.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
        conn.close()
        raise ValueError("This is not a compatible IPO database. Build it with python -m ipo_db.")
    conn.row_factory = sqlite3.Row
    return conn


def fetch_ipos(
    db_path, *, company=None, lead_manager=None, category=None,
    year=None, date_basis="opening", min_issue_size=None,
    min_closing_gain=None, include_incomplete=False,
):
    """Return one dictionary per IPO. Company and lead manager use substring matching."""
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
    order = " ORDER BY i.opening_date DESC, c.name, i.id"
    with closing(connect_readonly(db_path)) as conn:
        return [dict(row) for row in conn.execute(SELECT_IPOS + where + order, values)]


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
        return json.loads(row["value"])
