# IPO Subscription and Listing-Day Returns in India

Ankit Raj. Undergraduate research, Indian Institute of Technology Kanpur. December 2026.

[PDF edition](research_report.pdf)

**Abstract.** I compare the opening premium with the return from open to close for 634 Indian Mainboard initial public offerings (IPOs) listed between 2011 and October 2026. At the 75th percentile of subscription (49.9 times the offer), the fitted opening premium was 41.8 percentage points higher than at the 25th percentile (2.0 times), holding offer characteristics, financials and listing year fixed. The corresponding intraday difference was 1.4 points. The gap between the estimates was 40.4 points (95% confidence interval [34.5, 46.3]) and changed little in comparisons within listing months. Bids by investor category help explain intraday returns in the full sample with financial data. In annual comparisons over 2020–2026, however, the historical mean had smaller pooled intraday errors than either regression model. The estimates describe associations in a single vendor’s records.

## 1. Introduction

A share issued at ₹100, opening at ₹130 and closing at ₹125 would register a first-day gain of 25%. A buyer at the open would lose 3.85% by the close. The same listing can therefore look quite different depending on the price at which the investor entered.

The final subscription multiple measures how many shares investors bid for relative to the number on offer. If bids mainly anticipate the opening premium, even a strong relation between subscription and the first-day gain may tell a buyer at the open very little about the rest of the day.

I estimate this relation separately for the opening premium and the return from open to close. Figure 1 compares the two estimates for the same 634 listings, using the same controls. The interval for their difference comes from a regression on the difference between the two returns for each IPO.

![Figure 1](figures/opening_vs_intraday.png)

*Figure 1. Change in the fitted simple return when total subscription moves from its 25th to its 75th percentile (2.0125 to 49.9225 times), 634 Mainboard IPOs. The three estimates come from separate regressions on the same listings and controls. Bars are 95% intervals clustered by listing month.*

The gap persists when I compare listings within a month, omit one year at a time or exclude financial firms. The intraday estimate is more sensitive to how I measure demand. In particular, bids by investor category provide evidence of an association that is harder to detect using total bids alone.

## 2. Related work

Barry and Jennings (1993) compare the return up to the first transaction with the return up to the first close. Aggarwal and Conroy (2000) trace much of the initial return to the lead underwriter’s first pre-opening quote. Even an investor who bids before listing may miss some of the gain. In the model of Rock (1986), informed investors compete for shares in attractive issues, leaving uninformed subscribers with disproportionately large allocations in weaker ones.

Cornelli and Goldreich (2003) report that oversubscription is positively correlated with the first-day aftermarket return in a sample of international equity issues. Aggarwal et al. (2002) find that institutional allocation is positively related to first-day returns, only partly because of observed premarket demand. For French offerings, Derrien (2005) associates strong demand from individual investors with high offer prices, large initial returns and poor long-run performance.

In India, Neupane and Poshakwale (2012) find that retail participation responds to institutional bids. Clarke et al. (2016) separate voluntary underpricing from the contribution of first-day trading in 362 Indian offerings from 2003 to 2014. They link the trading component to unmet demand among non-institutional investors. I use the recorded opening price to divide the day and test whether the subscription slope differs between the two returns. This comparison requires no estimate of the price the underwriter intended to set.

## 3. Data and sample

### 3.1. Source and screens

I combined 30 overlapping workbooks from a commercial IPO database and kept the source rows for each listing. The export includes detailed records for 2,422 IPOs, of which 833 listed on the Mainboard and 1,589 on small and medium enterprise (SME) platforms. The latest listing in the export is dated 21 October 2026. The last listing to pass the Mainboard screens is dated 8 October 2026. All results for 2026 cover a partial year.

Of the Mainboard IPOs, 813 pass the price, subscription and date screens in Table 1. I refer to these listings as the broad sample. The financial statements needed for the regressions are available for only 2 of 174 eligible listings in 2007–2010, compared with 634 of 639 from 2011 onwards. This break in coverage sets the start of the primary sample.

**Table 1.** Construction of the primary sample. Screens apply in the order shown. QIB denotes qualified institutional buyers and NII non-institutional investors.

