"""Exploratory issue-size comparison on shared listing-month resamples."""

import numpy as np
from scipy.stats import rankdata

SEED = 20261217
DRAWS = 5000
WINDOWS = {"all": (0, np.inf), "125_500": (125, 500), "150_350": (150, 350)}


def small(size):
    return size <= 250


def concentration(x):
    """Observed intraday simple returns in percentage points. One basis point is .01."""
    x = np.asarray(x)
    result = dict(losses=(x < 0).sum(), loss_rate=(x < 0).mean())
    for cutoff in (5, 20):
        near = np.abs(np.abs(x)-cutoff) <= .01 + 1e-10
        result[f"plus_{cutoff}"] = (near & (x > 0)).sum()
        result[f"minus_{cutoff}"] = (near & (x < 0)).sum()
        result[f"near_{cutoff}_share"] = near.mean()
        result[f"beyond_{cutoff}"] = (np.abs(x) > cutoff + .01 + 1e-10).sum()
    return result


def ranks(values, weights):
    """Average ranks in every expanded draw, including original ties and repeated months."""
    _, code = np.unique(values, return_inverse=True)
    order = np.argsort(code)
    starts = np.r_[0, np.flatnonzero(np.diff(code[order]))+1]
    mass = np.add.reduceat(weights[:, order], starts, axis=1)
    return (mass.cumsum(axis=1) + (1-mass)*.5)[:, code]


def correlations(x, ys, weights):
    # In an expanded sample of size m, each marginal rank has mean (m+1)/2.
    mean = (weights.sum(axis=1, keepdims=True)+1)*.5
    a = ranks(x, weights) - mean
    xx = (a*a*weights).sum(axis=1)
    out = []
    for y in ys:
        b = ranks(y, weights) - mean
        denom = np.sqrt(xx * (b*b*weights).sum(axis=1))
        out.append(np.divide((a*b*weights).sum(axis=1), denom,
                             out=np.full(len(weights), np.nan), where=denom > 0))
    return np.array(out)


def spearman(x, y):
    return np.corrcoef(rankdata(x), rankdata(y))[0, 1]


def resample(d, draws):
    months, codes = np.unique(d.month.to_numpy(), return_inverse=True)
    m = len(months)
    counts = np.random.default_rng(SEED).multinomial(m, np.full(m, 1/m), size=draws)
    groups, estimates = [], []
    for window, (left, right) in WINDOWS.items():
        inside = d.issue_size.between(left, right)
        points, sampling = {}, {}
        for label, mask in (("small", small(d.issue_size)), ("large", ~small(d.issue_size))):
            use = inside & mask
            g = d.loc[use]
            x = g.total.to_numpy()
            y = g[["pp_io", "pp_oc"]].to_numpy().T
            groups.append(dict(window=window, group=label, n=len(g), months=g.month.nunique(),
                               at_cutoff=(g.issue_size == 250).sum(), **concentration(y[1])))
            points[label] = np.array([[spearman(x, z) for z in variant]
                                      for variant in (y.round(12), y, y.round(2))])
            selected = codes[use.to_numpy(dtype=bool)]
            sampling[label] = np.concatenate([
                correlations(x, y.round(12), chunk[:, selected])
                for chunk in np.array_split(counts, max(1, draws//250))], axis=1)
        points["difference"] = points["small"] - points["large"]
        sampling["difference"] = sampling["small"] - sampling["large"]
        for label in points:
            for j, leg in enumerate(("io", "oc")):
                v = sampling[label][j]
                valid = v[np.isfinite(v)]
                lower, upper = np.quantile(valid, [.025, .975])
                base, raw, bp = points[label][:, j]
                estimates.append(dict(window=window, group=label, leg=leg, rho=base,
                                      low=lower, high=upper, valid=len(valid),
                                      raw_precision=raw, rounded_bp=bp))
    return groups, estimates
