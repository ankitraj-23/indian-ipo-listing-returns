# Research data dictionary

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
| manual_mappings | Persistent reviewed source-row/issue mappings, with evidence, reviewer and timestamp; no mappings have been invented |
| dataset_state | Import revision and audit metadata |

## Units and interpretation

| Fields | Unit / definition |
|---|---|
| issue_price, listing_open/close/high/low, eps_pre/post | INR per share |
| issue_size, fresh_issue, ofs, revenue, pat, assets, net_worth, borrowing, ebitda | INR crore |
| subscription total/qib/nii/retail/anchor etc. | Multiples (×), following vendor category definitions |
| applications, volume | Counts of applications or shares respectively |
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

Percentages are stored in percentage points: a value of 10 means 10%, not 0.10. Numeric predicates exclude missing values. Zero-valued filters are valid. A calendar-year filter uses opening date unless the user selects listing-date basis. The app does not silently reinterpret a calendar year as a financial year.

One IPO with several managers is counted once. Lead-manager counts overlap. `source_row_id` identifies the row supporting a structured observation; all other source rows remain inspectable. Additional fields such as promoters, address, allotment details and valuation ratios remain available in source payloads even where they are not primary filters.

## Research limitations

Current issue identity uses ISIN + opening date + issue type. Incomplete records missing ISIN use company name + opening date + type and require provider confirmation. Company identities do not merge merely because an ISIN matches.

Financial observations must not automatically be treated as pre-IPO information. The review queue flags a post-IPO financial period. Listing prices are not assigned to NSE/BSE separately when the source does not establish that attribution. No daily stock-price history, benchmark adjustment, survival-bias correction or complete annual financial series is supplied by this prototype.
