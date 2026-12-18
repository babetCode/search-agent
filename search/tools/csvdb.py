#!/usr/bin/env python3
"""Read and write the research CSVs in search/csv-search-results/ safely.

Every agent reads and writes the data through this tool instead of editing CSV
lines by hand. It quotes fields correctly, writes files atomically, assigns
IDs, validates values against the schema, and refuses research writes unless
the caller holds the lock.

Run from the repository root:

    uv run search/tools/csvdb.py <command> ...      (or: python3 search/tools/csvdb.py ...)

Commands (see `--help` on each):

    briefing                       Session-start summary: lock, recent runs, work due
    show TABLE [filters]           Print rows as CSV (default limit 50)
    get TABLE ID                   Print one row, one field per line
    find-lead [--url] [--title]    Look for an existing lead before adding one
    add TABLE --as AGENT k=v ...   Append a row; prints the new ID
    update TABLE ID --as AGENT k=v Change fields on one row
    record-query --as AGENT ...    Create or update a query row after running it
    check-source ID --as AGENT ... Record that a source was checked
    seen-on LEAD SOURCE --as AGENT Add a source to a lead's also_seen_on
    lock status|take|renew|release Manage lock.csv; `take` also starts the run (no git)
    validate                       Check every file against the schema

TABLE is one of: sources, queries, leads, runlog, annotations, lock.

This tool never runs git. Column meanings are in csv-search-results/schema.md;
the value rules below must be kept in sync with it (the architect's job).
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

DATA_DIR = Path(__file__).resolve().parent.parent / "csv-search-results"
LOCK_HOURS = 2

# --------------------------------------------------------------------------- schema

TABLES = {
    "sources": {"file": "sources.csv", "id": "source_id", "prefix": "S"},
    "queries": {"file": "queries.csv", "id": "query_id", "prefix": "Q"},
    "leads": {"file": "leads.csv", "id": "lead_id", "prefix": "L"},
    "runlog": {"file": "runlog.csv", "id": "run_id", "prefix": "R"},
    "annotations": {"file": "annotations.csv", "id": "lead_id", "prefix": None},
    "lock": {"file": "lock.csv", "id": "agent_id", "prefix": None},
}

# Shared columns, in order. leads.csv may have task-specific columns after these.
HEADERS = {
    "sources": ["source_id", "name", "type", "url", "search_method", "found_via",
                "check_every_days", "last_checked", "next_check_due", "leads_total",
                "leads_last_check", "status", "notes"],
    "queries": ["query_id", "source_id", "query", "filters", "first_run", "last_run",
                "times_run", "results_last", "new_leads_last", "new_leads_total",
                "new_sources_total", "status", "origin", "notes"],
    "leads": ["lead_id", "title", "url", "source_id", "query_id", "also_seen_on",
              "date_found", "last_verified", "agent_status", "fit", "fit_reason",
              "deadline", "summary"],
    "runlog": ["run_id", "agent_id", "started", "ended", "sources_new",
               "sources_rechecked", "queries_run", "leads_new", "leads_reverified",
               "leads_closed", "targets_met", "stopped_because", "questions_for_user",
               "next_session_plan", "strategy_notes"],
    "annotations": ["lead_id", "user_status", "user_interest", "user_notes", "updated"],
    "lock": ["agent_id", "run_id", "acquired", "expires"],
}
EXTENSIBLE = {"leads"}

ENUMS = {
    ("sources", "type"): {"search_engine", "listing_site", "aggregator", "org_site",
                          "directory", "feed", "other"},
    ("sources", "status"): {"to_check", "active", "slow", "exhausted", "blocked", "dead"},
    ("queries", "status"): {"untried", "productive", "rerun", "exhausted", "dead"},
    ("queries", "origin"): {"brainstorm", "routine"},
    ("leads", "agent_status"): {"open", "closed", "unverified", "duplicate"},
    ("annotations", "user_status"): {"interested", "applied", "not_interested"},
    ("runlog", "targets_met"): {"yes", "no"},
}
RANGES = {("leads", "fit"): (1, 5), ("annotations", "user_interest"): (1, 5)}
DATE_COLS = {"last_checked", "next_check_due", "first_run", "last_run", "date_found",
             "last_verified", "deadline"}
TIMESTAMP_COLS = {"started", "ended", "acquired", "expires", "updated"}
INT_COLS = {"check_every_days", "leads_total", "leads_last_check", "times_run",
            "results_last", "new_leads_last", "new_leads_total", "new_sources_total",
            "sources_new", "sources_rechecked", "queries_run", "leads_new",
            "leads_reverified", "leads_closed"}
MULTILINE = {("annotations", "user_notes")}
REQUIRED = {
    "sources": {"name", "type", "url", "status"},
    "queries": {"source_id", "query", "status"},
    "leads": {"title", "url", "source_id", "agent_status", "fit"},
    "runlog": {"agent_id", "started"},
    "annotations": {"lead_id", "updated"},
    "lock": {"agent_id", "acquired", "expires"},
}

TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?Z$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_RE = {t: re.compile(rf"^{m['prefix']}\d{{4,}}$") for t, m in TABLES.items() if m["prefix"]}

# Writable from the CLI only by these callers. annotations.csv belongs to the user
# (written by the visualizer server through write_annotation()).
CLI_WRITABLE = {"sources", "queries", "leads", "runlog"}


class DataError(Exception):
    """A user-facing error: printed without a traceback, exit code 1."""


# --------------------------------------------------------------------------- time

def now() -> datetime:
    return datetime.now(timezone.utc).replace(second=0, microsecond=0)


def now_ts() -> str:
    return now().strftime("%Y-%m-%dT%H:%MZ")


def today() -> date:
    return now().date()


def parse_ts(value: str) -> datetime:
    fmt = "%Y-%m-%dT%H:%M:%SZ" if value.count(":") == 2 else "%Y-%m-%dT%H:%MZ"
    return datetime.strptime(value, fmt).replace(tzinfo=timezone.utc)


# --------------------------------------------------------------------------- file io

def path_of(table: str) -> Path:
    return DATA_DIR / TABLES[table]["file"]


def read_table(table: str) -> tuple[list[str], list[dict[str, str]]]:
    path = path_of(table)
    if not path.exists():
        raise DataError(f"{path} does not exist")
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        try:
            header = next(reader)
        except StopIteration:
            raise DataError(f"{path.name} is empty: it must at least have a header row")
        rows = []
        for n, values in enumerate(reader, start=2):
            if not values:
                continue
            if len(values) != len(header):
                raise DataError(f"{path.name} record {n}: {len(values)} fields, header has {len(header)}")
            rows.append(dict(zip(header, values)))
    return header, rows


def write_table(table: str, header: list[str], rows: list[dict[str, str]]) -> None:
    """Write the whole file atomically: a crash mid-write never leaves a half file."""
    path = path_of(table)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(header)
            for row in rows:
                writer.writerow([row.get(col, "") for col in header])
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


# --------------------------------------------------------------------------- validation

def check_value(table: str, col: str, value: str) -> str | None:
    """Return an error message, or None if the value is allowed."""
    if value == "":
        return None
    if "\n" in value or "\r" in value:
        if (table, col) not in MULTILINE:
            return f"{col}: newlines are not allowed in this column"
    if (table, col) in ENUMS and value not in ENUMS[(table, col)]:
        return f"{col}: {value!r} is not one of {sorted(ENUMS[(table, col)])}"
    if (table, col) in RANGES:
        lo, hi = RANGES[(table, col)]
        if not value.isdigit() or not lo <= int(value) <= hi:
            return f"{col}: {value!r} must be a whole number {lo}-{hi}"
    if col in INT_COLS and not value.isdigit():
        return f"{col}: {value!r} must be a whole number"
    if col in DATE_COLS:
        if not DATE_RE.match(value):
            return f"{col}: {value!r} must be a date like 2026-12-18"
        try:
            date.fromisoformat(value)
        except ValueError:
            return f"{col}: {value!r} is not a real date"
    if col in TIMESTAMP_COLS and not TS_RE.match(value):
        return f"{col}: {value!r} must be a UTC timestamp like 2026-12-18T14:30Z"
    id_col = TABLES[table]["id"]
    if col == id_col and table in ID_RE and not ID_RE[table].match(value):
        return f"{col}: {value!r} must look like {TABLES[table]['prefix']}0001"
    return None


def check_row(table: str, row: dict[str, str], header: list[str]) -> list[str]:
    errors = [e for col in header if (e := check_value(table, col, row.get(col, "")))]
    errors += [f"{col}: required" for col in sorted(REQUIRED[table]) if not row.get(col)]
    return errors


def check_refs(table: str, row: dict[str, str]) -> list[str]:
    """Check that IDs this row points to exist."""
    errors = []
    need: list[tuple[str, str, str]] = []  # (column, value, table it must exist in)
    if table in ("leads", "queries") and row.get("source_id"):
        need.append(("source_id", row["source_id"], "sources"))
    if table == "leads":
        if row.get("query_id"):
            need.append(("query_id", row["query_id"], "queries"))
        for sid in filter(None, row.get("also_seen_on", "").split(";")):
            need.append(("also_seen_on", sid.strip(), "sources"))
    if table == "sources":
        fv = row.get("found_via", "")
        if fv and fv not in ("user", "brainstorm"):
            target = "queries" if fv.startswith("Q") else "sources" if fv.startswith("S") else None
            if target is None:
                errors.append(f"found_via: {fv!r} must be a query_id, a source_id, 'brainstorm', or 'user'")
            else:
                need.append(("found_via", fv, target))
    if table == "annotations" and row.get("lead_id"):
        need.append(("lead_id", row["lead_id"], "leads"))
    cache: dict[str, set[str]] = {}
    for col, value, target in need:
        if target not in cache:
            cache[target] = {r[TABLES[target]["id"]] for r in read_table(target)[1]}
        if value not in cache[target]:
            errors.append(f"{col}: {value} does not exist in {TABLES[target]['file']}")
    return errors


def parse_assignments(pairs: list[str], header: list[str], table: str) -> dict[str, str]:
    values = {}
    for pair in pairs:
        if "=" not in pair:
            raise DataError(f"expected column=value, got {pair!r}")
        col, value = pair.split("=", 1)
        col = col.strip()
        if col not in header:
            raise DataError(f"{TABLES[table]['file']} has no column {col!r}. Columns: {', '.join(header)}")
        values[col] = value.strip()
    return values


# --------------------------------------------------------------------------- helpers

def next_id(table: str, rows: list[dict[str, str]]) -> str:
    prefix = TABLES[table]["prefix"]
    id_col = TABLES[table]["id"]
    numbers = [int(r[id_col][1:]) for r in rows if ID_RE[table].match(r[id_col])]
    return f"{prefix}{(max(numbers) + 1 if numbers else 1):04d}"


TRACKING_PARAMS = re.compile(r"^(utm_.*|ref|refid|trk|fbclid|gclid|mc_cid|mc_eid|src)$", re.I)


def normalize_url(url: str) -> str:
    """Canonical form used for duplicate detection."""
    parts = urlsplit(url.strip())
    host = parts.netloc.lower().removeprefix("www.")
    query = urlencode(sorted((k, v) for k, v in parse_qsl(parts.query) if not TRACKING_PARAMS.match(k)))
    path = parts.path.rstrip("/") or "/"
    return urlunsplit(("https" if parts.scheme in ("http", "https") else parts.scheme, host, path, query, ""))


def normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def find_row(rows: list[dict[str, str]], id_col: str, row_id: str) -> dict[str, str]:
    for row in rows:
        if row[id_col] == row_id:
            return row
    raise DataError(f"no row with {id_col} = {row_id}")


def lock_holder() -> dict[str, str] | None:
    """The current lock row if it is held and not expired, else None."""
    _, rows = read_table("lock")
    for row in rows:
        if row.get("expires") and parse_ts(row["expires"]) > now():
            return row
    return None


def require_lock(agent: str) -> None:
    holder = lock_holder()
    if holder is None:
        raise DataError("you do not hold the lock (it is free or expired). Take it first: lock take --as " + agent)
    if holder["agent_id"] != agent:
        raise DataError(f"the lock is held by {holder['agent_id']} until {holder['expires']}, not by {agent}")


def emit(rows: list[dict[str, str]], cols: list[str], out=sys.stdout) -> None:
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(cols)
    for row in rows:
        writer.writerow([row.get(c, "") for c in cols])


# --------------------------------------------------------------------------- writes

def add_row(table: str, agent: str, values: dict[str, str], force: bool = False) -> str:
    if table not in CLI_WRITABLE:
        raise DataError(f"{table} cannot be written with add")
    require_lock(agent)
    header, rows = read_table(table)
    id_col = TABLES[table]["id"]
    if values.get(id_col):
        raise DataError(f"do not pass {id_col}: it is assigned automatically")
    row = {col: "" for col in header}
    # Sensible defaults; explicit values win.
    defaults = {
        "leads": {"date_found": today().isoformat()},
        "runlog": {"agent_id": agent, "started": now_ts()},
        "queries": {"first_run": today().isoformat(), "times_run": "0", "status": "untried", "origin": "routine"},
        "sources": {"status": "to_check"},
    }.get(table, {})
    row.update(defaults)
    row.update(values)
    row[id_col] = next_id(table, rows)

    if table == "queries":
        key = (row["source_id"], row["query"], row["filters"])
        for r in rows:
            if (r["source_id"], r["query"], r["filters"]) == key:
                raise DataError(f"this query already exists as {r['query_id']}: use record-query or update")
    if table == "leads" and not force:
        dup = duplicates(rows, row["url"], row["title"])
        if dup:
            raise DataError("possible duplicate of " + ", ".join(f"{r['lead_id']} ({r['title']})" for r in dup)
                            + f". If it is the same lead: seen-on {dup[0]['lead_id']} {row['source_id']}. "
                              "If it is really different, add again with --force.")
    if table == "sources" and not force:
        norm = normalize_url(row["url"])
        for r in rows:
            if normalize_url(r["url"]) == norm:
                raise DataError(f"source already exists as {r['source_id']} ({r['name']}). Use --force if different.")

    errors = check_row(table, row, header) + check_refs(table, row)
    if errors:
        raise DataError("not written:\n  " + "\n  ".join(errors))
    rows.append(row)
    write_table(table, header, rows)
    return row[id_col]


def update_row(table: str, agent: str, row_id: str, values: dict[str, str]) -> dict[str, str]:
    if table not in CLI_WRITABLE:
        raise DataError(f"{table} cannot be written with update")
    require_lock(agent)
    header, rows = read_table(table)
    id_col = TABLES[table]["id"]
    if id_col in values:
        raise DataError(f"{id_col} cannot be changed")
    row = find_row(rows, id_col, row_id)
    row.update(values)
    errors = check_row(table, row, header) + check_refs(table, row)
    if errors:
        raise DataError("not written:\n  " + "\n  ".join(errors))
    write_table(table, header, rows)
    return row


def duplicates(rows: list[dict[str, str]], url: str = "", title: str = "") -> list[dict[str, str]]:
    norm_url = normalize_url(url) if url else None
    norm_title = normalize_title(title) if title else None
    return [r for r in rows
            if (norm_url and normalize_url(r["url"]) == norm_url)
            or (norm_title and normalize_title(r["title"]) == norm_title)]


def write_annotation(lead_id: str, changes: dict[str, str]) -> dict[str, str]:
    """Used by the visualizer server only: the user's edits to annotations.csv."""
    allowed = {"user_status", "user_interest", "user_notes"}
    bad = set(changes) - allowed
    if bad:
        raise DataError(f"cannot edit {sorted(bad)} in annotations")
    header, rows = read_table("annotations")
    try:
        row = find_row(rows, "lead_id", lead_id)
    except DataError:
        row = {col: "" for col in header}
        row["lead_id"] = lead_id
        rows.append(row)
    row.update(changes)
    row["updated"] = now_ts()
    errors = check_row("annotations", row, header) + check_refs("annotations", row)
    if errors:
        raise DataError("; ".join(errors))
    write_table("annotations", header, rows)
    return row


