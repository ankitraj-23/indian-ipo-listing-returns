"""Estimation and resampling checks on constructed arrays. Only the snapshot test reads private data."""

import unittest
from importlib.util import find_spec

if any(find_spec(k) is None for k in ("numpy", "pandas", "scipy", "matplotlib")):
    raise unittest.SkipTest("Install requirements-research.txt to run the research checks")

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from research import issue_size, ols
from research.regressions import ROOT, TABLES, design, inputs, outcomes


class Estimation(unittest.TestCase):
    def setUp(self):
        self.x = pd.DataFrame({"const": 1., "T": [2., 0, 1, 5, 2, 7, 9, 4, 4, 5],
                               "z": [0., 1, 1, 1, 1, 0, 0, 1, 0, 1]})
        a, b = np.random.default_rng(4).normal(size=(2, len(self.x)))
        self.y = pd.DataFrame(dict(io=a, oc=b, ic=a+b, gap=a-b))
        self.m = pd.Series(list("aaabbcdddd"))
        self.w = pd.Series(1., index=self.x.index)

    def test_covariance_against_direct_sandwich(self):
        model = ols.fit(self.x, self.y, self.m, self.w)
        x = self.x.to_numpy()
        n, k = x.shape
        g = self.m.nunique()
        bread = np.linalg.inv(x.T @ x)
        for i, col in enumerate(self.y):
            y = self.y[col].to_numpy()
            e = y - x @ (bread @ x.T @ y)
            h = np.diag(x @ bread @ x.T)
            hc = bread @ x.T @ np.diag((e / (1-h))**2) @ x @ bread
            same_month = np.equal.outer(self.m.to_numpy(), self.m.to_numpy())
            cluster = bread @ x.T @ (same_month * np.outer(e, e)) @ x @ bread
            np.testing.assert_allclose(hc, model.cov["HC3"][i], atol=1e-12)
            np.testing.assert_allclose(cluster*(g/(g-1))*((n-1)/(n-k)),
                                       model.cov["CR1"][i], atol=1e-12)

    def test_identities_contrasts_and_deletion(self):
        fit = ols.fit(self.x, self.y, self.m, self.w)
        self.assertLess(max(ols.identities(fit, True).values()), 1e-12)
        changes, _ = fit.influence("T")
        for j in range(len(self.x)):
            beta = np.linalg.lstsq(self.x.drop(j), self.y.drop(j), rcond=None)[0]
            np.testing.assert_allclose(changes[j], beta[1]-fit.beta.loc["T"], atol=1e-12)
        fit.beta.loc["T", "gap"] += .1
        with self.assertRaisesRegex(ValueError, "identity"):
            ols.identities(fit, True)

    def test_alignment(self):
        with self.assertRaisesRegex(ValueError, "Misaligned"):
            ols.fit(self.x, self.y.iloc[::-1], self.m, self.w)
        for ids in ([1, 1], [2, 1]):
            with self.assertRaisesRegex(ValueError, "unique ordered"):
                ols.aligned(pd.Index(ids))
        with self.assertRaisesRegex(ValueError, "unit weights"):
            ols.fit(self.x, self.y, self.m, self.w*2)
        full = ols.fit(self.x, self.y, self.m, self.w)
        reduced = ols.fit(self.x.drop(columns="T"), self.y+1, self.m, self.w)
        with self.assertRaisesRegex(ValueError, "Unmatched"):
            list(full.compare(reduced))

    def test_holm(self):
        np.testing.assert_allclose(ols.holm([.04, .01, .03, .9]), [.09, .04, .09, .9])
        np.testing.assert_allclose(ols.holm([.4, .4, .4]), [1, 1, 1])
        with self.assertRaises(ValueError):
            ols.holm([np.nan, .1])

    def test_singular_and_unit_leverage(self):
        for col in (1., 0., 2*self.x.z):
            with self.assertRaisesRegex(ValueError, "Rank deficient"):
                ols.fit(self.x.assign(extra=col), self.y, self.m, self.w)
        with self.assertRaisesRegex(ValueError, "Unit leverage"):
            ols.fit(self.x.assign(singleton=self.x.index == 0), self.y, self.m, self.w)
        fit = ols.fit(self.x, self.y, self.m.isin(["a", "b"]), self.w)
        self.assertEqual(fit.contrast("io", ["T", "z"], "CR1")["status"], "singular restriction")


class SizeCheck(unittest.TestCase):
    def test_endpoint_and_tolerance(self):
        np.testing.assert_array_equal(issue_size.small(np.array([249., 250., 250.1])), [True, True, False])
        r = issue_size.concentration([5.01, -4.99, 5.0101, 20.01, -20.02])
        self.assertEqual((r["plus_5"], r["minus_5"], r["beyond_5"]), (1, 1, 3))
        self.assertEqual((r["plus_20"], r["beyond_20"], r["losses"]), (1, 1, 2))

    def test_month_bootstrap_against_literal_repetition(self):
        rng = np.random.default_rng(531)
        d = pd.DataFrame(dict(month=np.repeat(np.arange(8), 5),
                              issue_size=np.tile([170, 250, 310, 290, 470], 8),
                              total=rng.integers(1, 8, 40), pp_io=rng.normal(size=40),
                              pp_oc=rng.integers(-5, 6, 40)))
        draws = 30
        _, estimates = issue_size.resample(d, draws)
        weights = np.random.default_rng(issue_size.SEED).multinomial(8, np.ones(8)/8, size=draws)
        gaps = []
        for w in weights:
            expanded = d.iloc[np.repeat(np.arange(len(d)), w[d.month])]
            values = []
            for mask in (expanded.issue_size <= 250, expanded.issue_size > 250):
                a = expanded[mask]
                values.append(spearmanr(a.total, a.pp_oc).statistic)
            gaps.append(values[0]-values[1])
        r = next(r for r in estimates if (r["window"], r["leg"], r["group"]) == ("all", "oc", "difference"))
        np.testing.assert_allclose([r["low"], r["high"]], np.quantile(gaps, [.025, .975]), atol=1e-12)


class Snapshot(unittest.TestCase):
    def test_inputs_and_primary_estimates(self):
        db = ROOT / "data/ipo.sqlite3"
        if not db.exists():
            self.skipTest("Local vendor snapshot unavailable")
        g, _ = inputs(db)
        self.assertEqual([len(g[k]) for k in ["broad", "joint", "primary", "no_2011",
                                             "modern_joint", "primary_ex"]], [813, 636, 634, 597, 460, 563])
        d = g["primary"]
        x, f, demand = design(d)
        full = x.join(f).join(demand["T"])
        self.assertEqual(full.shape, (634, 21))
        y = outcomes(d, "log")
        direct = np.linalg.lstsq(full, y, rcond=None)[0][-1]
        tables = TABLES / "regressions"
        coef = pd.read_csv(tables / "coefficients.csv")
        selected = coef.query("sample=='primary' and model=='BT' and scale=='log' and term=='T' and method=='HC3'")
        np.testing.assert_allclose(selected.set_index("leg").loc[y.columns, "estimate"], direct, atol=1e-11)
        ranks = pd.read_csv(tables / "size_ranks.csv")
        self.assertTrue(ranks.valid.eq(5000).all())
        self.assertTrue((ranks.low <= ranks.high).all())
        self.assertTrue(pd.read_csv(tables / "family.csv").status.eq("ok").all())