| Screen                                         | Removed | Remaining |
|:-----------------------------------------------|--------:|----------:|
| Mainboard issues in the snapshot               |       – |       840 |
| Detailed IPO record available                  |       7 |       833 |
| Positive issue, opening and closing prices     |       3 |       830 |
| QIB, NII and retail subscription reported      |      12 |       818 |
| Subscription opens, closes, then shares list   |       1 |       817 |
| Open and close inside the reported daily range |       4 |       813 |
| Positive revenue and assets, profit reported   |     177 |       636 |
| Accounts end before subscription opens         |       0 |       636 |
| Listed in 2011 or later (primary sample)       |       2 |       634 |

SME listings are excluded from every regression. Of 638 SME listings that pass the price, demand and date screens, 381 (60%) closed within one basis point of a 5% move from the open and 83 opened at exactly 90% above issue. Returns that bunch at fixed values need a different model. The descriptive comparison is in Appendix A.

### 3.2. Variables

Subscription is the final reported multiple: shares bid for divided by shares offered, for the issue as a whole and for each investor category. The categories are qualified institutional buyers (QIB), non-institutional investors (NII) and retail investors. The vendor’s definitions are used without reconstruction. Multiples are strongly right-skewed, so the regressions use $`T=\ln(1+\text{total multiple})`$.

I control for log issue size, the fraction of the offer sold by existing shareholders (offer for sale, or OFS), log total assets, profit after tax (PAT) divided by assets, and listing year. The median offer size was ₹600 crore and the median OFS share was 42%. One crore is ten million. All issues in the primary sample used bookbuilding. I require the accounting period to end before bidding begins. The snapshot gives no publication date for the accounts.

### 3.3. The two returns

Let $`I`$, $`O`$ and $`C`$ be the issue, opening and closing prices. The simple returns $`R_o=O/I-1`$ and $`R_d=C/O-1`$ compound to the issue-to-close return,

``` math
(1+R_o)(1+R_d)=C/I, \tag{1}
```

so a simple sum omits the product of the two returns. The log returns add exactly, $`\ln(O/I)+\ln(C/O)=\ln(C/I)`$. I use simple returns to report differences in percentage points and log returns to decompose the full-day return. Neither measure includes a market adjustment.

**Table 2.** Distribution of listing-day simple returns, 634 primary IPOs. SD is the standard deviation. Exact zeros account for the remaining share.

| Return (%)     |  Mean | 25th pct. | Median | 75th pct. |    SD | Positive | Negative |
|:---------------|------:|----------:|-------:|----------:|------:|---------:|---------:|
| Issue to open  | 17.64 |      0.00 |   7.11 |     27.77 | 31.11 |    69.2% |    23.5% |
| Open to close  |  0.93 |     −5.00 |   0.36 |      5.42 | 14.46 |    52.2% |    47.6% |
| Issue to close | 18.74 |     −2.91 |  10.40 |     31.33 | 35.34 |    69.4% |    30.1% |

The median opening premium was 7.11% and the median intraday return was 0.36% (Table 2). The dispersion of intraday returns, with a standard deviation of 14.46 percentage points, owes much to one year. The 37 listings in 2011 account for all 12 intraday moves exceeding 50% in absolute value and 71% of the intraday sum of squared deviations.

## 4. Model and inference

For each return $`j`$, I fit by ordinary least squares, with equal weight on each IPO,

``` math
y_{ij}=\alpha_j+\beta_j T_i+x_i'\gamma_j+\delta_{j,t(i)}+\varepsilon_{ij}, \tag{2}
```

where $`x_i`$ contains the four offer and accounting controls in Section 3 and $`\delta_{j,t(i)}`$ denotes the listing-year effect. I use the same 634 IPOs and regressors for each outcome.

The quantity of interest is $`\beta_o-\beta_d`$, the gap between the opening and intraday slopes. I estimate it by using the difference between each IPO’s two returns as the outcome in equation (2). The slope equals the difference between the separate slopes, and its standard error accounts for the covariance between an IPO’s two returns. Observing that one slope is statistically significant and the other is not would not be a test of their difference.

