# IPO subscription and listing-day returns in India

Of the 169 IPOs that opened more than 25% above their issue price, 85 closed below the open. All 169 still closed above the issue price. For an investor who bought at the open, a reported listing gain could mean a loss.

I examined how subscription related to returns before and after the open across 634 Indian Mainboard IPOs. At the 75th percentile of subscription, the fitted opening premium was 41.8 percentage points higher than at the 25th. The corresponding difference from open to close was 1.4 points.

**[Read the paper (PDF)](reports/research_report.pdf)** · [Markdown edition](reports/research_report.md) · [Methodology](docs/methodology.md) · [Reproduction guide](docs/reproducibility.md)

![Change in fitted simple return for an interquartile increase in subscription. Issue to open 41.8 percentage points, open to close 1.4, paired difference 40.4, with 95% intervals.](reports/figures/opening_vs_intraday.png)

*Fitted change when total subscription rises from 2.0 to 49.9 times, holding issue size, offer-for-sale share, assets, profitability and listing year fixed. Bars are 95% intervals clustered by listing month.*

## Results

| Quantity | Estimate | 95% interval | IPOs |
| :--- | ---: | ---: | ---: |
| Issue-to-open return, change in percentage points | 41.78 | [36.26, 47.30] | 634 |
| Open-to-close return, change in percentage points | 1.41 | [−0.18, 2.99] | 634 |
| Paired difference, percentage points | 40.38 | [34.50, 46.26] | 634 |
| Paired log-return slope, listing-year controls | 0.11005 | [0.09569, 0.12441] | 634 |
| Paired log-return slope, listing-month controls | 0.11650 | [0.09706, 0.13595] | 606 |
| Median intraday return, premium above 25% minus positive premium up to 10%, percentage points | −0.10 | [−3.01, 3.08] | 169 and 155 |

The gap between the opening and intraday slopes changed little when I compared IPOs listed in the same month. The interval for the intraday difference includes zero and extends to nearly three percentage points. In a separate model that omits total subscription, bids by investor category jointly explain some variation in intraday returns.

For each year from 2020 through October 2026, I fitted the models on earlier years. Adding subscription to the controls reduced both measures of opening error every year. Across all 460 listings, the historical mean gave the smallest intraday errors.

## Data and method

I combined 30 overlapping workbooks from a commercial data provider. Of 833 Mainboard IPOs with detailed records, 813 passed the price, subscription and date checks. Financial statements were usable for 636 of them. Only 2 of 174 listings before 2011 had the required accounts, so the main analysis covers 634 listings from 2011 to October 2026. The paper reports SME listings separately.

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
