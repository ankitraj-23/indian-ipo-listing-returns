# Methodology

These notes define the data, variables, estimators and tests behind the [paper](../reports/research_report.pdf). All tables are aggregates in [reports/tables/](../reports/tables).

## 1. Source and event identity

The snapshot combines 30 overlapping vendor workbooks. [`ipo_db/importer.py`](../ipo_db/importer.py) stores every source row with its workbook, sheet and row number, and collapses identical overlaps. One row represents one IPO event, identified by ISIN, subscription opening date and issue type. Conflicting duplicates stop the import.

The snapshot holds 2,431 issues. Of these, 2,422 have detailed records and form the core sample of 833 Mainboard and 1,589 SME listings. Nine further events appear only in the subscription export and are excluded. The latest listing in the vendor export is 21 October 2026. The last one passing the Mainboard screens is 8 October 2026. Calendar 2026 is partial, and nothing is annualised.

[`research/audit.py`](../research/audit.py) runs before every analysis. It checks SQLite integrity and foreign keys, reconstructs event and company keys, verifies that each child record points to a source row of the right kind for the same issue, and compares table sizes with the import audit. With the original workbooks it can replay the import in memory and compare every row. The saved result is [audit.json](../reports/tables/sample/audit.json).

Other findings from the audit:

- Vendor percentage gains agree with gains recomputed from prices to within rounding. This confirms scale, not the accuracy of the prices.
- All recorded zeros for QIB, NII and anchor subscription are accompanied by zero applications and zero amounts. They are kept as zeros.
- Exchange codes differ between reports for some issues, mostly because one report leaves them blank. They are not used to join records.
- Missing QIB subscription is concentrated in fixed-price offers. Missing anchor data do not imply that there was no anchor allocation.

## 2. Sample screens

Screens are applied in the order below ([attrition](../reports/tables/sample/attrition.csv)).

| Screen | Rule |
| :--- | :--- |
| Core IPO | Complete detail record and issue type IPO |
| Prices | Issue, opening and closing prices all positive |
| Subscription | QIB, NII and retail multiples reported and nonnegative |
| Dates | Subscription opens on or before it closes, and closes before listing |
| Daily range | Positive high and low, with the open and close between them |
| Accounts | Positive assets and revenue, PAT reported (losses allowed) |
| Timing of accounts | Period end strictly before subscription opens |

| Sample | Definition | IPOs |
| :--- | :--- | ---: |
| Broad | Mainboard, first five screens | 813 |
| Joint | Broad with both accounts screens | 636 |
| **Primary** | Joint, listed in 2011 or later | **634** |
| Both QIB measures | Primary with QIB excluding anchors also reported | 563 |
| Excluding 2011 | Primary, listed in 2012 or later | 597 |
| From 2020 | Primary, listed in 2020 or later | 460 |
| SME | SME issues, first five screens | 638 |

Of the 177 broad listings lost to the accounts screen, 172 were listed from 2007 to 2010. The drop from 634 to 563 is a separate matter. It requires the QIB multiple excluding anchors and leaves the accounts screen unchanged.

There is no screen on size, trading volume, profitability or extreme returns. No price is corrected, swapped or winsorised. Weekend dates, long gaps before listing, old accounts and unusual ratios are flagged, and the flags remove observations only in labelled sensitivity checks. One primary observation has PAT larger than its assets and two report net worth above assets. The main sample keeps them.

## 3. Variables

For issue price $I$, opening price $O$ and closing price $C$:

| Leg | Simple return | Log return | Table code |
| :--- | :--- | :--- | :--- |
| Issue to open | $O/I-1$ | $\ln(O/I)$ | `io` |
| Open to close | $C/O-1$ | $\ln(C/O)$ | `oc` |
| Issue to close | $C/I-1$ | $\ln(C/I)$ | `ic` |
| Opening minus intraday | difference of the first two | difference of the first two | `gap` |

Gross simple returns multiply and log returns add. Both identities are checked on every observation to $10^{-12}$ ([identities](../reports/tables/descriptive/identities.csv)). Simple returns in tables are in percentage points.

- `T`, `Q`, `N` and `R` are $\ln(1+x)$ of the final total, QIB, NII and retail multiples as defined by the vendor. Zero maps to zero.
- `log_size` is the log of issue size in nominal ₹ crore. One crore is ten million.
- `ofs` is offer-for-sale proceeds divided by issue size. A blank component is read as zero only when the sale type and the other component confirm it. Otherwise the share is missing.
- `log_assets` is the log of total assets. `pat_assets` is signed PAT divided by period-end assets, not annualised.
- `fixed` marks fixed-price offers. All primary issues were bookbuilt, so it appears only in broad-sample models.

The accounts and final subscription figures describe periods before trading began. The snapshot does not record when either was published or revised.

