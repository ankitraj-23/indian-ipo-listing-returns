"""Investor mix, retracement, annual validation and replication checks."""

import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

if any(find_spec(k) is None for k in ("numpy", "pandas", "scipy", "matplotlib")):
    raise unittest.SkipTest("Install requirements-research.txt to run the research checks")

import numpy as np
import pandas as pd

from research import demand, verify_results
from research.regressions import ROOT, TABLES
from research.retracement_and_validation import fold_errors, metrics, monthly_gaps, opening_band, retracements
from research.robustness import build, matched, mix, support


class Mix(unittest.TestCase):
    def test_both_substitutions_and_support(self):
        d = pd.DataFrame(dict(log1p_qib=[3., 5, 6], log1p_qib_ex_anchor=[1., 3, 4],
                              log1p_nii=[2., 4, 1], log1p_retail=[1., 1, 4],
                              total=[10., 11., 10.], listing_year=[2020, 2020, 2021]))
        a, b = mix(d, False), mix(d, True)
        np.testing.assert_allclose(a, [[2, 0], [4, 1], [2, -4]])
        np.testing.assert_allclose(b.G, a.G-2)
        np.testing.assert_allclose(b.H, a.H+1)
        s = list(support(d, a))
        self.assertEqual([r["pairs"] for r in s], [1, 1])
        self.assertEqual([r["median_distance"] for r in s], [2, 1])

    def test_exact_intersection(self):
        d = pd.DataFrame(dict(ex_anchor_ok=[True, False, True], total=[1., 2., 3.]))
        a = d.iloc[[0, 2]]
        self.assertTrue(matched(d, a).equals(a))
        for b in (a.iloc[::-1], d.iloc[:2], a.assign(total=4.)):
            with self.assertRaises(ValueError):
                matched(d, b)


class Reversal(unittest.TestCase):
    def test_decimal_edges_and_retracement_direction(self):
        self.assertEqual([opening_band(10.1, x) for x in
                          (10, 10.1, 10.1001, 11.11, 11.1101, 12.625, 12.6251)],
                         ["discount", "flat", "low", "low", "middle", "middle", "high"])
        d = pd.DataFrame(dict(issue_price=100, listing_open=[90, 90, 100, 110, 110, 125, 130],
                              listing_close=[95, 101, 95, 105, 100, 126, 90], month="a"))
        rows, _ = retracements(d.assign(pp_oc=100*(d.listing_close/d.listing_open-1),
                                        pp_ic=d.listing_close-100))
        for i in (0, 2):
            self.assertEqual((rows[i]["partial_rate"], rows[i]["full_rate"]), (.5, .5))
        self.assertIsNone(rows[1]["full_rate"])
        self.assertEqual(rows[1]["loss_rate"], 1)
        self.assertEqual(rows[-1]["full_rate"], 1)
        self.assertTrue(all(r["sparse"] for r in rows))

    def test_paired_months_against_expansion(self):
        d = pd.DataFrame(dict(month=list("aabbbccdd"), pp_oc=[-1, 2, -2, 6, 0, 12, 3, 8, -2]))
        band = pd.Series(["high", "low"]*4+["high"])
        result = list(monthly_gaps(d, band, 100))
        literal = []
        for row in np.random.default_rng(demand.SEED).multinomial(4, [.25]*4, size=100):
            ix = np.repeat(d.index, row[pd.factorize(d.month)[0]])
            g = d.assign(group=band).iloc[ix].groupby("group").pp_oc
            literal.append([g.median()["high"]-g.median()["low"],
                            g.apply(lambda y: (y < 0).mean())["high"]-g.apply(lambda y: (y < 0).mean())["low"]])
        for i, r in enumerate(result):
            self.assertEqual(r["valid"], 100)
            np.testing.assert_allclose([r["low"], r["high"]], np.quantile(np.array(literal)[:, i], [.025, .975]))
        d = pd.DataFrame(dict(month=["a", "b"], pp_oc=[1, -2]))
        r = next(monthly_gaps(d, pd.Series(["high", "low"]), 100))
        self.assertLess(r["valid"], 95)
        self.assertIsNone(r["low"])


