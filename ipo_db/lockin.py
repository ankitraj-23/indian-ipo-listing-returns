"""Import confirmed lock-in inputs and compare prices around anchor lock-in expiries.

Nothing here estimates an expiry date or a price. Expiry dates come from confirmed input
rows, comparison sessions come from an imported exchange calendar with stated coverage,
and prices come from imported daily rows for the same exchange and price basis.
"""

import bisect
import csv
import datetime as dt
import hashlib
import io
import json
import math
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from . import IPO_ORDER, LOCKIN_TABLES, SCHEMA_VERSION, SELECT_IPOS
from . import connect_readonly, ipo_filters, schema_version

EVENTS = ("anchor_30d", "anchor_90d")
IDENTIFIERS = ("issue_id", "isin", "nse_symbol", "bse_code")
# Required CSV columns per manifest kind. Events and prices also need an identifier column.
KINDS = {
    "lockin_events": ("event", "status", "expiry_date", "source"),
    "daily_prices": ("exchange", "trade_date", "price_basis", "close", "volume", "source"),
    "exchange_sessions": ("exchange", "session_date", "source"),
    "session_coverage": ("exchange", "start_date", "end_date", "source"),
}
TABLE = {
    "lockin_events": "lockin_events", "daily_prices": "daily_prices",
    "exchange_sessions": "exchange_sessions", "session_coverage": "session_coverage",
}
NATURAL_KEY = {
    "lockin_events": ("issue_id", "event"),
    "daily_prices": ("issue_id", "exchange", "price_basis", "trade_date"),
    "exchange_sessions": ("exchange", "session_date"),
    "session_coverage": ("exchange", "start_date", "end_date"),
}
MAX_REPORTED_ERRORS = 20


def uid(*parts):
    return hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:24]


def require_lockin_schema(conn, db_path):
    version = schema_version(conn)
    if version != SCHEMA_VERSION:
        raise ValueError(
            f"{db_path} uses schema version {version} and has no lock-in tables. Create an "
            f"upgraded copy first: python -m ipo_db upgrade --db {db_path} --out <new-file>.sqlite3"
        )


# ---------------------------------------------------------------- parsing helpers


class RowError(ValueError):
    pass


def clean(value):
    return " ".join(str(value or "").split())


def iso_date(value, field):
    text = clean(value)
    try:
        parsed = dt.date.fromisoformat(text)
    except ValueError:
        raise RowError(f"{field} {text!r} is not a YYYY-MM-DD date") from None
    if parsed.isoformat() != text:
        raise RowError(f"{field} {text!r} is not a YYYY-MM-DD date")
    return text


def price(value):
    text = clean(value)
    if not re.fullmatch(r"\d+(?:\.\d+)?", text):
        raise RowError(f"close {text!r} must be a plain positive number such as 123.45")
    number = float(text)
    if not math.isfinite(number) or number <= 0:
        raise RowError(f"close {text!r} must be greater than zero")
    return number


def share_count(value):
    text = clean(value)
    if not re.fullmatch(r"\d+", text):
        raise RowError(f"volume {text!r} must be a whole number of shares without separators")
    return int(text)


def exchange_code(value):
    code = clean(value).upper()
    if not code:
        raise RowError("exchange is required")
    return code


def required_text(value, field):
    text = clean(value)
    if not text:
        raise RowError(f"{field} is required")
    return text


def identifier(field, value):
    text = clean(value)
    return text if field in ("issue_id", "bse_code") else text.upper()