Magnitudes refer to a move in total subscription from its 25th to its 75th percentile, 2.0125 to 49.9225 times, a change of 2.8275 in $`T`$. For simple returns these come from separate regressions in percentage points and are not conversions of the log estimates.

The main intervals are clustered by calendar month of listing, with the usual small-sample correction (CR1) and $`t`$ critical values with one fewer degree of freedom than the number of months (see Cameron and Miller 2015). Clustering allows IPOs listed in the same month to share unobserved shocks. The heteroskedasticity-robust HC3 estimator of MacKinnon and White (1985) is reported alongside it as an alternative that treats IPOs as independent.

The analysis is retrospective. Four tests on investor categories were specified first and form one family with the adjustment of Holm (1979) (Section 7). The focus on total subscription, the choice of 2011 as a starting year, and the month, size, investor-mix, retracement and validation analyses followed inspection of the same data. They are exploratory, and their intervals are not adjusted for the number of comparisons. The [methodology notes](../docs/methodology.md) record the order of the work.

## 5. Main result

The pattern is visible before any regression. Figure 2 divides the primary sample into five groups by total subscription. The median opening return rises from −0.14% in the lowest group to 38.89% in the highest. The median intraday return rises from −0.08% to 1.58%. The top-minus-bottom spread is 39.03 \[35.56, 54.30\] percentage points at the open and 1.66 \[−1.76, 6.08\] points intraday.

![Figure 2](figures/subscription_quintiles.png)

*Figure 2. Median simple returns by quintile of total subscription, 634 primary IPOs. Bars are 95% percentile intervals from 5,000 resamples of listing months with group membership fixed.*

After adjustment for offer characteristics, financials and year, the fitted difference between the 75th and 25th percentiles of subscription is 41.78 \[36.26, 47.30\] percentage points at the open and 1.41 \[−0.18, 2.99\] points from open to close (Table 3). Estimating the gap directly gives 40.38 \[34.50, 46.26\] points. The estimates are rounded separately.

**Table 3.** Association of total subscription with listing-day returns, 634 primary IPOs. The second column is the change in percentage points (pp) for the interquartile move in subscription. Log slopes are per unit of ln(1 + total subscription). Intervals are 95% and clustered by listing month except in the last column.

| Outcome | Simple return, pp | Log slope | Log slope, HC3 interval |
|:---|---:|---:|---:|
| Issue to open | 41.78 \[36.26, 47.30\] | 0.11594 \[0.10378, 0.12811\] | \[0.10613, 0.12576\] |
| Open to close | 1.41 \[−0.18, 2.99\] | 0.00589 \[0.00031, 0.01148\] | \[−0.00027, 0.01206\] |
| Issue to close | 43.61 \[37.82, 49.39\] | 0.12184 \[0.10951, 0.13416\] | \[0.11094, 0.13273\] |
| Opening minus intraday | 40.38 \[34.50, 46.26\] | 0.11005 \[0.09569, 0.12441\] | \[0.09780, 0.12230\] |

The log-return slopes add up before rounding. The issue-to-close slope of 0.12184 splits into 0.11594 up to the open and 0.00589 thereafter. Both methods of estimating uncertainty put the gap of 0.11005 well above zero.

For the intraday log return alone, the month-clustered interval just excludes zero and the HC3 interval just includes it. For the simple intraday return both intervals include zero. The clustered interval also allows a difference of nearly three percentage points. I set no threshold in advance for treating a difference as economically negligible.

Adding subscription to the controls raises the in-sample $`R^2`$ for the opening log return from 0.116 to 0.549. For the intraday log return it rises from 0.044 to 0.046.

## 6. Alternative explanations

### 6.1. Common conditions in the listing month

Subscription and opening premiums could both be high simply because the market is buoyant. Listing-year indicators absorb such conditions only coarsely. Replacing them with an indicator for each listing month compares IPOs only with others listed in the same month. This requires at least two eligible IPOs in a month, which drops 28 listings and leaves 606 in 110 months. Table 4 estimates both versions on those same 606 IPOs.

**Table 4.** Log slopes on ln(1 + total subscription) with year or month indicators, 606 IPOs in 110 listing months. Intervals are 95% and clustered by listing month.

