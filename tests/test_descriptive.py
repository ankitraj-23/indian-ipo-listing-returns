"""Descriptive statistics on constructed data, plus a read-only check of the private snapshot."""

import hashlib
import json
import unittest
from contextlib import closing
from importlib.util import find_spec
from pathlib import Path

if any(find_spec(name) is None for name in ("numpy", "pandas", "matplotlib")):
    raise unittest.SkipTest("Install requirements-research.txt to run the research checks")

import numpy as np
import pandas as pd

from ipo_db import connect_readonly
from research import demand as dm
from research.dataset import load_snapshot
from research.descriptive import describe, identity, prepare, samples

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "reports/tables/descriptive"


class DescriptiveRules(unittest.TestCase):
    def test_ties_keep_midpoint_and_never_split(self):
        x = pd.Series([1, 2, 2, 2, 4, 5, 6, 7, 8, 9])
        self.assertEqual(dm.quintiles(x).tolist(), [1, 2, 2, 2, 3, 3, 4, 4, 5, 5])
        self.assertEqual(dm.quintiles(pd.Series([1, 1, 3, 4, 5])).tolist(), [1, 1, 3, 4, 5])
        r = pd.DataFrame(dict(x=[1, 2, 3], y=[90., 90.00000000000001, 95.]))
        self.assertAlmostEqual(dm.rank_matrix(r).loc["x", "y"], np.sqrt(.75))

    def test_year_weights_exclude_sparse_and_constant(self):
        groups = []
        for year, n, sign in [(2010, 10, 1), (2011, 20, -1), (2012, 9, 1), (2013, 18, 0)]:
            groups.append(pd.DataFrame(dict(listing_year=year, x=np.arange(n), y=sign*np.arange(n))))
        d = pd.concat(groups, ignore_index=True)
        eligible, corr = dm.within_year(d, ["x", "y"])
        self.assertEqual(len(eligible), 30)
        self.assertAlmostEqual(corr.loc["x", "y"], -1/3)

    def test_moments_and_missing(self):
        stats = describe(pd.Series([-2., 0, 2, 4, np.nan]))
        self.assertEqual((stats["n"], stats["missing"]), (4, 1))
        self.assertAlmostEqual(stats["sd"], np.sqrt(20/3))
        self.assertAlmostEqual(stats["iqr"], 3)
        self.assertAlmostEqual(stats["p05"], -1.7)
        self.assertAlmostEqual(stats["negative"] + stats["positive"] + stats["zero"], 1)
        self.assertAlmostEqual(stats["excess_kurtosis"], -1.2)

    def test_both_identities_are_checked(self):
        d = pd.DataFrame(dict(simple_io=[.5], simple_oc=[-.2], simple_ic=[.2]))
        for k in dm.LEGS:
            d["log_"+k] = np.log1p(d["simple_"+k])
        self.assertEqual(identity(d)["n"], 1)
        for k in ("simple_ic", "log_ic"):
            with self.assertRaises(ValueError):
                identity(d.assign(**{k: .3}))

    def test_replicated_median(self):
        x = np.array([4., 0., -1., 1.])
        w = np.array([[1, 0, 0, 1], [1, 2, 0, 0], [3, 1, 1, 3], [0, 0, 0, 0]])
        result = dm.weighted_medians(x, w)
        np.testing.assert_allclose(result[:-1], [np.median(np.repeat(x, z)) for z in w[:-1]])
        self.assertTrue(np.isnan(result[-1]))

    def test_cluster_draws_reproduce_literal_month_sampling(self):
        # Both groups occur each month. Unequal cluster sizes must be retained.
        data = pd.DataFrame(dict(month=["a", "a", "b", "b", "b", "c", "c"],
                                 group=[1, 5, 1, 5, 5, 1, 5], pp_io=[0, 8, 2, 9, 12, 4, 6]))
        data["pp_oc"] = data.pp_io / 2
        data["pp_ic"] = data.pp_io + data.pp_oc
        rows = list(dm.bootstrap(data, True, 7, reps=100))
        self.assertEqual(rows, list(dm.bootstrap(data, True, 7, reps=100)))
        draws = np.random.default_rng(7).multinomial(3, np.full(3, 1/3), size=100)
        literal = []
        for w in draws:
            expanded = data.loc[data.index.repeat(w[pd.factorize(data.month)[0]])]
            med = expanded.groupby("group").pp_io.median()
            literal.append(med.loc[5] - med.loc[1])
        for leg, scale in [("io", 1.), ("io_minus_oc", .5)]:
            row = next(r for r in rows if r["group"] == "Q5-Q1" and r["leg"] == leg)
            self.assertEqual(row["units"], 3)
            np.testing.assert_allclose([row["lower"], row["upper"]],
                                       np.quantile(literal, [.025, .975]) * scale)

    def test_suppression_and_pairing(self):
        d = pd.DataFrame(dict(issue_id=list("abcdef"), qib=[9, 8, 7, 5, 3, 1],
                              retail=[1, 2, 3, 4, 5, 6], total=[10, 10.2, 30, 10.1, 30, 50],
                              listing_year=[2019, 2020, 2020, 2020, 2019, 2020],
                              demand_gap=0, log1p_nii=0, log1p_qib=0, log1p_retail=0))
        pooled, yearly = dm.overlap(d)
        self.assertEqual((pooled["pairs"], yearly["pairs"]), (2, 1))
        self.assertTrue(all("io_median" not in row for row in dm.profile_tables(d)))

    def test_associations_reject_mismatched_samples(self):
        d = pd.DataFrame({k: range(12) for k in dm.BASE + dm.SIMPLE + dm.LOG})
        d.loc[3, "pp_oc"] = np.nan
        with self.assertRaisesRegex(ValueError, "paired"):
            list(dm.associations(d, dm.BASE))