class IssueResolver:
    """Match input rows to issues by issue_id or by identifiers that select exactly one issue."""

    def __init__(self, conn):
        self.issues = {}
        self.index = {field: {} for field in IDENTIFIERS[1:]}
        for issue_id, isin, nse, bse, listing_date in conn.execute(
            "SELECT id, isin, nse_symbol, bse_code, listing_date FROM issues"
        ):
            self.issues[issue_id] = listing_date
            for field, value in (("isin", isin), ("nse_symbol", nse), ("bse_code", bse)):
                if value and clean(value):
                    self.index[field].setdefault(identifier(field, value), set()).add(issue_id)

    def resolve(self, row):
        given = {f: identifier(f, row[f]) for f in IDENTIFIERS if clean(row.get(f))}
        if not given:
            raise RowError("supply issue_id, isin, nse_symbol or bse_code")
        candidates = None
        if "issue_id" in given:
            if given["issue_id"] not in self.issues:
                raise RowError(f"issue_id {given['issue_id']!r} is not in this database")
            candidates = {given["issue_id"]}
        for field, value in given.items():
            if field == "issue_id":
                continue
            matches = self.index[field].get(value, set())
            if not matches:
                raise RowError(f"no issue has {field} {value!r}")
            candidates = set(matches) if candidates is None else candidates & matches
        if not candidates:
            raise RowError(f"identifiers {given} point to different issues")
        if len(candidates) > 1:
            raise RowError(
                f"identifiers {given} match {len(candidates)} issues; add issue_id to choose one"
            )
        return candidates.pop(), given