| Time controls | Issue to open | Open to close | Opening minus intraday |
|:---|---:|---:|---:|
| Listing year | 0.1165 \[0.1039, 0.1290\] | 0.0046 \[−0.0010, 0.0101\] | 0.1119 \[0.0971, 0.1267\] |
| Listing month | 0.1187 \[0.1020, 0.1355\] | 0.0022 \[−0.0051, 0.0096\] | 0.1165 \[0.0971, 0.1360\] |

The paired slope with month indicators is 0.11650 \[0.09706, 0.13595\], close to the estimate with year indicators. Conditions that shift the returns of all IPOs in a month by the same amount cannot account for the gap. Shocks on particular days, or market conditions that affect some IPOs more than others, still could.

The month indicators remove monthly averages from both returns and regressors. Clustering allows the residuals of IPOs listed in the same month to move together and affects the standard errors alone.

With month indicators there are more coefficients than independent cluster contributions, and the full clustered covariance matrix is singular. Residuals sum to zero within every month, so the months provide information about the 5 remaining regressors only. A joint test of every coefficient would therefore be unavailable. The test used here involves a single coefficient whose estimated variance is positive, and HC3 gives a narrower interval, 0.11650 \[0.10025, 0.13276\].

### 6.2. Sample composition and controls

Figure 3 repeats the main regression on other samples. The paired log slope lies between 0.108 and 0.117 in the year-indicator variants. Leaving out one listing year at a time gives a range of 0.102 to 0.119 (Table 10). The intraday slope is less stable in relative terms. Without 2011, the year with the extreme intraday moves, it is 0.00498 \[−0.00021, 0.01018\], and the interval now includes zero.

![Figure 3](figures/slope_sensitivity.png)

*Figure 3. Log-return slopes on ln(1 + total subscription) across samples and controls. The number of IPOs is in parentheses. Bars are 95% intervals clustered by listing month. Rows other than the second use listing-year indicators.*

### 6.3. Issue size

A 2012 circular from India’s securities regulator set first-day price bands in the normal session at 5% on either side of the reference price for issues up to ₹250 crore and 20% for larger issues (Securities and Exchange Board of India 2012). A tighter band could limit the variation in intraday returns. I use issue size as a proxy and compare rank correlations on either side of ₹250 crore for the 597 primary listings from 2012 onwards (Table 5).

**Table 5.** Spearman correlation between total subscription and the open-to-close return, by issue size, listings from 2012. Intervals are 95% percentile intervals from 5,000 resamples of listing months.

| Issue size | IPOs ≤ ₹250 crore | IPOs \> ₹250 crore | Correlation, smaller | Correlation, larger | Smaller minus larger |
|:---|---:|---:|---:|---:|---:|
| All sizes | 102 | 495 | 0.332 | 0.003 | 0.329 \[0.142, 0.502\] |
| ₹125–500 crore | 74 | 130 | 0.273 | −0.011 | 0.284 \[−0.006, 0.550\] |
| ₹150–350 crore | 53 | 35 | 0.251 | 0.213 | 0.038 \[−0.412, 0.582\] |

In the full set the correlation is 0.332 for smaller issues and 0.003 for larger ones. Closer to the cutoff the difference shrinks from 0.329 to 0.038, with an interval wide enough to allow a large gap in either direction. Issues far from ₹250 crore differ in many respects besides their price band, and few lie near it. Among the smaller issues 70% closed within one basis point of a 5% move, but the data do not record the reference price or whether a band was binding. These results do not support a causal reading of the threshold.

## 7. Investor composition

In the four original tests I replace $`T`$ with three variables, each the natural log of one plus the subscription multiple for QIB, NII or retail investors. Two use the broad sample and ask whether an equal increase in all three transformed variables is associated with a higher opening return and a larger opening-minus-intraday gap. Two use the 636 IPOs with eligible accounts and ask whether the three slopes are jointly zero in each leg.

**Table 6.** Original family of four tests on investor categories. The first two rows test the sum of the three category slopes in the broad sample with offer controls. The last two test that all three slopes are zero, adding accounting controls. Holm adjustment is applied within each column of p-values.

