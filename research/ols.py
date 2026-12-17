"""Equal-weight multivariate OLS with separate sandwich inference for each outcome."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.linalg import solve_triangular
from scipy.stats import f, t


def holm(p):
    """Step-down adjusted p-values in the input order."""
    p = np.asarray(p, float)
    if not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("Holm requires an estimable family")
    order = p.argsort()
    out = np.empty_like(p)
    out[order] = np.minimum(1, np.maximum.accumulate(p[order] * np.arange(len(p), 0, -1)))
    return out


def aligned(index, *frames):
    if not index.is_unique or not index.is_monotonic_increasing or index.hasnans:
        raise ValueError("Expected unique ordered event keys")
    if any(not frame.index.equals(index) for frame in frames):
        raise ValueError("Misaligned rows")


@dataclass
class Fit:
    x: pd.DataFrame
    y: pd.DataFrame
    months: pd.Series
    weights: pd.Series
    beta: pd.DataFrame
    residual: np.ndarray
    projection: np.ndarray
    leverage: np.ndarray
    rss: np.ndarray
    r2: np.ndarray
    adjusted: np.ndarray
    cov: dict
    df: dict

    def contrast(self, outcome, terms, method):
        """One linear contrast or a block of separate restrictions against zero."""
        i = self.y.columns.get_loc(outcome)
        restrictions = [terms] if isinstance(terms, dict) else [{k: 1} for k in terms]
        C = np.zeros((len(restrictions), self.x.shape[1]))
        for j, row in enumerate(restrictions):
            for term, value in row.items():
                C[j, self.x.columns.get_loc(term)] = value
        estimates = C @ self.beta[outcome].to_numpy()
        k, df = len(C), self.df[method]
        result = dict(df1=k, df2=df, estimate=estimates[0] if k == 1 else None)
        S = C @ self.cov[method][i] @ C.T
        if np.linalg.matrix_rank(S) < k or np.linalg.eigvalsh(S).min() <= 0:
            return dict(**result, status="singular restriction", p=np.nan)
        statistic = estimates @ np.linalg.solve(S, estimates) / k
        result.update(status="ok", wald_f=statistic, p=f.sf(statistic, k, df))
        if k == 1:
            se = np.sqrt(S[0, 0])
            width = t.ppf(.975, df) * se
            result.update(se=se, low=estimates[0]-width, high=estimates[0]+width)
        return result

    def compare(self, reduced):
        aligned(self.x.index, reduced.x)
        if not (self.weights.equals(reduced.weights) and self.y.equals(reduced.y)
                and self.months.equals(reduced.months)
                and self.x[reduced.x.columns].equals(reduced.x)):
            raise ValueError("Unmatched nested models")
        additions = [k for k in self.x if k not in reduced.x]
        if not additions or np.any(reduced.rss <= 0):
            raise ValueError("Invalid comparison")
        for j, leg in enumerate(self.y):
            for method in self.cov:
                yield dict(leg=leg, method=method, added="+".join(additions),
                           r2_base=reduced.r2[j], r2=self.r2[j],
                           adj_base=reduced.adjusted[j], adj=self.adjusted[j],
                           change=self.r2[j]-reduced.r2[j], partial=1-self.rss[j]/reduced.rss[j],
                           **self.contrast(leg, additions, method))

    def influence(self, term):
        """Columns are outcomes. Shifts are deleted estimate minus full estimate."""
        adjusted = self.residual / (1 - self.leverage[:, None])
        changes = -self.projection[self.x.columns.get_loc(term), :, None] * adjusted
        n, k = self.x.shape
        cooks = adjusted**2 * self.leverage[:, None] / (k * self.rss / (n-k))
        return changes, cooks


def fit(x, y, months, weights):
    aligned(x.index, y, months, weights)
    if not weights.eq(1).all() or weights.isna().any() or months.isna().any():
        raise ValueError("Require unit weights and observed months")
    a, b = x.to_numpy(float), y.to_numpy(float)
    n, k = a.shape
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("Incomplete model inputs")
    if not x.columns.is_unique or not y.columns.is_unique or n <= k or np.linalg.matrix_rank(a) != k:
        raise ValueError("Rank deficient design or no residual degrees of freedom")
    if not x["const"].eq(1).all():
        raise ValueError("Intercept required")
    codes, levels = pd.factorize(months, sort=True)
    g = len(levels)
    if g < 2:
        raise ValueError("Need at least two clusters")
    q, r = np.linalg.qr(a, mode="reduced")
    projection = solve_triangular(r, q.T)
    h = (q*q).sum(axis=1)
    if np.any(1-h <= 1e-12):
        raise ValueError("Unit leverage invalidates HC3")
    beta = projection @ b
    residual = b - a @ beta
    rss = (residual**2).sum(axis=0)
    tss = ((b-b.mean(axis=0))**2).sum(axis=0)
    if np.any(tss == 0):
        raise ValueError("Constant outcome")
    cov = {"HC3": [], "CR1": []}
    for e in residual.T:
        scores = projection.T * e[:, None]
        hc = scores / (1-h[:, None])
        clusters = np.zeros((g, k))
        np.add.at(clusters, codes, scores)
        cov["HC3"].append(hc.T @ hc)
        cov["CR1"].append((clusters.T @ clusters) * (g/(g-1)) * ((n-1)/(n-k)))
    return Fit(x, y, months, weights, pd.DataFrame(beta, index=x.columns, columns=y.columns),
               residual, projection, h, rss, 1-rss/tss, 1-rss/tss*(n-1)/(n-k),
               cov, {"HC3": n-k, "CR1": g-1})


def geometry(x):
    """Condition indices and inverse correlation diagonal after centring and scaling."""
    corr = x.drop(columns="const").corr()
    eigen = np.linalg.eigvalsh(corr)[::-1]
    if eigen.min() <= 0:
        raise ValueError("Singular standardised design")
    return dict(zip(corr, np.diag(np.linalg.inv(corr)))), np.sqrt(eigen[0] / eigen)


def identities(model, additive):
    b = model.beta
    gap = (b.io - b.oc - b.gap).abs().max()
    total = (b.io + b.oc - b.ic).abs().max() if additive else None
    if gap > 1e-10 or (additive and total > 1e-10):
        raise ValueError("Coefficient identity failed")
    return dict(gap_error=gap, sum_error=total)
