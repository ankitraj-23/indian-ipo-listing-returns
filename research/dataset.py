"""Build the issue-level dataset and the aggregate sample tables from a local IPO snapshot."""

import argparse
import csv
import json
import math
from contextlib import closing
from datetime import date
from pathlib import Path
from statistics import quantiles

from ipo_db import connect_readonly
from .audit import verify_snapshot

QUERY = """
SELECT i.id AS issue_id, i.isin, c.name AS company, i.status, i.category, i.issue_type,
       i.industry, i.pricing_method, i.sale_type, i.opening_date, i.closing_date, i.listing_date,
       i.issue_price, i.issue_size, i.fresh_issue, i.ofs,
       p.listing_open, p.listing_close, p.listing_high, p.listing_low, p.volume,
       s.total, s.qib, s.qib_ex_anchor, s.anchor, s.nii, s.retail,
       f.period_end, f.revenue, f.pat, f.assets, f.net_worth, f.borrowing,
       f.roe, f.roce, f.debt_equity, f.eps_pre, f.eps_post,
       i.source_row_id, f.source_row_id AS financial_source, s.source_row_id AS subscription_source,
       p.source_row_id AS performance_source, r.payload
FROM issues i JOIN companies c ON c.id=i.company_id
JOIN source_rows r ON r.id=i.source_row_id
LEFT JOIN subscriptions s ON s.issue_id=i.id
LEFT JOIN performance p ON p.issue_id=i.id
LEFT JOIN financials f ON f.issue_id=i.id
ORDER BY i.id
"""
EXTRAS = {
    "promoter_pre": "Pre-Issue Promoter Holding %",
    "promoter_post": "Post-Issue Promoter Holding %",
    "pb": "P/BV", "pe_pre": "P/E (X) Pre-IPO", "pe_post": "P/E (X) Post-IPO",
}
DEMAND = ("total", "qib", "qib_ex_anchor", "anchor", "nii", "retail")
PRICES = ("issue_price", "listing_open", "listing_close")
DATES = ("opening_date", "closing_date", "listing_date")
NUMERIC = (*PRICES, "listing_high", "listing_low", "volume", *DEMAND,
           "revenue", "pat", "assets", "net_worth", "borrowing", "issue_size", "fresh_issue",
           "ofs", "roe", "roce", "debt_equity", "eps_pre", "eps_post", *EXTRAS)
COVERAGE = (*NUMERIC, "issue_type", "pricing_method", "sale_type", "industry", *DATES, "period_end")
LEGS = {"io": ("issue_price", "listing_open"), "oc": ("listing_open", "listing_close"),
        "ic": ("issue_price", "listing_close")}
BASE = ("core", "ipo", "prices_ok", "demand_ok", "dates_ok", "ohlc_ok")
COHORTS = {
    "broad": ("Mainboard", BASE),
    "joint": ("Mainboard", (*BASE, "financials_ok", "prior_period")),
    "ex_anchor": ("Mainboard", (*BASE, "ex_anchor_ok")),
    "modern": ("Mainboard", (*BASE, "since_2020")),
    "sme": ("SME", BASE),
}


def parse_date(value):
    try:
        d = date.fromisoformat(value)
        return d if d.isoformat() == value else None
    except (TypeError, ValueError):
        return None


def present(value):
    return value is not None and str(value).strip() not in ("", "-", "NA", "N/A")


def positive(x):
    return x is not None and x > 0


def offering(r, payload):
    """Infer only a structurally absent component, never a malformed amount."""
    size, fresh, ofs = r["issue_size"], r["fresh_issue"], r["ofs"]
    kind = r["sale_type"]
    if not positive(size):
        return None
    if kind == "Fresh capital only" and positive(fresh):
        if ofs is None and payload.get("Offer For Sale (Rs.Cr.)", "absent") in (None, ""):
            ofs = 0
        if ofs != 0:
            return None
    elif kind == "OFS only" and positive(ofs):
        if fresh is None and payload.get("Fresh Issue (Rs.Cr.)", "absent") in (None, ""):
            fresh = 0
        if fresh != 0:
            return None
    elif kind != "Fresh capital cum OFS" or not (positive(fresh) and positive(ofs)):
        return None
    if max(fresh, ofs) > size or abs(fresh + ofs - size) > 0.010000001:
        return None
    return ofs / size


