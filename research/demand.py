"""Paired demand comparisons and fixed-group bootstrap for the descriptive tables."""

from itertools import combinations

import numpy as np
import pandas as pd

LEGS = ("io", "oc", "ic")
SIMPLE = ["pp_" + k for k in LEGS]
LOG = ["log_" + k for k in LEGS]
BASE = ["total", "qib", "nii", "retail"]
EX = "qib_ex_anchor"
MIN_YEAR = 10
REPS = 5000
SEED = 20261217


def midrank(x):
    """Empirical percentile at the midpoint of the mass at x."""
    return (x.rank(method="average") - .5) / len(x)


def quintiles(x):
    return np.ceil(5 * midrank(x)).astype(int)


def annual_sample(d, fields):
    """All requested series must vary within the same eligible years."""
    by = d.groupby("listing_year")[fields]
    keep = (by.size() >= MIN_YEAR) & by.nunique().gt(1).all(axis=1)
    return d.loc[d.listing_year.isin(keep.index[keep])]


def rank_matrix(d):
    return d.round(12).rank(method="average").corr()


def within_year(d, fields):
    """IPO-weighted average of annual Spearman matrices on eligible years."""
    eligible = annual_sample(d, fields)
    if eligible.empty:
        return eligible, None
    matrices = [len(g) * rank_matrix(g[fields]) for _, g in eligible.groupby("listing_year")]
    return eligible, sum(matrices) / len(eligible)


def associations(d, demand):
    # Restrict once across categories and both return conventions.
    columns = demand + SIMPLE + LOG
    if d[columns].isna().any().any():
        raise ValueError("Incomplete paired sample")
    eligible, within = within_year(d, columns)
    data = d[columns]
    transformed = data.copy()
    transformed[demand] = np.log1p(data[demand])
    matrices = {"pearson": data.corr(), "pearson_log1p": transformed.corr(),
                "spearman": rank_matrix(data)}
    if within is not None:
        matrices.update(eligible_spearman=rank_matrix(eligible[columns]), within_year=within)
    for method, matrix in matrices.items():
        sample = eligible if method in ("eligible_spearman", "within_year") else d
        for left, right in combinations(columns, 2):
            if left not in demand:
                continue
            yield dict(method=method, n=len(sample), years=sample.listing_year.nunique(),
                       demand=left, other=right, correlation=matrix.loc[left, right])


def collinearity(d, demand):
    """Predictor geometry only. Compute inverse correlation diagonals without fitting models."""
    for q in ["qib"] + ([EX] if EX in demand else []):
        for add_total in (False, True):
            cols = [q, "nii", "retail"] + (["total"] if add_total else [])
            corr = np.log1p(d[cols]).corr().to_numpy()
            eig = np.linalg.eigvalsh(corr)
            if eig[0] <= 1e-12:
                raise ValueError("Singular demand block")
            for variable, vif in zip(cols, np.diag(np.linalg.inv(corr))):
                yield dict(n=len(d), institutional=q, include_total=add_total,
                           condition_index=np.sqrt(eig[-1] / eig[0]), variable=variable, vif=vif)


def quintile_frames(d, matched=False):
    yield "pooled", d.assign(group=quintiles(d.total))
    a = annual_sample(d, ["total"])
    if matched:
        yield "eligible_pooled", a.assign(group=quintiles(a.total))
    yield "within_year", a.assign(group=a.groupby("listing_year").total.transform(quintiles))


def group_stats(g):
    out = dict(n=len(g), months=g.month.nunique(), total_min=g.total.min(),
               total_median=g.total.median(), total_max=g.total.max(),
               loss_oc=(g.pp_oc < 0).mean())
    for col, leg in zip(SIMPLE, LEGS):
        x = g[col]
        p05, p10, p25, med, p75, p90 = x.quantile([.05, .1, .25, .5, .75, .9])
        for stat, value in dict(mean=x.mean(), median=med, sd=x.std(), iqr=p75-p25,
                                p05=p05, p10=p10, p90=p90).items():
            out[f"{leg}_{stat}"] = value
    return out


