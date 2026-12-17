"""Figures for the paper, README and diagnostics.

Every figure except the two return distributions is drawn from the published aggregate tables.
No figure marks an individual listing.
"""

import matplotlib

matplotlib.use("Agg")

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import PercentFormatter

INK = "#222222"
GRAY = "#6b6b6b"
GRID = "#e4e4e4"
OPENING = "#0072B2"
INTRADAY = "#D55E00"
CLOSE = "#7a5195"
STYLE = {
    "font.family": "DejaVu Sans", "font.size": 8.5, "axes.titlesize": 9, "axes.labelsize": 8.5,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8, "legend.frameon": False,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#555555",
    "axes.linewidth": .7, "axes.axisbelow": True, "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": "#444444", "ytick.color": "#444444", "axes.titlelocation": "left",
    "pdf.fonttype": 42, "savefig.facecolor": "white",
}
WIDTH = 6.3  # inches, the text width of the paper
LEGS = (("io", "Issue to open", OPENING), ("oc", "Open to close", INTRADAY))


def panels(count=1, height=2.8, **kwargs):
    fig, axes = plt.subplots(1, count, figsize=(WIDTH, height), squeeze=False, layout="constrained", **kwargs)
    return fig, axes[0]


def grid(ax, axis="y"):
    ax.grid(axis=axis, color=GRID, lw=.6)


def zero(ax, vertical=False):
    (ax.axvline if vertical else ax.axhline)(0, color="#444444", lw=.9, zorder=1)


def interval(ax, low, point, high, y, color, marker="o", label=None):
    ax.hlines(y, low, high, color=color, lw=1.8, zorder=2)
    ax.scatter(point, y, color=color, s=24, marker=marker, label=label, zorder=3)


def years(ax, values):
    ax.set_xticks(values, [f"{y % 100:02}" + ("*" if y == 2026 else "") for y in values])
    ax.set_xlabel("Listing year (* partial)")


# Figures in the paper


def opening_vs_intraday(t):
    d = t["regressions"]["iqr"].query("scale=='pp' and method=='CR1'").set_index("leg")
    rows = [("io", "Issue to open", OPENING), ("oc", "Open to close", INTRADAY),
            ("gap", "Paired difference", INK)]
    fig, (ax,) = panels(height=2.0)
    grid(ax, "x")
    zero(ax, True)
    for y, (leg, label, color) in zip((2, 1, 0), rows):
        r = d.loc[leg]
        interval(ax, r.low, r.estimate, r.high, y, color)
        text = f"{r.estimate:.1f}  [{r.low:.1f}, {r.high:.1f}]".replace("-", "\N{MINUS SIGN}")
        ax.text(51, y, text, va="center", fontsize=8, color=color)
    ax.set_yticks((2, 1, 0), [r[1] for r in rows])
    ax.set_ylim(-.6, 2.6)
    ax.set_xlim(-4, 68)
    ax.set_xticks(range(0, 51, 10))
    ax.set_xlabel("Change in fitted simple return, 25th to 75th percentile of subscription\n(percentage points, 95% interval)")
    return fig


def subscription_quintiles(t):
    d = t["descriptive"]["bootstrap"].query("sample=='primary' and rule=='pooled' and resampling=='month'")
    fig, axes = panels(2, 2.6, sharey=True)
    for ax, (leg, label, color) in zip(axes, LEGS):
        a = d[(d.leg == leg) & (d.group != "Q5-Q1")]
        x = np.arange(1, 6)
        grid(ax)
        zero(ax)
        ax.vlines(x, a.lower, a.upper, color=color, lw=1.8)
        ax.scatter(x, a.median_pp, color=color, s=24, zorder=3)
        ax.set_xticks(x, ["1\nlowest", "2", "3", "4", "5\nhighest"])
        ax.set_xlabel("Subscription quintile")
        ax.set_title(label)
    axes[0].set_ylabel("Median simple return (%)")
    return fig


SENSITIVITY = (
    ("primary", "Primary sample"), ("within_month", "Within listing month"),
    ("no_2011", "Excluding 2011"), ("modern_joint", "From 2020"), ("no_2026", "Excluding 2026"),
    ("primary_ex", "Both QIB measures available"), ("no_finance", "Excluding financial firms"),
    ("industry", "Industry indicators added"),
)


def sensitivity_rows(t):
    """Clustered subscription slopes by sample, adding the within-month fit from its own table."""
    a = t["regressions"]["coefficients"].query("model=='BT' and scale=='log' and term=='T' and method=='CR1'")
    b = t["robustness"]["slopes"].query(
        "sample=='primary' and coverage=='multi' and form=='month' and term=='T' and method=='CR1'")
    for key, label in SENSITIVITY:
        rows = b if key == "within_month" else a[a["sample"] == key]
        yield label, rows.set_index("leg")


