"""A closed plan is fact, written by the act of closing it (ambiguity #347, #349): its figures and what they were worked
from do not move — as what a plan is read against for what changed, and as what a report compares with. Nothing is kept
of a plan while it is open: no version of a figure or an input is held inside a cycle.

Closing a plan writes out, once, as files beside the warehouse (`data/held/<plan>/`, with `held.json` saying when, by
whom, why and how many rows): each of its calculated figures as it stands (`plan.<table>.parquet`), and the structures
and registers it was worked from as they stand (`dims.<table>.parquet`) — the bills among them, as last read. From then
on every calculation, after it has worked, puts the held rows of that plan in place of whatever it worked for it
(`overlay`, the statement after every model of the plan schema), so what is worked from a closed plan downstream reads
the held figures too. A figure not worked when the plan closed is not worked for it later: its file is held empty.

A figure: every table of the plan schema that carries a plan, except the registers of acts and entries as placed, what
arrived from outside as sent, the states read from acts, and the items waiting to be resolved (`is_figure`). Those do
not change on a closed plan because nothing is taken on it, and the acts on the plan itself — close, reopen — must
still be read.

A plan that is closed and was never written — one that arrives closed in a new world, before there is a warehouse to
write from — is written by the first run that finds it so (`hold_closed`). Reopening a plan releases what was held: set
aside under `.released`, never removed. A hold that the record says stands and is not there stops the run — a closed
plan is not quietly worked again. Kept beside the warehouse and never in it, as the warehouse is made again from the
landing on a clean start; named from where the build is run, as the warehouse is (config.yaml)."""
from __future__ import annotations

import datetime as dt
import glob
import json
import os
import re

HELD_ROOT = "data/held"
HELD_NOT_PREFIX = ("version_", "worklist_")                      # the acts on a plan and what is read from them; items waiting
HELD_NOT_SUFFIX = ("_act", "_state")                             # registers of acts; states read from acts
HELD_NOT_NAMED = ("change_record", "submission", "layer_entry", "capex_item", "finance_edit", "finance_edit_cell", "schedule_edit", "supersession_link",
             "purchase_published", "purchase_published_version", "transfer_published", "recalc_setting",
             "promo_typed_event", "promo_sender_event", "forecast_run", "forecast_series",     # entries as placed, arrivals as sent
             "page_commentary")      # a review page's words as written: held with a closed plan's figures when the first plan closes holding some (ambiguity #409 (k))


def is_figure(table: str) -> bool:
    """Whether a table of the plan schema is a figure worked for a plan — held when the plan closes."""
    return not (table.startswith(HELD_NOT_PREFIX) or table.endswith(HELD_NOT_SUFFIX) or table in HELD_NOT_NAMED)


def held(root: str = HELD_ROOT) -> dict[str, dict]:
    """The plans whose figures are held: plan → what its hold says (when, why, rows a table)."""
    out = {}
    for f in sorted(glob.glob(os.path.join(root, "*", "held.json"))):
        with open(f, encoding="utf-8") as fh:
            m = json.load(fh)
        out[m["version"]] = m
    return out


def _record(root: str) -> list[dict]:
    try:
        with open(os.path.join(root, "record.jsonl"), encoding="utf-8") as fh:
            return [json.loads(x) for x in fh if x.strip()]
    except FileNotFoundError:
        return []