## 4. Descriptive statistics

Means and standard deviations weight IPOs equally. Percentiles use linear interpolation. Rank correlations use average ranks after rounding returns to 12 decimals, so that equal price ratios remain ties. Annual statistics require at least ten listings. Cells with fewer than five listings show counts only.

Quintiles place an observation at percentile $(r-0.5)/n$ for mean rank $r$, and ties stay together. They are formed on the pooled sample and, as a check, within listing year. Intervals come from 5,000 resamples, drawn either by IPO or by listing month, with group membership fixed. The paper uses the month version. Quintile intervals therefore omit uncertainty about the cutoffs.

For the figures comparing institutional and retail demand, IPOs are split at the sample medians of the QIB and retail multiples. Financial firms are identified by the vendor's literal industry labels, listed in [run.json](../reports/tables/descriptive/run.json), in a narrow group (banks, lenders and insurers) and a wider group that adds other financial services.

## 5. Main regressions

Equal-weight ordinary least squares, with one design matrix for all four outcomes. The baseline controls are `log_size`, `ofs`, `log_assets`, `pat_assets` and listing-year indicators. Model codes in the tables are:

| Code | Regressors | Samples |
| :--- | :--- | :--- |
| `X` | Constant, `log_size`, `ofs`, year indicators, `fixed` where it varies | All |
| `B` | `X` with `log_assets` and `pat_assets` | Joint, primary |
| `XT`, `BT` | Adds total subscription `T` | `BT` on primary is the main model |
| `XD`, `BD` | Adds `Q`, `N` and `R` instead of `T` | Original category tests |

`T` is never entered together with all three category levels. Its variance inflation factor would exceed 100.

**Paired comparison.** The `gap` outcome is regressed on the same design. Its slope equals the opening slope minus the intraday slope, and its variance includes the covariance between the two returns. The code checks this equality, and the additivity of the log slopes, to $10^{-10}$ for every coefficient.

**Magnitudes.** The interquartile move runs from 2.0125 to 49.9225 times, which is 2.8275 in `T`. Percentage-point effects come from separate fits to simple returns. The log fits also give changes in the fitted geometric gross return, stored in separate columns of [iqr.csv](../reports/tables/regressions/iqr.csv). The two are different quantities and should not be interchanged.

**Nested comparisons.** Reported changes in $R^2$ are in-sample and use identical rows, outcomes and weights in both models.

## 6. Inference

