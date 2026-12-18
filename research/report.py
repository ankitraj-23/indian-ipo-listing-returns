"""Build the paper, its figures and the README from the published aggregate tables.

    python -m research.report            # figures, README, Markdown edition and PDF
    python -m research.report --no-pdf   # the same without LaTeX

No database is read. The text lives in reports/paper/research_report.src.md and readme.src.md.
Source conventions, resolved here so that every edition carries the same numbers:

    {{key}}                              a formatted value from values()
    : Caption {#tbl:id}                  the numbered table with that id from paper_tables()
    ![Caption](figures/x.png){#fig:id}   a numbered figure
    $$ ... $$ {#eq:id}                   a numbered equation, with $$ on separate lines
    # Heading {#sec:id}                  a numbered section, lettered after <!-- appendix -->
    @fig:id @tbl:id @eq:id @sec:id       cross-references
    [[path|label]]                       a repository file, relative in Markdown and a URL in the PDF
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pandas as pd

from . import figures

ROOT = Path(__file__).resolve().parents[1]
PAPER = Path("reports/paper")
REPO = "https://github.com/ankitraj-23/indian-ipo-listing-returns"
TITLE = "IPO Subscription and Listing-Day Returns in India"
AUTHOR = "Ankit Raj"
AFFILIATION = "Undergraduate research, Indian Institute of Technology Kanpur"
DATE = "December 2026"
EPOCH = "1797465600"  # 17 December 2026 UTC, so that rebuilt PDFs carry the same timestamps
LEGS = {"io": "Issue to open", "oc": "Open to close", "ic": "Issue to close", "gap": "Opening minus intraday"}
BANDS = {"discount": "Below issue price", "flat": "At issue price", "low": "Above 0% to 10%",
         "middle": "Above 10% to 25%", "high": "Above 25%"}


class BuildError(RuntimeError):
    pass


def load(root=ROOT):
    """Published tables as {directory: {name: frame}}."""
    return {folder.name: {p.stem: pd.read_csv(p, float_precision="round_trip") for p in sorted(folder.glob("*.csv"))}
            for folder in sorted((root / "reports/tables").iterdir()) if folder.is_dir()}


# Formatting. Values are rounded once, here.


def num(x, digits=2, sign=False):
    text = f"{x:{'+' if sign else ''},.{digits}f}"
    if float(text.replace(",", "")) == 0:
        text = text.lstrip("+-")
    return text.replace("-", "\N{MINUS SIGN}")


def bounds(r, digits=2, scale=1):
    return f"[{num(scale*r.low, digits)}, {num(scale*r.high, digits)}]"


def est(r, digits=2, scale=1):
    return f"{num(scale*r.estimate, digits)} {bounds(r, digits, scale)}"


def pvalue(p):
    return "<0.001" if p < .001 else f"{p:.3f}"


def percent(x, digits=1):
    return num(100*x, digits) + "%"


def one(frame, **keys):
    """The single row matching the keys. Anything else is an error rather than a silent choice."""
    for column, value in keys.items():
        frame = frame[frame[column] == value]
    if len(frame) != 1:
        raise BuildError(f"Expected one row for {keys}, found {len(frame)}")
    return frame.iloc[0]


def slopes(t, sample, leg, method="CR1"):
    return one(t["regressions"]["coefficients"], sample=sample, model="BT", scale="log", term="T", leg=leg, method=method)


def monthly(t, form, leg, method="CR1", sample="primary"):
    return one(t["robustness"]["slopes"], sample=sample, coverage="multi", form=form, term="T", leg=leg, method=method)


def mix_cases(t):
    """Composition tests in the order that separates selection from the change of QIB measure."""
    for label, sample, coverage, qib in (
            ("All primary listings, ordinary QIB", "primary", "full", "ordinary"),
            ("Both QIB measures available, ordinary QIB", "primary", "matched", "ordinary"),
            ("Both QIB measures available, QIB excluding anchors", "primary", "matched", "ex_anchor"),
            ("Excluding 2011, ordinary QIB", "primary_no2011", "full", "ordinary")):
        keys = dict(sample=sample, coverage=coverage)
        tests = [one(t["robustness"]["joint"], **keys, qib=qib, form="linear", leg="oc", method=m) for m in ("HC3", "CR1")]
        yield label, one(t["robustness"]["coverage"], **keys), *tests


def values(t):
    sample, desc, reg, rob = (t[k] for k in ("sample", "descriptive", "regressions", "robustness"))
    v = {}
    info = desc["samples"].set_index("sample")
    for key in ("broad", "joint", "primary", "primary_ex", "no_2011", "sme"):
        v["n."+key] = num(info.n[key], 0)
    core = sample["joint"].query("listing_year=='all'").set_index("segment").n
    v.update({"n.core": num(core.sum(), 0), "n.mainboard_core": num(core.Mainboard, 0), "n.sme_core": num(core.SME, 0)})
    cover = desc["coverage"].query("segment=='Mainboard'")
    early, late = cover[cover.year < 2011], cover[cover.year >= 2011]
    v.update({"n.early_valid": str(early.valid.sum()), "n.early_joint": str(early.joint.sum()),
              "n.late_valid": str(late.valid.sum()), "n.late_joint": str(late.joint.sum())})
    sme = info.loc["sme"]
    v.update({"sme.near5": str(sme.near_5), "sme.near5_share": percent(sme.near_5/sme.n, 0), "sme.open90": str(sme.open_90)})

    corporate = desc["corporate"].query("sample=='primary'").set_index("variable")["median"]
    v.update({"median.size": num(corporate.issue_size, 0), "median.ofs": percent(corporate.ofs_share, 0)})
    opening, intraday = (one(desc["returns"], sample="primary", variable="pp_"+leg) for leg in ("io", "oc"))
    v.update({"median.io": num(opening["median"]), "median.oc": num(intraday["median"]), "sd.oc": num(intraday.sd)})
    annual = one(desc["annual"], sample="primary", year=2011)
    v.update({"n.2011": str(annual.n), "y2011.extreme": str(annual.extreme_oc), "y2011.ss": percent(annual.ss_share_oc, 0)})
    quintile = desc["bootstrap"].query("sample=='primary' and rule=='pooled' and resampling=='month'")
    for leg in ("io", "oc"):
        r = one(quintile, group="Q5-Q1", leg=leg)
        v["spread."+leg] = f"{num(r.median_pp)} [{num(r.lower)}, {num(r.upper)}]"
    for group in ("1", "5"):
        for leg in ("io", "oc"):
            v[f"q{group}.{leg}"] = num(one(quintile, group=group, leg=leg).median_pp)

    for leg in LEGS:
        v["slope1."+leg] = num(slopes(t, "primary", leg).estimate, 5)
    for leg in ("io", "oc", "gap"):
        r = one(reg["iqr"], scale="pp", leg=leg, method="CR1")
        v.update({"pp."+leg: est(r), "pp1."+leg: num(r.estimate, 1), "pp1ci."+leg: bounds(r, 1)})
    v.update({"p25": num(r.p25, 1), "p75": num(r.p75, 1), "p25.full": num(r.p25, 4), "p75.full": num(r.p75, 4),
              "delta_t": num(r.delta_t, 4)})
    m = monthly(t, "month", "gap")
    v.update({"month.n": str(m.n), "month.months": str(m.months), "month.rank": str(m.covariance_rank),
              "month.lost": str(info.n.primary-m.n), "month.gap": est(m, 5), "month.gap.hc3": est(monthly(t, "month", "gap", "HC3"), 5)})
    for leg in ("io", "oc"):
        r = one(reg["nested"], sample="primary", base="B", expanded="BT", leg=leg, method="CR1")
        v.update({"r2."+leg: num(r.change, 4 if leg == "io" else 5), "r2base."+leg: num(r.r2_base, 3), "r2full."+leg: num(r.r2, 3)})
    v["no2011.oc"] = est(slopes(t, "no_2011", "oc"), 5)
    cases = [slopes(t, key, "gap") for key, _ in figures.SENSITIVITY if key != "within_month"]
    omitted = [slopes(t, f"omit_{y}", "gap") for y in range(2011, 2027)]
    v.update({"sens.low": num(min(c.estimate for c in cases), 3), "sens.high": num(max(c.estimate for c in cases), 3),
              "omit.low": num(min(c.estimate for c in omitted), 3), "omit.high": num(max(c.estimate for c in omitted), 3)})
    design = one(reg["designs"], sample="primary", model="BT", scale="log")
    v.update({"design.k": str(design["columns"]), "design.h": num(design.max_h), "design.vif": num(design.max_vif)})
    joint_rank = one(reg["fit"], sample="joint", model="BD", scale="log", leg="oc", method="CR1")
    v.update({"joint.rank": str(joint_rank.covariance_rank), "joint.k": str(joint_rank["columns"])})

    block = one(reg["family"], family="original", test="block", leg="oc", method="HC3")
    v["holm.hc3"] = pvalue(block.holm)
    v["holm.cr1"] = pvalue(one(reg["family"], family="original", test="block", leg="oc", method="CR1").holm)
    for window in ("all", "150_350"):
        r = one(reg["size_ranks"], window=window, group="difference", leg="oc")
        v["size1."+window] = num(r.rho, 3)
    for group in ("small", "large"):
        v["size.all."+group] = num(one(reg["size_ranks"], window="all", group=group, leg="oc").rho, 3)
    v["size.near5"] = percent(one(reg["size_counts"], window="all", group="small").near_5_share, 0)

    full, matched, ex_anchor, _ = mix_cases(t)
    v.update({"mix.full.cr1": pvalue(full[3].p), "mix.matched.cr1": pvalue(matched[3].p), "mix.ex.cr1": pvalue(ex_anchor[3].p),
              "mix.full.extreme": str(full[1].extreme), "mix.matched.n2011": str(matched[1].year_2011)})
    v["mix.lost"] = str(info.n.primary-info.n.primary_ex)
    v["mix.gap"] = pvalue(one(rob["joint"], sample="primary", coverage="full", qib="ordinary", form="linear", leg="gap", method="CR1").p)

    band = rob["reversal"].query("sample=='primary'").set_index("band")
    high, broad = band.loc["high"], one(rob["reversal"], sample="broad", band="high")
    v.update({"high.n": str(high.n), "high.loss": str(round(high.n*high.loss_rate)), "high.above": str(round(high.n*(1-high.full_rate))), "low.n": str(band.n.low),
              "low.full": str(round(band.n.low*band.full_rate.low)),
              "broad.high.n": str(broad.n), "broad.high.above": str(round(broad.n*(1-broad.full_rate)))})
    v["gap.median"] = est(one(rob["gaps"], sample="primary", statistic="median_oc"))
    v["gap.loss"] = est(one(rob["gaps"], sample="primary", statistic="loss_rate"), 1, 100)

    errors = rob["errors"].query("sample=='primary' and model=='plus_T'")
    words = "zero one two three four five six seven".split()
    for leg in ("io", "oc"):
        for base in ("controls", "mean"):
            a = errors[(errors.leg == leg) & (errors.base == base) & (errors.period != "pooled")]
            # Count years in which both errors fall against the same baseline.
            improved = (a.delta_mae < 0) & (a.delta_rmse < 0)
            v[f"years.{leg}.{base}"] = words[int(improved.sum())]
    folds = rob["folds"].query("sample=='primary'")
    v.update({"fold.first": str(folds.train.iloc[0]), "fold.test": num(folds.test.sum(), 0)})
    return v


def paper_tables(t):
    """Each table is (column alignment, header, rows). Cells are plain text."""
    desc, reg, rob = t["descriptive"], t["regressions"], t["robustness"]
    out = {}
    steps = {"segment": "Mainboard issues in the snapshot", "core": "Detailed IPO record available", "ipo": None,
             "prices_ok": "Positive issue, opening and closing prices", "demand_ok": "QIB, NII and retail subscription reported",
             "dates_ok": "Subscription opens, closes, then shares list",
             "ohlc_ok": "Open and close inside the reported daily range",
             "financials_ok": "Positive revenue and assets, profit reported", "prior_period": "Accounts end before subscription opens"}
    rows = []
    for r in t["sample"]["attrition"].query("cohort=='joint'").itertuples():
        if steps[r.step]:
            rows.append([steps[r.step], num(r.excluded, 0) if r.step != "segment" else "–", num(r.remaining, 0)])
    primary = one(desc["samples"], sample="primary").n
    rows.append(["Listed in 2011 or later (primary sample)", str(r.remaining-primary), str(primary)])
    out["sample"] = "lrr", ["Screen", "Removed", "Remaining"], rows

    rows = []
    for leg in ("io", "oc", "ic"):
        r = one(desc["returns"], sample="primary", variable="pp_"+leg)
        rows.append([LEGS[leg], *(num(r[k]) for k in ("mean", "p25", "median", "p75", "sd")), percent(r.positive), percent(r.negative)])
    out["returns"] = "lrrrrrrr", ["Return (%)", "Mean", "25th pct.", "Median", "75th pct.", "SD", "Positive", "Negative"], rows

    out["main"] = ("lrrr", ["Outcome", "Simple return, pp", "Log slope", "Log slope, HC3 interval"],
                   [[LEGS[leg], est(one(reg["iqr"], scale="pp", leg=leg, method="CR1")), est(slopes(t, "primary", leg), 5),
                     bounds(slopes(t, "primary", leg, "HC3"), 5)] for leg in LEGS])

    out["month"] = ("lrrr", ["Time controls", "Issue to open", "Open to close", "Opening minus intraday"],
                    [[label, *(est(monthly(t, form, leg), 4) for leg in ("io", "oc", "gap"))]
                     for form, label in (("year", "Listing year"), ("month", "Listing month"))])

    names = {("common", "io"): "Common shift, issue to open", ("common", "gap"): "Common shift, opening minus intraday",
             ("block", "io"): "Category block, issue to open", ("block", "oc"): "Category block, open to close"}
    rows = []
    family = reg["family"].query("family=='original'")
    for (test, leg), label in names.items():
        a, b = (one(family, test=test, leg=leg, method=m) for m in ("HC3", "CR1"))
        rows.append([label, str(a.n), num(a.wald_f), pvalue(a.holm), num(b.wald_f), pvalue(b.holm)])
    out["family"] = "lrrrrr", ["Test", "IPOs", "F, HC3", "Holm p", "F, clustered", "Holm p"], rows

    out["mix"] = ("lrrrrrr", ["Sample and QIB measure", "IPOs", "In 2011", "Extreme", "Added R²", "p, HC3", "p, clustered"],
                  [[label, str(c.n), str(c.year_2011), str(c.extreme), num(b.change, 4), pvalue(a.p), pvalue(b.p)]
                   for label, c, a, b in mix_cases(t)])

    rows = []
    for key, label in BANDS.items():
        r = one(rob["reversal"], sample="primary", band=key)
        rows.append([label, str(r.n), num(r.median_oc), num(r.median_ic), percent(r.loss_rate),
                     "–" if key == "flat" else percent(r.full_rate)])
    out["retracement"] = ("lrrrrr", ["Opening price relative to issue", "IPOs", "Median intraday (%)", "Median issue to close (%)",
                                     "Closed below open", "Back to or through issue"], rows)

    rows = []
    for leg in ("io", "oc"):
        a = rob["errors"].query("sample=='primary' and period=='pooled' and leg==@leg")
        base, full = one(a, base="mean", model="controls"), one(a, base="controls", model="plus_T")
        for label, mae, rmse in (("Historical mean", base.mae_base, base.rmse_base), ("Controls", full.mae_base, full.rmse_base),
                                 ("Controls and subscription", full.mae, full.rmse)):
            rows.append([LEGS[leg], label, num(mae, 4), num(rmse, 4)])
    out["validation"] = "llrr", ["Return", "Model", "MAE", "RMSE"], rows

    windows = {"all": "All sizes", "125_500": "₹125–500 crore", "150_350": "₹150–350 crore"}
    rows = []
    for key, label in windows.items():
        n = [one(reg["size_counts"], window=key, group=g).n for g in ("small", "large")]
        rho = [one(reg["size_ranks"], window=key, group=g, leg="oc") for g in ("small", "large", "difference")]
        rows.append([label, *map(str, n), num(rho[0].rho, 3), num(rho[1].rho, 3), f"{num(rho[2].rho, 3)} {bounds(rho[2], 3)}"])
    out["size"] = ("lrrrrr", ["Issue size", "IPOs ≤ ₹250 crore", "IPOs > ₹250 crore", "Correlation, smaller", "Correlation, larger", "Smaller minus larger"], rows)

    out["omit"] = ("rrrrr", ["Year omitted", "IPOs", "Issue to open", "Open to close", "Opening minus intraday"],
                   [[str(y), str(slopes(t, f"omit_{y}", "io").n), num(slopes(t, f"omit_{y}", "io").estimate, 4),
                     est(slopes(t, f"omit_{y}", "oc"), 4), est(slopes(t, f"omit_{y}", "gap"), 4)] for y in range(2011, 2027)])

    gap = one(rob["gaps"], sample="primary", statistic="median_oc")
    month = monthly(t, "month", "gap")
    pp = {leg: one(reg["iqr"], scale="pp", leg=leg, method="CR1") for leg in LEGS}
    out["readme"] = "lrrr", ["Quantity", "Estimate", "95% interval", "IPOs"], [
        ["Issue-to-open return, change in percentage points", num(pp["io"].estimate), bounds(pp["io"]), str(primary)],
        ["Open-to-close return, change in percentage points", num(pp["oc"].estimate), bounds(pp["oc"]), str(primary)],
        ["Paired difference, percentage points", num(pp["gap"].estimate), bounds(pp["gap"]), str(primary)],
        ["Paired log-return slope, listing-year controls", num(slopes(t, "primary", "gap").estimate, 5), bounds(slopes(t, "primary", "gap"), 5), str(primary)],
        ["Paired log-return slope, listing-month controls", num(month.estimate, 5), bounds(month, 5), str(month.n)],
        ["Median intraday return, premium above 25% minus positive premium up to 10%, percentage points", num(gap.estimate), bounds(gap), " and ".join(str(one(rob["reversal"], sample="primary", band=b).n) for b in ("high", "low"))],
    ]
    return out


# Rendering

PLACE = re.compile(r"\{\{([^{}]+)\}\}")
FIGURE = re.compile(r"^!\[(.*)\]\((\S+)\)\{#(fig:[\w-]+)([^}]*)\}$")
TABLE = re.compile(r"^: (.+) \{#tbl:([\w-]+)\}$")
EQUATION = re.compile(r"^\$\$\n(.*?)\n\$\$ \{#(eq:[\w-]+)\}$", re.S | re.M)
HEADING = re.compile(r"^(#{1,2}) (.+?)(?: \{(?:#(sec:[\w-]+))?(-)?\})?$")
REFERENCE = re.compile(r"@(fig|tbl|eq|sec):([\w-]+)")
LINK = re.compile(r"\[\[([^\]|]+)\|([^\]]+)\]\]")
WORDS = {"fig": "Figure", "tbl": "Table", "sec": "Section"}


def fill(text, v):
    def value(m):
        if m.group(1) not in v:
            raise BuildError(f"Unknown value {m.group(1)}")
        return v[m.group(1)]
    return PLACE.sub(value, re.sub(r"<!--(?! appendix).*?-->\n?", "", text, flags=re.S))


def pipe_table(table):
    align, header, rows = table
    rule = ["---:" if a == "r" else ":---" for a in align]
    return "\n".join("| " + " | ".join(cells) + " |" for cells in (header, rule, *rows))


def tex(text):
    return re.sub(r"([%&#_$])", r"\\\1", text)


def latex_table(table, caption, label):
    align, header, rows = table
    wrap = "X" if max(len(r[0]) for r in rows) > 45 else "l"
    spec = "@{}" + (">{\\raggedright\\arraybackslash}X" if wrap == "X" else "l" if align[0] == "l" else "r") + align[1:] + "@{}"
    # Headers may break over lines. Numbers never do.
    heads = [tex(header[0])] + [f"\\makecell[b{a}]{{{breaks(tex(h))}}}" for a, h in zip(align[1:], header[1:])]
    lines = [" & ".join(heads), *(" & ".join(map(tex, r)) for r in rows)]
    env, width = ("tabularx", "{\\linewidth}") if wrap == "X" else ("tabular", "")
    body = lines[0] + " \\\\\n\\midrule\n" + " \\\\\n".join(lines[1:]) + " \\\\"
    return (f"\\begin{{table}}[!htbp]\n\\centering\\small\n\\caption{{{tex(caption)}}}\\label{{tbl:{label}}}\n"
            f"\\begin{{{env}}}{width}{{{spec}}}\n\\toprule\n{body}\n\\bottomrule\n\\end{{{env}}}\n\\end{{table}}")


def breaks(text, width=14):
    lines = [""]
    for word in text.split():
        if lines[-1] and len(lines[-1]) + 1 + len(word) > width:
            lines.append("")
        lines[-1] = (lines[-1] + " " + word).strip()
    return "\\\\".join(lines)


def label_numbers(text):
    """Numbers in document order, matching the LaTeX counters."""
    found, count, section, appendix = {}, {"fig": 0, "tbl": 0}, [0, 0], False
    headings = {}
    for i, line in enumerate(text.split("\n")):
        if line == "<!-- appendix -->":
            appendix, section = True, [0, 0]
        for kind, pattern, group in (("fig", FIGURE, 3), ("tbl", TABLE, 2)):
            if m := pattern.match(line):
                count[kind] += 1
                found[kind + ":" + m.group(group).removeprefix(kind+":")] = str(count[kind])
        if (m := HEADING.match(line)) and not m.group(4):
            section = [section[0]+1, 0] if len(m.group(1)) == 1 else [section[0], section[1]+1]
            first = chr(64+section[0]) if appendix else str(section[0])
            number = first if len(m.group(1)) == 1 else f"{first}.{section[1]}"
            headings[i] = number
            if m.group(3):
                found[m.group(3)] = number
    found.update({m.group(2): str(i) for i, m in enumerate(EQUATION.finditer(text), 1)})
    return found, headings


def render(text, tables, latex, root=ROOT):
    numbers, headings = label_numbers(text)
    out = []
    for i, line in enumerate(text.split("\n")):
        if line == "<!-- appendix -->":
            line = "\\appendix" if latex else ""
        elif m := FIGURE.match(line):
            caption, path, label, _ = m.groups()
            if not (root / "reports" / path).exists():
                raise BuildError(f"Missing figure {path}")
            line = (f"![{caption}]({Path(path).stem}){{#{label} width=100%}}" if latex
                    else f"![{WORDS['fig']} {numbers[label]}]({path})\n\n*Figure {numbers[label]}. {caption}*")
        elif m := TABLE.match(line):
            caption, label = m.groups()
            line = ("```{=latex}\n" + latex_table(tables[label], caption, label) + "\n```" if latex
                    else f"**Table {numbers['tbl:'+label]}.** {caption}\n\n{pipe_table(tables[label])}")
        elif not latex and (m := HEADING.match(line)):
            line = f"{m.group(1)} {headings[i]+'. ' if i in headings else ''}{m.group(2)}"
        out.append(line)
    text = "\n".join(out)
    if latex:
        text = EQUATION.sub(lambda m: f"\\begin{{equation}}\\label{{{m.group(2)}}}\n{m.group(1)}\n\\end{{equation}}", text)
    else:
        text = EQUATION.sub(lambda m: f"$$\n{m.group(1)} \\tag{{{numbers[m.group(2)]}}}\n$$", text)

    def reference(m):
        key = m.group(1) + ":" + m.group(2)
        if key not in numbers:
            raise BuildError(f"Undefined reference {key}")
        word = WORDS.get(m.group(1))
        if m.group(1) == "sec" and numbers[key].isalpha():
            word = "Appendix"
        if latex:  # a backslash and space is a fixed space in both pandoc Markdown and LaTeX
            return f"{word}\\ \\ref{{{key}}}" if word else f"equation\\ \\eqref{{{key}}}"
        return f"{word} {numbers[key]}" if word else f"equation ({numbers[key]})"
    text = REFERENCE.sub(reference, text)

    def link(m):
        path, label = m.groups()
        if not (root / path).exists():
            raise BuildError(f"Missing linked file {path}")
        if latex:
            return f"[{label}]({REPO}/{'tree' if (root/path).is_dir() else 'blob'}/main/{path})"
        return f"[{label}]({os.path.relpath(path, 'reports')})"
    return LINK.sub(link, text)


def run(command, **kwargs):
    if not shutil.which(command[0]):
        raise BuildError(f"{command[0]} is not installed. See docs/reproducibility.md")
    r = subprocess.run(command, capture_output=True, text=True, **kwargs)
    if r.returncode:
        raise BuildError(f"{command[0]} failed\n{r.stdout[-3000:]}\n{r.stderr[-2000:]}")
    return r.stdout


def markdown(text, abstract, root, out):
    body = run(["pandoc", "-f", "markdown-implicit_figures", "-t", "gfm", "--wrap=none", "--citeproc",
                f"--bibliography={root/PAPER/'references.bib'}", "--shift-heading-level-by=1"], input=text)
    out.write_text(f"# {TITLE}\n\n{AUTHOR}. {AFFILIATION}. {DATE}.\n\n[PDF edition](research_report.pdf)\n\n"
                   f"**Abstract.** {abstract}\n\n{body.rstrip()}\n", encoding="utf-8")


def typeset(text, abstract, root, tmp, out):
    meta = {"title": TITLE, "author": AUTHOR, "date": f"{AFFILIATION}\\\n{DATE}", "abstract": abstract,
            "link-citations": True, "lang": "en-GB"}
    (tmp / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    (tmp / "paper.md").write_text(text, encoding="utf-8")
    run(["pandoc", "paper.md", "-f", "markdown", "-t", "latex", "--standalone", "--citeproc",
         f"--bibliography={root/PAPER/'references.bib'}", "--metadata-file=meta.json",
         f"--include-in-header={root/PAPER/'preamble.tex'}", "-V", "documentclass=article", "-V", "fontsize=11pt",
         "-V", "papersize=a4", "-V", "geometry=margin=25mm", "-V", "numbersections", "-V", "colorlinks=true",
         "-V", "linkcolor=blue!45!black", "-V", "citecolor=blue!45!black", "-V", "urlcolor=blue!45!black",
         "-o", "paper.tex"], cwd=tmp)
    env = dict(os.environ, SOURCE_DATE_EPOCH=EPOCH, FORCE_SOURCE_DATE="1")
    for _ in range(3):  # cross-references settle on the third pass
        run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", "paper.tex"], cwd=tmp, env=env)
    log = (tmp / "paper.log").read_text(errors="replace")
    shutil.copyfile(tmp / "paper.pdf", out)
    return [line for line in log.splitlines() if re.search(r"Warning.*undefined|Overfull|Missing character", line)]


def paper_text(v, tables, latex, root=ROOT):
    """Body and abstract of the paper for one output format."""
    source = fill((root / PAPER / "research_report.src.md").read_text(encoding="utf-8"), v)
    abstract, body = re.fullmatch(r"\s*# Abstract\n(.*?)\n(# .*)", source, re.S).groups()
    return render(body, tables, latex, root), abstract.strip()


def build(root=ROOT, pdf=True, keep=None):
    t = load(root)
    v, tables = values(t), paper_tables(t)
    readme = fill((root / PAPER / "readme.src.md").read_text(encoding="utf-8"), v)
    for distribution in figures.DISTRIBUTION_FIGURES:
        if not (root / "reports/figures" / f"{distribution.__name__}.png").exists():
            raise BuildError(f"{distribution.__name__}.png needs research.descriptive --figures and the private data")
    with tempfile.TemporaryDirectory(prefix="ipo-report-") as folder:
        tmp = Path(folder)
        figures.save(figures.TABLE_FIGURES, t, root / "reports/figures", vector=tmp if pdf else None)
        readme = re.sub(TABLE.pattern, lambda m: pipe_table(tables[m.group(2)]), readme, flags=re.M)
        (root / "README.md").write_text(readme, encoding="utf-8")
        markdown(*paper_text(v, tables, False, root), root, root / "reports/research_report.md")
        warnings = []
        if pdf:
            for distribution in figures.DISTRIBUTION_FIGURES:
                shutil.copy(root / "reports/figures" / f"{distribution.__name__}.png", tmp)
            warnings = typeset(*paper_text(v, tables, True, root), root, tmp, root / "reports/research_report.pdf")
        if keep:
            keep.mkdir(parents=True, exist_ok=True)
            for path in tmp.glob("paper.*"):
                shutil.copy(path, keep)
    return warnings


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--no-pdf", action="store_true", help="Skip LaTeX and build the figures, README and Markdown edition")
    parser.add_argument("--keep", type=Path, help="Copy the intermediate LaTeX files to this directory")
    args = parser.parse_args()
    try:
        for warning in build(pdf=not args.no_pdf, keep=args.keep):
            print("LaTeX:", warning)
    except BuildError as error:
        raise SystemExit(f"Build failed: {error}")
