"""Read the workbench's vendor workbook formats into research tables."""

import collections
import datetime as dt
import hashlib
import json
import re
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
PERIODS = ["2007–2012", "2012–2017", "2017–2022", "2022–2027"]
STRUCTURED = {"Issue_Details", "Issue_Subscription", "Listing_Post_Listing_Performance"}
SOURCE_ONLY = {
    "Merchant_Banker_Performance", "Anchor_Investors",
    "IPO_Daily_Subscription_Category_wise", "IPO_Subscription_Detail_Category_wise",
    "Grey_Market_Premium_GMP",
}
# Kept across refreshes: reviewed mappings, audit state and supplemental lock-in inputs.
NOT_FROM_WORKBOOKS = {
    'manual_mappings', 'dataset_state', 'input_files', 'lockin_events', 'daily_prices',
    'exchange_sessions', 'session_coverage',
}
def uid(*parts): return hashlib.sha256('|'.join(str(p) for p in parts).encode()).hexdigest()[:24]
def norm(v): return re.sub(r'\s+', ' ', str(v or '').strip()).casefold()
def present(v): return v is not None and str(v).strip() not in ('','-','NA','N/A')
def date(v):
    if not present(v): return None
    if isinstance(v,(dt.date,dt.datetime)): return v.strftime('%Y-%m-%d')
    return dt.datetime.fromisoformat(str(v)).date().isoformat()
def serial(v):
    if isinstance(v,(dt.datetime,dt.date)): return v.isoformat()
    return v
def key(d):
    # Subscription-only incomplete issues receive explicit provisional name keys.
    return (str(d.get('ISIN')).strip() if present(d.get('ISIN')) else 'name:'+norm(d.get('Company')), date(d.get('Opening Date')), d.get('Issue Type') or 'IPO')
def kind(name):
    return re.split(r'_\d{1,2}_[A-Za-z]{3}_', name, maxsplit=1)[0]


