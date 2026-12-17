"""Sample rules on temporary fixtures, plus an optional read-only check of the private snapshot."""

import csv
import json
import math
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import openpyxl

from examples.make_demo import write_demo
from ipo_db import build_database, connect_readonly
from research.audit import verify_snapshot, verify_workbooks
from research.dataset import COHORTS, COVERAGE, attrition, build, derive, joint_counts, offering


def observation(**updates):
    r = dict.fromkeys(COVERAGE)
    r.update(issue_id="test", status="core", category="Mainboard", issue_type="IPO",
             opening_date="2019-12-23", closing_date="2019-12-26", listing_date="2020-01-01",
             issue_price=100, listing_open=120, listing_close=90, listing_high=120, listing_low=90,
             qib=0, nii=2, retail=3, assets=50, pat=-5, revenue=100, period_end="2019-09-30",
             issue_size=100, sale_type="Fresh capital only", fresh_issue=100,
             payload=json.dumps({"Offer For Sale (Rs.Cr.)": "", "P/BV": -2}))
    r.update(updates)
    return derive(r)


class Rules(unittest.TestCase):
    def test_returns_and_units(self):
        r = observation()
        self.assertAlmostEqual(r["simple_io"], .2)
        self.assertAlmostEqual(r["simple_oc"], -.25)
        self.assertAlmostEqual(r["simple_ic"], -.1)
        self.assertAlmostEqual(r["log_io"], math.log(1.2))
        self.assertAlmostEqual(r["log_oc"], math.log(.75))
        self.assertAlmostEqual(r["log_io"] + r["log_oc"], r["log_ic"])
        self.assertAlmostEqual(r["demand_gap"], -math.log(4))
        self.assertEqual(r["pb"], -2)
        self.assertEqual(r["pat_assets"], -.1)
        self.assertEqual(r["pat_revenue"], -.05)
        self.assertTrue(r["joint"] and r["modern"])
        self.assertFalse(r["ex_anchor"] or r["sme"])

    def test_zeros_missing_and_invalid(self):
        self.assertEqual(observation()["log1p_qib"], 0)
        for v in (None, -1):
            r = observation(qib=v)
            self.assertFalse(r["broad"])
            self.assertIsNone(r["log1p_qib"])
            self.assertIsNone(r["demand_gap"])
        with self.assertRaisesRegex(ValueError, "Invalid nii"):
            observation(nii=math.inf)
        for v in (None, 0, -2):
            r = observation(listing_open=v)
            self.assertFalse(r["prices_ok"])
            self.assertIsNone(r["log_io"])
            self.assertIsNone(r["simple_oc"])
            self.assertIsNotNone(r["log_ic"])
            self.assertIsNone(observation(assets=v)["pat_assets"])

    def test_gates_and_dates(self):
        for kwargs in (dict(listing_low=91), dict(listing_high=119), dict(listing_high=None),
                       dict(listing_low=0), dict(listing_date="2020-02-31"), dict(opening_date=None),
                       dict(closing_date="2019-12-20"), dict(listing_date="2019-12-26"),
                       dict(status="incomplete"), dict(issue_type="FPO")):
            with self.subTest(kwargs=kwargs):
                self.assertFalse(any(observation(**kwargs)[k] for k in COHORTS))
        for kwargs in (dict(revenue=0), dict(assets=-1), dict(pat=None), dict(period_end=None),
                       dict(period_end="2019-12-23"), dict(period_end="2020-01-01")):
            r = observation(**kwargs)
            self.assertTrue(r["broad"])
            self.assertFalse(r["joint"])
        self.assertFalse(observation(listing_date="2019-12-31")["modern"])
        self.assertTrue(observation(qib_ex_anchor=0)["ex_anchor"])

    def test_structural_blanks_require_evidence(self):
        r = observation()
        self.assertIsNone(r["ofs"])
        self.assertEqual(r["ofs_share"], 0)
        self.assertIsNone(offering(r, {}))
        self.assertIsNone(offering(r, {"Offer For Sale (Rs.Cr.)": "bad"}))
        self.assertIsNone(observation(issue_size=101)["ofs_share"])
        self.assertIsNone(observation(ofs=1)["ofs_share"])
        self.assertIsNone(observation(sale_type="Fresh capital cum OFS")["ofs_share"])
        self.assertIsNone(observation(sale_type=None)["ofs_share"])
        mixed = observation(sale_type="Fresh capital cum OFS", fresh_issue=60.01, ofs=40)
        self.assertEqual(mixed["ofs_share"], .4)
        pure = observation(sale_type="OFS only", fresh_issue=None, ofs=100,
                           payload='{"Fresh Issue (Rs.Cr.)":""}')
        self.assertEqual(pure["ofs_share"], 1)

    def test_attrition_and_intersections(self):
        sample = [observation(), observation(qib=None, listing_low=98),
                  observation(category="SME"), observation(qib_ex_anchor=2, pat=None)]
        totals = {step["cohort"]: step["remaining"] for step in attrition(sample)}
        self.assertEqual(totals, dict(broad=2, joint=1, ex_anchor=1, modern=2, sme=1))
        self.assertEqual(next(joint_counts(sample))["joint_ex"], 0)
        self.assertTrue(sample[2]["sme"])
        self.assertFalse(sample[2]["broad"])


