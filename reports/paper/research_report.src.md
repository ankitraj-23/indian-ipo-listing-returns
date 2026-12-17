<!--
Text of reports/research_report.md and reports/research_report.pdf.
Rebuild with: python -m research.report. Conventions are described in research/report.py.
-->

# Abstract

I compare the opening premium with the return from open to close for {{n.primary}} Indian Mainboard initial public offerings (IPOs) listed between 2011 and October 2026. At the 75th percentile of subscription ({{p75}} times the offer), the fitted opening premium was {{pp1.io}} percentage points higher than at the 25th percentile ({{p25}} times), holding offer characteristics, financials and listing year fixed. The corresponding intraday difference was {{pp1.oc}} points. The gap between the estimates was {{pp1.gap}} points (95% confidence interval {{pp1ci.gap}}) and changed little in comparisons within listing months. Bids by investor category help explain intraday returns in the full sample with financial data. In annual comparisons over 2020–2026, however, the historical mean had smaller pooled intraday errors than either regression model. The estimates describe associations in a single vendor’s records.

# Introduction

A share issued at ₹100, opening at ₹130 and closing at ₹125 would register a first-day gain of 25%. A buyer at the open would lose 3.85% by the close. The same listing can therefore look quite different depending on the price at which the investor entered.

The final subscription multiple measures how many shares investors bid for relative to the number on offer. If bids mainly anticipate the opening premium, even a strong relation between subscription and the first-day gain may tell a buyer at the open very little about the rest of the day.

I estimate this relation separately for the opening premium and the return from open to close. @fig:main compares the two estimates for the same {{n.primary}} listings, using the same controls. The interval for their difference comes from a regression on the difference between the two returns for each IPO.