Let $A=(X'X)^{-1}X'$ with columns $a_i$, residuals $e_i$, leverages $h_i$, $n$ observations, $k$ columns and $G$ listing months.

- **HC3** sums $a_ia_i'e_i^2/(1-h_i)^2$ and uses $n-k$ degrees of freedom.
- **CR1** forms $s_g=\sum_{i\in g}a_ie_i$ for each listing month and computes $\frac{G}{G-1}\frac{n-1}{n-k}\sum_g s_gs_g'$, with $G-1$ degrees of freedom.

Two-sided intervals use Student's $t$. Joint tests divide the Wald statistic by the number of restrictions and use an $F$ reference distribution with the same denominator degrees of freedom. CR1 allows any dependence within a listing month and none across months.

**Singular clustered covariance.** Several designs have more coefficients than independent cluster score directions. With month indicators, residuals sum to zero within each month, so only the five other regressors contribute, and the full CR1 matrix has rank 5 out of 115 columns. In the joint sample, the two listings from 2010 share a month and the matrix is one short of full rank. A test of all coefficients is then unavailable. A specific contrast $c'\beta$ is still testable when $c'Vc>0$, and the code requires the covariance of every tested restriction to be positive definite. It never uses a generalised inverse. HC3 is reported for every contrast.

**Month indicators and clustering.** Month indicators change the estimand to a comparison within listing months. Clustering changes only the variance estimate. The month comparison uses the 606 primary IPOs in the 110 months with at least two eligible listings, and the year-indicator model is refitted on the same rows.

**Multiplicity.** Four tests form the original family: the sum of the `Q`, `N` and `R` slopes for the opening and gap outcomes in the broad sample (`XD`), and the joint significance of the three slopes for each leg in the 636-IPO joint sample (`BD`). Holm's adjustment is applied to these four, separately for HC3 and CR1. All other tests are unadjusted and exploratory. The same four tests on the 634 primary IPOs appear in [family.csv](../reports/tables/regressions/family.csv) as analogues and are outside the family.

**Diagnostics.** The tables record design rank, leverage, variance inflation factors, condition indices, summaries of Cook’s distances and the range of `T` slopes across single-IPO deletions ([designs](../reports/tables/regressions/designs.csv), [geometry](../reports/tables/regressions/geometry.csv), [influence](../reports/tables/regressions/influence.csv)). In the primary log-return model, the largest absolute change in the paired slope from dropping one IPO is 0.00130.

## 7. Sensitivity checks

The main model is refitted on samples that omit, in turn, each listing year, partial 2026, accounts older than 365 days, absolute PAT/assets of at least one, net worth above assets, and either financial-firm group. Further variants start in 2020, require both QIB measures, replace PAT/assets with PAT/revenue, and add indicators for industries with at least ten listings. All appear in [coefficients.csv](../reports/tables/regressions/coefficients.csv).

**Issue size.** Among the 597 primary listings from 2012, issues of up to ₹250 crore are compared with larger ones over all sizes and in windows of ₹125–500 and ₹150–350 crore. Spearman correlations are recomputed in each of 5,000 resamples of listing months, and the same draws are used for both groups. The ₹250 crore line is a proxy for the first-day price-band rule in [SEBI circular CIR/MRD/DP/02/2012](https://www.sebi.gov.in/sebi_data/attachdocs/1327052990613.pdf). The data do not show the exchange, the reference price or whether a band was binding. Regression versions with a size interaction are in [contrasts.csv](../reports/tables/regressions/contrasts.csv).

## 8. Investor mix

Let $G=Q-R$ and $H=N-(Q+R)/2$. The test compares the main model with the same model plus $G$ and $H$. It asks whether the mix of demand adds to the total. The original category block omits the total and asks a different question.

The test is repeated in three steps so that a change of sample is not mistaken for a change of measure: ordinary QIB on all 634 IPOs, ordinary QIB on the 563 with both measures, and QIB excluding anchors on those same 563. Total subscription is unchanged throughout. Versions that add squared, centred `T`, exclude 2011 or use the broad sample are in [joint.csv](../reports/tables/robustness/joint.csv).

Overlap is limited. Among same-year pairs of primary IPOs whose total multiples differ by at most 10%, 538 listings form 904 pairs ([support](../reports/tables/robustness/support.csv)). Category multiples are relative to the shares reserved for each category. They are not shares of demand in rupees and do not identify later trading.

## 9. Retracement

Openings are classed as below issue, at issue, above 0% through 10%, above 10% through 25%, and above 25%, using decimal arithmetic at the boundaries. A partial retracement closes strictly between open and issue. A full one reaches or crosses the issue price. Both are undefined when the open equals the issue price.

The comparison of premiums above 25% with positive premiums up to 10% uses 5,000 resamples of listing months. Each draw recomputes both medians and both loss rates together. The opening price defines the groups and is also the base of the intraday return, so an error in it can create an apparent reversal.

## 10. Annual validation

For each year from 2020 to partial 2026, models are fitted on all eligible earlier listings and scored on that year. The first primary fold trains on 174 listings. Year indicators cannot be estimated for a future year and are replaced by a linear trend. Three predictions are scored on the same rows: the training mean, the controls, and the controls with `T`. For the annual counts in the paper, a model improves on a benchmark in a given year if both MAE and RMSE fall relative to that benchmark in that year. The [error table](../reports/tables/robustness/errors.csv) gives annual and pooled MAE and RMSE in log units.

These years had been examined before the exercise was designed, and the availability dates of the inputs are unverified. The exercise describes stability over time. It is not a holdout test or a live forecast.

## 11. Design history

All analyses use one snapshot, and all results are retrospective.

1. **Original design.** Written after the availability counts and an inspection of 2024–2026, and before any regression. It named the two legs, the paired comparison, HC3 inference and the four category tests with Holm's adjustment, on the 813 and 636 samples.
2. **After the descriptive statistics.** The primary sample became the 634 listings from 2011, because only two earlier listings had accounts. Total subscription became the main regressor. The four original tests kept their original samples.
3. **Regression plan.** Recorded before the regressions were run but after the descriptive results were known. It set the control variables, month clustering, the sensitivity list and the issue-size comparison, which was already labelled exploratory.
4. **Further questions.** The review of the main regressions already included a within-month estimate and checks on the coverage of QIB demand excluding anchors. The subsequent analysis reproduced the month comparison and examined investor mix at fixed total demand, retracement and annual validation.

I examined recent listings before the original design and used the same snapshot throughout. No evaluation period was held back from model selection. The design was not registered externally.

## 12. Verification

[`research/verify_results.py`](../research/verify_results.py) compares fresh output with the published tables by key. Counts, labels, blanks and run metadata must match exactly. Other numbers must agree to a relative tolerance of $10^{-9}$ or an absolute tolerance of $10^{-12}$, and p-values to the relative tolerance alone. It then rebuilds the two paired slopes and their intervals from a separate SQL query with its own least-squares and variance code, and checks that models appearing in two tables agree.

## 13. Scope

The return series ends at the first close. The separate [lock-in example](DATABASE_GUIDE.md#lock-in-comparison-optional) uses synthetic data.