class Time(unittest.TestCase):
    def test_separation_and_training_mean(self):
        rng = np.random.default_rng(3)
        d = pd.DataFrame(rng.normal(size=(22, 6)), columns="ln_issue_size ofs_share log1p_total log_io log_oc log_ic".split())
        d = d.assign(pricing_method="Bookbuilding", listing_year=[2018]*10+[2019]*10+[2020]*2)
        train, test = d.iloc[:20], d.iloc[20:]
        a, status = fold_errors(train, test, False)
        self.assertEqual(status, "ok")
        np.testing.assert_allclose(a["mean"][:, 0], test.log_io-train.log_io.mean())
        b, _ = fold_errors(train, test.assign(log_io=test.log_io+7), False)
        for k in a:
            np.testing.assert_allclose(b[k]-a[k], [[7., 0.], [7., 0.]])
        with self.assertRaises(ValueError):
            fold_errors(d, test, False)
        self.assertIsNone(fold_errors(train, test.assign(pricing_method="Fixed Price"), False)[0])
        self.assertIsNone(fold_errors(train.assign(ofs_share=1.), test, False)[0])

    def test_error_differences(self):
        x = np.array([[3., 0], [4., 1]])
        r = list(metrics(dict(mean=x*3, controls=x*2, plus_T=x)))[2]
        self.assertEqual(r["delta_mae"], -3.5)
        self.assertAlmostEqual(r["delta_rmse"], -np.sqrt(12.5))
        self.assertEqual(r["improvement"], .75)


class Replication(unittest.TestCase):
    def test_tolerances_keys_and_missingness(self):
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder)/"a", Path(folder)/"b"
            a.write_text("term,n,estimate,p,status\nT,10,1.0,1e-80,ok\nG,20,,,ok\n")
            good = "term,n,estimate,p,status\nG,20,,,ok\nT,10,1.0000000001,1e-80,ok\n"
            b.write_text(good)
            verify_results.compare_table(a, b, ["term"])
            for old, new in [("1e-80", "2e-80"), ("1e-80", "0"), ("10,", "11,"),
                             ("G,", "T,"), ("G,", "H,"), ("ok", "bad"), (",,,", ",0,,"),
                             ("1.0000000001", "1.00001")]:
                b.write_text(good.replace(old, new))
                with self.assertRaises(ValueError):
                    verify_results.compare_table(a, b, ["term"])

    def test_metadata_and_freshness(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(FileExistsError):
                build(None, folder)
            a, b = Path(folder)/"a", Path(folder)/"b"
            for i, root in enumerate((a, b)):
                root.mkdir()
                for name in verify_results.KEYS["robustness"]:
                    (root/(name+".csv")).touch()
                (root/"run.json").write_text(json.dumps({"seed": i}))
            with self.assertRaisesRegex(ValueError, "Metadata"):
                verify_results.compare("robustness", a, b)

    def test_published_tables_have_complete_unique_keys(self):
        for stage, tables in verify_results.KEYS.items():
            self.assertEqual(verify_results.compare(stage, TABLES/stage, TABLES/stage), len(tables))

    def test_source_reconciliation(self):
        db = ROOT/"data/ipo.sqlite3"
        if not db.exists():
            self.skipTest("Private snapshot unavailable")
        tables = TABLES/"robustness"
        verify_results.validate(db, tables)
        folds = pd.read_csv(tables/"folds.csv")
        self.assertTrue(folds.status.eq("ok").all())
        self.assertEqual(folds.loc[folds.year == 2020, "train"].tolist(), [174, 351])
        gaps = pd.read_csv(tables/"gaps.csv")
        self.assertTrue(gaps.valid.eq(5000).all())