# --------------------------------------------------------------------------- commands

def cmd_show(args) -> None:
    header, rows = read_table(args.table)
    for flt in args.where or []:
        rows = apply_filter(rows, header, flt)
    cols = args.cols.split(",") if args.cols else header
    unknown = [c for c in cols if c not in header]
    if unknown:
        raise DataError(f"unknown columns {unknown}")
    total = len(rows)
    if args.limit:
        rows = rows[-args.limit:] if args.last else rows[: args.limit]
    emit(rows, cols)
    if len(rows) < total:
        print(f"# {total - len(rows)} more rows not shown (use --limit 0 for all)", file=sys.stderr)


FILTER_RE = re.compile(r"^(\w+)(<=|>=|!=|=|<|>|~)(.*)$")


def apply_filter(rows, header, expr):
    m = FILTER_RE.match(expr)
    if not m:
        raise DataError(f"bad filter {expr!r}: use col=val, col!=val, col<val, col<=val, col>val, col>=val, col~text")
    col, op, val = m.groups()
    if col not in header:
        raise DataError(f"unknown column {col!r}")

    def key(x: str):
        return (0, float(x)) if re.fullmatch(r"-?\d+(\.\d+)?", x) else (1, x)

    def keep(row):
        cell = row[col]
        if op == "=":
            return cell in val.split("|")
        if op == "!=":
            return cell not in val.split("|")
        if op == "~":
            return val.lower() in cell.lower()
        if cell == "":
            return False
        a, b = key(cell), key(val)
        return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]

    return [r for r in rows if keep(r)]