| Test                                 | IPOs | F, HC3 |  Holm p | F, clustered |  Holm p |
|:-------------------------------------|-----:|-------:|--------:|-------------:|--------:|
| Common shift, issue to open          |  813 | 363.47 | \<0.001 |       239.51 | \<0.001 |
| Common shift, opening minus intraday |  813 | 148.25 | \<0.001 |       121.89 | \<0.001 |
| Category block, issue to open        |  636 | 169.67 | \<0.001 |       113.09 | \<0.001 |
| Category block, open to close        |  636 |   3.60 |   0.013 |         4.45 |   0.005 |

All four tests reject their null hypotheses at the 5% level after Holm adjustment (Table 6). For the joint test of the three intraday slopes, the adjusted p-values are 0.013 using HC3 and 0.005 with month clustering. Because the regression omits total subscription, the three slopes can reflect both overall demand and the composition of bids.

To isolate differences in investor mix at a given level of total subscription, I add two contrasts to the main model. One compares QIB with retail demand. The other compares NII demand with the average of the two. The joint test for intraday returns gives a month-clustered p-value of 0.115 in the primary sample.

The vendor also reports QIB demand excluding anchor investors, who receive a separate allocation. This measure covers 563 of the 634 IPOs (Table 7). The 71 omitted listings include all 12 extreme intraday moves and all but 6 of the 37 listings from 2011. Keeping the original QIB definition and restricting the sample alone brings the p-value to 0.009. Excluding anchors on those same listings brings it to 0.003. The evidence for a role of investor mix thus strengthens even before the definition changes.

**Table 7.** Joint test that investor mix adds to total subscription for the open-to-close log return. “Extreme” counts absolute intraday moves above 50%. Added R² is the in-sample gain from the two contrasts. No multiplicity adjustment is applied.

| Sample and QIB measure | IPOs | In 2011 | Extreme | Added R² | p, HC3 | p, clustered |
|:---|---:|---:|---:|---:|---:|---:|
| All primary listings, ordinary QIB | 634 | 37 | 12 | 0.0056 | 0.139 | 0.115 |
| Both QIB measures available, ordinary QIB | 563 | 6 | 0 | 0.0149 | 0.022 | 0.009 |
| Both QIB measures available, QIB excluding anchors | 563 | 6 | 0 | 0.0174 | 0.011 | 0.003 |
| Excluding 2011, ordinary QIB | 597 | 0 | 0 | 0.0153 | 0.014 | 0.011 |

For the difference between opening and intraday returns, the same two contrasts add little in the full primary sample (p = 0.906). The category multiples describe bids relative to the shares reserved for each group. They reveal neither who traded after listing nor how those trades performed.

## 8. Do large premiums fade?

Table 8 groups IPOs by the size of the opening premium. A listing can give up part of that premium during the day and still close above the issue price.

**Table 8.** Intraday behaviour by opening premium, 634 primary IPOs. The last column is the share whose closing price returned to the issue price or passed through it. It is undefined for listings that opened at the issue price.

| Opening price relative to issue | IPOs | Median intraday (%) | Median issue to close (%) | Closed below open | Back to or through issue |
|:---|---:|---:|---:|---:|---:|
| Below issue price | 149 | 0.29 | −7.30 | 49.7% | 15.4% |
| At issue price | 46 | 0.17 | 0.17 | 47.8% | – |
| Above 0% to 10% | 155 | −0.16 | 4.50 | 50.3% | 27.1% |
| Above 10% to 25% | 115 | 3.57 | 19.44 | 37.4% | 2.6% |
| Above 25% | 169 | −0.25 | 47.42 | 50.3% | 0.0% |

Of the 169 IPOs opening more than 25% above issue, 85 closed below the open. All 169 closed above issue. The corresponding count above issue in the broad sample was 207 out of 208. Among IPOs with a positive opening premium of at most 10%, 42 of 155 closed at or below issue. A smaller premium takes less of a fall to erase.

Comparing the group above 25% with the group above 0% and up to 10%, the difference in median intraday returns was −0.10 \[−3.01, 3.08\] percentage points. The difference in the share closing below the open was 0.0 \[−10.3, 10.7\] points. Both intervals allow sizeable differences in either direction.