def slope_sensitivity(t):
    cases = list(sensitivity_rows(t))
    fig, (ax,) = panels(height=3.7)
    grid(ax, "x")
    zero(ax, True)
    y = np.arange(len(cases))[::-1]
    for leg, label, color, marker, shift in (
            ("io", "Issue to open", OPENING, "o", .22), ("oc", "Open to close", INTRADAY, "s", 0),
            ("gap", "Paired difference", INK, "D", -.22)):
        r = [rows.loc[leg] for _, rows in cases]
        interval(ax, [x.low for x in r], [x.estimate for x in r], [x.high for x in r], y+shift, color, marker, label)
    ax.set_yticks(y, [f"{label} ({rows.n.iloc[0]})" for label, rows in cases])
    ax.set_xlabel("Change in log return per unit of ln(1 + total subscription), 95% interval")
    fig.legend(*ax.get_legend_handles_labels(), loc="outside lower center", ncol=3)
    return fig


def annual_validation(t):
    d = t["robustness"]["errors"].query("sample=='primary' and model=='plus_T' and period!='pooled'")
    fig, axes = panels(2, 2.9, sharey=True)
    for ax, (leg, label, _) in zip(axes, LEGS):
        grid(ax)
        zero(ax)
        for base, name, color, shift in (("controls", "Against controls", OPENING, -.19),
                                         ("mean", "Against historical mean", "#9a9a9a", .19)):
            a = d[(d.leg == leg) & (d.base == base)]
            x = a.period.astype(int).to_numpy()
            ax.bar(x+shift, a.delta_rmse, width=.36, color=color, label=name)
        years(ax, x)
        ax.set_title(label)
    axes[0].set_ylabel("Change in RMSE from adding\nsubscription (log units)")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncol=2)
    return fig


# Diagnostics


def coverage_by_year(t):
    d = t["descriptive"]["coverage"].query("segment=='Mainboard'")
    fig, (ax,) = panels(height=2.7)
    grid(ax)
    # Overlaid bars. Each shorter bar is a subset of the one behind it.
    ax.bar(d.year, d.core, color="#c9c9c9", label="Fails price, demand or date screens")
    ax.bar(d.year, d.valid, color="#9cc7e0", label="Passes, without eligible financials")
    ax.bar(d.year, d.joint, color=OPENING, label="Passes, with eligible financials")
    years(ax, d.year)
    ax.set_ylabel("Mainboard IPOs")
    ax.legend(loc="upper left")
    return fig


def subscription_deciles(t):
    d = t["descriptive"]["deciles"].query("sample=='primary'")
    fig, axes = panels(2, 2.7)
    ticks = [1, 3, 10, 30, 100]
    for ax, (leg, label, color) in zip(axes, LEGS):
        x = np.log1p(d.total_median)
        grid(ax)
        zero(ax)
        ax.fill_between(x, d[leg+"_p10"], d[leg+"_p90"], color=color, alpha=.18, lw=0)
        ax.plot(x, d[leg+"_median"], "o-", color=color, ms=4, lw=1.4)
        ax.set_xticks(np.log1p(ticks), [f"{v}×" for v in ticks])
        ax.set_xlabel("Median subscription in decile")
        ax.set_title(label)
    axes[0].set_ylabel("Simple return (%)")
    return fig


def demand_correlations(t):
    d = t["descriptive"]["correlations"].query("sample=='primary' and block=='paired_ex'")
    names = {"total": "Total", "qib": "QIB", "qib_ex_anchor": "QIB ex-anchor", "nii": "NII", "retail": "Retail"}
    fields = list(names)
    cmap = LinearSegmentedColormap.from_list("blues", ["#f2f7fb", "#9cc7e0", "#0072B2", "#003f66"])
    fig, axes = panels(2, 3.1)
    for ax, method, title in zip(axes, ("spearman", "pearson_log1p"), ("Spearman", "Pearson on ln(1 + multiple)")):
        matrix = np.eye(len(fields))
        for r in d[(d.method == method) & d.other.isin(fields)].itertuples():
            i, j = fields.index(r.demand), fields.index(r.other)
            matrix[i, j] = matrix[j, i] = r.correlation
        ax.imshow(matrix, cmap=cmap, vmin=0, vmax=1)
        for (i, j), v in np.ndenumerate(matrix):
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7.5, color="white" if v > .7 else INK)
        ax.set_xticks(range(5), names.values(), rotation=35, ha="right")
        ax.set_yticks(range(5), names.values())
        ax.set_title(title)
    return fig