def derive(r):
    payload = json.loads(r.pop("payload"))
    for field, header in EXTRAS.items():
        v = payload.get(header)
        r[field] = v if present(v) else None
    for field in NUMERIC:
        x = r[field]
        if x is not None and (type(x) not in (int, float) or not math.isfinite(x)):
            raise ValueError(f"Invalid {field} for {r['issue_id']}")
    opened, closed, listed = (parse_date(r[k]) for k in DATES)
    end = parse_date(r["period_end"])
    r["listing_year"] = listed.year if listed else None
    r["period_age_days"] = (opened - end).days if opened and end else None
    r["core"] = r["status"] == "core"
    r["ipo"] = r["issue_type"] == "IPO"
    r["prices_ok"] = all(positive(r[k]) for k in PRICES)
    lo, hi, op, cl = (r[k] for k in ("listing_low", "listing_high", "listing_open", "listing_close"))
    r["ohlc_ok"] = (all(positive(x) for x in (lo, hi, op, cl))
                    and lo <= min(op, cl) and max(op, cl) <= hi)
    r["dates_ok"] = bool(opened and closed and listed and opened <= closed < listed)
    r["since_2020"] = bool(listed and listed.year >= 2020)
    for k in DEMAND:
        x = r[k]
        r["log1p_" + k] = math.log1p(x) if x is not None and x >= 0 else None
    r["demand_ok"] = all(r["log1p_" + k] is not None for k in ("qib", "nii", "retail"))
    r["ex_anchor_ok"] = r["log1p_qib_ex_anchor"] is not None
    r["demand_gap"] = (r["log1p_qib"] - r["log1p_retail"]
                       if r["log1p_qib"] is not None and r["log1p_retail"] is not None else None)
    r["financials_ok"] = positive(r["assets"]) and positive(r["revenue"]) and r["pat"] is not None
    r["prior_period"] = bool(end and opened and end < opened)
    for k in ("assets", "issue_size"):
        r["ln_" + k] = math.log(r[k]) if positive(r[k]) else None
    for k in ("assets", "revenue"):
        r["pat_" + k] = r["pat"] / r[k] if r["pat"] is not None and positive(r[k]) else None
    r["ofs_share"] = offering(r, payload)
    for leg, (a, b) in LEGS.items():
        ratio = r[b] / r[a] if positive(r[a]) and positive(r[b]) else None
        r["simple_" + leg] = ratio - 1 if ratio is not None else None
        r["log_" + leg] = math.log(ratio) if ratio is not None else None
    r["identity_error"] = None
    if r["prices_ok"]:
        r["identity_error"] = abs(r["log_io"] + r["log_oc"] - r["log_ic"])
        if r["identity_error"] > 1e-12:
            raise ValueError(f"Log return identity failed for {r['issue_id']}")

    # Flags can overlap. Only the named cohort gates below remove observations.
    r["weekend"] = any(d and d.weekday() >= 5 for d in (opened, closed, listed))
    r["long_lag"] = bool(listed and closed and (listed - closed).days > 45)
    r["stale"] = bool(opened and end and (opened - end).days > 365)
    r["range_conflict"] = (None not in (lo, hi, op, cl)
                           and (lo > min(op, cl) or hi < max(op, cl)))
    r["nonpositive_price"] = any(r[k] is not None and r[k] <= 0 for k in (*PRICES, "listing_high", "listing_low"))
    r["bad_volume"] = r["volume"] is not None and (r["volume"] <= 0 or not float(r["volume"]).is_integer())
    r["extreme_pat_assets"] = abs(r["pat_assets"] or 0) >= 1
    r["extreme_open"] = abs(r["simple_io"] or 0) > 1
    r["extreme_intraday"] = abs(r["simple_oc"] or 0) > .5
    r["open_90pct"] = abs((r["simple_io"] or 0) - .9) <= 1e-9
    r["intraday_near_5pct"] = abs(abs(r["simple_oc"] or 0) - .05) <= .000100000001
    for name, (segment, gates) in COHORTS.items():
        r[name] = r["category"] == segment and all(r[k] for k in gates)
    return r


def attrition(rows):
    for name, (segment, gates) in COHORTS.items():
        sample = [r for r in rows if r["category"] == segment]
        for step in ("segment", *gates):
            before = len(sample)
            if step != "segment":
                sample = [r for r in sample if r[step]]
            yield dict(cohort=name, segment=segment, step=step, before=before,
                       excluded=before-len(sample), remaining=len(sample))


