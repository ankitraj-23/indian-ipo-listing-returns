"""Synthetic-data checks for listing-day volume, lock-in imports and comparisons.

Run from the repo root: python -m unittest discover -s tests
Everything is built in a temporary folder; data/ is never touched.
"""

import hashlib
import json
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from examples.make_demo import write_demo, write_lockin_demo
from ipo_db import (
    LOCKIN_TABLES, build_database, fetch_ipos, fetch_lockin, get_ipo, import_lockin_inputs,
    read_audit, upgrade_database,
)


def counts(db):
    with closing(sqlite3.connect(db)) as conn:
        return {t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in LOCKIN_TABLES}


def by_case(results):
    return {(r["company"], r["event"], r["exchange"]): r for r in results}


class LockinDemo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.vendor_manifest = write_demo(cls.tmp / "demo")
        cls.lockin_manifest = write_lockin_demo(cls.tmp / "demo")
        cls.vendor_only = cls.tmp / "vendor-only.sqlite3"
        build_database(cls.vendor_manifest, cls.vendor_only)
        cls.base = cls.tmp / "base.sqlite3"
        shutil.copy(cls.vendor_only, cls.base)
        import_lockin_inputs(cls.lockin_manifest, cls.base)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def copy(self, source=None):
        path = Path(tempfile.mkdtemp(dir=self.tmp)) / "db.sqlite3"
        shutil.copy(source or self.base, path)
        return path

    def extra_manifest(self, files):
        """Write CSV files plus a manifest in a new folder. files: {(id, kind): csv text}."""
        folder = Path(tempfile.mkdtemp(dir=self.tmp))
        entries = []
        for (entry_id, kind), text in files.items():
            (folder / f"{entry_id}.csv").write_text(text, encoding="utf-8")
            entries.append({"id": entry_id, "kind": kind, "path": f"{entry_id}.csv"})
        (folder / "manifest.json").write_text(json.dumps(entries), encoding="utf-8")
        return folder / "manifest.json"

    def test_listing_day_volume_is_exposed_and_nullable(self):
        rows = {r["company"]: r for r in fetch_ipos(self.base, include_incomplete=True)}
        self.assertEqual(rows["Demo Solar Ltd"]["listing_day_volume"], 1250000)
        self.assertEqual(rows["Demo Tools Ltd"]["listing_day_volume"], 96000)
        detail = get_ipo(self.base, rows["Demo Solar Ltd"]["id"])
        self.assertEqual(detail["performance"]["volume"], 1250000)
        path = self.copy()
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute("UPDATE performance SET volume = NULL")
        self.assertIsNone(fetch_ipos(path)[0]["listing_day_volume"])

    def test_comparison_cases(self):
        results = by_case(fetch_lockin(self.base))
        self.assertEqual(len(results), 6)
        normal = results[("Demo Solar Ltd", "anchor_30d", "NSE")]
        self.assertEqual(normal["status"], "ok")
        self.assertEqual((normal["pre_session_date"], normal["post_session_date"]),
                         ("2025-02-11", "2025-02-12"))
        self.assertEqual((normal["pre_close"], normal["post_close"]), (130.0, 124.8))
        self.assertEqual((normal["pre_volume"], normal["post_volume"]), (400000, 1000000))
        self.assertAlmostEqual(normal["close_return_pct"], -4.0)
        self.assertAlmostEqual(normal["volume_change_pct"], 150.0)
        self.assertEqual(normal["listing_day_volume"], 1250000)
        self.assertEqual(normal["price_basis"], "unadjusted")
        self.assertTrue(normal["pre_input"].startswith("demo-daily-prices row "))

        bse = results[("Demo Solar Ltd", "anchor_30d", "BSE")]
        self.assertEqual(bse["status"], "ok")
        self.assertAlmostEqual(bse["close_return_pct"], 100 * (124.7 / 130.1 - 1))

        weekend = results[("Demo Solar Ltd", "anchor_90d", "NSE")]
        self.assertEqual(weekend["expiry_date"], "2025-04-13")  # Sunday; Monday is a demo holiday
        self.assertEqual((weekend["pre_session_date"], weekend["post_session_date"]),
                         ("2025-04-11", "2025-04-15"))
        self.assertAlmostEqual(weekend["close_return_pct"], -5.0)
        self.assertAlmostEqual(weekend["volume_change_pct"], 50.0)

        uncovered = results[("Demo Solar Ltd", "anchor_90d", "BSE")]
        self.assertEqual(uncovered["status"], "calendar_coverage_missing")
        self.assertIsNone(uncovered["pre_session_date"])
        self.assertIsNone(uncovered["post_session_date"])
        self.assertIsNone(uncovered["close_return_pct"])

        missing = results[("Demo Tools Ltd", "anchor_30d", "NSE")]
        self.assertEqual(missing["status"], "missing_observation")
        self.assertEqual((missing["pre_session_date"], missing["post_session_date"]),
                         ("2025-05-09", "2025-05-12"))
        self.assertIsNone(missing["pre_close"])
        self.assertEqual(missing["post_close"], 45.0)  # kept, but no return is computed
        self.assertIsNone(missing["close_return_pct"])

        na = results[("Demo Tools Ltd", "anchor_90d", None)]
        self.assertEqual(na["status"], "not_applicable")
        self.assertIsNone(na["expiry_date"])

    def test_filters_and_confirmed_only(self):
        self.assertEqual(len(fetch_lockin(self.base, confirmed_only=True)), 5)
        solar = fetch_lockin(self.base, company="solar", event="anchor_90d")
        self.assertEqual({r["exchange"] for r in solar}, {"NSE", "BSE"})
        unknown = fetch_lockin(self.vendor_only)
        self.assertEqual({r["status"] for r in unknown}, {"expiry_unknown"})
        self.assertEqual(len(unknown), 4)
        self.assertEqual(fetch_lockin(self.vendor_only, confirmed_only=True), [])

    def test_no_price_data_and_zero_baseline_volume(self):
        path = self.copy()
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute("UPDATE daily_prices SET volume = 0 WHERE trade_date = '2025-02-11'")
        normal = by_case(fetch_lockin(path))[("Demo Solar Ltd", "anchor_30d", "NSE")]
        self.assertEqual(normal["status"], "ok")
        self.assertIsNotNone(normal["close_return_pct"])
        self.assertIsNone(normal["volume_change_pct"])
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute("DELETE FROM daily_prices")
        statuses = {r["status"] for r in fetch_lockin(path, confirmed_only=True)}
        self.assertEqual(statuses, {"no_price_data"})

    def test_retry_is_a_no_op(self):
        path = self.copy()
        before = counts(path)
        report = import_lockin_inputs(self.lockin_manifest, path)
        self.assertEqual({i["status"] for i in report["inputs"]}, {"unchanged"})
        self.assertEqual(counts(path), before)
        self.assertEqual(fetch_lockin(path), fetch_lockin(self.base))

    def test_rejected_input_leaves_no_partial_update(self):
        path = self.copy()
        before = counts(path)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest = self.extra_manifest({
            ("good-sessions", "exchange_sessions"): "exchange,session_date,source\nNSE,2025-07-01,x\n",
            ("bad-prices", "daily_prices"):
                "isin,exchange,trade_date,price_basis,close,volume,source\n"
                "DEMO00000001,NSE,2025-07-01,unadjusted,10,100,x\n"
                "DEMO00000001,NSE,2025-02-30,unadjusted,10,100,x\n"
                "DEMO00000001,NSE,2025-07-02,unadjusted,-1,100,x\n"
                "DEMO00000001,NSE,2025-07-03,unadjusted,10,1.5,x\n"
                "NOPE,NSE,2025-07-04,unadjusted,10,100,x\n"
                "DEMO00000001,NSE,2024-12-31,unadjusted,10,100,x\n",
        })
        with self.assertRaises(ValueError) as caught:
            import_lockin_inputs(manifest, path)
        message = str(caught.exception)
        for fragment in ("row 3", "row 4", "row 5", "row 6", "row 7", "before the listing date"):
            self.assertIn(fragment, message)
        self.assertEqual(counts(path), before)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)

    def test_duplicate_keys_are_rejected(self):
        path = self.copy()
        within = self.extra_manifest({("dup", "exchange_sessions"):
                                      "exchange,session_date,source\nNSE,2025-07-01,x\nnse,2025-07-01,y\n"})
        with self.assertRaisesRegex(ValueError, "same file"):
            import_lockin_inputs(within, path)
        across = self.extra_manifest({("overlap", "exchange_sessions"):
                                      "exchange,session_date,source\nNSE,2025-02-12,x\n"})
        with self.assertRaisesRegex(ValueError, "demo-exchange-sessions"):
            import_lockin_inputs(across, path)
        event = self.extra_manifest({("again", "lockin_events"):
                                     "isin,event,status,expiry_date,source\n"
                                     "DEMO00000001,anchor_30d,confirmed,2025-02-13,x\n"})
        with self.assertRaisesRegex(ValueError, "duplicate key"):
            import_lockin_inputs(event, path)
        self.assertEqual(counts(path), counts(self.base))

    def test_identifier_validation(self):
        path = self.copy(self.vendor_only)
        tools_id = next(r["id"] for r in fetch_ipos(path) if r["company"] == "Demo Tools Ltd")
        cases = {
            "point to different issues": f"{tools_id},DEMO00000001,anchor_30d,confirmed,2025-02-12,x",
            "not in this database": "missing-id,,anchor_30d,confirmed,2025-02-12,x",
            "omit the row when unknown": f"{tools_id},,anchor_30d,unknown,,x",
            "not after the listing date": f"{tools_id},,anchor_30d,confirmed,2025-04-11,x",
            "leave expiry_date blank": f"{tools_id},,anchor_90d,not_applicable,2025-07-01,x",
            "must be one of": f"{tools_id},,anchor_60d,confirmed,2025-06-01,x",
        }
        for expected, line in cases.items():
            manifest = self.extra_manifest({("events", "lockin_events"):
                                            "issue_id,isin,event,status,expiry_date,source\n" + line + "\n"})
            with self.subTest(expected), self.assertRaisesRegex(ValueError, expected):
                import_lockin_inputs(manifest, path)
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute("UPDATE issues SET isin = 'DEMO00000001'")  # make the ISIN ambiguous
        manifest = self.extra_manifest({("events", "lockin_events"):
                                        "isin,event,status,expiry_date,source\n"
                                        "DEMO00000001,anchor_30d,confirmed,2025-06-01,x\n"})
        with self.assertRaisesRegex(ValueError, "match 2 issues; add issue_id"):
            import_lockin_inputs(manifest, path)
        self.assertEqual(counts(path)["lockin_events"], 0)

    def test_changed_file_needs_replace(self):
        path = self.copy()
        folder = Path(tempfile.mkdtemp(dir=self.tmp))
        shutil.copytree(self.lockin_manifest.parent, folder, dirs_exist_ok=True)
        events = folder / "lockin_events.csv"
        events.write_text(events.read_text().replace("2025-02-12", "2025-02-13"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "--replace"):
            import_lockin_inputs(folder / "manifest.json", path)
        report = import_lockin_inputs(folder / "manifest.json", path, replace=True)
        statuses = {i["id"]: i["status"] for i in report["inputs"]}
        self.assertEqual(statuses["demo-lockin-events"], "replaced")
        self.assertEqual(statuses["demo-daily-prices"], "unchanged")
        normal = by_case(fetch_lockin(path))[("Demo Solar Ltd", "anchor_30d", "NSE")]
        self.assertEqual((normal["pre_session_date"], normal["post_session_date"]),
                         ("2025-02-12", "2025-02-13"))
        self.assertEqual(counts(path), counts(self.base))

    def test_vendor_refresh_keeps_lockin_inputs(self):
        path = self.copy()
        updated = write_demo(self.tmp / "demo-updated", updated=True)
        build_database(updated, path, replace=True)
        self.assertEqual(counts(path), counts(self.base))
        solar = next(r for r in fetch_ipos(path) if r["company"] == "Demo Solar Ltd")
        self.assertEqual(solar["issue_price"], 105)
        self.assertEqual(len(fetch_lockin(path)), 6)

    def test_upgrade_copy_from_schema_v1(self):
        v1 = self.copy(self.vendor_only)
        with closing(sqlite3.connect(v1)) as conn, conn:
            for table in LOCKIN_TABLES:
                conn.execute(f"DROP TABLE {table}")
            conn.execute("PRAGMA user_version = 1")
        digest = hashlib.sha256(v1.read_bytes()).hexdigest()
        self.assertEqual({r["listing_day_volume"] for r in fetch_ipos(v1)}, {1250000, 96000})
        self.assertIsNotNone(get_ipo(v1, fetch_ipos(v1)[0]["id"]))
        self.assertNotIn("lockin_inputs", read_audit(v1))
        with self.assertRaisesRegex(ValueError, "upgrade"):
            fetch_lockin(v1)
        with self.assertRaisesRegex(ValueError, "upgrade"):
            import_lockin_inputs(self.lockin_manifest, v1)
        with self.assertRaisesRegex(ValueError, "upgrade"):
            build_database(self.vendor_manifest, v1, replace=True)
        out = v1.with_name("v2.sqlite3")
        result = upgrade_database(v1, out)
        self.assertEqual((result["from_version"], result["to_version"]), (1, 2))
        self.assertEqual(hashlib.sha256(v1.read_bytes()).hexdigest(), digest)
        self.assertEqual(fetch_ipos(out), fetch_ipos(v1))
        import_lockin_inputs(self.lockin_manifest, out)
        self.assertEqual(fetch_lockin(out), fetch_lockin(self.base))
        with self.assertRaisesRegex(ValueError, "exists"):
            upgrade_database(v1, out)
        with self.assertRaisesRegex(ValueError, "already uses schema version 2"):
            upgrade_database(out, out.with_name("v3.sqlite3"))


if __name__ == "__main__":
    unittest.main()