def _note(root: str, act: str, version: str, by: str, why: str) -> None:
    os.makedirs(root, exist_ok=True)
    with open(os.path.join(root, "record.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"act": act, "version": version, "at": dt.datetime.now().isoformat(timespec="seconds"), "by": by, "why": why}) + "\n")


def standing(root: str = HELD_ROOT) -> list[str]:
    """The plans the record says are held: the latest act on each is a hold."""
    last = {}
    for r in _record(root):
        last[r["version"]] = r["act"]
    return sorted(v for v, a in last.items() if a == "hold")


def overlay(relation: str, this: str, columns: list[str], fetch, root: str = HELD_ROOT) -> list[str]:
    """The statements that put the held rows of every held plan in place of what `this` — the table just worked for
    `relation` — holds for them. None where no plan holds this table. A column the table has gained since a plan was
    held is empty on its rows; one it has lost is left behind."""
    found = [f for f in sorted(glob.glob(os.path.join(root, "*", relation + ".parquet"))) if os.path.exists(os.path.join(os.path.dirname(f), "held.json"))]
    if not found:
        return []
    versions = ", ".join("'" + os.path.basename(os.path.dirname(f)) + "'" for f in found)
    src = "read_parquet([" + ", ".join("'" + f.replace(os.sep, "/") + "'" for f in found) + "], union_by_name = true)"
    has = {r[0] for r in fetch("DESCRIBE SELECT * FROM " + src)}
    cols = ", ".join('"' + c + '"' for c in columns if c in has)
    return [f"DELETE FROM {this} WHERE version_id IN ({versions})",
            f"INSERT INTO {this} ({cols}) SELECT {cols} FROM {src} WHERE version_id IN ({versions})"]


def hold(version: str, fetch, execute, by: str, why: str, root: str = HELD_ROOT) -> dict:
    """Write a plan's figures, and what they were worked from, out as they stand in the warehouse, once. Refused where
    the plan is already held."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", version):
        raise ValueError(f"not a plan's id: {version!r}")
    dest = os.path.join(root, version)
    if os.path.exists(dest):
        raise FileExistsError(f"{version} is already held: its figures are fact and are not written again")
    tables = [r[0] for r in fetch("SELECT DISTINCT table_name FROM information_schema.columns WHERE table_catalog = current_database() "
                                  "AND table_schema = 'plan' AND column_name = 'version_id' ORDER BY 1") if is_figure(r[0])]
    tmp = os.path.join(root, f".{version}.{os.getpid()}.tmp")
    os.makedirs(tmp)
    rows, inputs = {}, {}
    for t in tables:
        path = os.path.join(tmp, f"plan.{t}.parquet").replace(os.sep, "/")
        execute(f"COPY (SELECT * FROM plan.{t} WHERE version_id = '{version}') TO '{path}' (FORMAT PARQUET)")
        rows[t] = fetch(f"SELECT COUNT(*) FROM read_parquet('{path}')")[0][0]
    for (t,) in fetch("SELECT DISTINCT table_name FROM information_schema.tables WHERE table_catalog = current_database() AND table_schema = 'dims' ORDER BY 1"):
        path = os.path.join(tmp, f"dims.{t}.parquet").replace(os.sep, "/")      # what the figures were worked from, whole, as it stands
        execute(f"COPY (SELECT * FROM dims.{t}) TO '{path}' (FORMAT PARQUET)")
        inputs[t] = fetch(f"SELECT COUNT(*) FROM read_parquet('{path}')")[0][0]
    m = {"version": version, "held_at": dt.datetime.now().isoformat(timespec="seconds"), "by": by, "why": why, "rows": rows, "inputs": inputs}
    with open(os.path.join(tmp, "held.json"), "w", encoding="utf-8") as fh:
        json.dump(m, fh, indent=1)
    os.rename(tmp, dest)                                    # whole or not at all: a hold without its `held.json` is not read
    _note(root, "hold", version, by, why)
    return m


def at_close(version: str, warehouse: str, by: str, why: str, root: str = HELD_ROOT) -> dict:
    """The act of closing a plan: its figures and what they were worked from written out from the warehouse as it stands."""
    import duckdb
    con = duckdb.connect(str(warehouse), read_only=True)
    try:
        return hold(version, lambda sql: con.execute(sql).fetchall(), con.execute, by, why, root)
    finally:
        con.close()


def held_as(version: str, relation: str, root: str = HELD_ROOT) -> str | None:
    """The file a held plan keeps for one table — a figure (`plan.x`) or what it was worked from (`dims.x`). None if not held."""
    path = os.path.join(root, version, relation + ".parquet")
    return path if os.path.exists(path) and os.path.exists(os.path.join(root, version, "held.json")) else None


def release(version: str, by: str, why: str, root: str = HELD_ROOT) -> str | None:
    """Let go of a plan's held figures because it is reopened: set aside, never removed. Says where; None if not held."""
    src = os.path.join(root, version)
    if not os.path.exists(os.path.join(src, "held.json")):
        return None
    aside = os.path.join(root, ".released", f"{version}-{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}")
    os.makedirs(os.path.dirname(aside), exist_ok=True)
    os.rename(src, aside)
    _note(root, "release", version, by, why)
    return aside


def hold_closed(fetch, execute, root: str = HELD_ROOT) -> list[str]:
    """After a run: a plan found closed that was never written — closed before there was a warehouse to write from — is
    written as the run left it; a held plan found open is released. Stops where the record says a plan is held and its
    figures are not there. Returns the plans newly held. A plan closed from the page is written by that act, before its run."""
    have = held(root)
    lost = [v for v in standing(root) if v not in have]
    if lost:
        raise RuntimeError(f"the figures held for {', '.join(lost)} are not in {root}: a closed plan is not worked again — put them back, or reopen the plan")
    state = dict(fetch("SELECT s.version_id, s.state FROM plan.version_state s JOIN dims.ctl_version v ON v.version_id = s.version_id WHERE v.version_kind <> 'actual'"))
    for v in have:
        if state.get(v) == "open":
            release(v, "the run", "found open", root)
    new = [v for v, s in sorted(state.items()) if s == "closed" and v not in have]
    for v in new:
        hold(v, fetch, execute, "the run", "found closed and never written: held as the run left it", root)
    return new