def groups(rows):
    for segment in sorted({r["category"] for r in rows}):
        group = [r for r in rows if r["category"] == segment]
        yield segment, "all", group
        for year in sorted({r["listing_year"] or 0 for r in group}):
            yield segment, year or "unknown", [r for r in group if (r["listing_year"] or 0) == year]


def availability(rows):
    for segment, year, sample in groups(rows):
        info = dict(segment=segment, listing_year=year, n=len(sample))
        yield info | {k: sum(not present(r[k]) for r in sample) for k in COVERAGE}


def joint_counts(rows):
    for segment, year, sample in groups(rows):
        screen = [r for r in sample if r["ipo"] and r["prices_ok"] and r["demand_ok"]]
        valid = [r for r in screen if r["dates_ok"] and r["ohlc_ok"]]
        joint = [r for r in valid if r["financials_ok"] and r["prior_period"]]
        yield dict(segment=segment, listing_year=year, n=len(sample),
                   positive_prices=sum(r["prices_ok"] for r in sample),
                   demand=sum(r["demand_ok"] for r in sample), screen=len(screen),
                   screen_fin=sum(r["financials_ok"] for r in screen),
                   screen_ex=sum(r["ex_anchor_ok"] for r in screen), valid=len(valid),
                   valid_positive_demand=sum(min(r["qib"], r["nii"], r["retail"]) > 0 for r in valid),
                   valid_ex=sum(r["ex_anchor_ok"] for r in valid), joint=len(joint),
                   joint_ex=sum(r["ex_anchor_ok"] for r in joint),
                   joint_five=sum(r["net_worth"] is not None and r["borrowing"] is not None for r in joint),
                   joint_controls=sum(positive(r["issue_size"]) and r["ofs_share"] is not None
                                      and present(r["pricing_method"]) and present(r["industry"]) for r in joint))


def distributions(rows):
    for segment, year, sample in groups(rows):
        if year != "all":
            continue
        for k in (*NUMERIC, "simple_io", "simple_oc", "simple_ic", "pat_assets", "pat_revenue", "ofs_share"):
            x = [r[k] for r in sample if r[k] is not None]
            cut = quantiles(x, n=100, method="inclusive") if len(x) > 1 else (x or [None]) * 99
            yield dict(segment=segment, variable=k, observed=len(x), missing=len(sample)-len(x),
                       zero=x.count(0), negative=sum(v < 0 for v in x), minimum=min(x, default=None),
                       p01=cut[0], median=cut[49], p99=cut[98], maximum=max(x, default=None))


def write_csv(path, records):
    records = iter(records)
    first = next(records)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(first), lineterminator="\n")
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(records)


def load_snapshot(db_path):
    """Return validated observations in memory without exporting identifiers."""
    with closing(connect_readonly(db_path)) as db:
        db.execute("BEGIN")
        audit = verify_snapshot(db)
        rows = [derive(dict(row)) for row in db.execute(QUERY)]
    core = [r for r in rows if r["core"]]
    if not core or len(rows) != audit["counts"]["issues"] or len({r["issue_id"] for r in rows}) != len(rows):
        raise ValueError("Expected one row per issue and a nonempty core")
    if any(r["category"] not in ("Mainboard", "SME") for r in rows):
        raise ValueError("Review unknown market segment before analysis")
    return rows, audit


def build(db_path, out):
    rows, audit = load_snapshot(db_path)
    core = [r for r in rows if r["core"]]
    audit["cohorts"] = {k: sum(r[k] for r in rows) for k in COHORTS}
    audit["identity_tests"] = sum(r["prices_ok"] for r in core)
    audit["max_identity_error"] = max((r["identity_error"] for r in core if r["prices_ok"]), default=None)
    audit["flags"] = {segment: {k: sum(r[k] for r in sample) for k in (
        "weekend", "long_lag", "stale", "range_conflict", "nonpositive_price", "bad_volume",
        "extreme_pat_assets", "extreme_open", "extreme_intraday", "open_90pct", "intraday_near_5pct")}
        for segment, year, sample in groups(core) if year == "all"}
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    write_csv(out / "issues.csv", rows)
    write_csv(out / "missing.csv", availability(core))
    write_csv(out / "joint.csv", joint_counts(core))
    write_csv(out / "distribution.csv", distributions(core))
    write_csv(out / "attrition.csv", attrition(rows))
    (out / "audit.json").write_text(json.dumps(audit, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="New private directory, preferably under data/")
    args = parser.parse_args()
    print(json.dumps(build(args.db, args.out)["cohorts"], sort_keys=True))


if __name__ == "__main__":
    main()