def cmd_get(args) -> None:
    header, rows = read_table(args.table)
    row = find_row(rows, TABLES[args.table]["id"], args.id)
    for col in header:
        print(f"{col}: {row[col]}")


def cmd_find_lead(args) -> None:
    if not args.url and not args.title:
        raise DataError("give --url and/or --title")
    _, rows = read_table("leads")
    found = duplicates(rows, args.url or "", args.title or "")
    if not found:
        print("no match")
        return
    emit(found, ["lead_id", "title", "url", "source_id", "also_seen_on", "agent_status"])


def cmd_add(args) -> None:
    header, _ = read_table(args.table)
    print(add_row(args.table, args.agent, parse_assignments(args.values, header, args.table), args.force))


def cmd_update(args) -> None:
    header, _ = read_table(args.table)
    update_row(args.table, args.agent, args.id, parse_assignments(args.values, header, args.table))
    print(f"updated {args.id}")


def cmd_record_query(args) -> None:
    """Create or update the row for a query that was just run."""
    require_lock(args.agent)
    header, rows = read_table("queries")
    key = (args.source, args.query, args.filters)
    match = [r for r in rows if (r["source_id"], r["query"], r["filters"]) == key]
    t = today().isoformat()
    if match:
        row = match[0]
        changes = {
            "last_run": t,
            "times_run": str(int(row["times_run"] or 0) + 1),
            "results_last": str(args.results),
            "new_leads_last": str(args.new_leads),
            "new_leads_total": str(int(row["new_leads_total"] or 0) + args.new_leads),
            "new_sources_total": str(int(row["new_sources_total"] or 0) + args.new_sources),
            "status": args.status or ("productive" if args.new_leads else row["status"]),
        }
        if args.notes is not None:
            changes["notes"] = args.notes
        update_row("queries", args.agent, row["query_id"], changes)
        print(row["query_id"])
    else:
        qid = add_row("queries", args.agent, {
            "source_id": args.source, "query": args.query, "filters": args.filters,
            "first_run": t, "last_run": t, "times_run": "1",
            "results_last": str(args.results), "new_leads_last": str(args.new_leads),
            "new_leads_total": str(args.new_leads), "new_sources_total": str(args.new_sources),
            "status": args.status or ("productive" if args.new_leads else "rerun"),
            "origin": args.origin or "routine",
            "notes": args.notes or "",
        })
        print(qid)