class SnapshotChecks(unittest.TestCase):
    def test_cohorts_against_sql(self):
        db = ROOT / "data/ipo.sqlite3"
        if not db.is_file():
            self.skipTest("Private snapshot unavailable")
        before = hashlib.sha256(db.read_bytes()).digest()
        with closing(connect_readonly(db)) as c:
            revision = c.execute("SELECT value FROM dataset_state WHERE id='revision'").fetchone()[0]
            if revision != json.loads((TABLES / "run.json").read_text())["revision"]:
                self.skipTest("Different vendor revision")
            sql = """
              SELECT i.id, i.category, strftime('%Y',i.listing_date), qib_ex_anchor>=0,
                     revenue>0 AND assets>0 AND pat IS NOT NULL AND period_end<opening_date
              FROM issues i JOIN subscriptions s ON s.issue_id=i.id
              JOIN performance p ON p.issue_id=i.id JOIN financials f ON f.issue_id=i.id
              WHERE i.status='core' AND issue_type='IPO' AND issue_price>0 AND listing_low>0
              AND listing_open BETWEEN listing_low AND listing_high
              AND listing_close BETWEEN listing_low AND listing_high
              AND opening_date<=closing_date AND closing_date<listing_date
              AND qib>=0 AND nii>=0 AND retail>=0
            """
            expected = {k: set() for k in ("broad", "joint", "modern", "sme", "ex_anchor",
                                           "primary", "primary_ex", "modern_joint")}
            for key, category, year, ex, joint in c.execute(sql):
                if category == "SME":
                    expected["sme"].add(key)
                    continue
                flags = dict(broad=True, joint=joint, modern=year >= "2020", ex_anchor=ex,
                             primary=joint and year >= "2011", primary_ex=joint and ex and year >= "2011",
                             modern_joint=joint and year >= "2020")
                for k, flag in flags.items():
                    if flag:
                        expected[k].add(key)
        rows, _ = load_snapshot(db)
        groups = samples(prepare(rows))
        counts = pd.read_csv(TABLES / "samples.csv").set_index("sample").n
        for k, ids in expected.items():
            self.assertEqual(set(groups[k].issue_id), ids)
            self.assertEqual(len(ids), counts[k])
        primary = groups["primary"]
        self.assertTrue(primary.loc[primary.financial_core, "financial"].all())
        self.assertEqual(primary.extreme_intraday.sum(), 12)
        self.assertTrue(primary.loc[primary.extreme_intraday, "listing_year"].eq(2011).all())
        self.assertEqual(before, hashlib.sha256(db.read_bytes()).digest())

    def test_public_aggregates(self):
        for path in TABLES.glob("*.csv"):
            data = pd.read_csv(path)
            self.assertFalse({"issue_id", "company", "isin", "source_row_id", "listing_date"} & set(data))
        intervals = pd.read_csv(TABLES / "bootstrap.csv")
        self.assertGreaterEqual(intervals.valid.min(), 5000)
        self.assertEqual(set(intervals.resampling), {"ipo", "month"})
        quint = pd.read_csv(TABLES / "quintiles.csv")
        samples_table = pd.read_csv(TABLES / "samples.csv").set_index("sample")
        pooled = quint[quint.rule == "pooled"].groupby("sample").n.sum()
        self.assertTrue(pooled.eq(samples_table.n).all())