The opening price enters both returns. Recording it too high inflates the premium and depresses the intraday return, creating an apparent reversal. If the overstatement were systematically greater for heavily subscribed IPOs, it would also widen the estimated gap in Section 5. A second source for opening prices would help assess this risk.

## 9. Validation on later years

The estimates so far describe the sample used to fit them. To see whether the association carries over between periods, I fit each model on all primary listings before a given year and predict the listings of that year, for 2020 to the available part of 2026. The first training set has 174 IPOs, and 460 are predicted in total. Because indicators for future years cannot be estimated, a linear time trend replaces them. Three predictions are compared: the historical mean return, the controls, and the controls with total subscription.

![Figure 4](figures/annual_validation.png)

*Figure 4. Change in root mean squared error (RMSE) when total subscription is added, by evaluation year. Negative values are improvements. Blue bars compare with the model containing only controls, grey bars with the mean return of earlier years. Both panels use the same vertical scale.*

I count a year as an improvement when both the mean absolute error (MAE) and the root mean squared error (RMSE) fall. For opening returns, the model with subscription beat the controls in seven of seven years and the historical mean in six of seven (Figure 4). The historical mean did better in 2025. For intraday returns, both errors fell relative to the controls in four years. Both fell relative to the historical mean in just one year (2023). Across all 460 predictions the historical mean had the lowest intraday MAE and RMSE (Table 9).

**Table 9.** Prediction errors for log returns, 460 primary IPOs listed from 2020 to October 2026. MAE is the mean absolute error and RMSE the root mean squared error.

| Return        | Model                     |    MAE |   RMSE |
|:--------------|:--------------------------|-------:|-------:|
| Issue to open | Historical mean           | 0.1790 | 0.2408 |
| Issue to open | Controls                  | 0.2005 | 0.2462 |
| Issue to open | Controls and subscription | 0.1365 | 0.1770 |
| Open to close | Historical mean           | 0.0655 | 0.0822 |
| Open to close | Controls                  | 0.0685 | 0.0860 |
| Open to close | Controls and subscription | 0.0679 | 0.0854 |

The annual comparisons measure stability over time. I had already examined all seven years when choosing the models, and the snapshot does not establish whether each input was public before trading began.

## 10. Limitations

Market sentiment can affect the terms of an issue, the bids it attracts and the price at which it opens. Even among IPOs listed in the same month, these common influences make a causal interpretation difficult. Month clustering also leaves any dependence across months unaccounted for.

An investor who bids for shares may receive only part of the requested allocation or none at all. The records give no executable quotes or trading costs, so the price changes alone cannot establish what a subscriber or a buyer at the open could have earned.

The data come from one vendor. The snapshot has not been checked against a complete list of Indian IPOs. Listings dropped for lack of financial statements may differ from those retained. The vendor does not identify the exchange for the opening and closing prices or give verified release dates for accounts and subscription figures.

## 11. Conclusion

In this sample of Indian Mainboard IPOs, the association between subscription and the opening premium is much larger than the association between subscription and the return from open to close. The difference persists among listings in the same month.

For a buyer at the open, the second return is the relevant one. Although investor categories help explain some intraday variation, the historical mean gave smaller pooled intraday errors than the model using total subscription. A prospective test would require dated inputs and listings excluded from model selection.

## Data and code

The project repository contains the [aggregate tables](tables), analysis code and [instructions for rebuilding the paper](../docs/reproducibility.md). Re-estimating the tables requires separate access to the vendor data.

## References

<div id="refs" class="references csl-bib-body hanging-indent">

<div id="ref-aggarwal_conroy_2000" class="csl-entry">

Aggarwal, Reena, and Pat Conroy. 2000. “Price Discovery in Initial Public Offerings and the Role of the Lead Underwriter.” *The Journal of Finance* 55 (6): 2903–22. <https://doi.org/10.1111/0022-1082.00312>.

</div>

<div id="ref-aggarwal_prabhala_puri_2002" class="csl-entry">