class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.manifest = write_demo(self.root)
        self.path = self.root / "fixture.sqlite3"

    def make_fixture(self):
        # Adapt the demo in the test directory to exercise valid research joins.
        for path in self.root.glob("*.xlsx"):
            book = openpyxl.load_workbook(path)
            sheet = book.active
            for i in (2, 3):
                sheet.cell(i, 2).value = f"TEST{i}"
            extra = {"Issue_Details": {"Closing Date": ["2025-01-09", "2025-04-07"],
                                       "P/E (X) Pre-IPO": [12, None]},
                     "Listing_Post_Listing_Performance": {"Low Price On Listing (Rs.)": [100, 35],
                                                           "High Price On Listing (Rs.)": [130, 45]},
                     "Issue_Subscription": {"QIB (X)": [0, None], "NII (X)": [2, 3]}}
            for header, values in extra[path.stem].items():
                col = sheet.max_column + 1
                for i, value in enumerate([header, *values], 1):
                    sheet.cell(i, col).value = value
            book.save(path)
            book.close()
        build_database(self.manifest, self.path)

    def test_replay_determinism_and_read_only(self):
        self.make_fixture()
        before = self.path.read_bytes()
        with closing(connect_readonly(self.path)) as db:
            verify_workbooks(db, self.manifest)
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("DELETE FROM issues")
        a, b = self.root / "a", self.root / "b"
        self.assertEqual(build(self.path, a), build(self.path, b))
        for p in a.iterdir():
            self.assertEqual(p.read_bytes(), (b / p.name).read_bytes())
        with (a / "issues.csv").open() as f:
            rows = {r["category"]: r for r in csv.DictReader(f)}
        self.assertEqual(rows["Mainboard"]["pe_pre"], "12")
        self.assertEqual(rows["Mainboard"]["broad"], "True")
        self.assertEqual(rows["SME"]["sme"], "False")
        with self.assertRaises(FileExistsError):
            build(self.path, a)
        self.assertEqual(self.path.read_bytes(), before)

    def test_damaged_link_and_changed_data(self):
        self.make_fixture()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE performance SET listing_close=42")
            db.execute("UPDATE issues SET source_row_id='broken'")
        with closing(connect_readonly(self.path)) as db:
            with self.assertRaisesRegex(ValueError, "Invalid issue source"):
                verify_snapshot(db)
            with self.assertRaisesRegex(ValueError, "performance"):
                verify_workbooks(db, self.manifest)

    def test_demo_refused(self):
        build_database(self.manifest, self.path)
        with self.assertRaisesRegex(ValueError, "Demo"):
            build(self.path, self.root / "out")
        self.assertFalse((self.root / "out").exists())

    def test_audit_uses_importer_isin_normalisation(self):
        for path in self.root.glob("*.xlsx"):
            book = openpyxl.load_workbook(path)
            book.active.cell(2, 2).value = "  TEST2  "
            book.active.cell(3, 2).value = "-"
            book.save(path)
            book.close()
        build_database(self.manifest, self.path)
        with closing(connect_readonly(self.path)) as db:
            self.assertEqual(verify_snapshot(db)["counts"]["issues"], 2)


class Snapshot(unittest.TestCase):
    def test_against_independent_sql_and_published_tables(self):
        """Runs only with the private snapshot at the published vendor revision."""
        root = Path(__file__).resolve().parents[1]
        snapshot = root / "data/ipo.sqlite3"
        published = root / "reports/tables/sample"
        if not snapshot.is_file():
            self.skipTest("Private IPO database unavailable")
        expected = json.loads((published / "audit.json").read_text(encoding="utf-8"))
        with closing(connect_readonly(snapshot)) as db:
            revision = db.execute("SELECT value FROM dataset_state WHERE id='revision'").fetchone()[0]
            if revision != expected["revision"]:
                self.skipTest("Different vendor revision")
            ids = {k: set() for k in COHORTS}
            for issue, segment, joint, ex, modern in db.execute("""
                SELECT i.id, category,
                       assets>0 AND revenue>0 AND pat IS NOT NULL AND date(period_end)<date(opening_date),
                       qib_ex_anchor>=0, date(listing_date)>='2020-01-01'
                FROM issues i JOIN performance p ON i.id=p.id JOIN subscriptions s ON i.id=s.id
                LEFT JOIN financials f ON f.id=i.id
                WHERE status='core' AND issue_type='IPO' AND issue_price>0
                  AND listing_low>0 AND listing_open BETWEEN listing_low AND listing_high
                  AND listing_close BETWEEN listing_low AND listing_high
                  AND min(qib, nii, retail)>=0
                  AND date(opening_date)<=date(closing_date) AND date(closing_date)<date(listing_date)
            """):
                if segment == "SME":
                    ids["sme"].add(issue)
                else:
                    ids["broad"].add(issue)
                    if joint:
                        ids["joint"].add(issue)
                    if ex:
                        ids["ex_anchor"].add(issue)
                    if modern:
                        ids["modern"].add(issue)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "export"
            audit = build(snapshot, out)
            self.assertEqual(audit["cohorts"], expected["cohorts"])
            self.assertEqual(audit["identity_tests"], expected["identity_tests"])
            with (out / "issues.csv").open(encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            for k in COHORTS:
                self.assertEqual(ids[k], {r["issue_id"] for r in rows if r[k] == "True"})
            for name in ("missing.csv", "attrition.csv", "joint.csv"):
                self.assertEqual((out / name).read_bytes(), (published / name).read_bytes())
