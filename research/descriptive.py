"""Descriptive tables: coverage, return distributions, demand associations and subscription groups."""

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from . import demand as dm
from .dataset import COHORTS, load_snapshot

# Literal vendor labels. No name matching or external sector assignments.
BALANCE_SHEET = {
    "Life Insurance", "General Insurance", "Housing Finance Company", "Financial Institution",
    "Private Sector Bank", "Public Sector Bank", "Other Bank", "Microfinance Institutions",
    "Non Banking Financial Company (NBFC)",
}
SERVICES = {
    "Asset Management Company", "Depositories, Clearing Houses and Other Intermediaries",
    "Exchange and Data Platform", "Financial Products Distributor", "Financial Technology (Fintech)",
    "Insurance Distributors", "Investment Company", "Other Capital Market related Services",
    "Other Financial Services", "Ratings", "Stockbroking & Allied", "Holding Company",
}
SALES = {"fresh": "Fresh capital only", "ofs_only": "OFS only", "mixed": "Fresh capital cum OFS"}
FIN = ["issue_size", "assets", "pat_assets", "revenue_assets", "pat_revenue", "net_worth",
       "borrowing", "promoter_pre", "promoter_post", "ofs_share", *dm.BASE, dm.EX]
MAIN = ["broad", "primary", "sme"]


def prepare(rows):
    d = pd.DataFrame(rows)
    d["listing_year"] = d.listing_year.astype("Int64")
    d["month"] = d.listing_date.str[:7]
    d["financial_core"] = d.industry.isin(BALANCE_SHEET)
    d["financial"] = d.financial_core | d.industry.isin(SERVICES)
    d["primary"] = d.joint & d.listing_year.ge(2011)
    d["primary_ex"] = d.primary & d.ex_anchor
    d["modern_joint"] = d.joint & d.modern
    d["revenue_assets"] = d.revenue / d.assets.where(d.assets > 0)
    for leg in dm.LEGS:
        d["pp_" + leg] = d["simple_" + leg] * 100
    return d


def samples(d):
    result = {k: d[d[k]] for k in [*COHORTS, "primary", "primary_ex", "modern_joint"]}
    p, b = result["primary"], result["broad"]
    result.update(primary_2017=p[p.listing_year >= 2017], broad_2017=b[b.listing_year >= 2017],
                  no_2011=p[p.listing_year != 2011], no_finance=p[~p.financial],
                  no_finance_core=p[~p.financial_core], no_2026=p[p.listing_year != 2026],
                  broad_no_2026=b[b.listing_year != 2026], early=b[b.listing_year < 2011],
                  primary_2011_2016=p[p.listing_year <= 2016],
                  primary_2017_2019=p[p.listing_year.between(2017, 2019)],
                  primary_2020_2023=p[p.listing_year.between(2020, 2023)],
                  primary_2024_2026=p[p.listing_year >= 2024])
    for label, sale in SALES.items():
        result[label] = p[p.sale_type == sale]
    result["fresh_no_2011"] = result["fresh"][result["fresh"].listing_year != 2011]
    for key in ("broad", "sme"):
        a = result[key]
        result[key + "_recent_book"] = a[(a.listing_year >= 2023) & (a.pricing_method == "Bookbuilding")]
    return result


def identity(d):
    error_simple = ((1 + d.simple_io) * (1 + d.simple_oc) - (1 + d.simple_ic)).abs()
    error_log = (d.log_io + d.log_oc - d.log_ic).abs()
    for errors in (error_simple, error_log):
        if not np.isfinite(errors).all() or (errors > 1e-12).any():
            raise ValueError("Return decomposition failed")
    return dict(n=len(d), simple_max=error_simple.max(), log_max=error_log.max())


def describe(x):
    a = x.dropna()
    pct = a.quantile([.05, .1, .25, .75, .9, .95])
    return dict(n=len(a), missing=len(x)-len(a), mean=a.mean(), median=a.median(),
                sd=a.std(), iqr=pct[.75]-pct[.25], minimum=a.min(), maximum=a.max(),
                **{f"p{round(100*q):02}": v for q, v in pct.items()},
                positive=a.gt(0).mean(), negative=a.lt(0).mean(), zero=a.eq(0).mean(),
                skew=a.skew(), excess_kurtosis=a.kurt())


