"""Compare fresh tables with the published ones and recompute the main estimate from source prices."""

import argparse
import csv
import json
import math
from contextlib import closing
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t

from ipo_db import connect_readonly
from .regressions import TABLES

# Columns that identify one row of each published table, grouped by output directory.
KEYS = {
    "sample": {
        "attrition": "cohort step", "distribution": "segment variable",
        "joint": "segment listing_year", "missing": "segment listing_year",
    },
    "descriptive": {
        "accounting_flags": "check", "annual": "sample year", "annual_bounds": "sample year group",
        "bootstrap": "sample rule resampling group leg",
        "collinearity": "sample block institutional include_total variable",
        "corporate": "sample variable", "correlations": "sample block method demand other",
        "coverage": "segment year", "deciles": "sample decile", "disagreement": "sample band measure",
        "identities": "sample", "overlap": "sample same_year", "profiles": "sample band profile",
        "quintiles": "sample rule group", "returns": "sample variable", "samples": "sample",
    },
    "regressions": {
        "coefficients": "sample model scale leg method term",
        "contrasts": "sample model scale leg method term", "designs": "sample model scale",
        "family": "family model test leg method", "fit": "sample model scale leg method",
        "geometry": "sample model scale statistic term", "influence": "sample model scale leg",
        "iqr": "scale leg method", "nested": "sample base expanded leg method",
        "size_counts": "window group", "size_ranks": "window group leg",
    },
    "robustness": {
        "coverage": "sample coverage", "designs": "sample coverage qib form",
        "slopes": "sample coverage qib form leg method term",
        "joint": "sample coverage qib form leg method", "support": "sample coverage qib term",
        "reversal": "sample band", "gaps": "sample statistic", "folds": "sample year",
        "errors": "sample period leg base model",
    },
}
METADATA = {"sample": "audit.json"}
PRIVATE = {"sample": {"issues.csv"}}  # issue-level export, never published


def keyed(path, keys):
    rows = {}
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames
        if not fields or len(fields) != len(set(fields)) or not set(keys) <= set(fields):
            raise ValueError(f"Invalid header in {path.name}")
        for row in reader:
            key = tuple(row[k] for k in keys)
            if not all(key) or key in rows or None in row or None in row.values():
                raise ValueError(f"Invalid key or width in {path.name}")
            rows[key] = row
    return set(fields), rows


def close(a, b, p=False):
    a, b = float(a), float(b)
    return (math.isfinite(a) and math.isfinite(b) and
            math.isclose(a, b, rel_tol=1e-9, abs_tol=0 if p else 1e-12))


def continuous(rows):
    """Columns holding a decimal or exponent in the reference. Counts and labels must match exactly."""
    found = set()
    for row in rows.values():
        for field, value in row.items():
            if field not in found and any(c in value for c in ".e"):
                try:
                    float(value)
                except ValueError:
                    continue
                found.add(field)
    return found


def compare_table(left, right, keys):
    fields, expected = keyed(left, keys)
    columns, actual = keyed(right, keys)
    if fields != columns or expected.keys() != actual.keys():
        raise ValueError(f"Keys or columns differ in {left.name}")
    numeric = continuous(expected)
    for key, row in expected.items():
        for field, a in row.items():
            b = actual[key][field]
            # An absolute tolerance would hide changes to very small p-values.
            ok = close(a, b, field in ("p", "holm")) if field in numeric and a and b else a == b
            if not ok:
                raise ValueError(f"Mismatch in {left.name} {key} {field}")


def compare(stage, left, right):
    """Match every published table and its run metadata against a fresh output directory."""
    meta = METADATA.get(stage, "run.json")
    files = {k+".csv" for k in KEYS[stage]} | {meta}
    for root in (left, right):
        if {f.name for f in root.iterdir()} - PRIVATE.get(stage, set()) != files:
            raise ValueError(f"Table inventory differs in {stage}")
    if json.loads((left/meta).read_text()) != json.loads((right/meta).read_text()):
        raise ValueError(f"Metadata differs in {stage}")
    for name, keys in KEYS[stage].items():
        compare_table(left/(name+".csv"), right/(name+".csv"), keys.split())
    return len(KEYS[stage])


# Deliberately independent of the dataset loader, design builder and OLS implementation.
SQL = """
SELECT i.issue_price ip, p.listing_open op, p.listing_close cl, i.issue_size amount,
       coalesce(i.ofs,0)*1.0/i.issue_size sale, f.assets, f.pat, s.total,
       substr(i.listing_date,1,4) yr, substr(i.listing_date,1,7) mo
FROM issues i JOIN financials f ON f.issue_id=i.id JOIN performance p ON p.issue_id=i.id
JOIN subscriptions s ON s.issue_id=i.id
WHERE i.status='core' AND i.issue_type='IPO' AND i.category='Mainboard'
 AND i.opening_date<=i.closing_date AND i.closing_date<i.listing_date AND i.listing_date>='2011-01-01'
 AND i.issue_price>0 AND p.listing_low>0 AND p.listing_open BETWEEN p.listing_low AND p.listing_high
 AND p.listing_close BETWEEN p.listing_low AND p.listing_high
 AND s.qib>=0 AND s.nii>=0 AND s.retail>=0 AND f.assets>0 AND f.revenue>0
 AND f.pat IS NOT NULL AND f.period_end<i.opening_date ORDER BY i.id
"""