Aggarwal, Reena, Nagpurnanand R. Prabhala, and Manju Puri. 2002. “Institutional Allocation in Initial Public Offerings: Empirical Evidence.” *The Journal of Finance* 57 (3): 1421–42. <https://doi.org/10.1111/1540-6261.00465>.

</div>

<div id="ref-barry_jennings_1993" class="csl-entry">

Barry, Christopher B., and Robert H. Jennings. 1993. “The Opening Price Performance of Initial Public Offerings of Common Stock.” *Financial Management* 22 (1): 54–63. <https://doi.org/10.2307/3665965>.

</div>

<div id="ref-cameron_miller_2015" class="csl-entry">

Cameron, A. Colin, and Douglas L. Miller. 2015. “A Practitioner’s Guide to Cluster-Robust Inference.” *Journal of Human Resources* 50 (2): 317–72. <https://doi.org/10.3368/jhr.50.2.317>.

</div>

<div id="ref-clarke_etal_2016" class="csl-entry">

Clarke, Jonathan, Arif Khurshed, Alok Pande, and Ajai K. Singh. 2016. “Sentiment Traders & IPO Initial Returns: The Indian Evidence.” *Journal of Corporate Finance* 37: 24–37. <https://doi.org/10.1016/j.jcorpfin.2015.10.007>.

</div>

<div id="ref-cornelli_goldreich_2003" class="csl-entry">

Cornelli, Francesca, and David Goldreich. 2003. “Bookbuilding: How Informative Is the Order Book?” *The Journal of Finance* 58 (4): 1415–43. <https://doi.org/10.1111/1540-6261.00572>.

</div>

<div id="ref-derrien_2005" class="csl-entry">

Derrien, François. 2005. “IPO Pricing in ‘Hot’ Market Conditions: Who Leaves Money on the Table?” *The Journal of Finance* 60 (1): 487–521. <https://doi.org/10.1111/j.1540-6261.2005.00736.x>.

</div>

<div id="ref-holm_1979" class="csl-entry">

Holm, Sture. 1979. “A Simple Sequentially Rejective Multiple Test Procedure.” *Scandinavian Journal of Statistics* 6: 65–70.

</div>

<div id="ref-mackinnon_white_1985" class="csl-entry">

MacKinnon, James G., and Halbert White. 1985. “Some Heteroskedasticity-Consistent Covariance Matrix Estimators with Improved Finite Sample Properties.” *Journal of Econometrics* 29 (3): 305–25. <https://doi.org/10.1016/0304-4076(85)90158-7>.

</div>

<div id="ref-neupane_poshakwale_2012" class="csl-entry">

Neupane, Suman, and Sunil S. Poshakwale. 2012. “Transparency in IPO Mechanism: Retail Investors’ Participation, IPO Pricing and Returns.” *Journal of Banking & Finance* 36 (7): 2064–76. <https://doi.org/10.1016/j.jbankfin.2012.03.010>.

</div>

<div id="ref-rock_1986" class="csl-entry">

Rock, Kevin. 1986. “Why New Issues Are Underpriced.” *Journal of Financial Economics* 15 (1–2): 187–212. <https://doi.org/10.1016/0304-405X(86)90054-1>.

</div>

<div id="ref-sebi_2012" class="csl-entry">

Securities and Exchange Board of India. 2012. *Trade Controls in Normal Trading Session for Initial Public Offering (IPO) and Other Category of Scrips*. Circular CIR/MRD/DP/02/2012, 20 January 2012. <https://www.sebi.gov.in/sebi_data/attachdocs/1327052990613.pdf>.

</div>

</div>

## A. Additional diagnostics

**Coverage.** Figure 5 shows the break in financial coverage before 2011 and the uneven number of listings across years.

![Figure 5](figures/coverage_by_year.png)

*Figure 5. Mainboard IPOs by listing year and data coverage. Bars are overlaid, so the full height of each is the number of IPOs with detailed records.*

**Return distributions.** Figure 6 plots the three returns for the primary sample. The opening return has a long right tail, while the intraday return is nearly centred on zero.

![Figure 6](figures/return_distributions.png)

*Figure 6. Cumulative distribution of listing-day simple returns, 634 primary IPOs. The right panel enlarges the centre of the left panel.*