![Change in the fitted simple return when total subscription moves from its 25th to its 75th percentile ({{p25.full}} to {{p75.full}} times), {{n.primary}} Mainboard IPOs. The three estimates come from separate regressions on the same listings and controls. Bars are 95% intervals clustered by listing month.](figures/opening_vs_intraday.png){#fig:main}

The gap persists when I compare listings within a month, omit one year at a time or exclude financial firms. The intraday estimate is more sensitive to how I measure demand. In particular, bids by investor category provide evidence of an association that is harder to detect using total bids alone.

# Related work

@barry_jennings_1993 compare the return up to the first transaction with the return up to the first close. @aggarwal_conroy_2000 trace much of the initial return to the lead underwriter’s first pre-opening quote. Even an investor who bids before listing may miss some of the gain. In the model of @rock_1986, informed investors compete for shares in attractive issues, leaving uninformed subscribers with disproportionately large allocations in weaker ones.

@cornelli_goldreich_2003 report that oversubscription is positively correlated with the first-day aftermarket return in a sample of international equity issues. @aggarwal_prabhala_puri_2002 find that institutional allocation is positively related to first-day returns, only partly because of observed premarket demand. For French offerings, @derrien_2005 associates strong demand from individual investors with high offer prices, large initial returns and poor long-run performance.

In India, @neupane_poshakwale_2012 find that retail participation responds to institutional bids. @clarke_etal_2016 separate voluntary underpricing from the contribution of first-day trading in 362 Indian offerings from 2003 to 2014. They link the trading component to unmet demand among non-institutional investors. I use the recorded opening price to divide the day and test whether the subscription slope differs between the two returns. This comparison requires no estimate of the price the underwriter intended to set.

# Data and sample {#sec:data}

## Source and screens

I combined 30 overlapping workbooks from a commercial IPO database and kept the source rows for each listing. The export includes detailed records for {{n.core}} IPOs, of which {{n.mainboard_core}} listed on the Mainboard and {{n.sme_core}} on small and medium enterprise (SME) platforms. The latest listing in the export is dated 21 October 2026. The last listing to pass the Mainboard screens is dated 8 October 2026. All results for 2026 cover a partial year.

Of the Mainboard IPOs, {{n.broad}} pass the price, subscription and date screens in @tbl:sample. I refer to these listings as the broad sample. The financial statements needed for the regressions are available for only {{n.early_joint}} of {{n.early_valid}} eligible listings in 2007–2010, compared with {{n.late_joint}} of {{n.late_valid}} from 2011 onwards. This break in coverage sets the start of the primary sample.

: Construction of the primary sample. Screens apply in the order shown. QIB denotes qualified institutional buyers and NII non-institutional investors. {#tbl:sample}

SME listings are excluded from every regression. Of {{n.sme}} SME listings that pass the price, demand and date screens, {{sme.near5}} ({{sme.near5_share}}) closed within one basis point of a 5% move from the open and {{sme.open90}} opened at exactly 90% above issue. Returns that bunch at fixed values need a different model. The descriptive comparison is in @sec:diagnostics.

## Variables

Subscription is the final reported multiple: shares bid for divided by shares offered, for the issue as a whole and for each investor category. The categories are qualified institutional buyers (QIB), non-institutional investors (NII) and retail investors. The vendor's definitions are used without reconstruction. Multiples are strongly right-skewed, so the regressions use $T=\ln(1+\text{total multiple})$.

I control for log issue size, the fraction of the offer sold by existing shareholders (offer for sale, or OFS), log total assets, profit after tax (PAT) divided by assets, and listing year. The median offer size was ₹{{median.size}} crore and the median OFS share was {{median.ofs}}. One crore is ten million. All issues in the primary sample used bookbuilding. I require the accounting period to end before bidding begins. The snapshot gives no publication date for the accounts.

## The two returns

Let $I$, $O$ and $C$ be the issue, opening and closing prices. The simple returns $R_o=O/I-1$ and $R_d=C/O-1$ compound to the issue-to-close return,

$$
(1+R_o)(1+R_d)=C/I,
$$ {#eq:compound}

so a simple sum omits the product of the two returns. The log returns add exactly, $\ln(O/I)+\ln(C/O)=\ln(C/I)$. I use simple returns to report differences in percentage points and log returns to decompose the full-day return. Neither measure includes a market adjustment.

: Distribution of listing-day simple returns, {{n.primary}} primary IPOs. SD is the standard deviation. Exact zeros account for the remaining share. {#tbl:returns}

The median opening premium was {{median.io}}% and the median intraday return was {{median.oc}}% (@tbl:returns). The dispersion of intraday returns, with a standard deviation of {{sd.oc}} percentage points, owes much to one year. The {{n.2011}} listings in 2011 account for all {{y2011.extreme}} intraday moves exceeding 50% in absolute value and {{y2011.ss}} of the intraday sum of squared deviations.

# Model and inference {#sec:model}

For each return $j$, I fit by ordinary least squares, with equal weight on each IPO,

$$
y_{ij}=\alpha_j+\beta_j T_i+x_i'\gamma_j+\delta_{j,t(i)}+\varepsilon_{ij},
$$ {#eq:model}

where $x_i$ contains the four offer and accounting controls in @sec:data and $\delta_{j,t(i)}$ denotes the listing-year effect. I use the same {{n.primary}} IPOs and regressors for each outcome.

The quantity of interest is $\beta_o-\beta_d$, the gap between the opening and intraday slopes. I estimate it by using the difference between each IPO's two returns as the outcome in @eq:model. The slope equals the difference between the separate slopes, and its standard error accounts for the covariance between an IPO's two returns. Observing that one slope is statistically significant and the other is not would not be a test of their difference.

Magnitudes refer to a move in total subscription from its 25th to its 75th percentile, {{p25.full}} to {{p75.full}} times, a change of {{delta_t}} in $T$. For simple returns these come from separate regressions in percentage points and are not conversions of the log estimates.

The main intervals are clustered by calendar month of listing, with the usual small-sample correction (CR1) and $t$ critical values with one fewer degree of freedom than the number of months [see @cameron_miller_2015]. Clustering allows IPOs listed in the same month to share unobserved shocks. The heteroskedasticity-robust HC3 estimator of @mackinnon_white_1985 is reported alongside it as an alternative that treats IPOs as independent.

The analysis is retrospective. Four tests on investor categories were specified first and form one family with the adjustment of @holm_1979 (@sec:mix). The focus on total subscription, the choice of 2011 as a starting year, and the month, size, investor-mix, retracement and validation analyses followed inspection of the same data. They are exploratory, and their intervals are not adjusted for the number of comparisons. The [[docs/methodology.md|methodology notes]] record the order of the work.

# Main result {#sec:main}

The pattern is visible before any regression. @fig:quintiles divides the primary sample into five groups by total subscription. The median opening return rises from {{q1.io}}% in the lowest group to {{q5.io}}% in the highest. The median intraday return rises from {{q1.oc}}% to {{q5.oc}}%. The top-minus-bottom spread is {{spread.io}} percentage points at the open and {{spread.oc}} points intraday.

![Median simple returns by quintile of total subscription, {{n.primary}} primary IPOs. Bars are 95% percentile intervals from 5,000 resamples of listing months with group membership fixed.](figures/subscription_quintiles.png){#fig:quintiles}

After adjustment for offer characteristics, financials and year, the fitted difference between the 75th and 25th percentiles of subscription is {{pp.io}} percentage points at the open and {{pp.oc}} points from open to close (@tbl:main). Estimating the gap directly gives {{pp.gap}} points. The estimates are rounded separately.

: Association of total subscription with listing-day returns, {{n.primary}} primary IPOs. The second column is the change in percentage points (pp) for the interquartile move in subscription. Log slopes are per unit of ln(1 + total subscription). Intervals are 95% and clustered by listing month except in the last column. {#tbl:main}

The log-return slopes add up before rounding. The issue-to-close slope of {{slope1.ic}} splits into {{slope1.io}} up to the open and {{slope1.oc}} thereafter. Both methods of estimating uncertainty put the gap of {{slope1.gap}} well above zero.

For the intraday log return alone, the month-clustered interval just excludes zero and the HC3 interval just includes it. For the simple intraday return both intervals include zero. The clustered interval also allows a difference of nearly three percentage points. I set no threshold in advance for treating a difference as economically negligible.

Adding subscription to the controls raises the in-sample $R^2$ for the opening log return from {{r2base.io}} to {{r2full.io}}. For the intraday log return it rises from {{r2base.oc}} to {{r2full.oc}}.

# Alternative explanations {#sec:alternatives}

## Common conditions in the listing month

Subscription and opening premiums could both be high simply because the market is buoyant. Listing-year indicators absorb such conditions only coarsely. Replacing them with an indicator for each listing month compares IPOs only with others listed in the same month. This requires at least two eligible IPOs in a month, which drops {{month.lost}} listings and leaves {{month.n}} in {{month.months}} months. @tbl:month estimates both versions on those same {{month.n}} IPOs.

: Log slopes on ln(1 + total subscription) with year or month indicators, {{month.n}} IPOs in {{month.months}} listing months. Intervals are 95% and clustered by listing month. {#tbl:month}

The paired slope with month indicators is {{month.gap}}, close to the estimate with year indicators. Conditions that shift the returns of all IPOs in a month by the same amount cannot account for the gap. Shocks on particular days, or market conditions that affect some IPOs more than others, still could.

The month indicators remove monthly averages from both returns and regressors. Clustering allows the residuals of IPOs listed in the same month to move together and affects the standard errors alone.

With month indicators there are more coefficients than independent cluster contributions, and the full clustered covariance matrix is singular. Residuals sum to zero within every month, so the months provide information about the {{month.rank}} remaining regressors only. A joint test of every coefficient would therefore be unavailable. The test used here involves a single coefficient whose estimated variance is positive, and HC3 gives a narrower interval, {{month.gap.hc3}}.

## Sample composition and controls

@fig:sensitivity repeats the main regression on other samples. The paired log slope lies between {{sens.low}} and {{sens.high}} in the year-indicator variants. Leaving out one listing year at a time gives a range of {{omit.low}} to {{omit.high}} (@tbl:omit). The intraday slope is less stable in relative terms. Without 2011, the year with the extreme intraday moves, it is {{no2011.oc}}, and the interval now includes zero.

![Log-return slopes on ln(1 + total subscription) across samples and controls. The number of IPOs is in parentheses. Bars are 95% intervals clustered by listing month. Rows other than the second use listing-year indicators.](figures/slope_sensitivity.png){#fig:sensitivity}

## Issue size {#sec:size}

A 2012 circular from India's securities regulator set first-day price bands in the normal session at 5% on either side of the reference price for issues up to ₹250 crore and 20% for larger issues [@sebi_2012]. A tighter band could limit the variation in intraday returns. I use issue size as a proxy and compare rank correlations on either side of ₹250 crore for the {{n.no_2011}} primary listings from 2012 onwards (@tbl:size).

: Spearman correlation between total subscription and the open-to-close return, by issue size, listings from 2012. Intervals are 95% percentile intervals from 5,000 resamples of listing months. {#tbl:size}

In the full set the correlation is {{size.all.small}} for smaller issues and {{size.all.large}} for larger ones. Closer to the cutoff the difference shrinks from {{size1.all}} to {{size1.150_350}}, with an interval wide enough to allow a large gap in either direction. Issues far from ₹250 crore differ in many respects besides their price band, and few lie near it. Among the smaller issues {{size.near5}} closed within one basis point of a 5% move, but the data do not record the reference price or whether a band was binding. These results do not support a causal reading of the threshold.

# Investor composition {#sec:mix}

In the four original tests I replace $T$ with three variables, each the natural log of one plus the subscription multiple for QIB, NII or retail investors. Two use the broad sample and ask whether an equal increase in all three transformed variables is associated with a higher opening return and a larger opening-minus-intraday gap. Two use the {{n.joint}} IPOs with eligible accounts and ask whether the three slopes are jointly zero in each leg.

: Original family of four tests on investor categories. The first two rows test the sum of the three category slopes in the broad sample with offer controls. The last two test that all three slopes are zero, adding accounting controls. Holm adjustment is applied within each column of p-values. {#tbl:family}

All four tests reject their null hypotheses at the 5% level after Holm adjustment (@tbl:family). For the joint test of the three intraday slopes, the adjusted p-values are {{holm.hc3}} using HC3 and {{holm.cr1}} with month clustering. Because the regression omits total subscription, the three slopes can reflect both overall demand and the composition of bids.

To isolate differences in investor mix at a given level of total subscription, I add two contrasts to the main model. One compares QIB with retail demand. The other compares NII demand with the average of the two. The joint test for intraday returns gives a month-clustered p-value of {{mix.full.cr1}} in the primary sample.

The vendor also reports QIB demand excluding anchor investors, who receive a separate allocation. This measure covers {{n.primary_ex}} of the {{n.primary}} IPOs (@tbl:mix). The {{mix.lost}} omitted listings include all {{mix.full.extreme}} extreme intraday moves and all but {{mix.matched.n2011}} of the {{n.2011}} listings from 2011. Keeping the original QIB definition and restricting the sample alone brings the p-value to {{mix.matched.cr1}}. Excluding anchors on those same listings brings it to {{mix.ex.cr1}}. The evidence for a role of investor mix thus strengthens even before the definition changes.

: Joint test that investor mix adds to total subscription for the open-to-close log return. “Extreme” counts absolute intraday moves above 50%. Added R² is the in-sample gain from the two contrasts. No multiplicity adjustment is applied. {#tbl:mix}

For the difference between opening and intraday returns, the same two contrasts add little in the full primary sample (p = {{mix.gap}}). The category multiples describe bids relative to the shares reserved for each group. They reveal neither who traded after listing nor how those trades performed.

# Do large premiums fade? {#sec:retracement}

@tbl:retracement groups IPOs by the size of the opening premium. A listing can give up part of that premium during the day and still close above the issue price.

: Intraday behaviour by opening premium, {{n.primary}} primary IPOs. The last column is the share whose closing price returned to the issue price or passed through it. It is undefined for listings that opened at the issue price. {#tbl:retracement}

Of the {{high.n}} IPOs opening more than 25% above issue, {{high.loss}} closed below the open. All {{high.above}} closed above issue. The corresponding count above issue in the broad sample was {{broad.high.above}} out of {{broad.high.n}}. Among IPOs with a positive opening premium of at most 10%, {{low.full}} of {{low.n}} closed at or below issue. A smaller premium takes less of a fall to erase.

Comparing the group above 25% with the group above 0% and up to 10%, the difference in median intraday returns was {{gap.median}} percentage points. The difference in the share closing below the open was {{gap.loss}} points. Both intervals allow sizeable differences in either direction.

The opening price enters both returns. Recording it too high inflates the premium and depresses the intraday return, creating an apparent reversal. If the overstatement were systematically greater for heavily subscribed IPOs, it would also widen the estimated gap in @sec:main. A second source for opening prices would help assess this risk.

# Validation on later years {#sec:validation}

The estimates so far describe the sample used to fit them. To see whether the association carries over between periods, I fit each model on all primary listings before a given year and predict the listings of that year, for 2020 to the available part of 2026. The first training set has {{fold.first}} IPOs, and {{fold.test}} are predicted in total. Because indicators for future years cannot be estimated, a linear time trend replaces them. Three predictions are compared: the historical mean return, the controls, and the controls with total subscription.

![Change in root mean squared error (RMSE) when total subscription is added, by evaluation year. Negative values are improvements. Blue bars compare with the model containing only controls, grey bars with the mean return of earlier years. Both panels use the same vertical scale.](figures/annual_validation.png){#fig:validation}

I count a year as an improvement when both the mean absolute error (MAE) and the root mean squared error (RMSE) fall. For opening returns, the model with subscription beat the controls in {{years.io.controls}} of seven years and the historical mean in {{years.io.mean}} of seven (@fig:validation). The historical mean did better in 2025. For intraday returns, both errors fell relative to the controls in {{years.oc.controls}} years. Both fell relative to the historical mean in just {{years.oc.mean}} year (2023). Across all {{fold.test}} predictions the historical mean had the lowest intraday MAE and RMSE (@tbl:validation).

: Prediction errors for log returns, {{fold.test}} primary IPOs listed from 2020 to October 2026. MAE is the mean absolute error and RMSE the root mean squared error. {#tbl:validation}

The annual comparisons measure stability over time. I had already examined all seven years when choosing the models, and the snapshot does not establish whether each input was public before trading began.

# Limitations {#sec:limits}

Market sentiment can affect the terms of an issue, the bids it attracts and the price at which it opens. Even among IPOs listed in the same month, these common influences make a causal interpretation difficult. Month clustering also leaves any dependence across months unaccounted for.

An investor who bids for shares may receive only part of the requested allocation or none at all. The records give no executable quotes or trading costs, so the price changes alone cannot establish what a subscriber or a buyer at the open could have earned.

The data come from one vendor. The snapshot has not been checked against a complete list of Indian IPOs. Listings dropped for lack of financial statements may differ from those retained. The vendor does not identify the exchange for the opening and closing prices or give verified release dates for accounts and subscription figures.

# Conclusion

In this sample of Indian Mainboard IPOs, the association between subscription and the opening premium is much larger than the association between subscription and the return from open to close. The difference persists among listings in the same month.

For a buyer at the open, the second return is the relevant one. Although investor categories help explain some intraday variation, the historical mean gave smaller pooled intraday errors than the model using total subscription. A prospective test would require dated inputs and listings excluded from model selection.

# Data and code {-}

The project repository contains the [[reports/tables|aggregate tables]], analysis code and [[docs/reproducibility.md|instructions for rebuilding the paper]]. Re-estimating the tables requires separate access to the vendor data.

# References {-}

::: {#refs}
:::

<!-- appendix -->

# Additional diagnostics {#sec:diagnostics}

**Coverage.** @fig:coverage shows the break in financial coverage before 2011 and the uneven number of listings across years.

![Mainboard IPOs by listing year and data coverage. Bars are overlaid, so the full height of each is the number of IPOs with detailed records.](figures/coverage_by_year.png){#fig:coverage}

**Return distributions.** @fig:distributions plots the three returns for the primary sample. The opening return has a long right tail, while the intraday return is nearly centred on zero.

![Cumulative distribution of listing-day simple returns, {{n.primary}} primary IPOs. The right panel enlarges the centre of the left panel.](figures/return_distributions.png){#fig:distributions}

**Stability across years.** @fig:annual gives the rank correlation of subscription with each return in every year with at least ten listings in the broad sample. @tbl:omit repeats the main regression with each year left out.

: Log slopes on ln(1 + total subscription) with one listing year omitted. Intervals are 95% and clustered by listing month. {#tbl:omit}

![Spearman correlation between total subscription and listing-day returns by year, {{n.broad}} IPOs in the broad sample. Numbers along the bottom are IPO counts. Years with fewer than ten listings are not plotted.](figures/annual_correlations.png){#fig:annual}

```{=latex}
\FloatBarrier
```

**Regression design.** The main design has {{design.k}} columns and full rank. The largest variance inflation factor is {{design.vif}} and the largest leverage is {{design.h}}. In the {{n.joint}}-IPO sample used for the last two tests in @tbl:family, the two listings from 2010 share a month, which leaves the clustered covariance matrix one short of full rank ({{joint.rank}} of {{joint.k}}). The three category restrictions tested there remain estimable. The [[reports/tables/regressions/influence.csv|influence table]] summarises how much the subscription slope changes when one IPO is dropped.

**SME listings.** @fig:sme compares the broad Mainboard sample with SME listings. The steps at 5% intraday moves and at a 90% opening premium are visible in the SME curves.

![Cumulative distribution of simple returns for Mainboard and SME listings. Dotted lines mark a 90% opening premium and intraday moves of 5% in either direction. The horizontal axes are truncated.](figures/mainboard_sme_returns.png){#fig:sme}

**Additional figures.** The repository also contains plots of [[reports/figures/subscription_deciles.png|return dispersion by subscription decile]], [[reports/figures/demand_correlations.png|correlations between investor categories]] and [[reports/figures/investor_profiles.png|institutional and retail demand profiles]].