def cmd_check_source(args) -> None:
    """Record a source check: dates, lead counts, and optionally a new status."""
    require_lock(args.agent)
    _, rows = read_table("sources")
    row = find_row(rows, "source_id", args.id)
    every = int(row["check_every_days"] or args.default_every)
    t = today()
    changes = {
        "last_checked": t.isoformat(),
        "check_every_days": str(every),
        "next_check_due": (t + timedelta(days=every)).isoformat(),
        "leads_last_check": str(args.new_leads),
        "leads_total": str(int(row["leads_total"] or 0) + args.new_leads),
    }
    if args.status:
        changes["status"] = args.status
    elif row["status"] == "to_check":
        changes["status"] = "active"
    if args.notes is not None:
        changes["notes"] = args.notes
    update_row("sources", args.agent, args.id, changes)
    print(f"{args.id}: next check due {changes['next_check_due']}")


def cmd_seen_on(args) -> None:
    _, rows = read_table("leads")
    row = find_row(rows, "lead_id", args.lead)
    seen = [s for s in row["also_seen_on"].split(";") if s]
    if args.source == row["source_id"] or args.source in seen:
        print(f"{args.lead} already credits {args.source}")
        return
    update_row("leads", args.agent, args.lead, {"also_seen_on": ";".join(seen + [args.source])})
    print(f"{args.lead}: also_seen_on += {args.source}")