def parse_rows(kind, name, data, resolver):
    """Validate one CSV file and return insertable rows plus ignored column names."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(f"{name} is not UTF-8 text") from None
    reader = csv.DictReader(io.StringIO(text, newline=""))
    headers = [clean(h) for h in (reader.fieldnames or [])]
    if not headers:
        raise ValueError(f"{name} has no header row")
    if len(set(headers)) != len(headers):
        raise ValueError(f"{name} repeats a column name")
    reader.fieldnames = headers
    missing = [c for c in KINDS[kind] if c not in headers]
    if kind in ("lockin_events", "daily_prices") and not set(IDENTIFIERS) & set(headers):
        missing.append("one of " + "/".join(IDENTIFIERS))
    if missing:
        raise ValueError(f"{name} is missing columns {missing}")
    known = set(KINDS[kind]) | (set(IDENTIFIERS) if kind in ("lockin_events", "daily_prices") else set())
    ignored = [h for h in headers if h not in known]

    rows, errors = [], []
    for number, raw in enumerate(reader, 2):
        if None in raw:
            errors.append(f"{name} row {number}: more values than columns")
            continue
        if not any(clean(v) for v in raw.values()):
            continue
        try:
            rows.append(parse_row(kind, raw, number, resolver))
        except RowError as error:
            errors.append(f"{name} row {number}: {error}")
    if errors:
        shown = errors[:MAX_REPORTED_ERRORS]
        more = len(errors) - len(shown)
        raise ValueError("Rejected input. Nothing was imported.\n" + "\n".join(shown)
                         + (f"\n... and {more} more" if more else ""))
    return rows, ignored


def parse_row(kind, raw, number, resolver):
    row = {"source": required_text(raw.get("source"), "source"), "row_number": number}
    if kind == "lockin_events":
        issue_id, _ = resolver.resolve(raw)
        event = clean(raw.get("event")).lower()
        if event not in EVENTS:
            raise RowError(f"event {event!r} must be one of {', '.join(EVENTS)}")
        status = clean(raw.get("status")).lower()
        expiry = clean(raw.get("expiry_date"))
        if status == "confirmed":
            expiry = iso_date(expiry, "expiry_date")
            listing = resolver.issues[issue_id]
            if listing and expiry <= listing:
                raise RowError(f"expiry_date {expiry} is not after the listing date {listing}")
        elif status == "not_applicable":
            if expiry:
                raise RowError("leave expiry_date blank when status is not_applicable")
            expiry = None
        else:
            raise RowError(
                f"status {status!r} must be confirmed or not_applicable; omit the row when unknown"
            )
        row.update(issue_id=issue_id, event=event, status=status, expiry_date=expiry)
    elif kind == "daily_prices":
        issue_id, given = resolver.resolve(raw)
        trade_date = iso_date(raw.get("trade_date"), "trade_date")
        listing = resolver.issues[issue_id]
        if listing and trade_date < listing:
            raise RowError(f"trade_date {trade_date} is before the listing date {listing}")
        row.update(
            issue_id=issue_id, exchange=exchange_code(raw.get("exchange")),
            price_basis=required_text(raw.get("price_basis"), "price_basis").lower(),
            trade_date=trade_date, close=price(raw.get("close")),
            volume=share_count(raw.get("volume")), isin=given.get("isin"),
            nse_symbol=given.get("nse_symbol"), bse_code=given.get("bse_code"),
        )
    elif kind == "exchange_sessions":
        row.update(exchange=exchange_code(raw.get("exchange")),
                   session_date=iso_date(raw.get("session_date"), "session_date"))
    else:
        start = iso_date(raw.get("start_date"), "start_date")
        end = iso_date(raw.get("end_date"), "end_date")
        if start > end:
            raise RowError(f"start_date {start} is after end_date {end}")
        row.update(exchange=exchange_code(raw.get("exchange")), start_date=start, end_date=end)
    return row


# ---------------------------------------------------------------- import


def read_manifest(manifest):
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(entries, list) or not entries:
        raise ValueError("The lock-in manifest must list at least one input file.")
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Each manifest entry must be an object with id, kind and path.")
        entry_id = entry.get("id")
        if not isinstance(entry_id, str) or not entry_id.strip() or entry_id in seen:
            raise ValueError(f"Invalid or duplicate manifest input ID {entry_id!r}")
        seen.add(entry_id)
        if entry.get("kind") not in KINDS:
            raise ValueError(f"{entry_id}: kind must be one of {', '.join(KINDS)}")
        if not isinstance(entry.get("path"), str) or not (manifest.parent / entry["path"]).is_file():
            raise ValueError(f"{entry_id}: file {entry.get('path')!r} not found next to the manifest")
    return entries


def import_lockin_inputs(manifest, db_path, *, replace=False):
    """Import every file in a lock-in manifest in one transaction.

    Re-running with unchanged files is a no-op. A file whose content changed under the same
    manifest ID is rejected unless replace=True, which swaps that file's rows. Any invalid
    row, duplicate key or ambiguous issue match rolls the whole import back.
    """
    manifest, path = Path(manifest), Path(db_path)
    entries = read_manifest(manifest)
    if not path.is_file():
        raise ValueError(f"{path} does not exist. Build or upgrade a database first.")
    report = []
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN IMMEDIATE")
        require_lockin_schema(conn, path)
        resolver = IssueResolver(conn)
        for entry in entries:
            entry_id, kind = entry["id"], entry["kind"]
            name = entry.get("name") or Path(entry["path"]).name
            data = (manifest.parent / entry["path"]).read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            table = TABLE[kind]
            action = "imported"
            prior = conn.execute(
                "SELECT kind, sha256, rows FROM input_files WHERE id = ?", (entry_id,)
            ).fetchone()
            if prior:
                if prior[0] != kind:
                    raise ValueError(f"{entry_id} was imported as {prior[0]}, not {kind}.")
                if prior[1] == digest:
                    report.append(dict(id=entry_id, kind=kind, name=name, rows=prior[2],
                                       status="unchanged"))
                    continue
                if not replace:
                    raise ValueError(
                        f"{entry_id} was imported earlier from different content. Rerun with "
                        "--replace to swap its rows, or give the new file a new ID."
                    )
                conn.execute(f"DELETE FROM {table} WHERE input_file_id = ?", (entry_id,))
                conn.execute("DELETE FROM input_files WHERE id = ?", (entry_id,))
                action = "replaced"
            rows, ignored = parse_rows(kind, name, data, resolver)
            conn.execute(
                "INSERT INTO input_files (id, kind, name, sha256, rows) VALUES (?, ?, ?, ?, ?)",
                (entry_id, kind, name, digest, len(rows)),
            )
            insert_rows(conn, kind, entry_id, name, rows)
            report.append(dict(id=entry_id, kind=kind, name=name, rows=len(rows), status=action,
                               ignored_columns=ignored))
        if conn.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Import would leave an invalid link. Nothing was imported.")
        counts = {t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in LOCKIN_TABLES}
    return {"database": str(path), "inputs": report, "counts": counts}


def insert_rows(conn, kind, entry_id, name, rows):
    table, key = TABLE[kind], NATURAL_KEY[kind]
    for row in rows:
        row = dict(row, id=uid(kind, *(row[k] for k in key)), input_file_id=entry_id)
        columns = ", ".join(f'"{c}"' for c in row)
        values = ", ".join(f":{c}" for c in row)
        try:
            conn.execute(f"INSERT INTO {table} ({columns}) VALUES ({values})", row)
        except sqlite3.IntegrityError:
            where = " AND ".join(f"{k} = ?" for k in key)
            other = conn.execute(
                f"SELECT input_file_id, row_number FROM {table} WHERE {where}",
                [row[k] for k in key],
            ).fetchone()
            described = ", ".join(f"{k}={row[k]}" for k in key)
            if other is None:
                raise
            origin = "an earlier row of the same file" if other[0] == entry_id else f"input {other[0]!r}"
            raise ValueError(
                f"Rejected input. Nothing was imported.\n{name} row {row['row_number']}: duplicate "
                f"key ({described}) already supplied by {origin}, row {other[1]}."
            ) from None


# ---------------------------------------------------------------- analysis


class Calendar:
    """Sessions for one exchange plus the date ranges where that session list is complete."""

    def __init__(self, conn, exchange):
        self.sessions = [r[0] for r in conn.execute(
            "SELECT session_date FROM exchange_sessions WHERE exchange = ? ORDER BY session_date",
            (exchange,),
        )]
        self.coverage = []
        for start, end in conn.execute(
            "SELECT start_date, end_date FROM session_coverage WHERE exchange = ? "
            "ORDER BY start_date, end_date", (exchange,),
        ):
            start, end = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
            if self.coverage and start <= self.coverage[-1][1] + dt.timedelta(days=1):
                self.coverage[-1][1] = max(self.coverage[-1][1], end)
            else:
                self.coverage.append([start, end])

    def covered(self, first, last):
        """True when every date from first to last is inside stated coverage (empty range is True)."""
        if first > last:
            return True
        return any(start <= first and last <= end for start, end in self.coverage)

    def last_before(self, day):
        """The last session before day, or None when coverage cannot establish it."""
        i = bisect.bisect_left(self.sessions, day.isoformat())
        if i == 0:
            return None
        candidate = dt.date.fromisoformat(self.sessions[i - 1])
        ok = self.covered(candidate + dt.timedelta(days=1), day - dt.timedelta(days=1))
        return candidate if ok else None

    def first_on_or_after(self, day):
        """The first session on or after day, or None when coverage cannot establish it."""
        i = bisect.bisect_left(self.sessions, day.isoformat())
        if i == len(self.sessions):
            return None
        candidate = dt.date.fromisoformat(self.sessions[i])
        return candidate if self.covered(day, candidate - dt.timedelta(days=1)) else None


def pct_change(new, base):
    return 100 * (new / base - 1)


def fetch_lockin(db_path, *, event=None, confirmed_only=False, **filters):
    """Compare the last session before each confirmed anchor lock-in expiry with the first on or after.

    Returns one dictionary per IPO, event, exchange and price basis. IPO filters match
    fetch_ipos (core IPOs by default). event limits results to anchor_30d or anchor_90d;
    confirmed_only drops events whose expiry is unknown or not applicable.
    """
    if event is not None and event not in EVENTS:
        raise ValueError(f"event must be one of {', '.join(EVENTS)}")
    events = (event,) if event else EVENTS
    where, values = ipo_filters(**filters)
    with closing(connect_readonly(db_path)) as conn:
        require_lockin_schema(conn, db_path)
        conn.execute("BEGIN")
        expiries = {(r["issue_id"], r["event"]): dict(r) for r in conn.execute(
            "SELECT issue_id, event, status, expiry_date, source, input_file_id, row_number "
            "FROM lockin_events"
        )}
        series = {}
        for r in conn.execute(
            "SELECT DISTINCT issue_id, exchange, price_basis FROM daily_prices "
            "ORDER BY issue_id, exchange, price_basis"
        ):
            series.setdefault(r[0], []).append((r[1], r[2]))
        calendars = {}
        results = []
        for ipo in conn.execute(SELECT_IPOS + where + IPO_ORDER, values):
            for name in events:
                base = {
                    "issue_id": ipo["id"], "company": ipo["company"], "isin": ipo["isin"],
                    "nse_symbol": ipo["nse_symbol"], "bse_code": ipo["bse_code"],
                    "category": ipo["category"], "listing_date": ipo["listing_date"],
                    "listing_day_volume": ipo["listing_day_volume"], "event": name,
                }
                expiry = expiries.get((ipo["id"], name))
                if expiry is None:
                    if not confirmed_only:
                        results.append(empty_result(base, None, "expiry_unknown",
                                                    "No confirmed expiry row has been imported."))
                    continue
                if expiry["status"] == "not_applicable":
                    if not confirmed_only:
                        results.append(empty_result(base, expiry, "not_applicable",
                                                    "The input source marks this event inapplicable."))
                    continue
                pairs = series.get(ipo["id"])
                if not pairs:
                    results.append(empty_result(base, expiry, "no_price_data",
                                                "No daily price rows are imported for this IPO."))
                    continue
                for exchange, basis in pairs:
                    if exchange not in calendars:
                        calendars[exchange] = Calendar(conn, exchange)
                    results.append(compare(conn, base, expiry, exchange, basis, calendars[exchange]))
        return results


def empty_result(base, expiry, status, detail, exchange=None, basis=None):
    return dict(
        base,
        expiry_status=expiry["status"] if expiry else "unknown",
        expiry_date=expiry["expiry_date"] if expiry else None,
        expiry_source=expiry["source"] if expiry else None,
        expiry_input=f"{expiry['input_file_id']} row {expiry['row_number']}" if expiry else None,
        exchange=exchange, price_basis=basis, status=status, status_detail=detail,
        pre_session_date=None, pre_close=None, pre_volume=None, pre_input=None,
        post_session_date=None, post_close=None, post_volume=None, post_input=None,
        close_return_pct=None, volume_change_pct=None,
    )


def compare(conn, base, expiry, exchange, basis, calendar):
    result = empty_result(base, expiry, "ok", None, exchange, basis)
    day = dt.date.fromisoformat(expiry["expiry_date"])
    pre, post = calendar.last_before(day), calendar.first_on_or_after(day)
    result["pre_session_date"] = pre.isoformat() if pre else None
    result["post_session_date"] = post.isoformat() if post else None
    unknown = [label for label, session in (("last session before", pre),
                                            ("first session on or after", post)) if session is None]
    if unknown:
        result["status"] = "calendar_coverage_missing"
        result["status_detail"] = (
            f"The imported {exchange} calendar and coverage do not establish the "
            f"{' or the '.join(unknown)} {day.isoformat()}."
        )
        return result
    missing = []
    for side, session in (("pre", pre), ("post", post)):
        row = conn.execute(
            "SELECT close, volume, input_file_id, row_number FROM daily_prices "
            "WHERE issue_id = ? AND exchange = ? AND price_basis = ? AND trade_date = ?",
            (base["issue_id"], exchange, basis, session.isoformat()),
        ).fetchone()
        if row is None:
            missing.append(session.isoformat())
            continue
        result[f"{side}_close"], result[f"{side}_volume"] = row[0], row[1]
        result[f"{side}_input"] = f"{row[2]} row {row[3]}"
    if missing:
        result["status"] = "missing_observation"
        result["status_detail"] = (
            f"No {exchange} {basis} daily row for this IPO on session(s) {', '.join(missing)}."
        )
        return result
    result["close_return_pct"] = pct_change(result["post_close"], result["pre_close"])
    if result["pre_volume"] > 0:
        result["volume_change_pct"] = pct_change(result["post_volume"], result["pre_volume"])
    else:
        result["status_detail"] = "Baseline volume is zero, so volume change is undefined."
    return result