def weighted_medians(x, weights):
    """One exact replicated-sample median per row of integer frequency weights."""
    order = np.argsort(x)
    cum = np.cumsum(weights[:, order], axis=1, dtype=np.int32)
    n = cum[:, -1:]
    lower = (cum < (n + 1) // 2).sum(axis=1)
    upper = (cum < (n + 2) // 2).sum(axis=1)
    # A resample can omit the whole group.
    upper[n[:, 0] == 0] = 0
    result = (x[order[lower]] + x[order[upper]]) / 2
    return np.where(n[:, 0] > 0, result, np.nan)


def bootstrap(d, cluster, seed, reps=REPS, all_groups=False):
    """Draw complete listings or complete listing months, retaining original group labels."""
    codes = pd.factorize(d.month, sort=True)[0] if cluster else np.arange(len(d))
    units = int(codes.max()) + 1
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(units, np.full(units, 1 / units), size=reps).astype(np.int32)
    groups = range(1, 6) if all_groups else (1, 5)
    results = {}
    for q in groups:
        mask = (d.group == q).to_numpy()
        weights = counts[:, codes[mask]]
        if not mask.any():
            raise ValueError("No observations in a required demand group")
        results[q] = np.column_stack([weighted_medians(x, weights)
                                      for x in d.loc[mask, SIMPLE].to_numpy().T])
    results["Q5-Q1"] = results[5] - results[1]
    medians = d.groupby("group")[SIMPLE].median()
    for q, draws in results.items():
        point = medians.loc[5] - medians.loc[1] if q == "Q5-Q1" else medians.loc[q]
        estimates = dict(zip(LEGS, zip(point, draws.T)))
        if q == "Q5-Q1":
            # A contrast between two median spreads, using the same listings in each draw.
            estimates["io_minus_oc"] = (point.iloc[0] - point.iloc[1], draws[:, 0] - draws[:, 1])
        for leg, (estimate, values) in estimates.items():
            valid = values[np.isfinite(values)]
            lo, hi = np.quantile(valid, [.025, .975])
            yield dict(resampling="month" if cluster else "ipo", units=units, seed=seed,
                       group=str(q), leg=leg, median_pp=estimate, lower=lo, upper=hi,
                       draws=reps, valid=len(valid))


def profiles(d):
    result = d.copy()
    result["profile"] = np.where(d.qib >= d.qib.median(), "H", "L").astype(object) + np.where(
        d.retail >= d.retail.median(), "H", "L").astype(object)
    result["rank_gap"] = midrank(d.qib) - midrank(d.retail)
    result["abs_gap"] = d.demand_gap.abs()
    result["nii_gap"] = d.log1p_nii - (d.log1p_qib + d.log1p_retail) / 2
    return result.assign(group=quintiles(d.total))


def profile_tables(d):
    """Suppress outcome summaries for sparse intersections. Keep counts for all cells."""
    d = profiles(d)
    for band, sample in [("all", d), *d.groupby("group")]:
        for label in ("HH", "HL", "LH", "LL"):
            g = sample[sample.profile == label]
            row = dict(band=band, profile=label, n=len(g))
            if len(g) >= 5:
                row.update(group_stats(g))
                for x in ("qib", "retail", "nii", "demand_gap"):
                    row[x] = g[x].median()
            yield row


def disagreement(d):
    d = profiles(d)
    for band, g in [("all", d), *d.groupby("group")]:
        for x in ("demand_gap", "abs_gap", "rank_gap", "nii_gap"):
            row = dict(band=band, measure=x, n=len(g), median=g[x].median(),
                       p10=g[x].quantile(.1), p90=g[x].quantile(.9),
                       strong_qib=(g.rank_gap >= .4).sum(), strong_retail=(g.rank_gap <= -.4).sum())
            for y in ["total", *SIMPLE]:
                row["rho_" + y] = g[x].rank().corr(g[y].round(12).rank())
            yield row


def overlap(d):
    """Check support among discordant profiles at similar total demand, without using outcomes."""
    a = profiles(d)
    high = a[a.profile == "HL"].sort_values("issue_id")
    low = a[a.profile == "LH"].sort_values("issue_id")
    distance = np.abs(np.subtract.outer(np.log(high.total.to_numpy()), np.log(low.total.to_numpy())))
    for same_year in (False, True):
        valid = distance <= np.log(1.10)
        if same_year:
            valid &= np.equal.outer(high.listing_year.to_numpy(int), low.listing_year.to_numpy(int))
        # Closest pair first, without replacement. Array indices break equal-distance ties.
        pairs = []
        used_h, used_l = set(), set()
        for _, i, j in sorted((distance[i, j], i, j) for i, j in zip(*np.where(valid))):
            if i not in used_h and j not in used_l:
                pairs.append((i, j))
                used_h.add(i)
                used_l.add(j)
        row = dict(same_year=same_year, hl=len(high), lh=len(low), pairs=len(pairs))
        if len(pairs) >= 5:
            left, right = zip(*pairs)
            h, l = high.iloc[list(left)], low.iloc[list(right)]
            for x in ["total", "nii", *SIMPLE]:
                row["hl_" + x] = h[x].median()
                row["lh_" + x] = l[x].median()
                row["median_difference_" + x] = np.median(h[x].to_numpy() - l[x].to_numpy())
        yield row
