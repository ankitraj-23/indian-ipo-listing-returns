"""Agreement between the published tables and the paper, plus link and privacy checks."""

import csv
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

if any(find_spec(k) is None for k in ("numpy", "pandas", "scipy", "matplotlib", "PIL")):
    raise unittest.SkipTest("Install requirements-research.txt to run the research checks")

from research import check_publication as check
from research import figures, report

ROOT = report.ROOT
EDITIONS = {"README.md": ROOT / "README.md", "Markdown edition": ROOT / "reports/research_report.md"}


def row(table, **keys):
    """One table row read without pandas or the report code."""
    with (ROOT / "reports/tables" / table).open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if all(r[k] == v for k, v in keys.items())]
    assert len(rows) == 1, (table, keys, len(rows))
    return rows[0]


def shown(r, digits, fields=("estimate", "low", "high")):
    return [f"{float(r[k]):.{digits}f}".replace("-", "\N{MINUS SIGN}") for k in fields]


class ReportedValues(unittest.TestCase):
    def headline(self):
        for leg in ("io", "oc", "gap"):
            yield shown(row("regressions/iqr.csv", scale="pp", leg=leg, method="CR1"), 2)
        yield shown(row("regressions/coefficients.csv", sample="primary", model="BT", scale="log", leg="gap",
                        method="CR1", term="T"), 5)
        yield shown(row("robustness/slopes.csv", sample="primary", coverage="multi", form="month", leg="gap",
                        method="CR1", term="T"), 5)
        yield shown(row("robustness/gaps.csv", sample="primary", statistic="median_oc"), 2)

    def test_editions_match_tables(self):
        texts = {name: path.read_text(encoding="utf-8") for name, path in EDITIONS.items()}
        if shutil.which("pdftotext"):
            texts["PDF"] = check.text_of(ROOT / "reports/research_report.pdf")
        for name, text in texts.items():
            text = re.sub(r"[\s|]+", " ", text.replace("\\", ""))
            for estimate, low, high in self.headline():
                with self.subTest(edition=name, estimate=estimate):
                    self.assertTrue(f"{estimate} [{low}, {high}]" in text)

    def test_generated_text_is_current(self):
        tables = report.load()
        values, formatted = report.values(tables), report.paper_tables(tables)
        source = (ROOT / report.PAPER / "readme.src.md").read_text(encoding="utf-8")
        expected = re.sub(report.TABLE.pattern, lambda m: report.pipe_table(formatted[m.group(2)]),
                          report.fill(source, values), flags=re.M)
        self.assertEqual(EDITIONS["README.md"].read_text(encoding="utf-8"), expected)
        if not shutil.which("pandoc"):
            self.skipTest("Pandoc is needed to rebuild the Markdown edition")
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "paper.md"
            report.markdown(*report.paper_text(values, formatted, latex=False), ROOT, out)
            self.assertEqual(out.read_text(encoding="utf-8"), EDITIONS["Markdown edition"].read_text(encoding="utf-8"))

    def test_unknown_values_and_references_stop_the_build(self):
        for call in (lambda: report.fill("{{no.such.value}}", {}), lambda: report.render("@tbl:none", {}, False),
                     lambda: report.render("[[no/such/file|x]]", {}, True)):
            with self.assertRaises(report.BuildError):
                call()

    def test_years_improving_on_both_metrics(self):
        values = report.values(report.load())
        # MAE and RMSE individually beat the mean twice, together only in 2023.
        self.assertEqual(values["years.oc.mean"], "one")
        self.assertEqual(values["years.oc.controls"], "four")
        self.assertEqual(values["years.io.mean"], "six")
        self.assertEqual(values["years.io.controls"], "seven")

    def test_formatting(self):
        self.assertEqual(report.num(-.004), "0.00")
        self.assertEqual(report.num(-1234.5, 1), "\N{MINUS SIGN}1,234.5")
        self.assertEqual(report.pvalue(1e-9), "<0.001")


class Files(unittest.TestCase):
    def test_figures_and_commands(self):
        names = {f.__name__ + ".png" for f in (*figures.TABLE_FIGURES, *figures.DISTRIBUTION_FIGURES)}
        self.assertEqual({p.name for p in (ROOT / "reports/figures").iterdir()}, names)
        for module in ("audit", "dataset", "descriptive", "regressions", "robustness", "verify_results", "report",
                       "check_publication"):
            with self.subTest(module=module):
                subprocess.run([sys.executable, "-m", "research." + module, "--help"], cwd=ROOT, check=True, capture_output=True)

    def test_public_files_are_clean(self):
        self.assertEqual(list(check.problems()), [])

    def test_private_content_is_detected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "a.md").write_text("See [x](missing.md) and " + "/ho" + "me/someone/file")
            (root / "b.csv").write_text("isin,total\nX,1\n")
            (root / "c.sqlite3").write_text("")
            found = " ".join(check.problems(root))
        for message in ("missing link", "local path", "issue-level columns", "private file type"):
            self.assertIn(message, found)