def cmd_lock(args) -> None:
    header, rows = read_table("lock")
    holder = lock_holder()
    if args.action == "status":
        if holder:
            print(f"held by {holder['agent_id']} (run {holder['run_id'] or '-'}) until {holder['expires']}")
        elif rows:
            r = rows[0]
            print(f"free (stale row: {r['agent_id']} run {r['run_id'] or '-'} expired {r['expires']})")
        else:
            print("free")
        return
    if not args.agent:
        raise DataError("--as AGENT is required")
    expires = (now() + timedelta(hours=LOCK_HOURS)).strftime("%Y-%m-%dT%H:%MZ")
    if args.action == "take":
        # For a researcher this also starts the run: it picks the run_id, appends the
        # runlog row, and marks a crashed previous run. Architect takes carry no run.
        if holder:
            raise DataError(f"lock held by {holder['agent_id']} until {holder['expires']}: stop")
        stale = rows[0] if rows else None
        run_id = ""
        if args.agent != "architect":
            run_header, runs = read_table("runlog")
            run_id = next_id("runlog", runs)
            if stale and stale["run_id"]:
                for r in runs:
                    if r["run_id"] == stale["run_id"] and not r["ended"] and not r["stopped_because"]:
                        r["stopped_because"] = f"crashed: lock expired, found by {run_id}"
            runs.append({**{c: "" for c in run_header}, "run_id": run_id,
                         "agent_id": args.agent, "started": now_ts()})
            write_table("runlog", run_header, runs)
        write_table("lock", header, [{"agent_id": args.agent, "run_id": run_id,
                                      "acquired": now_ts(), "expires": expires}])
        print(f"lock taken by {args.agent} until {expires}")
        if run_id:
            print(f"run_id: {run_id} (runlog row started)")
        if stale:
            print(f"replaced a stale lock: {stale['agent_id']} run {stale['run_id'] or '-'} expired {stale['expires']}."
                  + (f" Marked {stale['run_id']} crashed in runlog; check its last saved work." if stale["run_id"] else ""))
    elif args.action == "renew":
        require_lock(args.agent)
        rows[0]["expires"] = expires
        write_table("lock", header, rows)
        print(f"lock renewed until {expires}")
    elif args.action == "release":
        require_lock(args.agent)
        write_table("lock", header, [])
        print("lock released")