def investor_profiles(t):
    a = t["descriptive"]["profiles"].query("sample=='primary' and band=='all'").set_index("profile")
    names = {"HH": "High QIB, high retail", "HL": "High QIB, low retail",
             "LH": "Low QIB, high retail", "LL": "Low QIB, low retail"}
    a = a.loc[list(names)]
    y = np.arange(4)[::-1]
    fig, axes = panels(2, 2.4, sharey=True)
    for ax, (leg, label, color) in zip(axes, LEGS):
        grid(ax, "x")
        zero(ax, True)
        interval(ax, a[leg+"_p10"], a[leg+"_median"], a[leg+"_p90"], y, color)
        ax.set_xlabel("Simple return (%)")
        ax.set_title(label)
    axes[0].set_yticks(y, [f"{name} ({n})" for name, n in zip(names.values(), a.n)])
    return fig


def annual_correlations(t):
    a = t["descriptive"]["annual"].query("sample=='broad'")
    fig, (ax,) = panels(height=2.7)
    grid(ax)
    zero(ax)
    for (leg, label, color), marker in zip(LEGS, "os"):
        ax.plot(a.year, a["total_"+leg], marker+"-", color=color, ms=4, lw=1.4, label=label)
    years(ax, a.year)
    ax.set_ylim(-.45, 1.05)
    for r in a.itertuples():
        ax.text(r.year, -.42, r.n, ha="center", color=GRAY, fontsize=7)
    ax.set_ylabel("Spearman correlation with\ntotal subscription")
    ax.legend(loc="upper left", ncol=2)
    return fig


def cdf(ax, x, label, color, style="-"):
    # A regular grid over the full support, so no plotted vertex corresponds to one listing.
    points = np.linspace(np.floor(x.min())-1, np.ceil(x.max())+1, 1500)
    ax.plot(points, np.searchsorted(np.sort(x), points, side="right") / len(x),
            style, lw=1.5, color=color, label=label)
    ax.yaxis.set_major_formatter(PercentFormatter(1))


def return_distributions(groups):
    p = groups["primary"]
    fig, axes = panels(2, 2.9, sharey=True)
    for ax in axes:
        grid(ax)
        zero(ax, True)
        for field, label, color, style in (("pp_io", "Issue to open", OPENING, "-"),
                                           ("pp_oc", "Open to close", INTRADAY, "--"),
                                           ("pp_ic", "Issue to close", CLOSE, ":")):
            cdf(ax, p[field], label, color, style)
        ax.set_xlabel("Simple return (%)")
    axes[0].set_title("Full range")
    axes[1].set_title("Between −20% and +40%")
    axes[1].set_xlim(-20, 40)
    axes[0].set_ylabel("Share of IPOs at or below")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncol=3)
    return fig


def mainboard_sme_returns(groups):
    fig, axes = panels(2, 2.9, sharey=True)
    for ax, (leg, label, _), limits in zip(axes, LEGS, ((-30, 150), (-10, 10))):
        grid(ax)
        for name, title, color, style in (("broad", "Mainboard", OPENING, "-"), ("sme", "SME", INTRADAY, "--")):
            cdf(ax, groups[name]["pp_"+leg], f"{title} ({len(groups[name])})", color, style)
        ax.set_xlim(*limits)
        ax.set_xlabel("Simple return (%)")
        ax.set_title(label)
    axes[0].axvline(90, color=GRAY, lw=.8, ls=":")
    for v in (-5, 5):
        axes[1].axvline(v, color=GRAY, lw=.8, ls=":")
    axes[0].set_ylabel("Share of IPOs at or below")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncol=2)
    return fig


TABLE_FIGURES = (opening_vs_intraday, subscription_quintiles, slope_sensitivity, annual_validation,
                 coverage_by_year, subscription_deciles, demand_correlations, investor_profiles,
                 annual_correlations)
DISTRIBUTION_FIGURES = (return_distributions, mainboard_sme_returns)


def save(functions, data, out, vector=None):
    """Write each figure as PNG, and as a PDF for typesetting when a vector directory is given."""
    out.mkdir(parents=True, exist_ok=True)
    with plt.rc_context(STYLE):
        for draw in functions:
            fig = draw(data)
            fig.savefig(out / f"{draw.__name__}.png", dpi=220, metadata={"Software": None})
            if vector:
                fig.savefig(vector / f"{draw.__name__}.pdf",
                            metadata=dict.fromkeys(("CreationDate", "ModDate", "Creator", "Producer")))
            plt.close(fig)


def distribution_figures(groups, out):
    save(DISTRIBUTION_FIGURES, groups, out)
