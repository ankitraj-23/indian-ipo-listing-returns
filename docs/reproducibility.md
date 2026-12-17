# Reproduction guide

The published tables and figures are sufficient to rebuild the paper. Re-estimating the tables requires separate access to the vendor snapshot.

Run all commands from the repository root with Python 3.10 or newer.

## 1. Rebuild the paper

```bash
python -m pip install -r requirements-research.txt
python -m research.report
```

This reads [reports/tables/](../reports/tables) and writes `README.md`, `reports/research_report.md`, `reports/research_report.pdf` and nine figures in `reports/figures/`. The build runs without a database.

| Edit | To change |
| :--- | :--- |
| [reports/paper/research_report.src.md](../reports/paper/research_report.src.md) | Text of the paper |
| [reports/paper/readme.src.md](../reports/paper/readme.src.md) | Text of the README |
| [reports/paper/references.bib](../reports/paper/references.bib), [preamble.tex](../reports/paper/preamble.tex) | References and typesetting |
| [research/report.py](../research/report.py), [research/figures.py](../research/figures.py) | Table layouts, formatted values and figures |

Numbers appear in the text as `{{key}}` and are filled from the tables. The generated files should not be edited directly.

**External tools.** Use [Pandoc](https://pandoc.org) 3.11 to reproduce the published Markdown exactly. Other Pandoc 3 releases may format equations, tables and citations differently. The PDF also needs XeLaTeX with the `xcharter`, `libertinus-fonts`, `newunicodechar`, `titlesec`, `fancyhdr`, `caption`, `booktabs`, `makecell` and `placeins` packages from TeX Live. Use `--no-pdf` to skip LaTeX, and `--keep DIR` to save the intermediate files.

Two figures, `return_distributions.png` and `mainboard_sme_returns.png`, show full distributions and cannot be redrawn from summary tables. The build uses the published files.

## 2. Run the tests

```bash
python -m unittest discover -s tests
```

The test `test_generated_text_is_current` compares the Markdown byte for byte. If it fails, check `pandoc --version` and inspect the diff before replacing any published files.

Without the private snapshot, the four tests that read it are skipped. Without the research dependencies, the research test modules are skipped and the database tests still run.

To check the files intended for publication for broken links, private identifiers and local paths:

```bash
python -m research.check_publication
```

With `--db data/ipo.sqlite3`, the check also searches for issuer names, ISINs and internal identifiers from the snapshot. The PDF check uses `pdftotext` and `pdfinfo` from Poppler.

## 3. Re-estimate the tables

This section is for authorised users of the snapshot. Place it at `data/ipo.sqlite3`. It is opened read-only. The import revision must be the one recorded in [audit.json](../reports/tables/sample/audit.json), or the regressions stop.

Each command needs a new output directory. Keep them under the ignored `data/` directory, because the first writes an issue-level file.

```bash
export OPENBLAS_NUM_THREADS=1
python -m research.audit --db data/ipo.sqlite3
python -m research.dataset --db data/ipo.sqlite3 --out data/replica/sample
python -m research.descriptive --db data/ipo.sqlite3 --out data/replica/descriptive --figures data/replica/figures
python -m research.regressions --db data/ipo.sqlite3 --out data/replica/regressions
python -m research.robustness --db data/ipo.sqlite3 --out data/replica/robustness
python -m research.verify_results --db data/ipo.sqlite3 --results data/replica
```

The estimation commands include every 5,000-draw resampling analysis, with seed 20261217. `--smoke` runs the last two with 50 draws, and the verifier rejects such output.

`verify_results` compares all 40 tables and their metadata with the published versions, then recomputes the two paired slopes from source prices with separate code. The tolerances are in the [methodology](methodology.md#12-verification). With the original workbooks, `python -m research.audit --db data/ipo.sqlite3 --workbooks MANIFEST` also replays the import and compares every row.

## 4. Tested environment

| Component | Version |
| :--- | :--- |
| Python, SQLite | 3.14.10, 3.55.0 |
| NumPy, pandas, SciPy | 2.5.5, 2.3.3, 1.18.1 |
| Matplotlib, Pillow, openpyxl | 3.11.2, 13.0.0, 3.1.5 |
| Pandoc, XeTeX | 3.11, 0.999998 (TeX Live 2026) |

With these versions, repeated builds of the Markdown, PDF and figures are byte-identical. Other versions may change rounding in the last digits, figure rendering or line breaks.
