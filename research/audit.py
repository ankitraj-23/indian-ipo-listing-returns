"""Check a local IPO snapshot and optionally replay its vendor manifest in memory."""

import argparse
import json
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from ipo_db import VENDOR_TABLES, connect_readonly, schema_version
from ipo_db.importer import STRUCTURED, build_dataset, key, norm, uid


def verify_snapshot(db):
    """Fail closed on broken provenance, ambiguous events or multiplying joins."""
    if [r[0] for r in db.execute("PRAGMA integrity_check")] != ["ok"]:
        raise ValueError("SQLite integrity failure")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Foreign key failure")
    state = dict(db.execute("SELECT id, value FROM dataset_state"))
    audit = json.loads(state["audit"])
    counts = {t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in VENDOR_TABLES}
    if state["revision"] != audit["revision"] or any(counts[t] != n for t, n in audit["counts"].items()):
        raise ValueError("Inconsistent import audit")
    events = {}
    names = set()
    for r in db.execute("SELECT i.*, c.name FROM issues i JOIN companies c ON i.company_id=c.id"):
        identity = key({"ISIN": r["isin"], "Company": r["name"],
                        "Opening Date": r["opening_date"], "Issue Type": r["issue_type"]})
        name_key = (norm(r["name"]), *identity[1:])
        if r["id"] != uid("issue", *identity) or name_key in names or r["company_id"] != uid("company", name_key[0]):
            raise ValueError(f"Ambiguous or inconsistent issue {r['id']}")
        if r["isin"] in ("DEMO00000001", "DEMO00000002"):
            raise ValueError("Demo inputs cannot be used for research")
        names.add(name_key)
        events[r["id"]] = r

    kinds = {"financials": "Issue_Details", "subscriptions": "Issue_Subscription",
             "performance": "Listing_Post_Listing_Performance"}
    sources = {}
    previews = Counter()
    duplicates = Counter()
    payloads = defaultdict(dict)
    for r in db.execute("""
        SELECT r.*, f.kind FROM source_rows r JOIN source_files f ON r.source_id=f.id
        WHERE r.sheet='Preview' ORDER BY r.id
    """):
        previews[r["source_id"]] += 1
        kind, issue = r["kind"], r["issue_id"]
        if kind not in STRUCTURED:
            continue
        d = json.loads(r["payload"])
        if (issue not in events or uid("issue", *key(d)) != issue
                or norm(d["Company"]) != norm(events[issue]["name"])
                or r["id"] != uid(r["source_id"], r["sheet"], r["row_number"])):
            raise ValueError(f"Inconsistent source identity {r['id']}")
        if kind in payloads[issue]:
            if payloads[issue][kind] != d:
                raise ValueError(f"Conflicting {kind} rows for {issue}")
            duplicates[kind] += 1
        payloads[issue][kind] = d
        sources[r["id"]] = (issue, kind)

    for source, n in db.execute("SELECT id, rows FROM source_files"):
        if previews[source] != n:
            raise ValueError(f"Preview count mismatch for {source}")
    for issue, r in events.items():
        if r["status"] not in ("core", "incomplete") or (r["status"] == "core") != ("Issue_Details" in payloads[issue]):
            raise ValueError(f"Invalid issue status {issue}")
        link = sources.get(r["source_row_id"])
        if not link or link[0] != issue or (r["status"] == "core" and link[1] != "Issue_Details"):
            raise ValueError(f"Invalid issue source {issue}")
    for table, kind in kinds.items():
        linked = set()
        for pk, issue, source in db.execute(f"SELECT id, issue_id, source_row_id FROM {table}"):
            if pk != issue or sources.get(source) != (issue, kind):
                raise ValueError(f"Invalid {table} key or source {pk}")
            linked.add(issue)
        if linked != {i for i, reports in payloads.items() if kind in reports}:
            raise ValueError(f"Missing {table} records")
    return {"schema": schema_version(db), "revision": state["revision"], "counts": counts,
            "identical_overlaps": dict(duplicates), "cross_report_differences": compare_reports(payloads),
            "unit_checks": unit_checks(payloads)}


def unit_checks(payloads):
    """Cross-check vendor units without replacing structured observations."""
    checks = Counter()
    for reports in payloads.values():
        if "Issue_Details" not in reports:
            continue
        s = reports.get("Issue_Subscription", {})
        for label in ("QIB", "NII", "Retail", "QIB (Ex Anchor)", "Anchor"):
            if s.get(f"{label} (X)") == 0:
                supported = (s.get(f"{label} - Applications") == 0
                             and s.get(f"{label} - Amount Of Shares Applied (Rs.Cr.)") == 0)
                checks[label + (" zero supported" if supported else " zero unverified")] += 1
        p = reports.get("Listing_Post_Listing_Performance", {})
        for leg in ("Open", "Close"):
            base = reports["Issue_Details"].get("Issue Price (Rs.)")
            price = p.get(f"{leg} Price On Listing (Rs.)")
            gain = p.get(f"Gain/Loss % - Issue Price V/S {leg} Price On Listing")
            if all(type(x) in (float, int) for x in (base, price, gain)) and base > 0:
                checks[leg + " comparisons"] += 1
                if abs(100 * (price / base - 1) - gain) > .005000001:
                    checks[leg + " outside rounding"] += 1
    return dict(checks)


def compare_reports(payloads):
    """Count issues with conflicting or differently populated common fields."""
    differences = Counter()
    for reports in payloads.values():
        values = defaultdict(set)
        for d in reports.values():
            for k, v in d.items():
                values["Retail (X)" if k == "RII (X)" else k].add(v)
        differences.update(k for k, vs in values.items() if len(vs) > 1)
    return dict(differences)


def replay(path):
    if path.suffix.lower() != ".zip":
        return build_dataset(path)
    # Only copy the flat workbook bundle to a private temporary directory.
    with ZipFile(path) as archive, TemporaryDirectory() as tmp:
        manifests = [n for n in archive.namelist() if n.endswith("/data/sources/manifest.json")]
        if len(manifests) != 1:
            raise ValueError("Expected one workbench data/sources/manifest.json")
        manifest = Path(tmp) / "manifest.json"
        manifest.write_bytes(archive.read(manifests[0]))
        for entry in json.loads(manifest.read_text(encoding="utf-8")):
            name = entry["path"]
            if Path(name).name != name or not name.endswith(".xlsx"):
                raise ValueError("Expected a flat workbench workbook bundle")
            (manifest.parent / name).write_bytes(archive.read(manifests[0].removesuffix("manifest.json") + name))
        return build_dataset(manifest)


def verify_workbooks(db, path):
    dataset, audit = replay(path)
    mismatches = {}
    for table, rows in dataset.items():
        expected = {r["id"]: r for r in rows}
        actual = {r["id"]: dict(r) for r in db.execute(f"SELECT * FROM {table}")}
        changed = sum(expected.get(k) != actual.get(k) for k in expected.keys() | actual.keys())
        if changed:
            mismatches[table] = changed
    stored = json.loads(db.execute("SELECT value FROM dataset_state WHERE id='audit'").fetchone()[0])
    if mismatches or stored != audit:
        raise ValueError(f"Workbook replay differs in rows {mismatches}, audit changed={stored != audit}")
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--workbooks", type=Path, help="Local manifest.json or original workbench ZIP")
    args = parser.parse_args()
    with closing(connect_readonly(args.db)) as db:
        db.execute("BEGIN")
        result = verify_snapshot(db)
        if args.workbooks:
            result["matched_replay"] = verify_workbooks(db, args.workbooks)
        print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