def cmd_briefing(args) -> None:
    """Everything a researcher needs at session start, without reading whole files."""
    t = today()
    _, sources = read_table("sources")
    _, queries = read_table("queries")
    _, leads = read_table("leads")
    _, runs = read_table("runlog")
    _, notes = read_table("annotations")
    ann = {r["lead_id"]: r for r in notes}
    out = sys.stdout

    def section(title, rows, cols):
        print(f"\n## {title} ({len(rows)})", file=out)
        if rows:
            emit(rows, cols, out)

    holder = lock_holder()
    print(f"today (UTC): {t.isoformat()}")
    print("lock: " + (f"held by {holder['agent_id']} until {holder['expires']}" if holder else "free"))
    print(f"totals: {len(sources)} sources, {len(queries)} queries, {len(leads)} leads, {len(runs)} runs")

    run_cols = ["run_id", "agent_id", "started", "ended", "leads_new", "sources_new", "targets_met",
                "stopped_because", "questions_for_user", "next_session_plan", "strategy_notes"]
    latest_by_agent = {}
    for r in runs:
        if r["ended"]:
            latest_by_agent[r["agent_id"]] = r
    section("latest completed run of each agent (newest last)",
            sorted(latest_by_agent.values(), key=lambda r: r["run_id"]), run_cols)
    current = holder["run_id"] if holder else None
    section("runs with no end time (crashed; check their last saved work)",
            [r for r in runs if not r["ended"] and r["run_id"] != current],
            ["run_id", "agent_id", "started", "stopped_because"])

    horizon = (t + timedelta(days=14)).isoformat()
    recheck = []
    for lead in leads:
        a = ann.get(lead["lead_id"], {})
        if lead["agent_status"] not in ("open", "unverified") or a.get("user_status") == "not_interested":
            continue
        if ((lead["deadline"] and lead["deadline"] <= horizon)
                or a.get("user_status") in ("interested", "applied")
                or a.get("user_interest") in ("4", "5")):
            recheck.append({**lead, **{k: a.get(k, "") for k in ("user_status", "user_interest")}})
    section("leads to re-verify", recheck,
            ["lead_id", "title", "deadline", "last_verified", "agent_status", "user_status", "user_interest", "url"])

    src_cols = ["source_id", "name", "type", "status", "last_checked", "next_check_due", "leads_total", "url"]
    section("sources to check for the first time", [s for s in sources if s["status"] == "to_check"], src_cols)
    section("sources due for recheck",
            [s for s in sources if s["status"] not in ("to_check", "dead", "blocked")
             and s["next_check_due"] and s["next_check_due"] <= t.isoformat()], src_cols)
    section("queries untried or marked rerun", [q for q in queries if q["status"] in ("untried", "rerun")],
            ["query_id", "source_id", "query", "filters", "status", "last_run", "new_leads_total"])

    calib = []
    for lead in leads:
        a = ann.get(lead["lead_id"])
        if a and a["user_interest"] and lead["fit"] and abs(int(a["user_interest"]) - int(lead["fit"])) >= 2:
            calib.append({**lead, "user_interest": a["user_interest"], "user_notes": a["user_notes"]})
    section("calibration: fit vs. user_interest differ by 2+", calib,
            ["lead_id", "title", "fit", "user_interest", "fit_reason", "user_notes"])

    # Does brainstorming pay off? Compare yield of brainstormed work with the rest.
    def ratio(a: int, b: int) -> str:
        return f"{a / b:.2f}" if b else ""

    yield_rows = []
    for origin in ("brainstorm", "routine"):
        srcs = [s for s in sources if (s["found_via"] == "brainstorm") == (origin == "brainstorm")]
        qs = [q for q in queries if (q["origin"] or "routine") == origin]
        s_leads = sum(int(s["leads_total"] or 0) for s in srcs)
        q_runs = sum(int(q["times_run"] or 0) for q in qs)
        q_leads = sum(int(q["new_leads_total"] or 0) for q in qs)
        yield_rows.append({"origin": origin, "sources": str(len(srcs)), "leads_from_sources": str(s_leads),
                           "leads_per_source": ratio(s_leads, len(srcs)), "queries": str(len(qs)),
                           "query_runs": str(q_runs), "leads_per_query_run": ratio(q_leads, q_runs)})
    section("exploration yield: brainstormed vs. routine", yield_rows, list(yield_rows[0]))