def build_dataset(manifest):
    manifest = Path(manifest)
    mf = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(mf, list) or not mf:
        raise ValueError("The manifest must contain at least one workbook.")

    defs = json.loads((ROOT / "database/tables.json").read_text(encoding="utf-8"))
    numeric_warnings = []
    current_row = None

    def number(v):
        if not present(v):
            return None
        if isinstance(v, (int, float)):
            return v
        value = str(v).replace(",", "").strip()
        if not re.fullmatch(r"-?\d+(?:\.\d+)?", value):
            numeric_warnings.append((current_row, v))
            return None
        return float(value)

    tables = {table: {} for table in defs}
    staged = []
    inputs = []
    duplicate_rows = 0
    issue_by_name = {}

    def put(t,r): tables[t][r['id']]=r
    def flag(code,msg,issue=None,row=None,severity='review'):
        put('quality_items',dict(id=uid(code,msg,issue,row),issue_id=issue,source_row_id=row,severity=severity,code=code,message=msg))
    manifest_ids = set()
    for f in mf:
        source_key = f["id"]
        if not isinstance(source_key, str) or not source_key.strip() or source_key in manifest_ids:
            raise ValueError(f"Invalid or duplicate manifest source ID {source_key!r}")
        manifest_ids.add(source_key)
        period = f["period"]
        if isinstance(period, int) and not isinstance(period, bool) and 0 <= period < len(PERIODS):
            period = PERIODS[period]
        if not isinstance(period, str) or not period.strip():
            raise ValueError(f"Invalid period for {f['name']}")
        p = manifest.parent / f["path"]
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        source = uid(source_key, digest)
        k = f.get("kind") or kind(f["name"])
        if k not in STRUCTURED | SOURCE_ONLY:
            raise ValueError(f"Unsupported report kind {k!r} for {f['name']}")
        workbook = openpyxl.load_workbook(p, read_only=True, data_only=True)
        rs = []
        try:
            if "Preview" not in workbook.sheetnames:
                raise ValueError(f"{f['name']} has no Preview sheet")
            for sheet in workbook:
                rows = iter(sheet.values)
                headers = [str(v or "").strip() for v in next(rows, ())]
                if sheet.title == "Preview" and k in STRUCTURED:
                    required = {"Company", "Opening Date", "Issue Type"}
                    if k == "Issue_Details":
                        required.add("ISIN")
                    if missing := required.difference(headers):
                        raise ValueError(f"{f['name']} is missing columns {sorted(missing)}")
                for i, row in enumerate(rows, 2):
                    if not any(present(v) for v in row):
                        continue
                    d = {h: serial(v) for h, v in zip(headers, row) if h}
                    if sheet.title == "Preview" and k in STRUCTURED:
                        if not present(d.get("Company")) or not present(d.get("Opening Date")):
                            raise ValueError(f"{f['name']} row {i} is missing company or opening date")
                    rs.append((uid(source, sheet.title, i), sheet.title, i, d))
        finally:
            workbook.close()
        count=sum(1 for r in rs if r[1]=='Preview')
        status='structured' if k in STRUCTURED else 'needs_mapping' if k!='Merchant_Banker_Performance' else 'source_only'
        put('source_files',dict(id=source,name=f['name'],kind=k,period=period,url=f.get('url',''),sha256=digest,rows=count,status=status))
        for rid,sheet,n,d in rs:inputs.append((k,source,rid,sheet,n,d))
    # All issue events are created first, including incomplete subscription-only events.
    for k,source,rid,sheet,n,d in sorted(inputs,key=lambda r: {'Issue_Details':0,'Issue_Subscription':1,'Listing_Post_Listing_Performance':2}.get(r[0],3)):
        current_row = rid
        if sheet!='Preview' or k not in STRUCTURED:continue
        company = d["Company"]
        identity = key(d)
        name_key = (norm(company), identity[1], identity[2])
        iid = uid("issue", *identity)
        cid = uid("company", norm(company))
        prior = issue_by_name.setdefault(name_key, iid)
        if prior != iid or (iid in tables["issues"] and tables["issues"][iid]["company_id"] != cid):
            raise ValueError(
                f"Ambiguous issue identity for {company!r} on {identity[1]}. "
                "Review the company, date, type and ISIN across the active exports."
            )
        put("companies", dict(id=cid, name=company))
        if iid in tables['issues']:
            if k=='Issue_Details':duplicate_rows+=1
            continue
        put('issues',dict(id=iid,company_id=cid,isin=d.get('ISIN') or None,category=d.get('Issue Category') or None,industry=d.get('Industry') or None,state=d.get('State') or None,issue_type=d.get('Issue Type') or 'IPO',pricing_method=d.get('Pricing Method') or None,sale_type=d.get('Sale Type') or None,opening_date=date(d.get('Opening Date')),closing_date=date(d.get('Closing Date')),listing_date=date(d.get('Listing Date')),issue_price=number(d.get('Issue Price (Rs.)')),issue_size=number(d.get('Issue Amount (Rs.Cr.)')),fresh_issue=number(d.get('Fresh Issue (Rs.Cr.)')),ofs=number(d.get('Offer For Sale (Rs.Cr.)')),nse_symbol=d.get('NSE Symbol') or None,bse_code=str(d.get('BSE Scrip Code')) if present(d.get('BSE Scrip Code')) else None,status='core' if k=='Issue_Details' else 'incomplete',source_row_id=rid))
    # Preserve source rows and reject inconsistent overlaps in the same report type.
    structured_rows = {}
    for k,source,rid,sheet,n,d in inputs:
        current_row = rid
        iid=None
        if sheet=='Preview' and present(d.get('Company')):
            iid=issue_by_name.get((norm(d['Company']),date(d.get('Opening Date')),d.get('Issue Type') or 'IPO'))
        status='linked' if iid else 'metadata' if sheet!='Preview' else 'needs_mapping'
        if k=='Merchant_Banker_Performance' and iid:status='source_only'
        if iid and k in STRUCTURED:
            report_key = (iid, k)
            previous = structured_rows.setdefault(report_key, (d, source, sheet, n))
            if d != previous[0]:
                first = tables["source_files"][previous[1]]["name"]
                second = tables["source_files"][source]["name"]
                raise ValueError(
                    f"Conflicting {k} rows for {d['Company']!r} on {d['Opening Date']}: "
                    f"{first} ({previous[2]} row {previous[3]}) and "
                    f"{second} ({sheet} row {n}). Reconcile the active manifest."
                )
        put('source_rows',dict(id=rid,source_id=source,sheet=sheet,row_number=n,issue_id=iid,payload=json.dumps(d,ensure_ascii=False,separators=(',',':')),status=status))
        if sheet!='Preview':continue
        if not iid:
            staged.append(dict(source_id=source,kind=k,row_id=rid));continue
        if k in ('Issue_Details','Listing_Post_Listing_Performance'):
            for col,role in [('Lead Manager(S)','lead_manager'),('Registrar','registrar'),('Market Maker(S)','market_maker')]:
                for name in re.split(r',\s*',str(d.get(col) or '')):
                    if not present(name):continue
                    oid=uid('organisation',norm(name));put('organisations',dict(id=oid,name=name.strip(),normalised_name=norm(name)))
                    lid=uid(iid,oid,role)
                    if lid not in tables['issue_organisations']:put('issue_organisations',dict(id=lid,issue_id=iid,organisation_id=oid,role=role,source_row_id=rid))
        if k=='Issue_Details':
            if iid in tables['financials']:continue
            fin=dict(id=iid,issue_id=iid,period_end=date(d.get('Period Ended')),source_row_id=rid)
            for col,out in [('Revenue (Rs.Cr.)','revenue'),('Profit After Tax (Rs.Cr.)','pat'),('Assets (Rs.Cr.)','assets'),('Net Worth (Rs.Cr.)','net_worth'),('Total Borrowing (Rs.Cr.)','borrowing'),('EBITDA (Rs.Cr.)','ebitda'),('ROE %','roe'),('ROCE %','roce'),('Debt/Equity','debt_equity'),('EPS (Pre-Issue)','eps_pre'),('EPS (Post-Issue)','eps_post')]:fin[out]=number(d.get(col))
            put('financials',fin)
            if fin['period_end'] and fin['period_end']>tables['issues'][iid]['opening_date']:flag('financial_period_after_ipo','Financial period ends after IPO opening. Do not use as a pre-IPO predictor without verification.',iid,rid)
        elif k=='Issue_Subscription':
            sub=dict(id=iid,issue_id=iid,source_row_id=rid)
            for col,out in [('Total (X)','total'),('QIB (X)','qib'),('QIB (Ex Anchor) (X)','qib_ex_anchor'),('Anchor (X)','anchor'),('NII (X)','nii'),('BNII (X)','bnii'),('SNII (X)','snii'),('Retail (X)','retail'),('Total - Applications','applications')]:sub[out]=number(d.get(col))
            put('subscriptions',sub)
        elif k=='Listing_Post_Listing_Performance':
            p=dict(id=iid,issue_id=iid,source_row_id=rid,market_as_of=date(d.get('Price As On')))
            for col,out in [('Open Price On Listing (Rs.)','listing_open'),('Close Price On Listing (Rs.)','listing_close'),('High Price On Listing (Rs.)','listing_high'),('Low Price On Listing (Rs.)','listing_low'),('Listing Day Volume','volume'),('Gain/Loss % - Issue Price V/S Close Price On Listing','reported_closing_gain'),('Gain/Loss % - Issue Price V/S Market Price','market_gain')]:p[out]=number(d.get(col))
            price=tables['issues'][iid]['issue_price']
            for src,out in [('listing_open','opening_gain'),('listing_close','closing_gain')]:p[out]=100*(p[src]/price-1) if price and p[src] is not None else None
            put('performance',p)
            if p['closing_gain'] is not None and p['reported_closing_gain'] is not None and abs(p['closing_gain']-p['reported_closing_gain'])>.02:flag('return_difference','Calculated listing closing return differs from source by more than 0.02 percentage points.',iid,rid)
    for rid,v in numeric_warnings:
        sr=tables['source_rows'].get(rid)
        fields=[c for c,x in json.loads(sr['payload']).items() if x==v] if sr else []
        flag('malformed_numeric',f'Unparseable numeric value {v!r} in {", ".join(fields)}. Raw value preserved; structured numeric value left missing.',sr['issue_id'] if sr else None,rid)
    for i in tables['issues'].values():
        if i['status']=='incomplete':flag('subscription_only','Subscription record has no matching issue-detail record. Kept as an incomplete issue.',i['id'],i['source_row_id'])
        if i['status']=='core' and i['id'] not in tables['performance']:flag('missing_performance','No listing-performance row supplied for this IPO.',i['id'],i['source_row_id'],'info')
    by_isin=collections.defaultdict(list)
    for i in tables['issues'].values():
        if i['isin']:by_isin[i['isin']].append(i)
    for isin,rs in by_isin.items():
        if len({r['company_id'] for r in rs})>1:
            for r in rs:flag('isin_multiple_companies',f'ISIN {isin} occurs on different company identities. Separate events retained; verify with provider.',r['id'],r['source_row_id'])
    for f in tables['source_files'].values():
        if f['status']=='needs_mapping':flag('missing_issue_identifier',f"{f['name']}: no company/IPO identifier available; {f['rows']} preview rows await verified mapping.")
    dataset={t:list(rs.values()) for t,rs in tables.items() if t not in NOT_FROM_WORKBOOKS}

    revision = hashlib.sha256(
        json.dumps(dataset, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    audit = {
        "revision": revision,
        "counts": {table: len(rows) for table, rows in dataset.items()},
        "core_issues": sum(row["status"] == "core" for row in dataset["issues"]),
        "incomplete_issues": sum(row["status"] == "incomplete" for row in dataset["issues"]),
        "overlapping_core_rows": duplicate_rows,
        "unlinked_preview_rows": len(staged),
    }
    return dataset, audit
