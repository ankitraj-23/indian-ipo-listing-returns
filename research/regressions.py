"""Paired opening and intraday regressions for Mainboard IPOs. Writes aggregate results only."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from . import issue_size, ols
from .dataset import load_snapshot
from .descriptive import prepare, samples

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "reports/tables"
CATEGORY = ["Q", "N", "R"]
COHORTS = ("broad", "joint", "primary", "no_2011", "modern_joint", "primary_ex")


def inputs(db):
    rows, audit = load_snapshot(db)
    frame = prepare(rows).set_index("issue_id")
    ols.aligned(frame.index)
    groups = samples(frame)
    # Refuse a snapshot that the published sample tables do not describe.
    prior = TABLES / "descriptive"
    if json.loads((prior / "run.json").read_text())["revision"] != audit["revision"]:
        raise ValueError("Snapshot revision differs from the published descriptive tables")
    expected = pd.read_csv(prior / "samples.csv").set_index("sample")
    for key in COHORTS:
        g = groups[key]
        if (len(g) != expected.loc[key, "n"] or g.month.nunique() != expected.loc[key, "months"]
                or not g.category.eq("Mainboard").all()):
            raise ValueError(f"Unexpected sample: {key}")
    return groups, audit["revision"]


def design(d, industry=False, margin=False):
    if d.pricing_method.isna().any() or d.listing_year.isna().any():
        raise ValueError("Missing offer classification or year")
    x = pd.DataFrame(dict(const=1., log_size=d.ln_issue_size, ofs=d.ofs_share))
    if d.pricing_method.nunique() > 1:
        if set(d.pricing_method) != {"Fixed Price", "Bookbuilding"}:
            raise ValueError("Review pricing labels")
        x["fixed"] = d.pricing_method.eq("Fixed Price").astype(float)
    x = x.join(pd.get_dummies(d.listing_year, prefix="year", drop_first=True, dtype=float))
    if industry:
        if d.industry.isna().any():
            raise ValueError("Missing industry")
        labels = d.industry.where(d.groupby("industry").industry.transform("size") >= 10, "Other")
        x = x.join(pd.get_dummies(labels, prefix="industry", dtype=float).drop(columns="industry_Other"))
    f = pd.DataFrame({"log_assets": d.ln_assets,
                      "margin" if margin else "pat_assets": d.pat_revenue if margin else d.pat_assets})
    demand = d[["log1p_total", "log1p_qib", "log1p_nii", "log1p_retail"]].copy()
    demand.columns = ["T", *CATEGORY]
    return x, f, demand


def outcomes(d, scale):
    if scale == "loss":
        return pd.DataFrame({"loss": (d.listing_close < d.listing_open).astype(float)})
    y = d[[scale+"_"+k for k in ("io", "oc", "ic")]].copy()
    y.columns = ["io", "oc", "ic"]
    return y.assign(gap=y.io-y.oc)


def run_model(tables, sample, name, d, x, scale="log", contrasts=None, details=False):
    if {"T", *CATEGORY}.issubset(x):
        raise ValueError("Redundant category and aggregate demand")
    model = ols.fit(x, outcomes(d, scale), d.month, pd.Series(1., index=d.index))
    n, k = x.shape
    info = dict(sample=sample, model=name, scale=scale, n=n, months=d.month.nunique())
    checks = ols.identities(model, scale == "log") if scale != "loss" else {}
    vifs, indices = ols.geometry(x)
    tables["designs"].append(dict(**info, columns=k, rank=np.linalg.matrix_rank(x.to_numpy(float)),
        df_resid=n-k, max_h=model.leverage.max(), max_vif=max(vifs.values()),
        condition_max=indices.max(), **checks))
    if details:
        for col, vif in vifs.items():
            tables["geometry"].append(dict(**info, statistic="vif", term=col, value=vif))
        for j, ci in enumerate(indices, 1):
            tables["geometry"].append(dict(**info, statistic="condition_index", term=f"axis_{j}", value=ci))
    if "T" in x:
        changes, cooks = model.influence("T")
    for j, leg in enumerate(model.y):
        entry = dict(**info, leg=leg)
        if "T" in x:
            tables["influence"].append(dict(**entry, max_cook=cooks[:, j].max(),
                cooks_over_4_n=(cooks[:, j] > 4/n).sum(), max_abs_shift=np.abs(changes[:, j]).max(),
                min_deleted=model.beta[leg]["T"]+changes[:, j].min(),
                max_deleted=model.beta[leg]["T"]+changes[:, j].max()))
        for method, cov in model.cov.items():
            label = dict(**entry, method=method)
            rank = np.linalg.matrix_rank(cov[j])
            tables["fit"].append(dict(**label, r2=model.r2[j], adj=model.adjusted[j],
                                      covariance_rank=rank, columns=k, singular=rank < k))
            for term in x:
                if not details and term != "T" and term not in CATEGORY:
                    continue
                tables["coefficients"].append(dict(**label, term=term,
                    **model.contrast(leg, {term: 1}, method)))
            for term, weights in (contrasts or {}).items():
                tables["contrasts"].append(dict(**label, term=term, **model.contrast(leg, weights, method)))
    return model


def nested(tables, sample, models, pairs):
    for base, expanded in pairs:
        for row in models[expanded].compare(models[base]):
            tables["nested"].append(dict(sample=sample, base=base, expanded=expanded,
                                         n=len(models[base].x), **row))


def families(tables, fits):
    for label, shift, block in (("original", "broad", "joint"), ("analogue", "primary", "primary")):
        for method in ("HC3", "CR1"):
            tests = []
            for sample, model, leg, terms in (
                (shift, "XD", "io", dict.fromkeys(CATEGORY, 1)),
                (shift, "XD", "gap", dict.fromkeys(CATEGORY, 1)),
                (block, "BD", "io", CATEGORY), (block, "BD", "oc", CATEGORY)):
                fit = fits[sample][model]
                tests.append(dict(family=label, sample=sample, n=len(fit.x), model=model,
                                  test="common" if model == "XD" else "block", leg=leg, method=method,
                                  **fit.contrast(leg, terms, method)))
            if label == "original":
                for row, adjusted in zip(tests, ols.holm([r["p"] for r in tests])):
                    row["holm"] = adjusted
            tables["family"].extend(tests)


def iqr_effects(tables, d, scale, model):
    q1, q3 = d.total.quantile([.25, .75])
    change = np.log1p(q3) - np.log1p(q1)
    for leg in model.y:
        for method in model.cov:
            c = model.contrast(leg, {"T": change}, method)
            row = dict(scale=scale, leg=leg, method=method, p25=q1, p75=q3, delta_t=change, **c)
            if scale == "log":
                for k in ("estimate", "low", "high"):
                    row["gross_pct_"+k] = 100*np.expm1(c[k])
            tables["iqr"].append(row)


def sensitivities(tables, groups):
    p = groups["primary"]
    cases = {k: groups[k] for k in ("no_2011", "modern_joint", "primary_ex", "no_2026",
                                     "no_finance_core", "no_finance")}
    cases.update(no_extreme_pat=p[~p.extreme_pat_assets], no_net_worth_flag=p[~(p.net_worth > p.assets)],
                 no_stale=p[~p.stale], margin=p, industry=p)
    for year in sorted(p.listing_year.unique()):
        cases[f"omit_{year}"] = p[p.listing_year != year]
    for key, d in cases.items():
        x, f, demand = design(d, industry=key == "industry", margin=key == "margin")
        run_model(tables, key, "BT", d, pd.concat([x, f, demand[["T"]]], axis=1))


def size_models(tables, d):
    x, f, demand = design(d)
    a = pd.concat([x, f, demand[["T"]]], axis=1)
    a["small"] = issue_size.small(d.issue_size).astype(float)
    a["T_small"] = a["T"] * a.small
    contrasts = dict(large={"T": 1}, small={"T": 1, "T_small": 1}, difference={"T_small": 1})
    for name in ("split", "continuous"):
        if name == "continuous":
            a = a.assign(T_log_size=a["T"] * np.log(d.issue_size / 250))
        for scale in ("log", "loss"):
            run_model(tables, "no_2011", name, d, a, scale, contrasts=contrasts, details=True)


def analyse(groups, draws):
    tables = defaultdict(list)
    fits = {}
    for key in ("broad", "joint", "primary"):
        d = groups[key]
        x, f, demand = design(d)
        b = x.join(f)
        specs = dict(X=x)
        pairs = []
        if key != "joint":
            specs.update(XT=x.join(demand["T"]), XD=x.join(demand[CATEGORY]))
            pairs.extend([("X", "XT"), ("X", "XD")])
        if key != "broad":
            specs.update(B=b, BD=b.join(demand[CATEGORY]), BT=b.join(demand["T"]))
            pairs.extend([("X", "B"), ("B", "BD"), ("B", "BT")])
        if key == "primary":
            pairs.append(("XT", "BT"))
        fits[key] = {name: run_model(tables, key, name, d, spec, details=True)
                     for name, spec in specs.items()}
        nested(tables, key, fits[key], pairs)
        if key == "primary":
            iqr_effects(tables, d, "log", fits[key]["BT"])
            simple = run_model(tables, key, "BT", d, specs["BT"], "pp")
            iqr_effects(tables, d, "pp", simple)
    families(tables, fits)
    sensitivities(tables, groups)
    size_models(tables, groups["no_2011"])
    tables["size_counts"], tables["size_ranks"] = issue_size.resample(groups["no_2011"], draws)
    return {k: pd.DataFrame(v) for k, v in tables.items()}


def build(db, out, smoke=False):
    out = Path(out)
    if out.exists():
        raise FileExistsError("Choose a fresh output directory")
    groups, revision = inputs(db)
    draws = 50 if smoke else issue_size.DRAWS
    tables = analyse(groups, draws)
    meta = dict(revision=revision, cohorts={k: len(groups[k]) for k in COHORTS},
                draws=draws, smoke=smoke, seed=issue_size.SEED, months=groups["no_2011"].month.nunique(),
                scheme="PCG64 multinomial, sorted months, shared by all legs, groups and windows",
                ranks="midranks recomputed per draw, simple percent returns rounded to 12 decimals",
                interval="percentile 2.5 and 97.5, small minus large")
    out.mkdir(parents=True)
    for name, table in tables.items():
        table.to_csv(out / f"{name}.csv", index=False, float_format="%.12g", lineterminator="\n")
    (out / "run.json").write_text(json.dumps(meta, indent=2, sort_keys=True)+"\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True, help="Local snapshot, opened read-only")
    parser.add_argument("--out", type=Path, required=True, help="New directory for aggregate tables")
    parser.add_argument("--smoke", action="store_true", help="50 draws, for a quick check of the code path")
    build(**vars(parser.parse_args()))
