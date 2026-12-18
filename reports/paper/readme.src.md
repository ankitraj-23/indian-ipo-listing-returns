<!-- Text of README.md. Rebuild with: python -m research.report -->
# IPO subscription and listing-day returns in India

Of the {{high.n}} IPOs that opened more than 25% above their issue price, {{high.loss}} closed below the open. All {{high.above}} still closed above the issue price. For an investor who bought at the open, a reported listing gain could mean a loss.

I examined how subscription related to returns before and after the open across {{n.primary}} Indian Mainboard IPOs. At the 75th percentile of subscription, the fitted opening premium was {{pp1.io}} percentage points higher than at the 25th. The corresponding difference from open to close was {{pp1.oc}} points.

**[Read the paper (PDF)](reports/research_report.pdf)** · [Markdown edition](reports/research_report.md) · [Methodology](docs/methodology.md) · [Reproduction guide](docs/reproducibility.md)

![Change in fitted simple return for an interquartile increase in subscription. Issue to open {{pp1.io}} percentage points, open to close {{pp1.oc}}, paired difference {{pp1.gap}}, with 95% intervals.](reports/figures/opening_vs_intraday.png)

*Fitted change when total subscription rises from {{p25}} to {{p75}} times, holding issue size, offer-for-sale share, assets, profitability and listing year fixed. Bars are 95% intervals clustered by listing month.*

## Results

: Main estimates {#tbl:readme}

The gap between the opening and intraday slopes changed little when I compared IPOs listed in the same month. The interval for the intraday difference includes zero and extends to nearly three percentage points. In a separate model that omits total subscription, bids by investor category jointly explain some variation in intraday returns.

For each year from 2020 through October 2026, I fitted the models on earlier years. Adding subscription to the controls reduced both measures of opening error every year. Across all {{fold.test}} listings, the historical mean gave the smallest intraday errors.

## Data and method

I combined 30 overlapping workbooks from a commercial data provider. Of {{n.mainboard_core}} Mainboard IPOs with detailed records, {{n.broad}} passed the price, subscription and date checks. Financial statements were usable for {{n.joint}} of them. Only {{n.early_joint}} of {{n.early_valid}} listings before 2011 had the required accounts, so the main analysis covers {{n.primary}} listings from 2011 to October 2026. The paper reports SME listings separately.

Subscription measures shares bid for relative to shares offered. I used ln(1 + total subscription) in both regressions and estimated the gap by subtracting each IPO’s intraday return from its opening return before fitting the same model. The estimates in the table are rounded separately.

## Interpretation

Market sentiment could drive both bids and opening prices. An error in the reported open also moves the two returns in opposite directions. I had already examined the evaluation years, and the snapshot gives no reliable publication dates for the inputs. These comparisons therefore tell us little about the profits a trader could have earned in real time.

## Quick start

Python 3.10 or newer is required. The demo builds a small database from synthetic workbooks and needs no vendor data.

```bash
git clone https://github.com/ankitraj-23/indian-ipo-listing-returns.git
cd indian-ipo-listing-returns
python -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt
python examples/make_demo.py
python -m ipo_db build --manifest data/demo/manifest.json --db data/demo.sqlite3
python -m ipo_db import-lockin --db data/demo.sqlite3 --manifest data/demo/lockin/manifest.json
python -m examples.query
```

The [database guide](docs/DATABASE_GUIDE.md) covers queries, imports, the optional lock-in workflow and common errors.

## Rebuild the paper

Install Pandoc 3 for the Markdown edition. The PDF also requires XeLaTeX and the [listed fonts and packages](docs/reproducibility.md). The build reads the aggregate tables, redraws nine figures and reuses two published distribution plots. It runs without the database.

```bash
python -m pip install -r requirements-research.txt
python -m research.report            # add --no-pdf to skip LaTeX
python -m unittest discover -s tests
```

The vendor snapshot is excluded from the repository. The [reproduction guide](docs/reproducibility.md) explains how to re-estimate the tables with access to it.

## Repository

| Path | Contents |
| :--- | :--- |
| [reports/](reports) | Paper, figures and aggregate tables. The text is edited in [reports/paper/](reports/paper) |
| [research/](research) | Sample construction, estimation, verification and report build |
| [docs/](docs) | Methodology, reproduction, [database guide](docs/DATABASE_GUIDE.md), [data dictionary](docs/DATA_DICTIONARY.md) and [update guide](docs/UPDATE_AND_FETCH.md) |
| [ipo_db/](ipo_db), [database/](database) | SQLite importer, queries, command line and schema |
| [examples/](examples), [tests/](tests) | Synthetic demo and test suite |

Ankit Raj, undergraduate research at the Indian Institute of Technology Kanpur.