def cmd_validate(args) -> None:
    problems = []
    ids: dict[str, set[str]] = {}
    for table in TABLES:
        try:
            header, rows = read_table(table)
        except DataError as e:
            problems.append(str(e))
            continue
        expected = HEADERS[table]
        if header[: len(expected)] != expected or (table not in EXTENSIBLE and header != expected):
            problems.append(f"{TABLES[table]['file']}: header does not match schema.\n    expected {expected}\n    found    {header}")
            continue
        id_col = TABLES[table]["id"]
        seen = set()
        for n, row in enumerate(rows, start=2):
            for e in check_row(table, row, header):
                problems.append(f"{TABLES[table]['file']} {row.get(id_col) or f'record {n}'}: {e}")
            if row[id_col] in seen:
                problems.append(f"{TABLES[table]['file']}: duplicate {id_col} {row[id_col]}")
            seen.add(row[id_col])
        ids[table] = seen
        if table == "lock" and len(rows) > 1:
            problems.append("lock.csv: more than one row")
    if not problems:
        for table in ("sources", "queries", "leads", "annotations"):
            for row in read_table(table)[1]:
                for e in check_refs(table, row):
                    problems.append(f"{TABLES[table]['file']} {row[TABLES[table]['id']]}: {e}")
    if problems:
        print("\n".join(problems))
        sys.exit(1)
    print("ok: " + ", ".join(f"{len(v)} {k}" for k, v in ids.items()))