def direct(d, period):
    # Remove group means before least squares. Group intercept leverage is 1/group size.
    a = pd.DataFrame(dict(size=np.log(d.amount), sale=d.sale, assets=np.log(d.assets),
                          ratio=d.pat/d.assets, T=np.log1p(d.total),
                          gap=2*np.log(d.op)-np.log(d.ip)-np.log(d.cl)))
    within = a-a.groupby(d[period]).transform("mean")
    x, y = within.iloc[:, :-1].to_numpy(), within.gap.to_numpy()
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    e = y-x@beta
    n, k, m = len(x), x.shape[1]+d[period].nunique(), d.mo.nunique()
    inverse = np.linalg.inv(x.T@x)
    h = ((x@inverse)*x).sum(axis=1) + 1/d.groupby(period).op.transform("size").to_numpy()
    score = (x@inverse[:, -1])*e
    cluster = pd.Series(score, index=d.index).groupby(d.mo).sum()
    for method, df, se in (
        ("HC3", n-k, np.linalg.norm(score/(1-h))),
        ("CR1", m-1, np.linalg.norm(cluster)*np.sqrt((n-1)*m/((n-k)*(m-1))))):
        width = t.ppf(.975, df)*se
        yield method, dict(estimate=beta[-1], se=se, low=beta[-1]-width, high=beta[-1]+width)


def validate(db, robustness, regressions=TABLES/"regressions"):
    """Rebuild both paired subscription slopes from SQL, then reconcile models shared by the two tables."""
    meta = json.loads((robustness/"run.json").read_text())
    with closing(connect_readonly(db)) as conn:
        conn.execute("BEGIN")
        revision = conn.execute("SELECT value FROM dataset_state WHERE id='revision'").fetchone()[0]
        if revision != meta["revision"] or revision != json.loads((regressions/"run.json").read_text())["revision"]:
            raise ValueError("Inconsistent revisions")
        d = pd.read_sql_query(SQL, conn)
    annual = pd.read_csv(regressions/"coefficients.csv", float_precision="round_trip")
    slopes = pd.read_csv(robustness/"slopes.csv", float_precision="round_trip")
    multi = d[d.groupby("mo").op.transform("size") > 1]
    for sample, period, rows, name in (
        (d, "yr", annual.query("sample=='primary' and scale=='log' and model=='BT'"), "Year indicators"),
        (multi, "mo", slopes.query("sample=='primary' and form=='month'"), "Month indicators")):
        for method, estimates in direct(sample, period):
            r = rows.query("term=='T' and leg=='gap' and method==@method")
            if len(r) != 1 or r.iloc[0].n != len(sample) or r.iloc[0].months != sample.mo.nunique():
                raise ValueError("Independent sample mismatch")
            if not all(close(v, r.iloc[0][k]) for k, v in estimates.items()):
                raise ValueError(f"Independent {name} {method} check failed")
            print(f"{name}, {method}, n={len(sample)}: paired slope", "{estimate:.10f} [{low:.10f}, {high:.10f}]".format(**estimates))
    # The total-demand models without mix terms appear in both tables and must agree on every outcome.
    for sample, previous, model in (("primary", "primary", "BT"), ("primary_no2011", "no_2011", "BT"),
                                    ("broad", "broad", "XT")):
        a = annual.query("sample==@previous and scale=='log' and model==@model and term=='T'")
        b = slopes.query("sample==@sample and coverage=='full' and form=='linear' and term=='T'")
        z = a.merge(b, on=["method", "leg", "n", "months", "df1", "df2", "status"], validate="1:1")
        if len(z) != 8:
            raise ValueError("Shared model rows differ")
        for col in ("estimate", "se", "low", "high", "wald_f", "p"):
            if not all(close(x, y, col=="p") for x, y in zip(z[col+"_x"], z[col+"_y"])):
                raise ValueError("Shared model estimates differ")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, type=Path, help="Local snapshot, opened read-only")
    parser.add_argument("--results", required=True, type=Path,
                        help="Directory with fresh sample, descriptive, regressions and robustness outputs")
    parser.add_argument("--reference", type=Path, default=TABLES)
    args = parser.parse_args()
    for stage in KEYS:
        print(stage, compare(stage, args.reference/stage, args.results/stage), "tables match")
    validate(args.db, args.results/"robustness", args.results/"regressions")
    print("Independent source checks agree")
