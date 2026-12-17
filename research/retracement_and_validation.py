"""Opening groups and expanding-year comparisons on validated Mainboard rows."""

from decimal import Decimal

import numpy as np
import pandas as pd

from . import demand, ols
from .regressions import outcomes

BANDS = ("discount", "flat", "low", "middle", "high")
YEARS = range(2020, 2027)


def opening_band(issue, opening):
    i, o = Decimal(str(issue)), Decimal(str(opening))
    if o <= i:
        return "discount" if o < i else "flat"
    if o * 100 <= i * 110:
        return "low"
    return "middle" if o * 100 <= i * 125 else "high"


def retracements(d):
    band = pd.Series([opening_band(i, o) for i, o in zip(d.issue_price, d.listing_open)], index=d.index)
    rows = []
    for label in BANDS:
        a = d[band == label]
        i, o, c = a.issue_price, a.listing_open, a.listing_close
        sign = np.sign(o-i)
        moved_back = (c-o)*sign < 0
        crossed = (c-i)*sign <= 0
        defined = label != "flat"
        rows.append(dict(band=label, n=len(a), months=a.month.nunique(),
                         sparse=len(a) < 10 or a.month.nunique() < 10,
                         median_oc=a.pp_oc.median(), median_ic=a.pp_ic.median(),
                         loss_rate=(c < o).mean(), partial_rate=(moved_back & ~crossed).mean() if defined else None,
                         full_rate=crossed.mean() if defined else None))
    return rows, band


def monthly_gaps(d, band, draws):
    ols.aligned(d.index, band)
    codes, levels = pd.factorize(d.month, sort=True)
    m = len(levels)
    if m < 2 or (codes < 0).any():
        raise ValueError("Invalid month keys")
    counts = np.random.default_rng(demand.SEED).multinomial(m, np.full(m, 1/m), size=draws)
    gaps = np.zeros((draws+1, 2))
    for label, direction in (("high", 1), ("low", -1)):
        mask = (band == label).to_numpy()
        if not mask.any():
            raise ValueError("Empty comparison group")
        y = d.pp_oc.to_numpy()[mask]
        w = np.vstack([np.ones(len(y), dtype=int), counts[:, codes[mask]]])
        n = w.sum(axis=1)
        loss = np.divide(w[:, y < 0].sum(axis=1), n, out=np.full(len(n), np.nan), where=n > 0)
        gaps += direction * np.column_stack([demand.weighted_medians(y, w), loss])
    for key, values in zip(("median_oc", "loss_rate"), gaps.T):
        valid = values[1:][np.isfinite(values[1:])]
        bounds = np.quantile(valid, [.025, .975]) if len(valid) >= .95*draws else (None, None)
        yield dict(statistic=key, n=len(d), months=m, draws=draws, valid=len(valid),
                   estimate=values[0], low=bounds[0], high=bounds[1])


def trend_controls(d, financial, pricing):
    # The available pricing levels are learned only on training rows.
    x = pd.DataFrame(dict(const=1., log_size=d.ln_issue_size, ofs=d.ofs_share,
                          trend=d.listing_year.astype(float)-2011))
    if pricing:
        x["fixed"] = d.pricing_method.eq("Fixed Price").astype(float)
    if financial:
        x = x.assign(log_assets=d.ln_assets, pat_assets=d.pat_assets)
    return x


def fold_errors(train, test, financial):
    if train.empty or test.empty:
        return None, "empty"
    if train.listing_year.max() >= test.listing_year.min() or not train.index.intersection(test.index).empty:
        raise ValueError("Training overlaps evaluation")
    pricing = set(train.pricing_method)
    if not pricing <= {"Fixed Price", "Bookbuilding"} or not set(test.pricing_method) <= pricing:
        return None, "unsupported pricing"
    inputs = []
    for a in (train, test):
        x = trend_controls(a, financial, len(pricing) > 1)
        y = outcomes(a, "log")[["io", "oc"]]
        xt = x.assign(T=a.log1p_total)
        ols.aligned(a.index, x, xt, y)
        if not np.isfinite(xt.to_numpy()).all() or not np.isfinite(y.to_numpy()).all():
            return None, "incomplete"
        inputs.append((x, xt, y))
    (x, xt, y), (z, zt, target) = inputs
    if len(xt) <= xt.shape[1] or np.linalg.matrix_rank(xt) != xt.shape[1]:
        return None, "deficient training design"
    errors = {"mean": (target-y.mean()).to_numpy()}
    for model, a, b in (("controls", x, z), ("plus_T", xt, zt)):
        beta = np.linalg.lstsq(a, y, rcond=None)[0]
        errors[model] = target.to_numpy() - b.to_numpy() @ beta
    return errors, "ok"


def metrics(errors):
    for j, leg in enumerate(("io", "oc")):
        mae = {k: np.abs(e[:, j]).mean() for k, e in errors.items()}
        mse = {k: np.square(e[:, j]).mean() for k, e in errors.items()}
        for base, new in (("mean", "controls"), ("mean", "plus_T"), ("controls", "plus_T")):
            yield dict(leg=leg, base=base, model=new, mae_base=mae[base], mae=mae[new],
                       delta_mae=mae[new]-mae[base], rmse_base=np.sqrt(mse[base]), rmse=np.sqrt(mse[new]),
                       delta_rmse=np.sqrt(mse[new])-np.sqrt(mse[base]),
                       improvement=1-mse[new]/mse[base] if mse[base] > 0 else None)


def expanding(d, financial):
    folds, scores, pool = [], [], []
    for year in YEARS:
        train, test = d[d.listing_year < year], d[d.listing_year == year]
        errors, status = fold_errors(train, test, financial)
        folds.append(dict(year=year, train=len(train), test=len(test), status=status, partial=year == 2026))
        if errors is not None:
            scores.extend(dict(period=str(year), n=len(test), **r) for r in metrics(errors))
            pool.append(errors)
    if pool:
        joined = {k: np.concatenate([a[k] for a in pool]) for k in pool[0]}
        scores.extend(dict(period="pooled", n=len(joined["mean"]), **r) for r in metrics(joined))
    return folds, scores