# --------------------------------------------------------------------------- cli

def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="csvdb", description=__doc__.split("\n\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    tables = list(TABLES)

    s = sub.add_parser("briefing", help="session-start summary")
    s.set_defaults(func=cmd_briefing)

    s = sub.add_parser("show", help="print rows as CSV")
    s.add_argument("table", choices=tables)
    s.add_argument("--where", "-w", action="append",
                   help="filter, repeatable: col=a|b, col!=x, col<=2026-12-18, col>=4, col~text")
    s.add_argument("--cols", "-c", help="comma-separated columns to print")
    s.add_argument("--limit", "-n", type=int, default=50, help="max rows (0 = all; default 50)")
    s.add_argument("--last", action="store_true", help="show the last rows instead of the first")
    s.set_defaults(func=cmd_show)

    s = sub.add_parser("get", help="print one row")
    s.add_argument("table", choices=tables)
    s.add_argument("id")
    s.set_defaults(func=cmd_get)

    s = sub.add_parser("find-lead", help="look for an existing lead by URL or title")
    s.add_argument("--url")
    s.add_argument("--title")
    s.set_defaults(func=cmd_find_lead)

    s = sub.add_parser("add", help="append a row; prints the new ID (runlog rows come from lock take)")
    s.add_argument("table", choices=["leads", "queries", "sources"])
    s.add_argument("--as", dest="agent", required=True, help="your agent_id (must hold the lock)")
    s.add_argument("--force", action="store_true", help="add even if it looks like a duplicate")
    s.add_argument("values", nargs="+", metavar="col=value")
    s.set_defaults(func=cmd_add)

    s = sub.add_parser("update", help="change fields on one row")
    s.add_argument("table", choices=sorted(CLI_WRITABLE))
    s.add_argument("id")
    s.add_argument("--as", dest="agent", required=True)
    s.add_argument("values", nargs="+", metavar="col=value")
    s.set_defaults(func=cmd_update)

    s = sub.add_parser("record-query", help="create or update a query row after running it; prints its ID")
    s.add_argument("--as", dest="agent", required=True)
    s.add_argument("--source", required=True, help="source_id it was run on")
    s.add_argument("--query", required=True)
    s.add_argument("--filters", default="", help="e.g. 'location=remote;posted=7d'")
    s.add_argument("--results", type=int, required=True, help="results reviewed")
    s.add_argument("--new-leads", type=int, default=0)
    s.add_argument("--new-sources", type=int, default=0)
    s.add_argument("--status", choices=sorted(ENUMS[("queries", "status")]))
    s.add_argument("--origin", choices=sorted(ENUMS[("queries", "origin")]),
                   help="only when creating: brainstorm if it came from this session's brainstorm (default routine)")
    s.add_argument("--notes")
    s.set_defaults(func=cmd_record_query)

    s = sub.add_parser("check-source", help="record that a source was checked")
    s.add_argument("id")
    s.add_argument("--as", dest="agent", required=True)
    s.add_argument("--new-leads", type=int, default=0)
    s.add_argument("--status", choices=sorted(ENUMS[("sources", "status")]))
    s.add_argument("--default-every", type=int, default=7,
                   help="check_every_days to set if the source has none (default 7)")
    s.add_argument("--notes")
    s.set_defaults(func=cmd_check_source)

    s = sub.add_parser("seen-on", help="credit another source on an existing lead")
    s.add_argument("lead")
    s.add_argument("source")
    s.add_argument("--as", dest="agent", required=True)
    s.set_defaults(func=cmd_seen_on)

    s = sub.add_parser("lock", help="lock.csv: status, take (also starts the run), renew, release. No git")
    s.add_argument("action", choices=["status", "take", "renew", "release"])
    s.add_argument("--as", dest="agent")
    s.set_defaults(func=cmd_lock)

    s = sub.add_parser("validate", help="check every file against the schema")
    s.set_defaults(func=cmd_validate)

    args = p.parse_args(argv)
    try:
        args.func(args)
    except DataError as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