def coverage(d):
    for (segment, year), g in d[d.core].groupby(["category", "listing_year"]):
        valid = g.broad | g.sme
        yield dict(segment=segment, year=year, core=len(g), valid=valid.sum(),
                   joint=(valid & g.financials_ok & g.prior_period).sum(),
                   ex_anchor=(valid & g.ex_anchor_ok).sum(), primary=g.primary.sum(),
                   primary_ex=g.primary_ex.sum(), financial=(valid & g.financial).sum())


def stability(d):
    squared = (d.pp_oc - d.pp_oc.mean()) ** 2
    for year, g in d.groupby("listing_year"):
        row = dict(year=year, n=len(g), extreme_oc=g.extreme_intraday.sum(),
                   near_5=g.intraday_near_5pct.sum(), open_90=g.open_90pct.sum())
        if len(g) >= dm.MIN_YEAR:
            corr = dm.rank_matrix(g[dm.BASE + dm.SIMPLE])
            for x in dm.BASE:
                for leg in dm.LEGS:
                    row[f"{x}_{leg}"] = corr.loc[x, "pp_" + leg]
            row.update(mean_oc=g.pp_oc.mean(), median_oc=g.pp_oc.median(), sd_oc=g.pp_oc.std(),
                       ss_share_oc=squared.loc[g.index].sum() / squared.sum(),
                       mean_log_oc=g.log_oc.mean(), fresh=(g.sale_type == SALES["fresh"]).sum())
        yield row


def accounting(p):
    checks = {
        "net_worth_above_assets": p.net_worth > p.assets,
        "abs_pat_assets_ge_1": p.pat_assets.abs() >= 1,
        "revenue_assets_gt_10": p.revenue_assets > 10,
        "negative_borrowing": p.borrowing < 0,
        "negative_net_worth": p.net_worth < 0,
        "nonpositive_pat": p.pat <= 0,
        "promoter_outside_range": (p.promoter_pre < 0) | (p.promoter_pre > 100)
                                  | (p.promoter_post < 0) | (p.promoter_post > 100),
        "increased_holding": p.promoter_post > p.promoter_pre,
        "invalid_ofs_share": ~p.ofs_share.between(0, 1),
        "period_age_gt_365": p.stale,
    }
    for name, flag in checks.items():
        yield dict(check=name, flagged=flag.sum(), financial=(flag & p.financial).sum(),
                   other=(flag & ~p.financial).sum())


def add_quintiles(tables, name, d):
    for rule, grouped in dm.quintile_frames(d, matched=name in MAIN):
        info = dict(sample=name, rule=rule)
        for group, g in grouped.groupby("group"):
            tables["quintiles"].append(dict(**info, group=group, **dm.group_stats(g)))
        if rule == "within_year" and name in MAIN:
            for (year, group), g in grouped.groupby(["listing_year", "group"]):
                # Sparse year cells give counts only, never single-issue multiples.
                row = dict(sample=name, year=year, group=group, n=len(g))
                if len(g) >= 5:
                    row.update(total_min=g.total.min(), total_max=g.total.max())
                tables["annual_bounds"].append(row)
        for cluster in (False, True):
            token = f"{dm.SEED}/{name}/{rule}/{cluster}".encode()
            seed = int(hashlib.sha256(token).hexdigest()[:8], 16)
            intervals = dm.bootstrap(grouped, cluster, seed, all_groups=name in MAIN)
            tables["bootstrap"].extend(info | r for r in intervals)


