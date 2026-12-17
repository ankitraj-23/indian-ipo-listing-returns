# Data dictionary

## Core entities

| Table | Meaning |
|---|---|
| companies | Company identities normalised by whitespace and case, separate from security/event identities |
| issues | IPO issue events with source identifiers, dates, classification and offering terms |
| organisations | Source-named organisations; aliases and historical renames are not inferred |
| issue_organisations | One issue/organisation/role link; lead manager, registrar or market maker |
| financials | One supplied issue-level financial snapshot with its period-end date |
| subscriptions | Final category-wise subscription summary, not a daily time series |
| performance | Listing prices/returns and available dated vendor market-return snapshot |
| source_files | Original filenames, Drive URLs, SHA-256 checksums, source periods, data-row counts and import status |
| source_rows | Every supplied field in its original row payload, sheet name, Excel row number and verified issue link where available |
| quality_items | Explicit unresolved source/import findings |
| manual_mappings | Persistent reviewed source-row/issue mappings, with evidence, reviewer and timestamp |
| dataset_state | Import revision and audit metadata |

### Lock-in tables

These are added in schema version 2 and filled only by `python -m ipo_db import-lockin`. The vendor build never writes them. Each row keeps `source`, `input_file_id` and the CSV `row_number`.

| Table | Meaning |
|---|---|
| input_files | One imported CSV per manifest ID: kind, file name, SHA-256 and row count |
| lockin_events | Confirmed anchor lock-in expiry (`anchor_30d` or `anchor_90d`) per issue, or a sourced `not_applicable`. Unknown events have no row. |
| daily_prices | Per issue, exchange, price basis and trade date: closing price (INR per share) and volume (shares), with the supplied ISIN, NSE symbol and BSE code |
| exchange_sessions | One row per exchange trading session |
| session_coverage | Inclusive date ranges where an exchange's session list is complete |

## Units and interpretation

| Fields | Unit / definition |
|---|---|
| issue_price, listing_open/close/high/low, eps_pre/post | INR per share |
| issue_size, fresh_issue, ofs, revenue, pat, assets, net_worth, borrowing, ebitda | INR crore |
| subscription total/qib/nii/retail/anchor etc. | Multiples (×), following vendor category definitions |
| applications, volume | Counts of applications or shares respectively |
| listing_day_volume | `performance.volume` as returned by `fetch`/`fetch_ipos`: vendor "Listing Day Volume" in shares, NULL when missing. The exchange it covers is not stated by the vendor. A company's listing exchange does not establish it. |
| daily_prices.close, daily_prices.volume | INR per share on the stated `price_basis`; shares traded on that exchange and date |
| close_return_pct | 100 × (first session on/after expiry close ÷ last session before expiry close − 1), same exchange and price basis |
| volume_change_pct | 100 × (post-session volume ÷ pre-session volume − 1); NULL when pre-session volume is zero |
| opening_gain | 100 × (listing opening price / issue price − 1) |
| closing_gain | 100 × (listing closing price / issue price − 1) |
| reported_closing_gain | Vendor percentage retained separately from calculated gain |
| market_gain | Vendor-reported issue-to-market return; adjustment methodology unverified |
| roe, roce | Percentages, as reported |
| debt_equity | Ratio |
| opening_date, closing_date, listing_date | Issue-event dates, stored as ISO date strings in SQLite |
| period_end | Supplied financial period-end date; period length is not established |
| market_as_of | Supplied Price As On date for vendor market observations |
| missing values | NULL, displayed as “—”; never automatically zero |

Percentages are stored in percentage points: a value of 10 means 10%, not 0.10. Numeric predicates exclude missing values. Zero-valued filters are valid. A calendar-year filter uses opening date unless the user selects listing-date basis. Calendar years run from January to December.

One IPO with several managers is counted once. Lead-manager counts overlap. `source_row_id` identifies the row supporting a structured observation; all other source rows remain inspectable. Additional fields such as promoters, address, allotment details and valuation ratios remain available in source payloads even where they are not primary filters.

## Research limitations

Current issue identity uses ISIN + opening date + issue type. Incomplete records missing ISIN use company name + opening date + type and require provider confirmation. Company identities do not merge merely because an ISIN matches.

Financial observations must not automatically be treated as pre-IPO information. The review queue flags a post-IPO financial period. Listing prices and listing-day volume are not assigned to NSE/BSE separately when the source does not establish that attribution. The vendor snapshot supplies no daily stock-price history, allotment dates, anchor lock-in expiry dates, benchmark adjustment, survival-bias correction or complete annual financial series.

Lock-in comparisons use only imported confirmed expiries, imported exchange calendars with stated coverage, and imported daily prices. Without those inputs, every event reports `expiry_unknown`. The statuses `not_applicable`, `no_price_data`, `calendar_coverage_missing` and `missing_observation` are defined in the [database guide](DATABASE_GUIDE.md#lock-in-comparison-optional). A missing observation is reported as missing and never replaced by a later trading day. The comparison is a two-session window. It applies no market or benchmark adjustment.

## Research dataset

`python -m research.dataset` writes `issues.csv`, one row per issue including excluded ones, to a private directory. It contains identifiers and must stay under the ignored `data/` directory. Variable construction and sample definitions are in the [methodology](methodology.md). The columns are:

| Columns | Content |
|---|---|
| issue_id, isin, company, *_source | Keys and links to the supporting source rows |
| status, category, issue_type, industry, pricing_method, sale_type | Vendor classifications |
| opening_date, closing_date, listing_date, listing_year, period_end, period_age_days | Dates, and days from the accounts to the subscription opening |
| issue_price, listing_open, listing_close, listing_high, listing_low, volume | Reported prices (INR per share) and shares traded |
| total, qib, qib_ex_anchor, anchor, nii, retail, with log1p_ versions | Subscription multiples and ln(1 + multiple) |
| issue_size, fresh_issue, ofs, ofs_share | Offer amounts in INR crore, and the validated offer-for-sale fraction |
| revenue, pat, assets, net_worth, borrowing, pat_assets, pat_revenue, ln_assets, ln_issue_size | Accounts in INR crore and derived ratios |
| simple_*, log_* | Returns for `io` (issue to open), `oc` (open to close) and `ic` (issue to close), as decimals |
| broad, joint, ex_anchor, modern, sme | Sample membership |
| core, ipo, prices_ok, demand_ok, dates_ok, ohlc_ok, financials_ok, prior_period, ex_anchor_ok, since_2020 | Individual screens |
| weekend, long_lag, stale, range_conflict, extreme_*, open_90pct, intraday_near_5pct | Diagnostic flags. They do not remove observations. |
