"""Within-month, investor-mix, retracement and annual-validation tables for Mainboard IPOs."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from . import demand, ols
from .regressions import ROOT, TABLES, design, inputs, outcomes
from .retracement_and_validation import expanding, monthly_gaps, retracements


def mix(d, ex):
    q = d.log1p_qib_ex_anchor if ex else d.log1p_qib
    r = d.log1p_retail
    return pd.DataFrame(dict(G=q-r, H=d.log1p_nii-(q+r)/2))


def support(d, gh):
    ols.aligned(d.index, gh)
    if not d.total.gt(0).all():
        raise ValueError("Ratio support requires positive totals")
    i, j = np.triu_indices(len(d), 1)
    y, t = d.listing_year.to_numpy(int), d.total.to_numpy()
    keep = (y[i] == y[j]) & (np.maximum(t[i], t[j]) <= 1.10*np.minimum(t[i], t[j])+1e-12)
    i, j = i[keep], j[keep]
    for term in gh:
        v = gh[term].to_numpy()
        yield dict(term=term, n=len(d), pairs=len(i), participants=len(np.union1d(i, j)),
                   years=len(np.unique(y[i])), median_distance=np.median(abs(v[i]-v[j])) if len(i) else None,
                   iqr=np.diff(np.quantile(v, [.25, .75]))[0])


def matched(full, selected):
    expected = full.loc[full.ex_anchor_ok]
    ols.aligned(expected.index, selected)
    if not expected.equals(selected):
        raise ValueError("QIB intersection differs")
    return selected


def estimate(tables, label, d, x, terms):
    if {"T", "Q", "N", "R"}.issubset(x):
        raise ValueError("Redundant demand levels")
    fit = ols.fit(x, outcomes(d, "log"), d.month, pd.Series(1., index=d.index))
    n, k = x.shape
    vifs, indices = ols.geometry(x)
    tables["designs"].append(dict(**label, n=n, months=d.month.nunique(), columns=k,
        rank=np.linalg.matrix_rank(x), df_resid=n-k, max_h=fit.leverage.max(),
        max_vif=max(vifs.values()), condition_max=indices.max(),
        **{"vif_"+key: vifs.get(key) for key in ("T", "G", "H", "T2")},
        **ols.identities(fit, True)))
    for j, leg in enumerate(fit.y):
        for method, cov in fit.cov.items():
            rank = np.linalg.matrix_rank(cov[j])
            for term in terms:
                c = fit.contrast(leg, {term: 1}, method)
                tables["slopes"].append(dict(**label, leg=leg, method=method, term=term,
                    n=n, months=d.month.nunique(), covariance_rank=rank, singular=rank < k, **c))
    return fit


def monthly(tables, sample, parent):
    d = parent[parent.groupby("month").month.transform("size") > 1]
    x, f, demand_block = design(d)
    years = x.join(f).join(demand_block["T"])
    months = years.drop(columns=years.filter(regex="^year_").columns).join(
        pd.get_dummies(d.month, prefix="month", drop_first=True, dtype=float))
    for name, a in (("year", years), ("month", months)):
        ols.aligned(d.index, a)
        label = dict(sample=sample, coverage="multi", qib="none", form=name)
        estimate(tables, label, d, a, ["T"])


def composition(tables, sample, d, financial, coverage):
    x, f, demand_block = design(d)
    bt = (x.join(f) if financial else x).join(demand_block["T"])
    info = dict(sample=sample, coverage=coverage)
    tables["coverage"].append(dict(**info, n=len(d), months=d.month.nunique(),
        singletons=d.month.value_counts().eq(1).sum(), year_2011=d.listing_year.eq(2011).sum(),
        extreme=d.extreme_intraday.sum(), extreme_2011=(d.extreme_intraday & d.listing_year.eq(2011)).sum()))
    mixes = {}
    for kind in (("ordinary", "ex_anchor") if coverage == "matched" else ("ordinary",)):
        gh = mix(d, kind == "ex_anchor")
        mixes[kind] = gh
        tables["support"].extend(dict(**info, qib=kind, **r) for r in support(d, gh))
    for form, base in (("linear", bt), ("curved", bt.assign(T2=(bt["T"]-bt["T"].mean())**2))):
        label = dict(**info, form=form)
        reduced = estimate(tables, dict(**label, qib="none"), d, base, ["T"])
        for kind, gh in mixes.items():
            key = dict(**label, qib=kind)
            expanded = estimate(tables, key, d, base.join(gh), ["G", "H"])
            tables["joint"].extend(dict(**key, n=len(d), **r) for r in expanded.compare(reduced))


def analyse(groups, draws):
    tables = defaultdict(list)
    for population, intersection, full_n, matched_n in (("primary", "primary_ex", 634, 563),
                                                         ("broad", "ex_anchor", 813, 602)):
        full = groups[population]
        selected = matched(full, groups[intersection])
        if (len(full), len(selected)) != (full_n, matched_n):
            raise ValueError("Unexpected coverage")
        financial = population == "primary"
        for exclude in (False, True):
            sample = population + ("_no2011" if exclude else "")
            d = full[full.listing_year != 2011] if exclude else full
            sub = selected[selected.listing_year != 2011] if exclude else selected
            if financial:
                monthly(tables, sample, d)
            composition(tables, sample, d, financial, "full")
            composition(tables, sample, matched(d, sub), financial, "matched")
            rows, band = retracements(d)
            tables["reversal"].extend(dict(sample=sample, **r) for r in rows)
            tables["gaps"].extend(dict(sample=sample, **r) for r in monthly_gaps(d, band, draws))
        folds, scores = expanding(full, financial)
        for key, rows in (("folds", folds), ("errors", scores)):
            tables[key].extend(dict(sample=population, **r) for r in rows)
    return {k: pd.DataFrame(v) for k, v in tables.items()}


def build(db, out, smoke=False):
    out = Path(out).resolve()
    if out.exists():
        raise FileExistsError("Choose a fresh output directory")
    if not out.is_relative_to((ROOT / "data").resolve()):
        raise ValueError("Use a private directory under data/")
    groups, revision = inputs(db)
    prior = json.loads((TABLES / "regressions/run.json").read_text())
    if revision != prior["revision"] or prior["smoke"] or prior["draws"] != 5000:
        raise ValueError("Regression tables use another revision or an incomplete run")
    draws = 50 if smoke else demand.REPS
    tables = analyse(groups, draws)
    meta = dict(revision=revision, draws=draws, seed=demand.SEED, smoke=smoke,
                scheme="PCG64 multinomial over sorted listing months, shared by groups and both statistics",
                contrast="above 25% minus (0,10%]", interval="percentile 2.5 and 97.5",
                endpoint=groups["broad"].listing_date.max())
    out.mkdir(parents=True, exist_ok=False)
    for name, data in tables.items():
        data.to_csv(out / (name+".csv"), index=False, float_format="%.15g", lineterminator="\n")
    (out / "run.json").write_text(json.dumps(meta, sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True, help="Local snapshot, opened read-only")
    parser.add_argument("--out", type=Path, required=True, help="New directory under data/")
    parser.add_argument("--smoke", action="store_true", help="50 draws, for a quick check of the code path")
    build(**vars(parser.parse_args()))