def analyse(d):
    tables = defaultdict(list)
    groups = samples(d)
    p = groups["primary"]
    tables["coverage"].extend(coverage(d))
    tables["accounting_flags"].extend(accounting(p))
    tables["identities"].append(dict(sample="all_positive_core", **identity(d[d.core & d.prices_ok])))
    for name, g in groups.items():
        if g.empty or g.total.isna().any() or (g.total < 0).any():
            raise ValueError(f"Review sample and total coverage for {name}")
        label = dict(sample=name)
        tables["samples"].append(dict(**label, n=len(g), months=g.month.nunique(),
            start_year=g.listing_year.min(), end_year=g.listing_year.max(), financial=g.financial.sum(),
            financial_core=g.financial_core.sum(), ex_available=g.ex_anchor_ok.sum(),
            extreme_oc=g.extreme_intraday.sum(), extreme_up=(g.pp_oc > 50).sum(),
            extreme_down=(g.pp_oc < -50).sum(), near_5=g.intraday_near_5pct.sum(),
            near_plus_5=(g.intraday_near_5pct & (g.pp_oc > 0)).sum(),
            near_minus_5=(g.intraday_near_5pct & (g.pp_oc < 0)).sum(),
            open_90=g.open_90pct.sum(), flat_oc=(g.pp_oc == 0).sum()))
        tables["identities"].append(dict(**label, **identity(g)))
        for field in dm.SIMPLE + dm.LOG:
            tables["returns"].append(dict(**label, variable=field, **describe(g[field])))
        # Always display both ordinary and ex-anchor QIB on their common intersection.
        blocks = [("full", g, dm.BASE)]
        if g.ex_anchor_ok.any():
            blocks.append(("paired_ex", g[g.ex_anchor_ok], dm.BASE + [dm.EX]))
        for block, a, cols in blocks:
            info = dict(**label, block=block)
            tables["correlations"].extend(info | r for r in dm.associations(a, cols))
            tables["collinearity"].extend(info | r for r in dm.collinearity(a, cols))
        add_quintiles(tables, name, g)
        if name in MAIN:
            tables["annual"].extend(label | r for r in stability(g))
        if name in MAIN + ["no_2011", "modern_joint", "primary_ex"]:
            tables["profiles"].extend(label | r for r in dm.profile_tables(g))
            tables["disagreement"].extend(label | r for r in dm.disagreement(g))
            tables["overlap"].extend(label | r for r in dm.overlap(g))
    sectors = {k: groups[k] for k in ["primary", *SALES, "no_finance"]}
    sectors.update(financial=p[p.financial], financial_core=p[p.financial_core],
                   services=p[p.financial & ~p.financial_core],
                   pat_assets_check=p[~p.extreme_pat_assets],
                   net_worth_check=p[~(p.net_worth > p.assets)])
    for label, g in sectors.items():
        for field in FIN:
            tables["corporate"].append(dict(sample=label, variable=field, **describe(g[field])))
    for name in ("broad", "primary", "sme"):
        g = groups[name]
        for decile, a in g.groupby(np.ceil(10 * dm.midrank(g.total)).astype(int)):
            tables["deciles"].append(dict(sample=name, decile=decile, **dm.group_stats(a)))
    return {k: pd.DataFrame(v) for k, v in tables.items()}


def build(db, out, figures=None):
    out = Path(out)
    if out.exists():
        raise FileExistsError(f"Choose a new output directory: {out}")
    rows, audit = load_snapshot(db)
    d = prepare(rows)
    tables = analyse(d)
    out.mkdir(parents=True)
    for name, data in tables.items():
        data.to_csv(out / f"{name}.csv", index=False, float_format="%.10g", lineterminator="\n")
    meta = dict(revision=audit["revision"], source_through=d.loc[d.core, "listing_date"].max(),
                minimum_annual_n=dm.MIN_YEAR, bootstrap_seed=dm.SEED, replications=dm.REPS,
                financial_core=sorted(BALANCE_SHEET), financial_services=sorted(SERVICES))
    (out / "run.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if figures:
        # These two distributions need issue-level returns. All other figures use the tables.
        from .figures import distribution_figures

        distribution_figures(samples(d), Path(figures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True, help="Local snapshot, opened read-only")
    parser.add_argument("--out", type=Path, required=True, help="New directory for aggregate tables")
    parser.add_argument("--figures", type=Path, help="Also draw the two return distributions here")
    args = parser.parse_args()
    build(args.db, args.out, args.figures)


if __name__ == "__main__":
    main()