**Stability across years.** Figure 7 gives the rank correlation of subscription with each return in every year with at least ten listings in the broad sample. Table 10 repeats the main regression with each year left out.

**Table 10.** Log slopes on ln(1 + total subscription) with one listing year omitted. Intervals are 95% and clustered by listing month.

| Year omitted | IPOs | Issue to open | Open to close | Opening minus intraday |
|---:|---:|---:|---:|---:|
| 2011 | 597 | 0.1172 | 0.0050 \[−0.0002, 0.0102\] | 0.1122 \[0.0977, 0.1267\] |
| 2012 | 623 | 0.1165 | 0.0061 \[0.0004, 0.0117\] | 0.1104 \[0.0958, 0.1250\] |
| 2013 | 631 | 0.1161 | 0.0058 \[0.0002, 0.0114\] | 0.1102 \[0.0958, 0.1246\] |
| 2014 | 629 | 0.1154 | 0.0059 \[0.0003, 0.0115\] | 0.1095 \[0.0951, 0.1239\] |
| 2015 | 615 | 0.1160 | 0.0057 \[0.0000, 0.0115\] | 0.1103 \[0.0956, 0.1250\] |
| 2016 | 607 | 0.1173 | 0.0073 \[0.0011, 0.0136\] | 0.1099 \[0.0946, 0.1253\] |
| 2017 | 602 | 0.1148 | 0.0062 \[0.0003, 0.0120\] | 0.1087 \[0.0937, 0.1236\] |
| 2018 | 610 | 0.1158 | 0.0062 \[0.0005, 0.0120\] | 0.1096 \[0.0947, 0.1245\] |
| 2019 | 618 | 0.1155 | 0.0058 \[0.0001, 0.0116\] | 0.1097 \[0.0949, 0.1246\] |
| 2020 | 620 | 0.1142 | 0.0063 \[0.0009, 0.0118\] | 0.1079 \[0.0936, 0.1221\] |
| 2021 | 572 | 0.1095 | 0.0076 \[0.0024, 0.0129\] | 0.1019 \[0.0880, 0.1157\] |
| 2022 | 596 | 0.1174 | 0.0054 \[−0.0004, 0.0111\] | 0.1121 \[0.0972, 0.1269\] |
| 2023 | 577 | 0.1140 | 0.0061 \[0.0002, 0.0120\] | 0.1079 \[0.0929, 0.1230\] |
| 2024 | 545 | 0.1110 | 0.0061 \[0.0000, 0.0123\] | 0.1049 \[0.0896, 0.1202\] |
| 2025 | 530 | 0.1237 | 0.0049 \[−0.0015, 0.0114\] | 0.1188 \[0.1029, 0.1347\] |
| 2026 | 538 | 0.1219 | 0.0047 \[−0.0019, 0.0113\] | 0.1172 \[0.1017, 0.1326\] |

![Figure 7](figures/annual_correlations.png)

*Figure 7. Spearman correlation between total subscription and listing-day returns by year, 813 IPOs in the broad sample. Numbers along the bottom are IPO counts. Years with fewer than ten listings are not plotted.*

**Regression design.** The main design has 21 columns and full rank. The largest variance inflation factor is 4.17 and the largest leverage is 0.80. In the 636-IPO sample used for the last two tests in Table 6, the two listings from 2010 share a month, which leaves the clustered covariance matrix one short of full rank (23 of 24). The three category restrictions tested there remain estimable. The [influence table](tables/regressions/influence.csv) summarises how much the subscription slope changes when one IPO is dropped.

**SME listings.** Figure 8 compares the broad Mainboard sample with SME listings. The steps at 5% intraday moves and at a 90% opening premium are visible in the SME curves.

![Figure 8](figures/mainboard_sme_returns.png)

*Figure 8. Cumulative distribution of simple returns for Mainboard and SME listings. Dotted lines mark a 90% opening premium and intraday moves of 5% in either direction. The horizontal axes are truncated.*

**Additional figures.** The repository also contains plots of [return dispersion by subscription decile](figures/subscription_deciles.png), [correlations between investor categories](figures/demand_correlations.png) and [institutional and retail demand profiles](figures/investor_profiles.png).
