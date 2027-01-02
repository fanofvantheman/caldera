"""The purchasing plans (DEC-20261121-01, on DEC-20261120-03 and -04): a material planner keeps plans of their own, each
named, each reading copies — never connections — and sends a snapshot of one into an IBP plan, where it stands as the one
read-only copy of purchasing's receipts until the next is sent.

Two kinds of thing, and no status on either: a plan is a working thing, one owner, and changes; a copy is made by a
deliberate act — taken, sent — and never changes. Received, standing and changed are looked up when a page is drawn.

Where things are — folders under the build's data, the cheapest form (DEC-20261120-04 point 2):

  workspaces/purchasing/plans/<plan>/plan.json        the plan: name, owner, when and from what it was made, its actuals
                                                      close and last period, the plants it buys for, what it reads now
  workspaces/purchasing/plans/<plan>/receipts.csv     the receipts typed in it — a quantity and a price together
  workspaces/purchasing/plans/<plan>/transfers.csv    the transfers between plants typed in it — one line a transfer:
                                                      a material, from, to, a period, a quantity (ambiguity #281). A
                                                      snapshot carries them with the receipts (#282): the copy standing
                                                      holds them, and its file of the register carries each as two
                                                      rows, one a side — move_out at the plant it leaves, move_in at
                                                      the plant it reaches (plan.transfer_act); the published copy the same
  workspaces/purchasing/plans/<plan>/freight.csv      freight logistics kept on a plan's transfers before freight left the
                                                      planner's plan (#288, #292, #377 (c)): read once, to carry each
                                                      amount onto the main plan's transfer it matches; nothing writes it
  workspaces/purchasing/plans/<plan>/bills.csv        the bills in use held in it (ambiguity #289, #293) — a product at a
                                                      plant from one period to another on another bill of the product;
                                                      the plan's own requirement is worked through them at once
                                                      (`calc.bills`, the warehouse's calculation); a snapshot carries
                                                      them, written as the standing file of the register of bills in use
                                                      (landing/plan/reg_bill_in_use/standing-purchasing-<IBP plan>-…)
  workspaces/purchasing/plans/<plan>/planned.csv      the planned requirement at each plant whose owner keeps the plan
                                                      (ambiguity #387 (d)): filled from the plan's own calculation when the
                                                      plant is first worked, then moved only by an adjustment — a figure
                                                      typed, with a reason — or by a refresh, which sets it to the
                                                      calculation as it then stands, keeping or overwriting what was
                                                      adjusted as the owner chooses. At a plant its owner does not keep, the
                                                      plan reads the main plan's, by its consumption copy
  workspaces/purchasing/plans/<plan>/copies/<copy>/   each copy it has taken, never changed
  workspaces/purchasing/plans/<plan>/history.json     its History as kept before the chain (ambiguity #430 (c), (e)): read
                                                      for a plan whose chain is not made yet, and once when it is; never written
  facts/refs/plans/<plan>/...                         its History now (ambiguity #444): states in the store of versioned
                                                      facts — the course it is on, the lines left behind, its reference points,
                                                      its pushes (`chain`, read by face/history.py). Made at the plan's first act
                                                      (`ensure`); a step is a save that changes a row
  workspaces/purchasing/plans/<plan>/at/<state>/      the plan as it stood at a state, written once to be read (`as_at`)
  A branch (#430 (a)) is a plan like any other, marked `branch_of` the plan asked on, forked from the plan as it stood when
  asked (its `point`, #444 (h)) — every row and the same copies; its chain begins at the point. Only the agent that made it,
  on that run, writes it.
  A plan stands on one IBP plan: its close and last period. When the main plan rolls it stays where it is, until its holder
  pulls it across whole (#473, `pull_across`); each such pull is kept in plan.json (`rolls`), with what it left behind.
  A scenario forked (#431 (d)) is made the same way and marked as nothing: every row and the same copies, none of the
  pushes and none of the steps of the plan it was forked from.
  workspaces/purchasing/people/<person>.json          a person's side (ambiguity #431 (b), (f), #432 (c)): which plan is
                                                      their My plan and since when, every swap in order, every push in
                                                      order — into which IBP plan, when, its note, which plan carried it —
                                                      with what the last one carried, and each plan removed by the name it
                                                      had. Written by an act (a swap, a push, a fork, a making, a removal),
                                                      never by a page: until the first, My plan is read by rule (`side`)
  workspaces/purchasing/plans/<plan>/sent.json        a plan's own last snapshot, as pushes were kept before the person's
                                                      record (#428 (c)): read as the record's beginning, never written now
  shared/standing/purchasing/<IBP plan>/<fact>--<place>.json
                                                      what stands in an IBP plan, a piece a fact and place (ambiguity
                                                      #377 (c)): a push replaces whole the pieces of the facts its sender
                                                      prepares, at the places they prepare them, and nothing else; a plan
                                                      started from another begins with the other's pieces carried across
                                                      (`carried` names where from), less what it does not plan. The older
                                                      form, <IBP plan>.json for the whole, is read and cut into pieces at
                                                      the first push that meets it
  landing/plan/reg_purchase_act/standing-purchasing-<IBP plan>-<fact>-<place>-<moment>.csv
                                                      each piece in the IBP plan's register of typed purchases; the
                                                      previous file of that fact and place is removed when it is
                                                      replaced, and plan.purchase_act takes the pieces' receipts, with
                                                      what was typed in the plan since its piece over them

A push is refused while the supply review is closed in the IBP plan it is sent to, and everything after purchasing — the costing,
the freight — reads what stands there from the next run (ambiguity #468 (b), (c)).

What a plan reads: a consumption copy per plant — the plant's production by product in one IBP plan and its usage
assumption (with the material requirement as the IBP plan worked it, read where a copy is older than the bills), the
prices in force of the key materials and the contract indices there; and a copy of the structures — the key material
master (its stock on hand and contracted receipts are the record at the plan's close), the materials' campaign windows,
the calendar, the bills and their lines, the routes. The requirement is `calc.bills` over those copies and the plan's own
bills in use — the calculation the IBP plan runs — and the balance `calc.purchases` over it and the plan's own receipts,
plant by plant, so nothing is built twice."""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import shutil
import pathlib
import re
import threading
from contextlib import contextmanager

import duckdb
from chassis import CONFIG, receipts
from chassis.landing import LogLanding
from chassis.warehouse import q
from chassis.working import History

from calc import bills as B
from calc import inventory as I
from calc import purchases as P
from . import reads                  # a stamp shown through reads.shown (ambiguity #451 (e))

ACT_COLUMNS = ["act_id", "action", "withdraws", "version_id", "input_code", "plant_code", "source_code", "period", "quantity", "price", "reason", "entered_by", "entered_at"]
ACTS = LogLanding("plan", "reg_purchase_act", ACT_COLUMNS)           # the IBP plan's register of typed purchases
BILL_REGISTER = ["act_id", "version_id"] + B.ACT_COLUMNS
BILLS = LogLanding("plan", "reg_bill_in_use", BILL_REGISTER)         # the IBP plan's register of bills in use (#289, #293)
ESTIMATE_COLUMNS = ["act_id", "element_code", "recorded_on", "quantity", "shift_periods", "reason", "entered_by", "entered_at"]
ESTIMATES = LogLanding("plan", "reg_supply_estimate", ESTIMATE_COLUMNS)   # expected supply, dated, never rewritten (#299, #304)
OWN_ESTIMATE_COLUMNS = ["element_code", "quantity", "shift_periods", "reason", "entered_by", "entered_at"]
ESTIMATE_FACT = "expected_supply"
# the allocation of supply, held in the plan (ambiguity #302, #307, #308 (c)): use_kind make (a making bill), pack (a product
# packed beyond demand), share (a product's share in a shortage) or sell; `cases` what a pack or a share is in the product's
# cases, worked when it was entered. Pushed as a fact of its own by whoever prepares it, and read by the main plan from the
# register below (#302 (e), #377 (c))
ALLOCATION_COLUMNS = ["input_code", "plant_code", "period", "use_kind", "use", "quantity", "cases", "entered_by", "entered_at"]
ALLOCATION_REGISTER = ["act_id", "version_id", *ALLOCATION_COLUMNS]
ALLOCATIONS = LogLanding("plan", "reg_allocation", ALLOCATION_REGISTER)     # the allocation standing in an IBP plan (#302 (e))
REQ_FACT = "planned_requirement"                                      # the requirement as its owner holds it (ambiguity #387)
REQUIREMENT_COLUMNS = ["input_code", "plant_code", "period", "quantity", "calculated", "adjusted", "reason", "entered_by", "entered_at"]
REQUIREMENT_REGISTER = ["act_id", "version_id", *REQUIREMENT_COLUMNS]
REQUIREMENTS = LogLanding("plan", "reg_planned_requirement", REQUIREMENT_REGISTER)   # the planned requirement standing in an IBP plan (#387 (f))
ORD_FACT = "scheduled_receipts"                                      # the ERP's orders, pulled by their owner (ambiguity #388)
# what the owner says an order line answers, carried on it when the orders are pushed (ambiguity #391 (d)): a request's
# reference, or `none` — it answers no request — and why it was bought; said on the order line, a part of scheduled receipts
LINK_COLUMNS = ["link", "link_reason", "linked_by", "linked_at"]
ORDER_REGISTER = ["act_id", "version_id", *P.ORDER_COLUMNS, *LINK_COLUMNS, "entered_by", "entered_at"]
ORDERS = LogLanding("plan", "reg_scheduled_receipt", ORDER_REGISTER)  # the orders standing in an IBP plan, a plant at a time (#388 (e))
SEEN = LogLanding("plan", "reg_open_order", ["act_id", *P.ORDER_COLUMNS])   # the ERP's orders as seen during the cycle (#388 (d))
RECEIPT_COLUMNS = ["input_code", "plant_code", "source_code", "period", "quantity", "price", "reason", "entered_by", "entered_at"]
# a source of the plan's own (ambiguity #298 (e)): one the planner added, or a price changed on one of the register's
SOURCE_COLUMNS = ["contract_code", "contract_name", "supplier", "input_code", "plants", "kind", "price", "lead_periods", "reason", "entered_by", "entered_at"]
TRANSFER_COLUMNS = ["input_code", "from_plant", "to_plant", "period", "quantity", "reason", "entered_by", "entered_at"]
TRANSFER_SHEET = ["input_code", "from_plant", "to_plant", "period", "quantity", "reason", "freight"]   # a transfer, as sent, with its freight
FREIGHT_COLUMNS = ["input_code", "from_plant", "to_plant", "period", "amount", "entered_by", "entered_at"]
SHEET_COLUMNS = ["input_code", "plant_code", "source_code", "period", "quantity", "price", "reason"]   # a planned purchase, as sent
SUBMITTER = "purchasing"                                             # one submitter, buying for all its plants

# what a consumption copy holds, taken from an IBP plan: each table's query, parameters (the IBP plan, the plant)
CONSUMPTION = {
    "plan.material_requirement": ("select version_id, input_code, plant_code, period, quantity from plan.material_requirement "
                                  "where version_id = ? and plant_code = ? order by input_code, period", True),
    "plan.input_price_in_force": ("select version_id, input_code, period, price from plan.input_price_in_force where version_id = ? "
                                  "and input_code in (select input_code from dims.ref_key_material) order by input_code, period", False),
    "plan.assumption_in_force": ("select version_id, assumption_code, period, value from plan.assumption_in_force where version_id = ? "
                                 "and assumption_code in (select contract_index from dims.ref_key_material where contract_index is not null "
                                 "union select yield_assumption from dims.supply_contract where yield_assumption is not null "
                                 "union select 'USAGE_' || plant_code from dims.ref_key_material) "
                                 "order by assumption_code, period", False),
    "plan.production_requirement": ("select version_id, material_code, plant_code, period, quantity, typed from plan.production_requirement "
                                    "where version_id = ? and plant_code = ? order by material_code, period", True),
    # what the plant's walk is made from, week by week: the plan works its own production from it (ambiguity #384 (b))
    "plan.plant_demand": ("select version_id, plant_code, material_code, week_id, period, demand, safety_stock, opening, review_weeks from plan.plant_demand "
                          "where version_id = ? and plant_code = ? order by material_code, week_id", True),
    # the orders standing there: what a plan reads at a plant its owner does not keep them at (ambiguity #388 (e))
    "plan.scheduled_receipt": ("select * from plan.scheduled_receipt where version_id = ? and plant_code = ? order by order_no, line_no", True),
    # the planned requirement as it stands there: what a plan reads at a plant its owner does not keep it at (ambiguity #387 (e))
    "plan.planned_requirement": ("select version_id, input_code, plant_code, period, quantity from plan.planned_requirement "
                                 "where version_id = ? and plant_code = ? order by input_code, period", True),
}
# the tables a copy takes only where the warehouse holds them — before its first run with the bills, a copy is as it was
NEEDS = {"plan.assumption_in_force": "supply_contract", "plan.production_requirement": "ref_bill", "plan.plant_demand": "plant_demand",
         "dims.ref_bill": "ref_bill", "dims.ref_bom": "ref_bill", "dims.ref_route": "ref_bill",
         "dims.supply_contract": "provisional_succession", "dims.supply_contract_line": "provisional_succession", "dims.provisional_succession": "provisional_succession",
         "dims.ref_open_order": "ref_open_order", "dims.ref_stock_layer": "ref_stock_layer", "dims.ref_opening_stock": "ref_opening_stock",
         "dims.contract_element": "contract_element", "dims.ref_variety": "ref_variety", "dims.ref_label": "ref_label", "plan.supply_estimate": "supply_estimate", "dims.ref_making_bill": "ref_making_bill",
         "plan.planned_requirement": "planned_requirement", "plan.scheduled_receipt": "scheduled_receipt"}
# what the structures copy holds — master data, the same whichever IBP plan a plant's consumption comes from
STRUCTURES = {
    "dims.ref_key_material": "select * from dims.ref_key_material order by input_code, plant_code",
    "dims.dim_input_material": "select * from dims.dim_input_material order by material_code",
    "dims.dim_period": "select period, fiscal_year, fiscal_period, period_start, period_end from dims.dim_period order by period",
    "dims.ref_bill": "select plant_code, parent_material, bill_code, bill_name, is_primary, approved, approved_by, approved_on, added_hours_per_k "
                     "from dims.ref_bill order by plant_code, parent_material, bill_code",
    "dims.ref_bom": "select bill_code, plant_code, parent_material, component_material, quantity_per_case, uom, yield_pct from dims.ref_bom "
                    "where component_material in (select input_code from dims.ref_key_material) order by plant_code, parent_material, bill_code, component_material",
    "dims.ref_route": "select material_code, plant_code, line_code, rate_cases_per_hour, is_primary from dims.ref_route order by material_code, plant_code",
    # the sources of supply, their delivery places and matches, the ERP's open orders and the opening's age (ambiguity #298, #303)
    "dims.supply_contract": "select * from dims.supply_contract order by contract_code",
    "dims.supply_contract_line": "select * from dims.supply_contract_line order by contract_code, plant_code",
    "dims.provisional_succession": "select * from dims.provisional_succession order by kind, provisional_id, successor_id",
    "dims.ref_open_order": "select * from dims.ref_open_order order by order_no, line_no, seen_on",
    "dims.ref_opening_stock": "select * from dims.ref_opening_stock order by item_code, node_code, period",
    "dims.ref_stock_layer": "select * from dims.ref_stock_layer order by input_code, plant_code, days_left",
    # a crop's fields, their varieties, the world's words and every estimate recorded on them (ambiguity #299, #304)
    "dims.contract_element": "select * from dims.contract_element order by contract_code, element_code",
    "dims.ref_variety": "select * from dims.ref_variety order by variety",
    "dims.ref_label": "select * from dims.ref_label order by term",
    "plan.supply_estimate": "select * from plan.supply_estimate order by element_code, recorded_on, entered_at",
    "dims.ref_making_bill": "select * from dims.ref_making_bill order by bill_code",
}
COLUMNS = {"plan.material_requirement": ["version_id", "input_code", "plant_code", "period", "quantity"],
           "plan.input_price_in_force": ["version_id", "input_code", "period", "price"],
           "plan.assumption_in_force": ["version_id", "assumption_code", "period", "value"],
           "plan.production_requirement": ["version_id", "material_code", "plant_code", "period", "quantity", "typed"],
           "plan.plant_demand": ["version_id", "plant_code", "material_code", "week_id", "period", "demand", "safety_stock", "opening", "review_weeks"],
           "plan.planned_requirement": ["version_id", "input_code", "plant_code", "period", "quantity"],
           "plan.scheduled_receipt": ["version_id", *P.ORDER_COLUMNS, "ordered_quantity", "period", "first_due", "times_moved", "delivered", "pushed"]}
BILL_COLUMNS = B.ACT_COLUMNS


def _holds(table: str) -> bool:
    """Whether the warehouse has a table, by name in any schema."""
    return bool(q("select 1 from information_schema.tables where table_name = ? limit 1", table))


def _data() -> pathlib.Path:
    return CONFIG.db.parent


def _plans_dir() -> pathlib.Path:
    return _data() / "workspaces" / "purchasing" / "plans"


def _standing_dir() -> pathlib.Path:
    return _data() / "shared" / "standing" / SUBMITTER


def _now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def _write_csv(path: pathlib.Path, rows: list[dict], columns: list[str] | None = None) -> None:
    cols = columns or (list(rows[0]) if rows else ["empty"])
    kept = _kept(path)                                 # a plan's own rows: the write is a step's, or refused in a branch
    before = _read_csv(path) if kept else None
    if kept:
        _may_write(kept[0])
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in cols})
    if kept:
        _changed_rows(kept[0], kept[1], before or [], rows)


def _read_csv(path: pathlib.Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _header(path: pathlib.Path) -> list[str]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return next(csv.reader(f), [])


def _num(x) -> float | None:
    return float(x) if x not in (None, "") else None


# ── History: every plan keeps its steps (ambiguity #430 (c), (e)) ───────────────────────────────────────────────────────

KEYS = {"receipts.csv": ("input_code", "plant_code", "source_code", "period"), "transfers.csv": ("input_code", "from_plant", "to_plant", "period"),
        "bills.csv": ("material_code", "plant_code", "from_period", "to_period"), "allocation.csv": ("input_code", "plant_code", "period", "use_kind", "use"),
        "estimates.csv": ("element_code",), "sources.csv": ("contract_code",), "planned.csv": ("input_code", "plant_code", "period"),
        "links.csv": ("order_no", "line_no"), "freight.csv": ("input_code", "from_plant", "to_plant", "period")}
KEPT_SAID = {"receipts.csv": "planned purchases", "transfers.csv": "transfers", "bills.csv": "bills in use", "allocation.csv": "the allocation",
             "estimates.csv": "expected supply", "sources.csv": "sources of the plan's own", "planned.csv": "the planned requirement",
             "links.csv": "orders tied to requests", "freight.csv": "freight", "reads": "what the plan reads"}
# the facts a kept row is: who prepares one at its plant is asked to put it back (#430 (h), #297)
KEPT_FACT = {"receipts.csv": ("purchases_under_contract", "purchases_open_market"), "transfers.csv": ("material_transfers",), "bills.csv": ("bills_in_use",),
             "allocation.csv": ("supply_allocation",), "estimates.csv": ("expected_supply",), "sources.csv": ("purchases_under_contract", "purchases_open_market"),
             "planned.csv": ("planned_requirement",), "links.csv": ("scheduled_receipts",), "freight.csv": ("transfer_freight",)}
_OPEN = threading.local()                              # the step open on this thread: {plan: record}, and who may write a branch


class BranchRefused(ValueError):
    """A write to a branch by anyone but the agent that made it, on the run that made it (#430 (b))."""


def _kept(path: pathlib.Path) -> tuple[str, str] | None:
    """(plan, file) where a path is one of a plan's own kept files; None for a copy, a register file or anything else."""
    try:
        if path.parent.parent.resolve() == _plans_dir().resolve() and path.name in KEYS:
            return path.parent.name, path.name
    except OSError:
        return None
    return None


def _flat(r: dict | None, cols=None) -> dict | None:
    if r is None:
        return None
    return {k: ("" if r.get(k) is None else str(r.get(k))) for k in (cols or r)}


def _key(fname: str, r: dict) -> list[str]:
    return [str(r.get(k) or "") for k in KEYS[fname]]


def _changed_rows(pid: str, fname: str, before: list[dict], after: list[dict]) -> None:
    cols = sorted({k for r in before + after for k in r if k not in ("source_file", "file_row_number")})
    was = {tuple(_key(fname, r)): _flat(r, cols) for r in before}
    now = {tuple(_key(fname, r)): _flat(r, cols) for r in after}
    ch = [{"file": fname, "key": list(k), "before": was.get(k), "after": now.get(k)} for k in sorted(set(was) | set(now)) if was.get(k) != now.get(k)]
    if ch:
        _add(pid, ch)


def _steps_on() -> dict:
    if not hasattr(_OPEN, "steps"):
        _OPEN.steps, _OPEN.quiet, _OPEN.writer, _OPEN.mark = {}, 0, None, None
    return _OPEN.steps


def _may_write(pid: str) -> None:
    """A branch is written by the agent that made it, on the run that made it, and by nothing else (#430 (b))."""
    _steps_on()
    if _OPEN.quiet:
        return
    p = plan(pid)
    if p and p.get("branch_of") and _OPEN.writer != (p.get("made_by"), p.get("run")):
        raise BranchRefused(f"{p['name']} is a branch the agent made — it is read, not typed in: adopt a step from it, or fork it as a scenario of your own")
    if p:
        ensure(pid)                                    # an act's first write: the plan's chain is made where it is not yet (#444 (m))
        fix_role(p)


def fix_role(p: dict) -> None:
    """A plan kept before roles were named gets the role the rule reads, written at its first act and never on opening a page
    (#445 (c)) — so no later row it holds changes which role it is of."""
    if p and not p.get("role") and not p.get("as_at"):
        role = role_of(p)[0]
        if role:
            pin_role(role)
            with quiet():
                _save_plan({**p, "role": role})


def _add(pid: str, changes: list[dict]) -> None:
    """Rows changed in a plan go into the step open for it; with none open, into one step for the whole request a page is
    answering; outside any request, a step of their own."""
    steps = _steps_on()
    if _OPEN.quiet:
        return
    if pid in steps:
        steps[pid]["changes"].extend(changes)
        return
    from flask import after_this_request, g, has_request_context
    who = next((str((c["after"] or {}).get("entered_by") or "") for c in changes if (c["after"] or {}).get("entered_by")), "") or (plan(pid) or {}).get("owner", "")
    if has_request_context():
        held = g.setdefault("plan_steps", {})
        if pid not in held:
            held[pid] = _record(who, "", "")
            if len(held) == 1:
                @after_this_request
                def _keep(resp):
                    for k, rec in (g.get("plan_steps") or {}).items():
                        _commit(k, rec)
                    g.plan_steps = {}
                    return resp
        held[pid]["changes"].extend(changes)
        return
    rec = _record(who, "", "")
    rec["changes"] = changes
    _commit(pid, rec)


def _record(who: str, act: str, says: str, asked: dict | None = None) -> dict:
    now = dt.datetime.now()
    return {"id": f"S-{now.strftime('%Y%m%d-%H%M%S-%f')}", "at": now.isoformat(timespec="microseconds"), "who": who, "act": act, "says": says,
            "asked": asked, "changes": []}


def _history_file(pid: str) -> pathlib.Path:
    return _plans_dir() / pid / "history.json"


def _old_load(pid: str) -> tuple[History, str | None]:
    """A plan's History as it was kept before the chain (#430): a list of row changes in a file beside the plan. Read for a plan
    whose chain is not made yet, and once more when it is made from it (#444 (m)); never written now."""
    f = _history_file(pid)
    if not f.exists():
        return History(), None
    d = json.loads(f.read_text(encoding="utf-8"))
    return History.from_data(d.get("steps")), d.get("began")


# ── the chain (ambiguity #444 (a), (b)): a plan's History as states in the store of versioned facts ────────────────────────
# A state holds the rows of each file the plan keeps (KEYS) and what it reads (the copies `reads` names), and the graph's
# state of each IBP plan the graph has shown it over (#444 (g)) — nothing else. A save that changes a row commits a state:
# that is the step. Who made it, the act's words, an adoption's mark and a taking out's ride on it (`meta`); the rows it
# changed are read by differing the state with its parent. The files on disk stay what every calculation reads: they are the
# state stood at, written out.

ROOT_SAY = "Where its History begins"


def chain(pid: str, p: dict | None = None):
    """The plan's one History (`face/history.py`): its courses, its reference points, its pushes."""
    from . import history as H
    p = p if p is not None else (plan(pid) or {})
    return H.Chain(H.store(), f"plans/{pid}/course/main", f"plans/{pid}/course", f"plans/{pid}/tag", closed=f"plans/{pid}/pushed",
                   root_say=ROOT_SAY, begins=p.get("point"))


def _rows_key(fname: str) -> str:
    from facts.store import key_of
    return key_of("rows", fname)


def _reads_key() -> str:
    from facts.store import key_of
    return key_of("reads")


def graph_key(code: str, version: str) -> str:
    from facts.store import key_of
    return key_of("graph", code, version)


def _contents(pid: str) -> dict[str, list[list]]:
    """The plan's files as a state holds them: each file the header then its rows, and what the plan reads."""
    d = _plans_dir() / pid
    out = {}
    for f in KEYS:
        path = d / f
        if path.exists():
            out[_rows_key(f)] = [[0, _header(path)]] + [[1, _flat(r)] for r in _read_csv(path)]
    pj = json.loads((d / "plan.json").read_text()) if (d / "plan.json").exists() else {}
    out[_reads_key()] = [[pj.get("reads") or {}]]
    return out


def _make_state(st, contents: dict, parent: str | None, who: str, note: str = "", meta: dict | None = None, at: str | None = None) -> str:
    """A state of the given contents on `parent`: a fact whose content has not changed keeps its version."""
    was = st.facts(parent) if parent else {}
    now = {}
    for k, rows in contents.items():
        cid = st.content(rows)
        prev = was.get(k)
        now[k] = prev if prev and st.get(prev)["content"] == cid else st.version(cid, prev, who, {"source": "step"})
    return st.state(now, parent, who, note, at=at, meta=meta)


def _carry(st, contents: dict, parent: str | None) -> dict:
    """What a state holds that is not on disk — the graph's states (#444 (g)) — carried from the step before."""
    from facts.store import parts_of
    if parent:
        for k, v in st.facts(parent).items():
            if k not in contents and parts_of(k)[0] == "graph":
                contents[k] = st.rows(parent, k)
    return contents


def _work_back(cont: dict, s: dict) -> dict | None:
    """The plan's contents before an old step, worked back from its rows' before and after; None where a row does not."""
    out = dict(cont)
    for c in s.get("changes") or []:
        if c["file"] == "reads":
            rd = json.loads(json.dumps((out.get(_reads_key()) or [[{}]])[0][0]))
            k = c["key"][0]
            pl = k.split(" ", 1)[1] if k.startswith("consumption ") else None
            cur = (rd.get("consumption") or {}).get(pl) if pl else rd.get("structures")
            if cur != (c["after"] or {}).get("copy"):
                return None
            was = (c["before"] or {}).get("copy")
            if pl:
                rd.setdefault("consumption", {})[pl] = was
            else:
                rd["structures"] = was
            out[_reads_key()] = [[rd]]
            continue
        if c["file"] not in KEYS:
            continue
        key = _rows_key(c["file"])
        rows = out.get(key)
        if rows is None:
            if c["after"] is not None:
                return None
            rows = [[0, list((c["before"] or {}).keys())]]
        header, body = rows[0][1], [dict(r[1]) for r in rows[1:]]
        i = next((j for j, r in enumerate(body) if _key(c["file"], r) == list(c["key"])), None)
        cur = _flat(body[i], list((c["after"] or c["before"] or {}).keys())) if i is not None else None
        if (cur or None) != (c["after"] or None):
            return None
        if c["before"] is None:
            del body[i]
        elif i is None:
            body.append(_flat({h: c["before"].get(h, "") for h in header} if header else c["before"]))
        else:
            body[i] = {**body[i], **c["before"]}
        out[key] = [[0, header]] + [[1, r] for r in body]
    return out


def _old_steps(pid: str) -> tuple[list[dict], str | None]:
    """The steps kept before the chain, in order — each one taken out put back where it stood, since its taking-out names it."""
    h, began = _old_load(pid)
    done = [x[0] for x in h.done if x]
    out = list(done) + [x["took_out"] for x in done if isinstance(x.get("took_out"), dict) and x["took_out"].get("id")]
    return sorted(out, key=lambda x: x.get("at") or ""), began


def _meta(rec: dict) -> dict:
    t = rec.get("took_out")
    m = {"id": rec.get("id"), "act": rec.get("act") or "", "says": said(rec), "asked": rec.get("asked")}
    if rec.get("adopted"):
        m["adopted"] = rec["adopted"]
    if rec.get("others"):
        m["others"] = rec["others"]
    if t:
        m["took_out"] = {"id": t.get("id"), "at": t.get("at"), "says": t.get("says") or said(t), **({"adopted": t["adopted"]} if t.get("adopted") else {})}
    return m


def ensure(pid: str) -> str | None:
    """The state the plan stands at, its chain made first where it is not yet — at an act, never on opening a page (#444 (m)).
    A plan kept before this: the state as it stands, and each earlier step's state worked back from the rows that step
    recorded; where a row does not work back the chain begins there, and the earlier steps are kept with its first state as
    record."""
    c = chain(pid)
    st = c.st
    head = st.ref(c.head)
    if head:
        return head
    p = plan(pid)
    if not p:
        return None
    now = _contents(pid)
    old, began = _old_steps(pid)
    states, cur, record = [now], now, []
    for i in range(len(old) - 1, -1, -1):
        back = _work_back(cur, old[i])
        if back is None:
            record = old[:i + 1]
            break
        states.insert(0, back)
        cur = back
    kept = old[len(record):]
    from . import history as H
    root = _make_state(st, states[0], None, p["owner"], "made", at=began or p.get("made_at"),
                       meta={"root": True, "record": [{"id": x.get("id"), "at": x.get("at"), "who": x.get("who"), "says": said(x)} for x in record]})
    st.move(c.head, root, None, p["owner"], "made")
    sid = root
    for x, cont in zip(kept, states[1:]):
        new = _make_state(st, cont, sid, x.get("who") or p["owner"], "step", meta=_meta(x), at=x.get("at"))
        st.move(c.head, new, sid, x.get("who") or p["owner"], "step|" + said(x))
        sid = new
    return sid


def _commit(pid: str, rec: dict) -> None:
    """A step: the plan's files as they now stand, committed as a state on the one it stands at (#444 (b)). A step that changes
    nothing is not one."""
    if not rec["changes"] and not rec.get("took_out") and not rec.get("graph"):
        return
    from . import history as H
    c = chain(pid)
    at = ensure(pid)
    if at is None:
        return
    contents = _carry(c.st, _contents(pid), at)
    for k, v in (rec.get("graph") or {}).items():
        contents[k] = v
    new = _make_state(c.st, contents, at, rec.get("who") or "", "step", meta=_meta(rec), at=rec.get("at"))
    if not c.st.differ(at, new):
        return
    H.advance(c, new, at, rec.get("who") or "", "step|" + said(rec))


_CHANGES: dict = {}


def changes_of(parent: str | None, sid: str) -> list[dict]:
    """The rows one state changed from its parent, row by row as the old History kept them: {file, key, before, after}."""
    k = (parent, sid)
    if k in _CHANGES:
        return _CHANGES[k]
    from . import history as H
    st = H.store()
    a, b = (st.facts(parent) if parent else {}), st.facts(sid)
    out = []
    for f in KEYS:
        rk = _rows_key(f)
        if a.get(rk) == b.get(rk):
            continue
        ra = st.rows(parent, rk) if rk in a else []
        rb = st.rows(sid, rk) if rk in b else []
        cols = sorted({k_ for r in ra + rb if r[0] == 1 for k_ in r[1]})
        was = {tuple(_key(f, r[1])): _flat(r[1], cols) for r in ra if r[0] == 1}
        now = {tuple(_key(f, r[1])): _flat(r[1], cols) for r in rb if r[0] == 1}
        out += [{"file": f, "key": list(x), "before": was.get(x), "after": now.get(x)} for x in sorted(set(was) | set(now)) if was.get(x) != now.get(x)]
    rk = _reads_key()
    if a.get(rk) != b.get(rk):
        ra = (st.rows(parent, rk) if rk in a else [[{}]])[0][0]
        rb = (st.rows(sid, rk) if rk in b else [[{}]])[0][0]
        pairs = [("structures", ra.get("structures"), rb.get("structures"))] + \
                [(f"consumption {pl}", (ra.get("consumption") or {}).get(pl), (rb.get("consumption") or {}).get(pl))
                 for pl in sorted(set(ra.get("consumption") or {}) | set(rb.get("consumption") or {}))]
        out += [{"file": "reads", "key": [x], "before": {"copy": u} if u else None, "after": {"copy": v} if v else None} for x, u, v in pairs if u != v]
    if len(_CHANGES) > 4000:
        _CHANGES.clear()
    _CHANGES[k] = out
    return out


def _rec(st, sid: str) -> dict:
    s = st.get(sid)
    m = s.get("meta") or {}
    r = {"id": sid, "was": m.get("id"), "at": s.get("at"), "who": s.get("who"), "act": m.get("act") or "", "says": m.get("says") or "",
         "asked": m.get("asked"), "changes": changes_of(s.get("parent"), sid)}
    for k in ("adopted", "took_out", "others"):
        if m.get(k):
            r[k] = m[k]
    return r


@contextmanager
def step(pid: str, who: str, act: str, says: str, asked: dict | None = None, writer: tuple | None = None, took_out: dict | None = None,
         others: list[dict] | None = None):
    """One step: whatever the plan's rows change by inside it, however many saves, is one step of its History (#430 (c)). A
    step that changes nothing is not one. `writer` — (agent, run) where an agent works in a branch it made on that run; any
    mark open (`marked`) goes on the step. `others` — in an option, the facts and places it enters that are another role's to
    push, with whose (#449 (b))."""
    steps = _steps_on()
    if pid in steps:                                   # already inside a step of this plan: one step
        yield steps[pid]
        return
    rec = _record(who, act, says, asked)
    if _OPEN.mark:
        rec.update(_OPEN.mark)
    if took_out:
        rec["took_out"] = took_out
    if others:
        rec["others"] = others
    steps[pid] = rec
    was = _OPEN.writer
    if writer:
        _OPEN.writer = writer
    try:
        yield rec
    except BaseException:
        steps.pop(pid, None)
        raise
    finally:
        _OPEN.writer = was
    steps.pop(pid, None)
    _commit(pid, rec)


@contextmanager
def marked(**mark):
    """A mark put on every step taken inside it — an adoption's (#430 (f))."""
    _steps_on()
    was = _OPEN.mark
    _OPEN.mark = mark
    try:
        yield
    finally:
        _OPEN.mark = was


@contextmanager
def quiet():
    """Writes that are not steps: a plan's making and a fork, whose rows are where the plan's History begins."""
    _steps_on()
    _OPEN.quiet += 1
    try:
        yield
    finally:
        _OPEN.quiet -= 1


def history(pid: str) -> dict:
    """The plan's History: its steps standing — the course from where it began to the step stood at — in order, each a record
    {id, at, who, act, says, asked, changes, adopted, took_out}; when it began; `chain` whether the chain is made. A plan whose
    chain is not made yet reads its old History, and nothing is written (#444 (m)). A branch's steps begin after the question's
    point (#444 (h))."""
    c = chain(pid)
    st = c.st
    head = st.ref(c.head) if "/" not in pid else None
    if not head:
        h, began = _old_load(pid)
        return {"began": began, "steps": [x[0] for x in h.done if x], "chain": False, "record": [], "head": None}
    course = st.course(head, {c.begins} if c.begins else None)
    if c.begins and course and course[-1] == c.begins:
        course = course[:-1]
    root = course[-1] if course and not st.get(course[-1]).get("parent") else None
    steps = [_rec(st, x) for x in reversed(course) if x != root]
    rm = st.meta(root) if root else {}
    return {"began": st.get(root)["at"] if root else (st.get(c.begins)["at"] if c.begins else None), "steps": steps, "chain": True,
            "record": rm.get("record") or [], "head": head, "root": root}


def standing_steps(pid_or_steps) -> list[dict]:
    """The steps of a History that stand: each not taken out by a later one."""
    steps = history(pid_or_steps)["steps"] if isinstance(pid_or_steps, str) else pid_or_steps
    gone = {(x.get("took_out") or {}).get("id") for x in steps if x.get("took_out")}
    return [x for x in steps if x["id"] not in gone and (x.get("was") or "") not in gone]


def said(rec: dict) -> str:
    """What a step did, in words: the act's own words, else the kinds of row it changed."""
    if rec.get("says"):
        return rec["says"]
    n: dict = {}
    for c in rec.get("changes") or []:
        n[c["file"]] = n.get(c["file"], 0) + 1
    return "; ".join(f"{KEPT_SAID.get(f, f)} — {x} row{'s' if x != 1 else ''} changed" for f, x in n.items()) or "nothing"


def row_said(c: dict) -> str:
    """One changed row, in words: what it is of and its key."""
    return f"{KEPT_SAID.get(c['file'], c['file'])} {' · '.join(x for x in c['key'] if x)}"


def put_back(pid: str, rec: dict) -> tuple[int, list[str]]:
    """Each row a step changed put back to what it held before, where it still holds what the step left (#430 (h); the
    brief's 1.5, at the row): (rows put back, the rows changed since — said, and left as they stand). Called inside the
    taking-out's own step, so what is put back is that step's."""
    done, left = 0, []
    by_file: dict = {}
    for c in rec.get("changes") or []:
        if c["file"] in KEYS:
            by_file.setdefault(c["file"], []).append(c)
    for fname, chs in by_file.items():
        path = _plans_dir() / pid / fname
        rows = _read_csv(path)
        cols = _header(path) or sorted({k for c in chs for r in (c["before"], c["after"]) if r for k in r})
        at = {tuple(_key(fname, r)): i for i, r in enumerate(rows)}
        out = list(rows)
        gone = set()
        for c in chs:
            k = tuple(c["key"])
            i = at.get(k)
            cur = _flat(rows[i], list((c["after"] or c["before"] or {}).keys())) if i is not None else None
            want = c["after"]
            if (cur or None) != (want or None):
                left.append(row_said(c)); continue
            if c["before"] is None:
                gone.add(i)
            elif i is None:
                out.append(dict(c["before"]))
            else:
                out[i] = {**rows[i], **c["before"]}
            done += 1
        _write_csv(path, [r for j, r in enumerate(out) if j not in gone], cols)
    return done, left


def branches_of(pid: str) -> list[dict]:
    """The branches of a plan, the oldest first."""
    return sorted([b for b in all_plans() if b.get("branch_of") == pid], key=lambda b: b["made_at"])


def fork(src: dict, owner: str, name: str, agent: str | None = None, run: str | None = None, at: str | None = None) -> dict:
    """A plan forked whole (#430 (a), #431 (d)): every row it holds and the same copies of what it reads — not fresh ones —
    none of its pushes and none of its steps. Nothing is worked on forking. Made by an agent on a run, it is a branch of the
    plan forked; made by the person (no agent), it is a scenario of theirs, free of what it came from. Owned by the person."""
    stamp = dt.datetime.now()
    pid = f"{stamp.strftime('%Y%m%d-%H%M%S-%f')}-{re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')[:32] or 'branch'}"
    if src.get("as_at"):                               # a fork of the plan as it stood: of the plan itself, from that state
        at, src = at or src.get("at_state"), plan(src["id"].split("/")[0]) or src
    with quiet():
        shutil.copytree(_plans_dir() / src["id"], _plans_dir() / pid,
                        ignore=shutil.ignore_patterns("sent.json", "history.json", "freight_carried.json", "plan.json", "at"))
        b = {**{k: v for k, v in src.items() if k not in ("refused", "made_by", "run", "branch_of", "forked_at", "point", "role")}, "id": pid, "name": name, "owner": owner,
             "made_at": stamp.isoformat(timespec="seconds"), "made_from": src["name"]}
        role = src.get("role") or role_of(src)[0]
        if role:
            b["role"] = role                               # a fork keeps the role of what it was forked from (#445 (c))
        if at:                                         # its rows are the state's, not the plan's files as they stand (#444 (h))
            from . import history as H
            rd = _write_out(_plans_dir() / pid, H.store(), at)
            if rd:
                b["reads"] = rd
                b.update(_horizon_at(src, rd))
        if agent:
            b.update({"made_by": agent, "run": run, "branch_of": src["id"], "forked_at": stamp.isoformat(timespec="microseconds")})
            if at:
                b["point"] = at
        _save_plan(b)
        if agent and at:                               # the branch's chain begins at the question's point: a line off it
            from . import history as H
            H.store().move(f"plans/{pid}/course/main", at, None, agent, "fork")
        _begin_graph(b, like=src["id"], at=at)
    return b


def in_step(b: dict) -> tuple[bool, dict | None]:
    """Whether a branch is in step with the plan it was asked on, read from the chain (#444 (k)): the plan stands at the
    question's point, or at steps since that were all adopted from this branch. Else the first other step. A branch made
    before the point was kept is read by the clock, as it was (#430 (i))."""
    if b.get("point"):
        c = chain(b["branch_of"])
        head = c.st.ref(c.head)
        course = c.st.course(head) if head else []
        if b["point"] not in course:
            return False, (_rec(c.st, head) if head else None)
        for sid in reversed(course[:course.index(b["point"])]):
            r = _rec(c.st, sid)
            if (r.get("adopted") or {}).get("branch") != b["id"]:
                return False, r
        return True, None
    for st in history(b["branch_of"])["steps"]:
        if st["at"] <= b.get("forked_at", ""):
            continue
        if (st.get("adopted") or {}).get("branch") != b["id"]:
            return False, st
    return True, None


def adopted_from(pid: str, branch: str | None = None) -> list[dict]:
    """The steps standing in a plan that were adopted from a branch (from the one given)."""
    return [st for st in standing_steps(pid) if st.get("adopted") and (branch is None or st["adopted"]["branch"] == branch)]


def adopted_at(pid: str, at: str, branches: set[str]) -> list[dict]:
    """The steps adopted from those branches that stood in the plan's History at a moment (#430 (k)): adopted by then and not
    taken out by then."""
    steps = [x for x in history(pid)["steps"] if (x.get("at") or "") <= at]
    return [x for x in standing_steps(steps) if x.get("adopted") and x["adopted"]["branch"] in branches]


def _write_out(d: pathlib.Path, st, sid: str, reads_into: dict | None = None) -> dict:
    """A state's rows written as the files of a plan's folder — each file it holds, and none it does not — and what it reads.
    Quiet: writing out a state is no step. Returns what the state reads."""
    d.mkdir(parents=True, exist_ok=True)
    facts = st.facts(sid)
    with quiet():
        for f in KEYS:
            k = _rows_key(f)
            path = d / f
            if k in facts:
                rows = st.rows(sid, k)
                header = next((r[1] for r in rows if r[0] == 0), None) or []
                _write_csv(path, [r[1] for r in rows if r[0] == 1], header or None)
            elif path.exists():
                path.unlink()
    rk = _reads_key()
    return (st.rows(sid, rk)[0][0] if rk in facts else None) or {}


def go(pid: str, to: str, who: str) -> tuple[bool, str]:
    """Undo, Redo, or any step listed gone to (#444 (c)): the files written from that state, the steps after it kept ahead to be
    gone forward to again. Refused on a branch, which is read, and behind the last push, which is record (#444 (f))."""
    from . import history as H
    p = plan(pid)
    if not p:
        return False, "no such plan"
    if p.get("branch_of"):
        return False, f"{p['name']} is a branch the agent made — it is read, not typed in"
    at = ensure(pid)
    c = chain(pid, p)
    if to == "@root":                                  # where the History of a plan kept before the chain begins
        to = history(pid).get("root") or ""
    to = _resolve(pid, to)
    why = H.refusal(c, to) if to else None
    if why:
        return False, why
    now = H.go(c, to, at, who) if to else None
    if not now:
        return False, "that is not a step of this plan's History"
    rd = _write_out(_plans_dir() / pid, c.st, now)
    if rd and rd != p.get("reads"):
        p = plan(pid)
        p["reads"] = rd
        p.update(_horizon_at(p, rd))                    # a step before a pull across a roll stands on the close it had (#473 (d))
        with quiet():
            _save_plan(p)
    return True, now


def _resolve(pid: str, sid: str) -> str | None:
    """A step named by its state, or — a step kept before the chain — by the id it had then."""
    from . import history as H
    st = H.store()
    try:
        st.get(sid)
        return sid
    except (KeyError, ValueError, OSError):
        pass
    c = chain(pid)
    head = st.ref(c.head)
    return next((x for x in (st.course(head) if head else []) if st.meta(x).get("id") == sid), None)


def set_point(pid: str, on: str | None, name: str, tid: str, who: str) -> tuple[bool, str]:
    """Set a reference point (#444 (e)): on the step stood at or any step of the chain, with a name or *Point n*."""
    from . import history as H
    p = plan(pid)
    if not p:
        return False, "no such plan"
    at = ensure(pid)
    tid = H.set_point(chain(pid, p), at, _resolve(pid, on) if on else at, name, tid, who)
    return True, tid


def close(pid: str, who: str, version: str, at: str) -> None:
    """A push (#444 (e), (f)): its state marked on the chain — the steps at and before it are record from now — and a reference
    point set there, *As pushed* with its date."""
    from . import history as H
    head = ensure(pid)
    if not head:
        return
    c = chain(pid)
    c.st.move(c.closed, head, c.st.ref(c.closed), who, f"push|{version}")
    from . import reads
    day = reads.shown_at(dt.datetime.fromisoformat(at)).strftime("%-d %b %H:%M") if at else ""
    H.set_point(c, head, head, f"As pushed {day}".strip(), "", who)


def point(pid: str) -> str | None:
    """A question's point (#444 (h)): the state the plan stood at when it was asked — the chain made first where it is not."""
    return ensure(pid)


def as_at(p: dict, sid: str | None) -> dict:
    """The plan as it stood at a state (#444 (i)), read by the functions a plan is read by: written out once beside the plan, by
    the state's own name — never listed as a plan, removed with it. A state never changes, so it is written once."""
    if not sid or "/" in p["id"]:
        return p
    from . import history as H
    st = H.store()
    rel = f"{p['id']}/at/{sid[:24]}"
    d = _plans_dir() / rel
    done = d / "plan.json"
    if done.exists():
        return json.loads(done.read_text())
    tmp = _plans_dir() / p["id"] / "at" / f".{sid[:24]}.{dt.datetime.now().strftime('%H%M%S%f')}"
    rd = _write_out(tmp, st, sid)
    cp = tmp / "copies"
    if not cp.exists():
        cp.symlink_to(pathlib.Path("..") / ".." / "copies")
    q_ = {**p, "id": rel, "reads": rd or p.get("reads"), "at_state": sid, "as_at": True, **_horizon_at(p, rd)}
    (tmp / "plan.json").write_text(json.dumps(q_, indent=1))
    try:
        tmp.rename(d)
    except OSError:                                    # written by another first: theirs is the same state
        shutil.rmtree(tmp, ignore_errors=True)
    return json.loads(done.read_text())


def graph_at(pid: str, code: str, version: str, sid: str | None = None) -> str | None:
    """The graph's state of an IBP plan as a state of this plan names it (#444 (g)) — the plan's head where no state is given;
    where the state names none, the graph's state the plan was first seen with there (the old name's), or None."""
    from . import history as H
    st = H.store()
    c = chain(pid)
    sid = sid or st.ref(c.head)
    k = graph_key(code, version)
    if sid and k in st.facts(sid):
        rows = st.rows(sid, k)
        return rows[0][1] if rows else None
    return st.ref(graph_first(pid, code, version))


def graph_first(pid: str, code: str, version: str) -> str:
    """The name the graph's state a plan began with is kept by, written by the act that made the plan (#466 (b))."""
    return f"plans/{pid}/graph/{_safe_ref(code)}/{_safe_ref(version)}"


def _begin_graph(p: dict, like: str | None = None, at: str | None = None) -> None:
    """The plan's state of each IBP plan it reads, written by the act in hand where it has none (#466 (b))."""
    from . import graph as G
    G.begin_plan(p["id"], [c["source"] for c in reads_of(p)["consumption"].values() if c and c.get("source")], at=at, like=like)


def _safe_ref(x) -> str:
    return re.sub(r"[^A-Za-z0-9@._-]+", "_", str(x or "none"))[:120] or "none"


def graph_step(pid: str, code: str, version: str, gname: str, gsid: str, was: str | None, who: str, says: str) -> None:
    """A move made on the graph with this plan presenting, a step on the plan's chain (#444 (g)): the graph's state as now,
    held in the plan's state as one fact that names it. The graph's state the plan was seen with before its first such step
    is kept as that fact's first value."""
    from . import history as H
    st = H.store()
    at = ensure(pid)
    if not at:
        return
    k = graph_key(code, version)
    first = graph_first(pid, code, version)
    if k not in st.facts(at) and was and not st.ref(first):
        st.move(first, was, None, who, "first")
    rec = _record(who, "graph", says)
    rec["graph"] = {k: [[gname, gsid]]}
    _commit(pid, rec)


def hist_view(p: dict, base: dict) -> dict:
    """A plan's chain as the shared script draws it (#444 (a)); a plan whose chain is not made yet, from its old History, with
    nothing written (#444 (m))."""
    from . import history as H
    h = history(p["id"])
    if h.get("chain"):
        return H.hist(chain(p["id"], p), h["head"], dict(base, root=h.get("root")))
    steps = [{"id": x["id"], "say": said(x), "at": x["at"], "who": x.get("who") or "", "here": i == 0, "ahead": False, "record": False, "tags": []}
             for i, x in enumerate(reversed(h["steps"]))]
    steps.append({"id": "@root", "say": ROOT_SAY, "at": h.get("began") or p.get("made_at") or "", "who": "", "here": not steps, "ahead": False, "record": False, "first": True, "tags": []})
    return {"steps": steps, "refs": [], "lines": [], "ref": dict(base), "base": base, "closed": None, "kept": None}


def points_of(p: dict) -> list[tuple[str, str, str]]:
    """The points of a plan's History another page may compare with (#444 (j)): the reference point in force, the last push and
    each earlier reference point — and for a branch the plan before its question was asked. (key, words, state). Read only: a
    plan whose chain is not made yet has none."""
    from . import history as H
    out = []
    if p.get("branch_of") and p.get("point"):
        out.append(("point:asked", "before you asked", p["point"]))
        return out
    c = chain(p["id"], p)
    head = c.st.ref(c.head)
    if not head:
        return out
    tg = H.tags(c)
    ref = H.reference(c, head, {"kind": "none"}, tg)
    if ref.get("kind") == "ref":
        out.append(("point:ref", f"vs reference point — {ref['name']}", ref["id"]))
    last = c.st.ref(c.closed)
    if last:
        out.append(("point:push", "vs last push", last))
    out += [(f"point:tag:{t['tag']}", f"reference point — {t['name']}", t["id"]) for t in tg if t["id"] != ref.get("id")]
    return out


# ── plans ────────────────────────────────────────────────────────────────────────────────────────────────────────────────

# ── a role's side: My plan is the role's (ambiguity #445) ──────────────────────────────────────────────────────────────────
# Every materials plan names one role, of those owning a fact a materials plan carries; there is one My plan for each such
# role, the same for everyone who holds it. Its record — which plan is My plan, since when and by whom, every swap and push
# with who made it, what the last push carried, the plan held from before the last swap — is the role's, kept in
# workspaces/purchasing/roles/<role>.json and written by an act, never by a page. Scenarios and branches stay the person's.

def _auth(sql: str, *params) -> list[dict]:
    try:
        return q(sql, *params)
    except Exception:                                  # noqa: BLE001 — a warehouse before the register of authority
        return []


def mat_roles(who: str | None) -> list[dict]:
    """The roles a person holds that own a fact a materials plan carries: {role, name, site}, by code."""
    marks = ",".join("?" * len(PIECE_FACTS))
    return [{"role": r["role_no"], "name": r["role_name"], "site": r["site"]} for r in _auth(
        f"""select role_no, any_value(role_name) role_name, any_value(site) site from dims.planning_authority
            where person = ? and level = 'prepare' and plan is null and fact in ({marks}) group by role_no order by role_no""", who or "", *PIECE_FACTS)]


def role_name(role: str | None) -> str:
    r = _auth("select role_name from dims.planning_role where role_no = ?", role or "")
    return r[0]["role_name"] if r else (role or "no role")


def role_holders(role: str | None) -> list[str]:
    """Who holds a role, people only: an agent works in branches, never in a role's My plan."""
    from .reviews import is_agent
    return [r["person"] for r in _auth("select distinct person from dims.planning_assignment where role_no = ? and live order by person", role or "") if not is_agent(r["person"])]


def role_pieces(role: str | None) -> list[tuple[str, str]]:
    """What may be pushed from a role's My plan: the facts the role owns, at the places it owns them (#445 (b))."""
    out = []
    rows = _auth(f"select distinct fact, site from dims.planning_authority where role_no = ? and level = 'prepare' and plan is null and fact in ({','.join('?' * len(PIECE_FACTS))})",
                 role or "", *PIECE_FACTS)
    plants = None
    for fact in PIECE_FACTS:
        for r in [x for x in rows if x["fact"] == fact]:
            if not _site_bound(fact):
                out.append((fact, ""))
            elif r["site"] is None:
                plants = plants if plants is not None else sorted(x["plant_code"] for x in q("select distinct plant_code from dims.ref_key_material"))
                out += [(fact, pl) for pl in plants]
            else:
                out.append((fact, r["site"]))
    return sorted(set(out), key=lambda x: (PIECE_FACTS.index(x[0]), x[1]))


def _held_pieces(p: dict) -> set[tuple[str, str]]:
    """The facts and places a plan holds rows for."""
    out = set()
    for r in typed(p["id"]):
        out.add((_receipt_fact(r, register_sources()) if r.get("source_code") else "purchases_open_market", r.get("plant_code") or ""))
    if transfers(p["id"]):
        out.add(("material_transfers", ""))
    if bills(p["id"]):
        out.add(("bills_in_use", ""))
    out |= {("supply_allocation", a.get("plant_code") or "") for a in allocation(p["id"])}
    out |= {(REQ_FACT, r.get("plant_code") or "") for r in planned(p["id"])}
    return out


def role_of(p: dict) -> tuple[str | None, str]:
    """A plan's role (#445 (c)): named on it as it was made, or — a plan kept before this — read by a rule, and nothing is
    written: the one materials role its keeper holds; of several, the role owning the most of the facts and places the plan
    holds rows for, then the role held to no one plant, then the lowest code. (role, how it was read)."""
    if p.get("role"):
        return p["role"], ""
    rs = mat_roles(p.get("owner"))
    if not rs:
        return None, "its keeper holds no role a materials plan is of"
    if len(rs) == 1:
        return rs[0]["role"], "the one materials role its keeper holds"
    held = _held_pieces(p)
    score = {r["role"]: len(held & set(role_pieces(r["role"]))) for r in rs}
    best = sorted(rs, key=lambda r: (-score[r["role"]], r["site"] is not None, r["role"]))[0]
    return best["role"], "read by rule: the role owning the most of what it holds rows for, then the one held to no plant"


def _role_file(role: str) -> pathlib.Path:
    return _plans_dir().parent / "roles" / f"{re.sub(r'[^A-Za-z0-9@._-]+', '-', role or 'none')}.json"


def role_side(role: str | None) -> dict:
    """A role's side as it stands (#445 (d)): `my_plan`, `since`, `by`, `how`, `swaps` (each with who made it), `pushes` (each
    with who pushed), `last` (what the last push carried), `held` (the plan as it stood before the last swap: a state), and
    `written`. Until an act writes it, My plan is read by rule and nothing is written: the plan of this role a holder's own
    record names as My plan, else the one last pushed, else the newest a holder made themself."""
    base = {"role": role, "my_plan": None, "since": None, "by": None, "how": "", "swaps": [], "pushes": [], "last": None, "held": None, "written": False}
    if not role:
        return base
    f = _role_file(role)
    if f.exists():
        d = {**base, **json.loads(f.read_text(encoding="utf-8")), "written": True}
        if plan(d.get("my_plan")) or not d.get("my_plan"):
            return d
        base = {**d, "my_plan": None}
    holders = role_holders(role)
    cand = [p for who in holders for p in _own(who) if not p.get("branch_of") and role_of(p)[0] == role]
    if cand:                                            # a plan made for each of two IBP plans: the one on the later is My plan (#473 (h))
        last = max(p["actuals_to"] for p in cand)
        cand = [p for p in cand if p["actuals_to"] == last]
    ids = {p["id"] for p in cand}
    for who in holders:
        s = side(who)
        if s.get("written") and s.get("my_plan") in ids:
            return {**base, "my_plan": s["my_plan"], "how": f"the plan {who} had as My plan", "pushes": base["pushes"] or [x for x in s.get("pushes") or [] if x.get("plan") in ids],
                    "last": base["last"] or ((s.get("last") or {}) if (s.get("last") or {}).get("plan") in ids else None)}
    pushed = sorted([x for who in holders for x in side(who).get("pushes") or [] if x.get("plan") in ids], key=lambda x: x.get("at") or "")
    if pushed:
        return {**base, "my_plan": pushed[-1]["plan"], "how": "the plan of this role last pushed"}
    made = sorted([p for p in cand if not p.get("made_by")], key=lambda p: p["made_at"], reverse=True)
    if made:
        return {**base, "my_plan": made[0]["id"], "how": "the newest plan of this role a holder made"}
    return base


def _write_role(d: dict) -> None:
    f = _role_file(d["role"])
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({k: d.get(k) for k in ("role", "my_plan", "since", "by", "how", "swaps", "pushes", "last", "held")}, indent=1), encoding="utf-8")


def pin_role(role: str | None) -> None:
    """Before an act that makes a plan of a role: its My plan as read, written, so the plan made does not take its place."""
    d = role_side(role)
    if role and not d["written"] and d["my_plan"]:
        _write_role(d)


def is_my_plan(p: dict | None) -> bool:
    return bool(p) and not p.get("branch_of") and role_side(role_of(p)[0])["my_plan"] == p["id"]


def may_open(who: str | None, p: dict | None) -> bool:
    """Who opens and types in a plan (#445 (e)): its keeper; and a role's My plan, everyone who holds the role. Whoever does not
    hold the role does not open it; a scenario or a branch is its keeper's alone (#254)."""
    if not p or not who:
        return False
    if p.get("owner") == who:
        return True
    return is_my_plan(p) and any(r["role"] == role_of(p)[0] for r in mat_roles(who))


def my_plans_of(who: str | None) -> list[dict]:
    """The My plans a person works: one for each materials role they hold that has one, by role code."""
    out, seen = [], set()
    for r in mat_roles(who):
        mp = plan(role_side(r["role"])["my_plan"])
        if mp and mp["id"] not in seen:
            seen.add(mp["id"])
            out.append(mp)
    return out


def swap_mark(who: str | None, p: dict) -> dict | None:
    """A colleague's swap, on the My plan row of every other holder (#445 (f)): who swapped and when, and the plan as it stood
    before — the last one only. It stays until the role's My plan is next pushed or swapped."""
    d = role_side(role_of(p)[0])
    sw = (d.get("swaps") or [])[-1:] or None
    if not sw or not d.get("held") or sw[0].get("by") == who or d.get("my_plan") != p["id"]:
        return None
    if any((x.get("at") or "") > (sw[0].get("at") or "") for x in d.get("pushes") or []):
        return None
    return {"by": sw[0].get("by"), "at": sw[0].get("at"), "held": d["held"]}


def _own(who: str | None) -> list[dict]:
    """Every plan this person keeps, branches among them, the newest first."""
    d = _plans_dir()
    out = [json.loads((x / "plan.json").read_text()) for x in d.iterdir() if (x / "plan.json").exists()] if d.is_dir() else []
    return sorted([p for p in out if p["owner"] == who], key=lambda p: p["made_at"], reverse=True)


def plans(who: str | None, branches: bool = False) -> list[dict]:
    """The plans this person keeps: My plan first, then their scenarios the newest first (#431 (i)) — a branch is not among
    them unless asked for (#430 (b)), and then each comes after the rest, the newest first."""
    own = _own(who)
    top = my_plans_of(who)                             # a My plan for each materials role held, whoever made it (#445 (a))
    ids = {p["id"] for p in top}
    rest = [p for p in own if p["id"] not in ids and not p.get("branch_of") and not is_my_plan(p)]
    return top + rest + ([p for p in own if p.get("branch_of")] if branches else [])


# ── a person's side: which plan is My plan, the swaps, the pushes (ambiguity #431 (b), (c), (f); #432 (c)) ─────────────────

MY_PLAN, SCENARIO, BRANCH = "My plan", "Scenario", "Branch"
CARRIED = ("receipts", "transfers", "bills", "allocations", "requirements", "pieces")     # what the last push carried, kept with the record


def _side_file(who: str) -> pathlib.Path:
    return _plans_dir().parent / "people" / f"{re.sub(r'[^A-Za-z0-9@._-]+', '-', who or 'nobody')}.json"


def _sent_file(pid: str) -> dict | None:
    f = _plans_dir() / pid / "sent.json"
    return json.loads(f.read_text()) if f.exists() else None


def _pushes_before(own: list[dict]) -> tuple[list[dict], dict | None]:
    """The pushes each plan kept of its own before the person's record (#428 (c)) — the record's beginning — and what the
    last of them carried."""
    out, files = [], {}
    for p in own:
        s = _sent_file(p["id"])
        if not s:
            continue
        files[p["id"]] = s
        for x in s.get("pushes") or [{k: s.get(k) or "" for k in ("version", "at", "by", "note")}]:
            out.append({**x, "plan": p["id"], "plan_name": p["name"]})
    out.sort(key=lambda x: x.get("at") or "")
    last = None
    if out:
        s = files[out[-1]["plan"]]
        last = {"plan": out[-1]["plan"], "at": s.get("at") or out[-1]["at"], "version": s.get("version") or out[-1]["version"],
                **{k: s.get(k) or [] for k in CARRIED}}
    return out, last


def side(who: str | None) -> dict:
    """A person's side as it stands: `my_plan` (a plan id, or None where they keep no plan), `since` (when it was swapped in,
    where it was), `how` (said on the page), `swaps`, `pushes` (the first first, each naming the plan that carried it),
    `last` (what the last push carried), `removed` (each plan removed, by the name it had) and `written` (whether an act has
    written the record yet). Where no plan is named, My plan is read by rule (#431 (c)): the plan last pushed, else the
    newest the person made themself, not one an agent made — and nothing is written."""
    own = [p for p in _own(who) if not p.get("branch_of")]
    ids = {p["id"] for p in own}
    f = _side_file(who)
    if f.exists():
        d = {**json.loads(f.read_text(encoding="utf-8")), "written": True}
        if d.get("my_plan") in ids:
            return d
    else:
        pushes, last = _pushes_before(own)
        d = {"person": who, "my_plan": None, "since": None, "how": "", "swaps": [], "pushes": pushes, "last": last, "removed": [], "written": False}
    pushed = next((x["plan"] for x in reversed(d["pushes"]) if x.get("plan") in ids), None)
    made = [p for p in own if not p.get("made_by")]
    if pushed:
        d.update(my_plan=pushed, since=None, how="the plan you last pushed")
    elif made:
        d.update(my_plan=made[0]["id"], since=None, how="the newest plan you made yourself")
    elif own:
        d.update(my_plan=own[0]["id"], since=None, how="the newest plan you keep")
    else:
        d.update(my_plan=None, since=None, how="")
    return d


def _write_side(d: dict) -> None:
    f = _side_file(d["person"])
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({k: d.get(k) for k in ("person", "my_plan", "since", "how", "swaps", "pushes", "last", "removed")}, indent=1), encoding="utf-8")


def pin(who: str) -> None:
    """Before an act that makes a plan of the person's: My plan as it is read, written, so that the plan made does not take
    its place by the rule. A person who keeps no plan has none to pin — their first plan is their My plan as it is made."""
    d = side(who)
    if not d["written"] and d["my_plan"]:
        _write_side(d)


def my_plan(who: str | None) -> dict | None:
    """The first of a person's My plans (by role code), or None."""
    m = my_plans_of(who)
    return m[0] if m else None


def kind_of(p: dict, s: dict | None = None) -> str:
    """What a plan is to the person who keeps it — read, never stored (#431 (b)): My plan, a branch, else a scenario."""
    if p.get("branch_of"):
        return BRANCH
    return MY_PLAN if is_my_plan(p) else SCENARIO


def swap_in(who: str, p: dict) -> dict:
    """A scenario named its role's My plan (#445 (f)): the plan it replaces becomes a scenario of the one who swapped, and the
    plan as it stood before the swap is held — a state of its chain, the last one only — for every other holder to make a
    scenario from. One entry in the role's record, naming who swapped; no row and nothing in the main plan moves."""
    role = role_of(p)[0]
    d = role_side(role)
    was = plan(d["my_plan"])
    for x in (p, was):
        if x:
            fix_role(x)
            _begin_graph(x)
    now = _now()
    x = {"at": now, "by": who, "from": d["my_plan"], "from_name": (was or {}).get("name"), "to": p["id"], "to_name": p["name"]}
    if was:
        d["held"] = {"plan": was["id"], "name": was["name"], "state": ensure(was["id"]), "at": now, "by": who}
        if was.get("owner") != who:                     # the plan it replaces becomes the swapper's scenario
            was["owner"] = who
            with quiet():
                _save_plan(was)
    d.update(my_plan=p["id"], since=now, by=who, how="swapped in")
    d["swaps"] = (d.get("swaps") or []) + [x]
    _write_role(d)
    return x


def until(s: dict | None, pid: str) -> str | None:
    """When a plan stopped being its role's My plan, where it was and is no longer."""
    p = plan(pid)
    d = role_side(role_of(p)[0]) if p else {}
    return next((x["at"] for x in reversed(d.get("swaps") or []) if x.get("from") == pid), None) if d.get("my_plan") != pid else None


def removed(who: str | None) -> dict[str, dict]:
    """The plans this person removed, by id — each by the name it had, when, and what it was (#432 (c))."""
    return {x["plan"]: x for x in side(who).get("removed") or []}


def entries(pid: str) -> int:
    """How many entries a plan holds: what was typed in it — purchases, transfers, bills, sources and expected supply of its
    own, allocation lines, and the planned requirement where it was adjusted."""
    return (len(typed(pid)) + len(transfers(pid)) + len(bills(pid)) + len(own_sources(pid)) + len(allocation(pid)) + len(own_estimates(pid))
            + sum(1 for r in planned(pid) if str(r.get("adjusted") or "").lower() == "true"))


def remove_plan(who: str, p: dict) -> list[dict]:
    """A scenario or a branch removed outright (#432 (b), (c)): its folder — its rows, the copies it took, its History. A
    scenario takes the branches asked on it with it. Nothing in the main plan moves; the person's record keeps each by the
    name it had. Returns what went, the plan first."""
    d = side(who)
    gone = [p] + ([] if p.get("branch_of") else branches_of(p["id"]))
    now = _now()
    out = [{"plan": x["id"], "name": x["name"], "kind": BRANCH if x.get("branch_of") else SCENARIO, "at": now, "branch_of": x.get("branch_of"),
            "run": x.get("run"), "entries": entries(x["id"]), "steps": len(history(x["id"])["steps"])} for x in gone]
    for x in gone:
        folder = _plans_dir() / x["id"]
        if re.fullmatch(r"[A-Za-z0-9-]+", x["id"]) and folder.parent.resolve() == _plans_dir().resolve() and folder.is_dir():
            shutil.rmtree(folder)
            from . import history as H                 # its chain's pointers with it; the states stay in the store, named by nothing
            refs = H.store().root / "refs" / "plans" / x["id"]
            if refs.is_dir():
                shutil.rmtree(refs)
    d["removed"] = (d.get("removed") or []) + out
    _write_side(d)
    return out


def all_plans() -> list[dict]:
    """Every materials plan, whoever keeps it — what a source's keeper reads of the plans resting on a source (ambiguity #334 (h), (i))."""
    d = _plans_dir()
    return [json.loads((x / "plan.json").read_text()) for x in sorted(d.iterdir()) if (x / "plan.json").exists()] if d.is_dir() else []


def plan(pid: str | None) -> dict | None:
    p = _plans_dir() / (pid or "-") / "plan.json"
    return json.loads(p.read_text()) if pid and re.fullmatch(r"[A-Za-z0-9-]+", pid) and p.exists() else None


def _save_plan(p: dict) -> None:
    """The plan written; where what it reads changed — a copy taken — that is a step (#430 (c)), and refused in a branch."""
    d = _plans_dir() / p["id"]
    d.mkdir(parents=True, exist_ok=True)
    f = d / "plan.json"
    old = json.loads(f.read_text()) if f.exists() else None
    ch = []
    if old:
        was, now = old.get("reads") or {}, p.get("reads") or {}
        pairs = [("structures", was.get("structures"), now.get("structures"))] + \
                [(f"consumption {pl}", (was.get("consumption") or {}).get(pl), (now.get("consumption") or {}).get(pl))
                 for pl in sorted(set(was.get("consumption") or {}) | set(now.get("consumption") or {}))]
        ch = [{"file": "reads", "key": [k], "before": {"copy": a} if a else None, "after": {"copy": b} if b else None} for k, a, b in pairs if a != b]
        if ch:
            _may_write(p["id"])
    f.write_text(json.dumps(p, indent=1))
    if ch:
        _add(p["id"], ch)


def key_plants() -> list[str]:
    return [r["plant_code"] for r in q("select distinct plant_code from dims.ref_key_material order by plant_code")]


def sources(close: str | None = None) -> list[dict]:
    """The IBP plans a copy may be taken from unasked — every Plan but the actuals, at the close given (or any)."""
    from . import reads
    return [v for v in reads.versions() if v.get("version_kind") != "actual" and v.get("from_period") and v.get("plan_through")
            and (close is None or v["from_period"] == close)]


SEED = "ibp"                                                         # start_from: seeded from the IBP plan the consumption is taken from


def typed_since(version: str) -> list[dict]:
    """What was typed in the IBP plan since the piece its cell falls in was pushed (DEC-20261121-03 (a), #377 (c)): it applies
    over the piece. Read from the run, so a change typed since the last run shows after it."""
    s = standing(version)
    if not s:
        return []
    rows = [{**r, "reason": r.get("reason") or ""} for r in
            _acts("select act_id, input_code, plant_code, {src} period, quantity, price, reason, entered_by, entered_at from plan.purchase_act "
                  "where version_id = ? and act_id not like 'STD-%' order by 2, 3, 4", version)]
    if not s.get("pieces"):
        return [r for r in rows if r["entered_at"] > s["at"]]
    reg = register_sources()
    at = {(x["fact"], x["place"] or ""): x["at"] for x in s["pieces"]}

    def stood(r: dict) -> str | None:
        f = _receipt_fact(r, reg)
        got = [at[k] for k in ((f, r["plant_code"]), (f, "")) if k in at]
        return max(got) if got else None              # no piece of its fact stands there: nothing it was typed over
    return [{**r, "fact": _receipt_fact(r, reg)} for r in rows if stood(r) is not None and r["entered_at"] > stood(r)]


def _acts(sql: str, *params) -> list[dict]:
    """The register of typed purchases read with each one's source — or, from a warehouse not yet rebuilt with sources, without."""
    try:
        return q(sql.format(src="source_code,"), *params)
    except Exception:                      # noqa: BLE001 — no source column before the rebuild
        return [{**r, "source_code": ""} for r in q(sql.format(src=""), *params)]


def unpushed(version: str) -> dict[str, list[dict]]:
    """What an IBP plan holds of the purchases, the bills in use and the allocation at a fact and plant no push stands at: what it
    arrived holding (ambiguity #453 (a), #471) — the season as its owners had settled it. Read from the run, as the run reads it;
    a push of the fact at the plant stands in its place."""
    at = {(x["fact"], x["place"] or "") for x in (standing(version) or {}).get("pieces") or []}

    def free(fact: str, plant: str) -> bool:
        return not {(fact, plant), (fact, "")} & at
    reg = register_sources()
    acts = _acts("select input_code, plant_code, {src} period, quantity, price, reason from plan.purchase_act where version_id = ? and act_id not like 'STD-%' order by 1, 2, 3", version)
    return {"receipts": [{**r, "reason": r.get("reason") or ""} for r in acts if free(_receipt_fact(r, reg), r["plant_code"])],
            "bills": [b for b in q("select material_code, plant_code, from_period, to_period, bill_code, reason, entered_by, entered_at from plan.bill_in_use_act "
                                   "where version_id = ? order by 2, 1, 3", version) if free("bills_in_use", b["plant_code"])],
            "allocations": [a for a in q("select input_code, plant_code, period, use_kind, \"use\", quantity, cases, entered_by, entered_at from plan.allocation_act "
                                         "where version_id = ? order by 2, 1, 3, 4, 5", version) if free("supply_allocation", a["plant_code"])]}


def stands(version: str) -> list[dict]:
    """Purchasing's receipts as they stand in an IBP plan: the copy standing there with what was typed there since over
    it, and at a fact and plant with none, what is typed on it."""
    s = standing(version)
    if s:
        cells = {_cell(r): r for r in unpushed(version)["receipts"]} if s.get("pieces") else {}
        cells.update({_cell(r): r for r in s.get("receipts", [])})
        cells.update({_cell(r): r for r in typed_since(version)})
        return [cells[k] for k in sorted(cells)]
    return [{**r, "reason": r.get("reason") or ""} for r in
            _acts("select input_code, plant_code, {src} period, quantity, price, reason from plan.purchase_act where version_id = ? order by 1, 2, 3", version)]


def plan_versions(versions: list[dict]) -> dict[str, dict]:
    """An IBP plan and a version are two keys (DEC-20261123-01 points 1–4), read here from the one code the build keeps for
    their intersection: the code without a what-if's letter is the plan; no letter is version 0, called Plan — the plan's
    number — and a letter is version 1, 2, … in order, labelled with what was said when it was made."""
    why = {r["version_id"]: r["reason"] for r in q("select version_id, reason from plan.version_act where act = 'name'")}
    out = {}
    for v in versions:
        m = re.fullmatch(r"(.+)-([A-Z])", v["version_id"])
        out[v["version_id"]] = {"plan": m.group(1) if m else v["version_id"], "n": ord(m.group(2)) - 64 if m else 0,
                                "label": (why.get(v["version_id"]) or "a copy") if m else "Plan"}
    return out


def make(who: str, name: str, source: str, plants: list[str], start_from: str | None, role: str | None = None) -> dict:
    """A new plan (`_make`), naming its role as it is made (#445 (c)); its rows as made are where its History begins, not a step
    (#430 (c))."""
    with quiet():
        return _make(who, name, source, plants, start_from, role)


def _make(who: str, name: str, source: str, plants: list[str], start_from: str | None, role: str | None = None) -> dict:
    """A new plan: its close and last period are the IBP plan its consumption is first taken from; a copy of that
    consumption for each plant and a copy of the structures are taken now; from another plan, its typed receipts and
    nothing else are copied; seeded (`SEED`), its typed receipts are purchasing's receipts standing in that IBP plan,
    whoever sent or typed them (DEC-20261121-03 point 4) — a copy, like every other."""
    from . import reads
    v = reads.version(source)
    if not v or v.get("version_kind") == "actual" or not v.get("from_period"):
        raise ValueError(f"no IBP plan {source} to take consumption from")
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    p = {"id": f"{stamp}-{re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')[:32] or 'plan'}", "name": name, "owner": who, "made_at": _now(),
         "made_from": None, "actuals_to": v["from_period"], "through": v["plan_through"], "plants": plants, "reads": {"consumption": {}, "structures": None}}
    if role:
        p["role"] = role
    _save_plan(p)
    if start_from == SEED:
        held = unpushed(source)
        p["made_from"] = f"what stands in {reads.plan_codes().get(source, (source, source))[1]}"
        _save_receipts(p["id"], [{**r, "reason": r.get("reason") or "", "entered_by": who, "entered_at": _now()}
                                 for r in stands(source) if r["plant_code"] in plants and p["actuals_to"] < r["period"] <= p["through"]])
        _save_transfers(p["id"], [{**t, "entered_by": who, "entered_at": _now()} for t in (standing(source) or {}).get("transfers", [])
                                  if t["from_plant"] in plants and t["to_plant"] in plants and p["actuals_to"] < t["period"] <= p["through"]])
        _save_bills(p["id"], [{**b, "entered_by": who, "entered_at": _now()} for b in (standing(source) or {}).get("bills", [])
                              + held["bills"] if b["plant_code"] in plants and b["to_period"] > p["actuals_to"] and b["from_period"] <= p["through"]])
        al = [{**a, "entered_by": who, "entered_at": _now()} for a in (standing(source) or {}).get("allocations", []) + held["allocations"]
              if a["plant_code"] in plants and p["actuals_to"] < a["period"] <= p["through"]]
        if al:                                          # the allocation standing there, as the plan's own (#302 (e))
            (_plans_dir() / p["id"]).mkdir(parents=True, exist_ok=True)
            _write_csv(_plans_dir() / p["id"] / "allocation.csv", al, ALLOCATION_COLUMNS)
    elif start_from:
        src = plan(start_from)
        if src and may_open(who, src):
            p["made_from"] = src["name"]
            rows = [r for r in typed(src["id"]) if r["plant_code"] in plants and p["actuals_to"] < r["period"] <= p["through"]]
            _save_receipts(p["id"], rows)
            _save_transfers(p["id"], [t for t in transfers(src["id"]) if t["from_plant"] in plants and t["to_plant"] in plants
                                      and p["actuals_to"] < t["period"] <= p["through"]])
            _save_bills(p["id"], [b for b in bills(src["id"]) if b["plant_code"] in plants and b["to_period"] > p["actuals_to"] and b["from_period"] <= p["through"]])
    take_structures(p, who)
    for pl in plants:
        take_consumption(p, pl, source, who)
    _save_plan(p)
    fill(p)                                             # the initial calculation fills the planned requirement (#387 (d))
    _begin_graph(p)                                     # where it stands from now: the main plan as it stands at this act (#466 (b))
    return p


def _new_copy(p: dict, what: str, who: str, **meta) -> tuple[dict, pathlib.Path]:
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    c = {"copy": f"{stamp}-{what}", "input": what, "taken_at": _now(), "taken_by": who, **meta}
    d = _plans_dir() / p["id"] / "copies" / c["copy"]
    d.mkdir(parents=True, exist_ok=True)
    return c, d


# the tables of the structures copy that hold the two read from actuals at the close; the rest of it is master data
AT_CLOSE = {"opening": ("dims.ref_stock_layer",), "contracted": ("dims.ref_open_order",)}
PARTS = {"structures": "materials, plants and calendar", "opening": "opening stock", "contracted": "contracted receipts"}


def _part_of(table: str) -> str:
    return next((k for k, ts in AT_CLOSE.items() if table in ts), "structures")


def take_structures(p: dict, who: str, part: str | None = None) -> dict:
    """A new copy of the structures. `part` — "structures" (the master data), "opening" or "contracted" — takes that part's
    tables again and carries the rest as the plan held them (ambiguity #311 (b)); the copy says when each part was taken."""
    held = copy_meta(p, p["reads"]["structures"]) if part else None
    was = _plans_dir() / p["id"] / "copies" / held["copy"] if held else None
    c, d = _new_copy(p, "structures", who, how="master data")
    parts = dict((held or {}).get("parts") or {k: (held or {}).get("taken_at") for k in PARTS})
    for t, sql in STRUCTURES.items():
        if was is not None and _part_of(t) != part:
            if (was / f"{t}.csv").exists():
                shutil.copyfile(was / f"{t}.csv", d / f"{t}.csv")
            continue
        if t in NEEDS and not _holds(NEEDS[t]):
            continue
        _write_csv(d / f"{t}.csv", q(sql))
    c["parts"] = {k: (c["taken_at"] if was is None or k == part else parts.get(k)) for k in PARTS}
    (d / "copy.json").write_text(json.dumps(c, indent=1))
    p["reads"]["structures"] = c["copy"]
    return c


def take_consumption(p: dict, plant: str, source: str, who: str) -> dict:
    """A copy of one plant's consumption from an IBP plan — refused at another actuals close (a later close is a new plan)."""
    from . import reads
    v = reads.version(source)
    if not v or v.get("version_kind") == "actual":
        raise ValueError(f"no IBP plan {source}")
    if v.get("from_period") != p["actuals_to"]:
        raise ValueError(f"{reads.plan_codes().get(source, (source, source))[1]} has actuals to {v.get('from_period')}; this plan has actuals to {p['actuals_to']} — a plan at another close is a new plan")
    if plant not in p["plants"]:
        raise ValueError(f"this plan does not buy for {plant}")
    c, d = _new_copy(p, "consumption", who, plant=plant, source=source, how="endorsed")
    for t, (sql, by_plant) in CONSUMPTION.items():
        if t in NEEDS and not _holds(NEEDS[t]):
            if t == "plan.assumption_in_force":            # the contracts not yet in the warehouse: the indices alone, as before
                sql = ("select version_id, assumption_code, period, value from plan.assumption_in_force where version_id = ? and assumption_code in "
                       "(select contract_index from dims.ref_key_material where contract_index is not null) order by assumption_code, period")
            else:
                continue
        _write_csv(d / f"{t}.csv", q(sql, source, plant) if by_plant else q(sql, source), COLUMNS[t])
    (d / "copy.json").write_text(json.dumps(c, indent=1))
    p["reads"]["consumption"][plant] = c["copy"]
    return c


def copy_meta(p: dict, cid: str | None) -> dict | None:
    f = _plans_dir() / p["id"] / "copies" / (cid or "-") / "copy.json"
    return json.loads(f.read_text()) if cid and f.exists() else None


def reads_of(p: dict) -> dict:
    """What the plan reads now: each plant's consumption copy (None: not received) and the structures copy."""
    return {"consumption": {pl: copy_meta(p, p["reads"]["consumption"].get(pl)) for pl in p["plants"]},
            "structures": copy_meta(p, p["reads"]["structures"])}


def change(pid: str, plant: str, source: str, who: str) -> dict:
    p = plan(pid)
    if not may_open(who, p):                       # its keeper, and on a role's My plan every holder (#445 (e))
        raise ValueError("not a plan of yours")
    _one_close(p)
    c = take_consumption(p, plant, source, who)
    _save_plan(p)
    _begin_graph(p)                                 # an IBP plan it did not read before
    return c


def refresh(pid: str, who: str) -> list[dict]:
    """A new copy from each IBP plan the plan reads, and of the structures. Nothing is previewed."""
    p = plan(pid)
    if not may_open(who, p):                       # its keeper, and on a role's My plan every holder (#445 (e))
        raise ValueError("not a plan of yours")
    _one_close(p)
    out = [take_structures(p, who)]
    for pl, c in reads_of(p)["consumption"].items():
        if c and c.get("source") and c.get("how") != "by request":     # a copy shared on request changes only by asking again
            out.append(take_consumption(p, pl, c["source"], who))
    _save_plan(p)
    return out


def pushed_said(took: list[dict]) -> str:
    """What a pull of other roles' pushed figures took, in a clause; empty where it took none."""
    return "; ".join(t["says"] for t in took)


def refresh_one(pid: str, what: str, who: str, plant: str | None = None) -> str:
    """One dependency taken again (ambiguity #311): a plant's consumption from the IBP plan it came from, or one part of
    the structures copy. A copy shared by request is changed only by asking again. Says what was taken."""
    p = plan(pid)
    if not may_open(who, p):                       # its keeper, and on a role's My plan every holder (#445 (e))
        raise ValueError("not a plan of yours")
    _one_close(p)
    if what == "consumption":
        c = reads_of(p)["consumption"].get(plant or "")
        if not c or not c.get("source"):
            raise ValueError("no copy of that consumption to take again — choose where it comes from")
        if c.get("how") == "by request":
            raise ValueError("a copy shared by request is changed only by asking again")
        take_consumption(p, plant, c["source"], who)
        said = "consumption"
    elif what in PARTS:
        if not p["reads"]["structures"]:
            raise ValueError("the plan holds no copy of the structures yet")
        if what == "contracted" and not any(keeps_orders(p, pl) for pl in p["plants"]):
            raise ValueError("the orders are pulled only by whoever plans with them at the plant; this plan takes them from the main plan, with its consumption")
        take_structures(p, who, part=what)
        said = PARTS[what]
    else:
        raise ValueError("not a dependency of the plan")
    _save_plan(p)
    return said


# ── another role's pushed figure, taken into a plan of one's own (ambiguity #450 (f), (g)) ─────────────────────────────

PULLED_FACTS = ("purchases_under_contract", "purchases_open_market", "material_transfers", "bills_in_use", "supply_allocation")
_PIECE_FILE = {"receipts": "receipts.csv", "transfers": "transfers.csv", "bills": "bills.csv", "allocations": "allocation.csv"}
_NOT_COMPARED = ("entered_by", "entered_at", "source_file", "file_row_number", "act_id", "version_id", "freight")


def _plan_rows(p: dict) -> dict:
    return {"receipts": typed(p["id"]), "transfers": transfers(p["id"]), "bills": bills(p["id"]), "allocations": allocation(p["id"])}


def _within(p: dict, what: str, r: dict) -> bool:
    """A row the plan can hold: at its plants, in its periods."""
    a, t, pls = p["actuals_to"], p["through"], set(p["plants"])
    if what == "transfers":
        return r.get("from_plant") in pls and r.get("to_plant") in pls and a < str(r.get("period") or "") <= t
    if what == "bills":
        return r.get("plant_code") in pls and str(r.get("to_period") or "") > a and str(r.get("from_period") or "") <= t
    return r.get("plant_code") in pls and a < str(r.get("period") or "") <= t


def _norm(r: dict) -> tuple:
    def one(v):
        if v in (None, ""):
            return ""
        try:
            return repr(float(v))
        except (TypeError, ValueError):
            return str(v)
    return tuple(sorted((k, one(v)) for k, v in r.items() if k not in _NOT_COMPARED))


def _rows_differing(p: dict, fact: str, place: str, x: dict, cut: dict | None = None) -> tuple[int, dict]:
    """How many of the plan's rows of a fact at a place differ from what stands pushed there — absent from it or other in a
    figure — and the plan's rows of it, by list. `cut` — the plan's rows split already."""
    held = (split(_plan_rows(p)) if cut is None else cut).get((fact, place)) or {}
    n = 0
    for what, fname in _PIECE_FILE.items():
        come = {tuple(_key(fname, r)): _norm(r) for r in x.get(what) or [] if _within(p, what, r)}
        n += sum(1 for r in held.get(what) or [] if come.get(tuple(_key(fname, r))) != _norm(r))
    return n, held


def _consumption_from(p: dict) -> dict[str, str]:
    """Each plant's IBP plan the plan takes its consumption from."""
    return {pl: c["source"] for pl, c in reads_of(p)["consumption"].items() if c and c.get("source")}


def others_pushed(p: dict | None) -> list[dict]:
    """Each fact at a place the plan covers that is another role's (the plan's push does not send it) and stands pushed in the
    IBP plan the plan takes its consumption from (#450 (f)): its fact and place, whose it is, who pushed it and when, when the
    plan last took it, whether it has changed since — its owner has pushed it since the plan last took it, or since the plan
    was made where it never has — and how many of the plan's rows of it differ from what would come (#450 (g)). Where the owner
    has pushed nothing of the fact there, there is no row. A branch has none: it is never pulled into."""
    if not p or p.get("branch_of"):
        return []
    from . import plan_acts
    mine, taken = sends(p), (p.get("reads") or {}).get("pieces") or {}
    by_version: dict[str, list[str]] = {}
    for pl, v in _consumption_from(p).items():
        by_version.setdefault(v, []).append(pl)
    out, seen, cut = [], set(), None
    for version, pls in sorted(by_version.items()):
        for x in pieces(version):
            fact, place = x.get("fact"), x.get("place") or ""
            if fact not in PULLED_FACTS or (place and place not in pls) or (fact, place) in seen or _sent_by(mine, fact, place):
                continue
            seen.add((fact, place))
            t = taken.get(f"{fact}|{place}") or {}
            since = t.get("pushed_at") if t.get("version") == version else None
            cut = split(_plan_rows(p)) if cut is None else cut
            n, _ = _rows_differing(p, fact, place, x, cut)
            w = plan_acts.whose(p, fact, place or None)
            out.append({"fact": fact, "place": place, "said": PIECE_SAID.get(fact, fact), "version": version, "whose": w["said"],
                        "by": x.get("by") or "", "at": x.get("at") or "", "taken_at": t.get("taken_at"), "taken_by": t.get("taken_by"),
                        "changed": (x.get("at") or "") > (since or ("" if t else p.get("made_at") or "")), "differs": n})
    return sorted(out, key=lambda r: (PIECE_FACTS.index(r["fact"]), r["place"]))


def take_pushed(p: dict, fact: str, place: str, who: str) -> dict:
    """Another role's pushed figure taken into a plan of one's own (#450 (f)): the plan's rows of that fact at that place
    replaced whole with what stands pushed in the IBP plan it takes its consumption from, the grain a push replaces at
    (#377 (c)) — one step of the plan's History, saying what it replaced, so it can be undone (#444). Returns the row taken."""
    if not may_open(who, p) or p.get("branch_of"):
        raise ValueError("not a plan of yours")
    row = next((r for r in others_pushed(p) if r["fact"] == fact and r["place"] == (place or "")), None)
    if not row:
        raise ValueError("nothing of another role's stands pushed for that fact there")
    x = next((y for y in pieces(row["version"]) if y.get("fact") == fact and (y.get("place") or "") == (place or "")), None) or {}
    n, held = _rows_differing(p, fact, place or "", x)
    now = _now()
    where = f" at {place}" if place else ""
    says = (f"took {row['said']}{where} as {row['by']} pushed it {reads.shown(row['at'])}: "
            + (f"{n} row{'s' if n != 1 else ''} of this plan replaced" if n else "no row of this plan differed"))
    rows = _plan_rows(p)
    with step(p["id"], who, "take_pushed", says, {"fact": fact, "place": place or "", "version": row["version"], "pushed_at": row["at"]}):
        for what, fname in _PIECE_FILE.items():
            gone = {tuple(_key(fname, r)) for r in held.get(what) or []}
            come = [{**r, "entered_by": who, "entered_at": now} for r in x.get(what) or [] if _within(p, what, r)]
            if not gone and not come:
                continue
            kept = [r for r in rows[what] if tuple(_key(fname, r)) not in gone]
            if what == "receipts":
                _save_receipts(p["id"], kept + come)
            elif what == "transfers":
                _save_transfers(p["id"], kept + come)
            elif what == "bills":
                _save_bills(p["id"], kept + come)
            else:
                _write_csv(_plans_dir() / p["id"] / "allocation.csv", kept + come, ALLOCATION_COLUMNS)
        p = plan(p["id"])
        p.setdefault("reads", {}).setdefault("pieces", {})[f"{fact}|{place or ''}"] = {
            "version": row["version"], "pushed_at": row["at"], "by": row["by"], "taken_at": now, "taken_by": who}
        _save_plan(p)
    return {**row, "replaced": n, "says": says}


def take_pushed_changed(p: dict, who: str) -> list[dict]:
    """Every other role's pushed figure that reads changed, taken; one unchanged is left, and the entry with it (#450 (f))."""
    return [take_pushed(plan(p["id"]), r["fact"], r["place"], who) for r in others_pushed(p) if r["changed"]]


# ── across a roll: the plan moved whole onto the plan the main side is on (ambiguity #473) ─────────────────────────────────

NOW_RECORD, PAST_END = "now the record", "past where that plan runs"


def stands_on(p: dict) -> str | None:
    """The IBP plan a plan stands on (#473 (b)): the one its consumption was taken from when it was made or at its last pull
    across a roll."""
    from . import levers
    return levers.source(p)


def plan_name(code: str | None) -> str:
    from . import reads
    return reads.plan_codes().get(code, (code, code))[1] if code else "no plan"


def rolled_to(p: dict | None) -> dict | None:
    """The IBP plan the main side is on, where it has rolled past the one this plan stands on (#473 (b)): the plan everyone works
    in, of the same kind, its actuals later than the plan's. None where the plan is level with it, and for a branch, never pulled."""
    if not p or p.get("branch_of"):
        return None
    from . import reads
    v = reads.version(reads.default_version() or "") or {}
    on = reads.version(stands_on(p) or "") or {}
    if not v.get("from_period") or v["from_period"] <= p["actuals_to"] or (on and on.get("version_kind") != v.get("version_kind")):
        return None
    return v


def _one_close(p: dict | None) -> None:
    """A dependency is not taken alone while the main side has rolled past the plan (#473 (c)): a plan has one close."""
    v = rolled_to(p)
    if v:
        raise ValueError(f"the main plan has rolled to {plan_name(v['version_id'])}: pull it into the plan whole first — "
                         "one dependency from it beside another from the earlier plan would be two closes in one balance")


def left_behind(p: dict, v: dict) -> list[dict]:
    """What the holder entered that the pull across a roll leaves behind, a row an entry (#473 (d)): its fact, place and period,
    the material, the quantity, and why — *now the record*, or past where the later plan runs. A bill held over the close
    stays: it is in use in the periods still planned."""
    a, t = v["from_period"], v["plan_through"]
    why = lambda per: NOW_RECORD if str(per) <= a else PAST_END if str(per) > t else None
    reg, out = register_sources(), []
    def add(fact, place, per, material, quantity, w):
        out.append({"fact": PIECE_SAID.get(fact, fact), "place": place, "period": per, "material": material, "quantity": quantity, "why": w})
    for r in typed(p["id"]):
        if w := why(r["period"]):
            add(_receipt_fact(r, reg), r["plant_code"], r["period"], r["input_code"], r["quantity"], w)
    for r in transfers(p["id"]):
        if w := why(r["period"]):
            add("material_transfers", f"{r['from_plant']} to {r['to_plant']}", r["period"], r["input_code"], _num(r.get("quantity")), w)
    for r in bills(p["id"]):
        w = NOW_RECORD if str(r["to_period"]) <= a else PAST_END if str(r["from_period"]) > t else None
        if w:
            add("bills_in_use", r["plant_code"], r["to_period"], r["material_code"], None, w)
    for r in allocation(p["id"]):
        if w := why(r["period"]):
            add("supply_allocation", r["plant_code"], r["period"], r["input_code"], _num(r.get("quantity")), w)
    for r in planned(p["id"]):
        if str(r.get("adjusted") or "").lower() == "true" and (w := why(r["period"])):
            add(REQ_FACT, r["plant_code"], r["period"], r["input_code"], _num(r.get("quantity")), w)
    return sorted(out, key=lambda r: (r["fact"], r["place"], r["period"], r["material"]))


def _horizon_at(p: dict, rd: dict | None) -> dict:
    """The close and last period of a state of the plan, by the structures copy it reads: each pull across a roll is kept on the
    plan with the copy it took, and a copy's name begins with its moment — so a step gone back to stands on the close it had."""
    rolls, s = p.get("rolls") or [], str((rd or {}).get("structures") or "")
    if not rolls:
        return {}
    h = rolls[0]["was"]
    for r in rolls:
        if s >= r["structures"]:
            h = r["now"]
    return {"actuals_to": h[0], "through": h[1]}


def pull_across(p: dict, who: str) -> dict:
    """The pull that crosses a roll (#473 (c), (d), (e)): the plan moved whole onto the plan the main side is on, however many
    rolls have passed — its close, its last period, each place's consumption, the structures with the actuals at the close, and
    what other roles have pushed there. The holder's entries in the periods still planned stay; those in a period that is now
    the record are left behind, on the step before; a period the later plan adds is filled by the initial calculation. One step
    of its History; where anything fails the plan is as it was."""
    if not may_open(who, p):
        raise ValueError("not a plan of yours")
    v = rolled_to(p)
    if not v:
        raise ValueError("the plan stands on the plan the main side is on")
    name = plan_name
    pid, was_on, left = p["id"], stands_on(p), left_behind(p, v)
    gone = {(r["fact"], r["place"], r["period"], r["material"]) for r in left}
    d = _plans_dir() / pid
    files = {f: (d / f).read_bytes() if (d / f).exists() else None for f in ("plan.json", *KEYS)}
    ensure(pid)
    fix_role(p)
    p = plan(pid)
    was = [p["actuals_to"], p["through"]]
    a, t = v["from_period"], v["plan_through"]
    inside = lambda per: a < str(per) <= t
    try:
        with step(pid, who, "pull_across", f"pulled {name(v['version_id'])}, from {name(was_on)}"
                  + (f": {len(left)} entr{'ies' if len(left) != 1 else 'y'} left behind" if left else ""), {"from": was_on, "version": v["version_id"]}):
            p.update(actuals_to=a, through=t)
            take_structures(p, who)
            for pl in p["plants"]:
                take_consumption(p, pl, v["version_id"], who)
            p["rolls"] = (p.get("rolls") or []) + [{"at": _now(), "by": who, "from": was_on, "to": v["version_id"], "was": was, "now": [a, t],
                                                    "structures": p["reads"]["structures"], "left_behind": left}]
            _save_plan(p)
            _save_receipts(pid, [r for r in typed(pid) if inside(r["period"])])
            _save_transfers(pid, [r for r in transfers(pid) if inside(r["period"])])
            _save_bills(pid, [r for r in bills(pid) if str(r["to_period"]) > a and str(r["from_period"]) <= t])
            if allocation(pid):
                _write_csv(d / "allocation.csv", [r for r in allocation(pid) if inside(r["period"])], ALLOCATION_COLUMNS)
            rows = [r for r in planned(pid) if inside(r["period"])]
            have = {(r["plant_code"], r["period"]) for r in rows}
            for pl in p["plants"]:
                if keeps_requirement(p, pl):
                    rows += [{"input_code": m, "plant_code": pl_, "period": per, "quantity": x, "calculated": x, "adjusted": "", "reason": "",
                              "entered_by": who, "entered_at": _now()} for (m, pl_, per), x in sorted(calculated(p, pl).items())
                             if inside(per) and (pl_, per) not in have]
            if rows or planned(pid):
                _save_planned(pid, rows)
            took = [take_pushed(plan(pid), r["fact"], r["place"], who) for r in others_pushed(plan(pid))]
            _begin_graph(plan(pid))
    except BaseException:
        for f, b in files.items():
            if b is None:
                (d / f).unlink(missing_ok=True)
            else:
                (d / f).write_bytes(b)
        raise
    return {"from": was_on, "from_name": name(was_on), "to": v["version_id"], "to_name": name(v["version_id"]), "left": left, "took": took,
            "was": was, "now": [a, t], "plan": plan(pid)}


# ── changed since: has a dependency's source moved on from the copy the plan holds (ambiguity #309) ─────────────────────

SAID = {"dims.ref_key_material": "the key materials", "dims.dim_input_material": "materials", "dims.dim_period": "the calendar",
        "dims.ref_bill": "bills", "dims.ref_bom": "bills", "dims.ref_route": "routes", "dims.ref_making_bill": "bills",
        "dims.supply_contract": "sources of supply", "dims.supply_contract_line": "sources of supply", "dims.provisional_succession": "sources of supply",
        "dims.contract_element": "fields", "dims.ref_variety": "varieties", "dims.ref_label": "names", "plan.supply_estimate": "expected supply",
        "dims.ref_open_order": "open orders", "dims.ref_stock_layer": "the age of stock on hand",
        "plan.input_price_in_force": "prices", "plan.assumption_in_force": "rates in force", "plan.plant_demand": "what the centres ask of the plant"}


def _as_written(rows: list[dict], cols: list[str] | None) -> set[tuple]:
    """Rows as a copy's file holds them — text, an empty for nothing — so a copy and the source now compare as equals."""
    cols = cols or (list(rows[0]) if rows else [])
    return {tuple("" if r.get(k) is None else str(r.get(k)) for k in cols) for r in rows}


def _differs(path: pathlib.Path, rows: list[dict], cols: list[str] | None) -> tuple[bool, set, set]:
    """Whether a copied table differs in content from the rows its source gives now; and the rows of each side alone."""
    with_file = path.exists()
    held = _read_csv(path) if with_file else []
    cols = cols or (list(held[0]) if held else (list(rows[0]) if rows else []))
    a, b = _as_written(held, cols), _as_written(rows, cols)
    return (not with_file and bool(rows)) or a != b, a - b, b - a


def changed_since(p: dict, memo: dict | None = None) -> dict:
    """The one test of whether a plan's dependencies have changed since it took its copies (ambiguity #309): what each
    source would give now, by the reading the copy was taken with, against the copy held — content, not time. Returns
    {"consumption": {plant: reason | None}, "structures": …, "opening": …, "contracted": …}: None where it is the latest (or
    nothing is held), else a one-line reason saying what changed. `memo` keeps the source's rows across plans in one page."""
    memo = {} if memo is None else memo
    base = _plans_dir() / p["id"] / "copies"

    def now(sql: str, *params) -> list[dict]:
        if (sql, params) not in memo:
            memo[(sql, params)] = q(sql, *params)
        return memo[(sql, params)]

    def holds(t: str) -> bool:
        if ("holds", t) not in memo:
            memo[("holds", t)] = not (t in NEEDS and not _holds(NEEDS[t]))
        return memo[("holds", t)]

    out: dict = {"consumption": {}, "structures": None, "opening": None, "contracted": None}
    for pl, c in reads_of(p)["consumption"].items():
        if not c or not c.get("source"):
            out["consumption"][pl] = None
            continue
        said = []
        for t, (sql, by_plant) in CONSUMPTION.items():
            if not holds(t):
                continue                                   # not taken, or (the rates) read as the indices alone: not compared
            if t == "plan.planned_requirement" and keeps_requirement(p, pl):
                continue                                   # kept in the plan itself at this plant, not read from the main plan (#387 (d))
            if t == "plan.scheduled_receipt" and keeps_orders(p, pl):
                continue                                   # pulled from the ERP at this plant by the plan's owner (#388 (f))
            diff, gone, new = _differs(base / c["copy"] / f"{t}.csv", now(sql, c["source"], pl) if by_plant else now(sql, c["source"]), COLUMNS[t])
            if not diff:
                continue
            if t == "plan.material_requirement":
                n = len({r[1] for r in gone | new})
                said.append(f"consumption of {n} material{'' if n == 1 else 's'}")
            elif t == "plan.production_requirement":
                n = len({r[1] for r in gone | new})
                said.append(f"production of {n} product{'' if n == 1 else 's'}")
            elif t == "plan.planned_requirement":
                said.append("the planned requirement")
            elif t == "plan.scheduled_receipt":
                said.append("the orders as pushed")
            else:
                said.append(SAID.get(t, "figures"))
        if said:
            tail = " — a later copy is asked for again" if c.get("how") == "by request" else ""
            out["consumption"][pl] = "changed: " + ", ".join(dict.fromkeys(said)) + tail
    st = reads_of(p)["structures"]
    if st:
        by_row: dict[str, list[str]] = {"structures": [], "opening": [], "contracted": []}
        kept = {pl for pl in p["plants"] if keeps_orders(p, pl)}
        for t, sql in STRUCTURES.items():
            if not holds(t):
                continue
            if t == "dims.ref_open_order":                 # the orders: at the plants the plan's owner pulls them at, and only there (#388 (f))
                held_o = [r for r in _read_csv(base / st["copy"] / f"{t}.csv") if r.get("plant_code") in kept]
                cols = list(held_o[0]) if held_o else None
                if kept and _as_written(held_o, cols or P.ORDER_COLUMNS) != _as_written([r for r in now(sql) if r.get("plant_code") in kept], cols or P.ORDER_COLUMNS):
                    by_row["contracted"].append(SAID[t])
                continue
            if _differs(base / st["copy"] / f"{t}.csv", now(sql), None)[0]:
                row = next((k for k, ts in AT_CLOSE.items() if t in ts), "structures")
                by_row[row].append(SAID.get(t, "master data"))
        rep = _replaced(p, base / st["copy"], now) if holds("dims.provisional_succession") else []
        if rep:
            by_row["structures"] = [x for x in by_row["structures"] if x != SAID["dims.supply_contract"]] + rep
        for row, said in by_row.items():
            out[row] = ("changed: " + ", ".join(dict.fromkeys(said))) if said else None
    return out


FIGURE_SAID = {"price": "price", "minimum_quantity": "at least", "maximum_quantity": "at most", "period_limit": "at most a period", "term_from": "from",
               "term_through": "through", "price_index": "index", "currency": "currency", "supplier": "supplier", "contract_name": "name"}


def _replaced(p: dict, copy: pathlib.Path, now) -> list[str]:
    """A figure the ERP replaced (ambiguity #329 (f), #334 (g)): each anticipated source the plan's purchases name, held in its
    copy, that the register now succeeds — its successor and each ERP figure that differs, from what to what."""
    from calc import provisional as PV
    held = _read_csv(copy / "dims.provisional_succession.csv")
    was = {(r["kind"], r["provisional_id"], r["successor_id"]) for r in held}
    table = PV.succession(lambda sql: now(sql))
    named = {r.get("source_code") for r in typed(p["id"]) if r.get("source_code")}
    old = {r["contract_code"]: r for r in _read_csv(copy / "dims.supply_contract.csv")}
    cur = {r["contract_code"]: r for r in now("select * from dims.supply_contract")}
    erp = [r["attribute"] for r in now("select attribute from dims.ref_attribute_holder where kind = 'source' and held_by = 'erp'") if r["attribute"] in FIGURE_SAID]

    def show(x) -> str:
        if x in (None, ""):
            return "none"
        try:
            return f"{float(x):,.2f}".rstrip("0").rstrip(".")
        except (TypeError, ValueError):
            return str(x)
    out = []
    for (kind, pid), succs in table.items():
        if kind != "source" or pid not in named or all(("source", pid, s_) in was for s_, _ in succs):
            continue
        a = old.get(pid, {})
        for s_, share in succs:
            b = cur.get(s_, {})
            diffs = [f"{FIGURE_SAID[k]} {show(a.get(k))} → {show(b.get(k))}" for k in erp if show(a.get(k)) != show(b.get(k)) and k not in ("contract_name", "supplier")]
            out.append(f"{a.get('contract_name') or pid} is now the ERP's {b.get('contract_name') or s_}" + (f" ({share:.0%})" if share < 0.9999 else "")
                       + (": " + ", ".join(diffs) if diffs else ""))
    return out


# ── receipts typed in a plan─────────────────────────────────────────────────────────────────────────────────────────────

def typed(pid: str) -> list[dict]:
    return [{**r, "quantity": _num(r["quantity"]), "price": _num(r["price"])} for r in _read_csv(_plans_dir() / pid / "receipts.csv")]


def _save_receipts(pid: str, rows: list[dict]) -> None:
    """Every save of a plan's rows passes here, and here a row on an agreed source is held to what the contract leaves
    open (ambiguity #310): a quantity, and no price — the price is the contract's. A row naming no source, or the open
    market, may be a price alone: a quote."""
    agreed = {c for c, r in register_sources().items() if r.get("state") == "agreed"}
    for r in rows:
        if (r.get("source_code") or "") in agreed:
            where = f"{r['input_code']} at {r['plant_code']} from {r['source_code']} in {r['period']}"
            if _num(r.get("quantity")) is None:
                raise ValueError(f"{where}: a purchase against an agreed contract is a quantity")
            if _num(r.get("price")) is not None:
                raise ValueError(f"{where}: the price is the contract's, not the plan's")
    (_plans_dir() / pid).mkdir(parents=True, exist_ok=True)
    _write_csv(_plans_dir() / pid / "receipts.csv", sorted(rows, key=lambda r: (r["input_code"], r["plant_code"], r.get("source_code") or "", r["period"])), RECEIPT_COLUMNS)


def set_purchases(pid: str, cells: dict, notes: dict, who: str) -> None:
    """Planned purchases typed in the plan (ambiguity #298 (b)): {(material, plant, source, period): quantity} — the quantity
    alone; its price is the source's. None takes the cell away, so a contract's call-off stands there again. `notes` —
    {cell: note}; a cell given none keeps its own."""
    rows = {_cell(r): r for r in typed(pid)}
    for (i, pl, src, per), x in cells.items():
        k = (i, pl, src, per)
        if x is None:
            rows.pop(k, None)
            continue
        rows[k] = {"input_code": i, "plant_code": pl, "source_code": src, "period": per, "quantity": x, "price": "",
                   "reason": notes.get(k, (rows.get(k) or {}).get("reason") or ""), "entered_by": who, "entered_at": _now()}
    for k, n in notes.items():
        if k in rows and k not in cells:
            rows[k] = {**rows[k], "reason": n}
    _save_receipts(pid, list(rows.values()))


# ── the allocation of supply, in the plan only (ambiguity #302, #307, #308) ─────────────────────────────────────────────

def allocation(pid: str) -> list[dict]:
    """The allocation held in the plan: what supply is made into, packed beyond demand, shared in a shortage or sold."""
    return [{**r, "quantity": _num(r["quantity"]), "cases": _num(r.get("cases"))} for r in _read_csv(_plans_dir() / pid / "allocation.csv")]


def set_allocation(pid: str, cells: dict, who: str) -> None:
    """{(material, plant, period, use_kind, use): (quantity, cases) or None}: each the whole figure for that use; None takes
    it away."""
    key = lambda r: (r["input_code"], r["plant_code"], r["period"], r["use_kind"], r["use"])
    rows = {key(r): r for r in allocation(pid)}
    for k, x in cells.items():
        rows.pop(k, None)
        if x is not None:
            rows[k] = {"input_code": k[0], "plant_code": k[1], "period": k[2], "use_kind": k[3], "use": k[4], "quantity": x[0], "cases": x[1],
                       "entered_by": who, "entered_at": _now()}
    (_plans_dir() / pid).mkdir(parents=True, exist_ok=True)
    _write_csv(_plans_dir() / pid / "allocation.csv", sorted(rows.values(), key=key), ALLOCATION_COLUMNS)


# ── the plan's own estimates of expected supply (ambiguity #299 (g), #304 (d), (g)) ──────────────────────────────────────

def own_estimates(pid: str) -> dict[str, dict]:
    """The estimates this plan holds of its own, by element — read over the standing ones in its balance; a snapshot carries
    them only where its sender prepares the fact."""
    return {r["element_code"]: {**r, "quantity": _num(r["quantity"]), "shift_periods": int(_num(r.get("shift_periods")) or 0)}
            for r in _read_csv(_plans_dir() / pid / "estimates.csv")}


def set_estimates(pid: str, cells: dict[str, dict | None], who: str) -> None:
    """Estimates typed in the plan: {element: {"quantity", "shift_periods"}}; None takes the plan's own away, so the standing
    estimate is read again."""
    rows = {k: v for k, v in own_estimates(pid).items()}
    for e, x in cells.items():
        if x is None:
            rows.pop(e, None)
        else:
            rows[e] = {"element_code": e, "quantity": x["quantity"], "shift_periods": x.get("shift_periods") or 0, "reason": x.get("reason") or "",
                       "entered_by": who, "entered_at": _now()}
    (_plans_dir() / pid).mkdir(parents=True, exist_ok=True)
    _write_csv(_plans_dir() / pid / "estimates.csv", sorted(rows.values(), key=lambda r: r["element_code"]), OWN_ESTIMATE_COLUMNS)


def standing_estimates(p: dict) -> dict[str, dict]:
    """The estimate standing on each element in the plan's copy."""
    return {r["element_code"]: r for r in structures(p, "plan.supply_estimate") if str(r.get("stands")).lower() in ("true", "1")}


def place_estimates(p: dict, who: str) -> tuple[list[str], list[str]]:
    """The plan's own estimates that differ from what stands, placed as new dated estimates — where `who` prepares the fact.
    Returns what was placed and what was left out, said."""
    from . import reads
    mine = own_estimates(p["id"])
    now = standing_estimates(p)
    diff = {e: x for e, x in mine.items() if not now.get(e) or abs((_num(now[e].get("quantity")) or 0.0) - (x["quantity"] or 0.0)) > 1e-6
            or int(_num(now[e].get("shift_periods")) or 0) != int(x["shift_periods"] or 0)}
    if not diff:
        return [], []
    if not reads.may_enter(who, ESTIMATE_FACT):
        o = reads.fact_preparer(ESTIMATE_FACT) or {}
        return [], [f"{len(diff)} estimate{'s' if len(diff) != 1 else ''} of expected supply — prepared by {o.get('type_name') or 'nobody yet'}"]
    at = dt.datetime.now()
    ESTIMATES.place([{"act_id": f"EST-{at.strftime('%Y%m%d-%H%M%S-%f')}-{i:03d}", "element_code": e, "recorded_on": reads.the_day().isoformat(), "quantity": x["quantity"],
                      "shift_periods": x["shift_periods"], "reason": x.get("reason") or f"sent from {p['name']}", "entered_by": who, "entered_at": at.isoformat(timespec="seconds")}
                     for i, (e, x) in enumerate(sorted(diff.items()), start=1)], who)
    return [f"{len(diff)} estimate{'s' if len(diff) != 1 else ''} of expected supply recorded"], []


# ── the plan's own sources (ambiguity #298 (e)) ─────────────────────────────────────────────────────────────────────────

def own_sources(pid: str) -> list[dict]:
    """The sources the plan holds of its own: one the planner added (a code no register source has), or a price changed on
    one of the register's (its code). The plan rests on them, and cannot be sent while it does."""
    return _read_csv(_plans_dir() / pid / "sources.csv")


def keep_source(pid: str, row: dict, who: str) -> None:
    rows = {r["contract_code"]: r for r in own_sources(pid)}
    rows[row["contract_code"]] = {**{c: row.get(c, "") for c in SOURCE_COLUMNS}, "entered_by": who, "entered_at": _now()}
    (_plans_dir() / pid).mkdir(parents=True, exist_ok=True)
    _write_csv(_plans_dir() / pid / "sources.csv", sorted(rows.values(), key=lambda r: r["contract_code"]), SOURCE_COLUMNS)


def drop_source(pid: str, code: str) -> None:
    rows = [r for r in own_sources(pid) if r["contract_code"] != code]
    _write_csv(_plans_dir() / pid / "sources.csv", rows, SOURCE_COLUMNS)


def register_sources() -> dict[str, dict]:
    """The register's live sources as they stand, by code — what a send is checked against."""
    for sql in ("select contract_code, input_code, price, state, plants, kind from dims.supply_contract",
                "select contract_code, input_code, price, state, plants from dims.supply_contract",
                "select contract_code, input_code, price, plants from dims.supply_contract"):
        try:
            return {r["contract_code"]: r for r in q(sql)}
        except Exception:                  # noqa: BLE001 — a warehouse not yet rebuilt with sources
            continue
    return {}


def resting(pid: str) -> list[str]:
    """What the plan rests on that the register does not hold (ambiguity #298 (e)): a source of its own, or a price it changed —
    each said; empty when every source it names is the register's at the register's price."""
    reg, out = register_sources(), []
    named = {r.get("source_code") for r in typed(pid) if r.get("source_code") and (r.get("quantity") or 0) > 0}
    for o in own_sources(pid):
        r = reg.get(o["contract_code"])
        if not r:
            if o["contract_code"] in named:
                out.append(f"{o.get('contract_name') or o['contract_code']} is a source of this plan only — procurement has not taken it on")
        elif o.get("price") not in (None, "") and (r.get("price") is None or abs(float(o["price"]) - float(r["price"])) > 1e-9):
            out.append(f"{o.get('contract_name') or o['contract_code']} at {float(o['price']):,.2f} here, {('%.2f' % float(r['price'])) if r.get('price') is not None else 'the price in force'} in the register")
    return out


def merged(pid: str, cells: dict) -> dict:
    """Cells as they would stand once typed: {(input, plant, period): {"quantity", "price"}} — what is typed over what the
    cell already held in the plan."""
    have = {(r["input_code"], r["plant_code"], r["period"]): r for r in typed(pid)}
    return {k: {"quantity": d.get("quantity") if d.get("quantity") is not None else (have.get(k) or {}).get("quantity"),
                "price": d.get("price") if d.get("price") is not None else (have.get(k) or {}).get("price")} for k, d in cells.items()}


def type_cells(pid: str, cells: dict, reason, who: str) -> None:
    """Cells typed in the plan; each must come out with a quantity and a price (`merged`) — the caller refuses otherwise.
    `reason` is the notes written in cells, {cell: note} (or one note for all of them); a cell given none keeps the one it has."""
    notes = reason if isinstance(reason, dict) else {k: reason for k in cells if reason}
    rows = {(r["input_code"], r["plant_code"], r["period"]): r for r in typed(pid)}
    for (i, pl, per), d in merged(pid, cells).items():
        if d["quantity"] is None or d["price"] is None:
            raise ValueError(f"{i} at {pl} in {per}: a receipt is a quantity and a price together")
        rows[(i, pl, per)] = {"input_code": i, "plant_code": pl, "period": per, "quantity": d["quantity"], "price": d["price"],
                              "reason": notes[(i, pl, per)] if (i, pl, per) in notes else (rows.get((i, pl, per)) or {}).get("reason") or "",
                              "entered_by": who, "entered_at": _now()}
    _save_receipts(pid, list(rows.values()))


def drop(pid: str, cell: tuple) -> None:
    """A typed cell taken away: (material, plant, period) for one from before sources, or (material, plant, source, period)."""
    _save_receipts(pid, [r for r in typed(pid) if (_cell(r) if len(cell) == 4 else (r["input_code"], r["plant_code"], r["period"])) != cell])


# ── transfers between plants typed in a plan (ambiguity #281) ────────────────────────────────────────────────────────────

def transfers(pid: str) -> list[dict]:
    return [{**r, "quantity": _num(r["quantity"])} for r in _read_csv(_plans_dir() / pid / "transfers.csv")]


def _save_transfers(pid: str, rows: list[dict]) -> None:
    (_plans_dir() / pid).mkdir(parents=True, exist_ok=True)
    _write_csv(_plans_dir() / pid / "transfers.csv", sorted(rows, key=lambda r: (r["input_code"], r["period"], r["from_plant"], r["to_plant"])), TRANSFER_COLUMNS)


def transfer_key(t: dict) -> tuple[str, str, str, str]:
    return (t["input_code"], t["from_plant"], t["to_plant"], t["period"])


def freight(pid: str) -> dict[tuple, dict]:
    """The freight logistics has kept on the plan's transfers: {transfer: its row} — a row whose transfer is gone is kept and
    read by nothing."""
    return {transfer_key(r): {**r, "amount": _num(r["amount"])} for r in _read_csv(_plans_dir() / pid / "freight.csv")}


FREIGHT_ACT_COLUMNS = ["act_id", "version_id", "input_code", "from_plant", "to_plant", "period", "amount", "entered_by", "entered_at"]
FREIGHT_ACTS = LogLanding("plan", "reg_transfer_freight", FREIGHT_ACT_COLUMNS)   # freight typed against the main plan's transfers (#377 (c))


def carry_freight(only: str | None = None) -> int:
    """Freight kept in a plan of one's own before freight left the planner's plan (#377 (c)): each amount carried onto every
    IBP plan's standing transfer it matches — material, from, to, period — as an act of the main plan's register, kept as
    from whoever typed it, when; each once, recorded beside the plan (freight_carried.json). Nothing is removed."""
    standing_on: dict[tuple, list[str]] = {}
    for version, s in standing_all().items():
        for t in s.get("transfers") or []:
            standing_on.setdefault(transfer_key(t), []).append(version)
    d = _plans_dir()
    rows, stamp = [], dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    for x in sorted(d.iterdir()) if d.is_dir() else []:
        if (only and x.name != only) or not (x / "freight.csv").exists():
            continue
        mark = x / "freight_carried.json"
        done = json.loads(mark.read_text()) if mark.exists() else {}
        for k, r in freight(x.name).items():
            for version in standing_on.get(k, []):
                tag = "|".join(k) + "@" + version
                if r.get("amount") is None or tag in done:
                    continue
                rows.append({"act_id": f"FRC-{stamp}-{len(rows):04d}", "version_id": version, "input_code": k[0], "from_plant": k[1], "to_plant": k[2],
                             "period": k[3], "amount": r["amount"], "entered_by": r.get("entered_by") or "", "entered_at": r.get("entered_at") or ""})
                done[tag] = _now()
        mark.write_text(json.dumps(done, indent=1))
    if rows:
        FREIGHT_ACTS.place(rows, "carried")
    return len(rows)


FREIGHT_RATES = LogLanding("plan", "reg_freight_rate", ["from_plant", "to_plant", "rate_from", "rate_per_pallet", "set_by", "set_on"])   # a lane's rate, dated (#375)


def freight_worked(pid: str) -> dict[tuple, dict]:
    """The freight on each of the plan's transfers (ambiguity #375): the pallets moved, the lane's rate in force and the worked
    amount (`calc.freight`). A plan of one's own keeps no freight (ambiguity #377 (c)): what logistics types stands over the
    worked amount against the transfers standing in the main plan, so here the worked amount is what stands. The rates and
    what a pallet holds are read from the warehouse as the last run left them."""
    from calc import freight as F
    try:
        rates = q("select from_plant, to_plant, rate_from, rate_per_pallet from dims.reg_freight_rate")
    except duckdb.Error:                              # the rates' register not yet built in this warehouse
        rates = []
    upp = {r["item_code"]: r["units_per_pallet"] for r in q("select item_code, units_per_pallet from dims.ref_storage_attribute where item_kind = 'input'")}
    out = {}
    for t in transfers(pid):
        k = transfer_key(t)
        rate = F.rate_in_force(rates, t["from_plant"], t["to_plant"], t["period"])
        w = F.worked(t["quantity"], upp.get(t["input_code"]), rate)
        amount, stands = F.standing(None, w)
        out[k] = {**t, "pallets": F.pallets(t["quantity"], upp.get(t["input_code"])), "rate": rate, "worked": w, "typed": None, "amount": amount, "stands": stands,
                  "entered_by": None}
    return out


def with_transfers() -> list[dict]:
    """Every purchasing plan that holds a transfer, whoever keeps it, the newest first — what logistics reads (#292)."""
    d = _plans_dir()
    out = [json.loads((x / "plan.json").read_text()) for x in d.iterdir() if (x / "plan.json").exists() and (x / "transfers.csv").exists()] if d.is_dir() else []
    return sorted([p for p in out if transfers(p["id"])], key=lambda p: p["made_at"], reverse=True)


def holds(p: dict) -> dict[str, list[str]]:
    """Each key material and the plants of this plan that hold it — a transfer runs between two of them."""
    out: dict[str, list[str]] = {}
    for k in structures(p, "dims.ref_key_material"):
        if k["plant_code"] in p["plants"]:
            out.setdefault(k["input_code"], []).append(k["plant_code"])
    return out


def applies(p: dict, t: dict) -> bool:
    """Whether a transfer is in the balance: both plants hold the material in this plan and both have their consumption
    received — a transfer is never shown on one side only."""
    got = {pl for pl, c in p["reads"]["consumption"].items() if copy_meta(p, c)}
    at = holds(p).get(t["input_code"], [])
    return t["from_plant"] != t["to_plant"] and all(x in at and x in got for x in (t["from_plant"], t["to_plant"]))


def set_net(pid: str, cells: dict, who: str) -> None:
    """Transfers typed as a plant's net in a period: {(material, plant, the other plant, period): net} — above zero comes in
    from the other plant, below zero goes out to it, zero is none. The pair's transfers in the period are replaced by the
    one that makes the net, so the other plant's row moves with it."""
    rows = transfers(pid)
    for (i, pl, other, per), net in cells.items():
        was = next((r for r in rows if r["input_code"] == i and r["period"] == per and {r["from_plant"], r["to_plant"]} == {pl, other}), {})
        rows = [r for r in rows if not (r["input_code"] == i and r["period"] == per and {r["from_plant"], r["to_plant"]} == {pl, other})]
        if abs(net) > 1e-9:
            rows.append({"input_code": i, "from_plant": other if net > 0 else pl, "to_plant": pl if net > 0 else other, "period": per,
                         "quantity": abs(net), "reason": was.get("reason") or "", "entered_by": who, "entered_at": _now()})
    _save_transfers(pid, rows)


def drop_transfer(pid: str, t: tuple[str, str, str, str]) -> None:
    _save_transfers(pid, [r for r in transfers(pid) if (r["input_code"], r["from_plant"], r["to_plant"], r["period"]) != t])


# ── bills in use held in a plan (ambiguity #289, #293) ──────────────────────────────────────────────────────────────────

def bills(pid: str) -> list[dict]:
    """The bills in use held in the plan, in order of entry."""
    return _read_csv(_plans_dir() / pid / "bills.csv")


def _save_bills(pid: str, rows: list[dict]) -> None:
    (_plans_dir() / pid).mkdir(parents=True, exist_ok=True)
    _write_csv(_plans_dir() / pid / "bills.csv", sorted(rows, key=lambda r: r["entered_at"]), BILL_COLUMNS)


def bill_key(b: dict) -> tuple[str, str, str, str]:
    return (b["material_code"], b["plant_code"], b["from_period"], b["to_period"])


def alternates(p: dict) -> list[dict]:
    """The other bills in the plan's copy of the bills, at the plants it buys for: a row a product, plant and bill — any bill
    but the product's primary, approved or not, in the ERP or not yet (ambiguity #390, #392 (h))."""
    return [b for b in structures(p, "dims.ref_bill") if b["plant_code"] in p["plants"] and str(_primary(b)).lower() not in ("true", "1", "y")]


def _primary(b: dict):
    """Whether a bill in a copy is the product's primary bill — a copy taken before the bills named it so says
    `is_standard` (ambiguity #367 (d)), and is read as it was taken."""
    return b["is_primary"] if "is_primary" in b else b.get("is_standard")


def hold_bill(pid: str, products: list[str], plant: str, start: str, end: str, bill: str, reason: str, who: str) -> None:
    """Another bill held in use for each product at the plant from one period to another; a bill held before for
    the same product, plant and periods is replaced."""
    rows = {bill_key(b): b for b in bills(pid)}
    for m in products:
        r = {"material_code": m, "plant_code": plant, "from_period": start, "to_period": end, "bill_code": bill, "reason": reason, "entered_by": who, "entered_at": _now()}
        rows.pop(bill_key(r), None)
        rows[bill_key(r)] = r
    _save_bills(pid, list(rows.values()))


def drop_bill(pid: str, key: tuple[str, str, str, str]) -> None:
    _save_bills(pid, [b for b in bills(pid) if bill_key(b) != key])


def _bills_table(rows: list[dict], version: str) -> str:
    """Bills in use as a table the calculation reads, each on the IBP plan the plant's consumption is copied from."""
    lit = lambda s: "'" + str(s).replace("'", "''") + "'"
    body = " union all ".join(f"select {lit(version)} version_id, {lit(b['material_code'])} material_code, {lit(b['plant_code'])} plant_code, "
                              f"{lit(b['from_period'])} from_period, {lit(b['to_period'])} to_period, {lit(b['bill_code'])} bill_code, {lit(b['entered_at'])} entered_at"
                              for b in rows)
    return f"({body})" if rows else ("(select null::text version_id, null::text material_code, null::text plant_code, null::text from_period, "
                                     "null::text to_period, null::text bill_code, null::text entered_at where false)")


def worked(p: dict, cd: pathlib.Path) -> bool:
    """Whether a plant's requirement is worked in the plan (`calc.bills` over production and the bills) — its consumption
    copy holds production and the structures copy the bills — or read as the IBP plan worked it (a copy older than both)."""
    st = _plans_dir() / p["id"] / "copies" / (p["reads"]["structures"] or "-")
    return (cd / "plan.production_requirement.csv").exists() and (st / "dims.ref_bill.csv").exists() and (st / "dims.ref_bom.csv").exists()


def effects(p: dict) -> list[dict]:
    """Each bill in use held in the plan, a row a period: its cases, line, the line's hours and the hours the bill adds —
    `calc.bills.effects_sql` over the plant's copies."""
    out: list[dict] = []
    held = bills(p["id"])
    con = duckdb.connect()
    try:
        for pl, cid in p["reads"]["consumption"].items():
            meta = copy_meta(p, cid)
            mine = [b for b in held if b["plant_code"] == pl]
            if not meta or not mine or not worked(p, _plans_dir() / p["id"] / "copies" / cid):
                continue
            T = _tables(p, pl, meta, con)
            cur = con.execute(B.effects_sql(T))
            cols = [c[0] for c in cur.description]
            out += [dict(zip(cols, r)) for r in cur.fetchall()]
    finally:
        con.close()
    return out


_PRODUCTION: dict = {}                              # what a plant's production was worked to, by its copy and the allocation it was worked with


def production(p: dict) -> dict[str, dict[tuple, dict]]:
    """The plan's production, plant by plant: {plant: {(material, period): {quantity, proposed, without_allocation, allocated,
    typed, finished_stock}}}. The plant's walk (`calc.inventory.plant`, the run's own) over its copy of what the centres ask of
    the plant, with this plan's own allocation in place of the main plan's (ambiguity #384 (b)) — a pack made in its period and
    carried as finished stock, so the weeks after propose less; a share in place of the proposal — and a figure the plant typed
    in the IBP plan standing over both. A copy taken before the plant's walk was copied has no `plan.plant_demand`: its
    production is read as copied, this plan's allocation laid over it as before — a later copy is asked for again."""
    out: dict[str, dict[tuple, dict]] = {}
    alloc = allocation(p["id"])
    for pl, cid in (p.get("reads") or {}).get("consumption", {}).items():
        if not cid:
            continue
        cd = _plans_dir() / p["id"] / "copies" / cid
        mine = tuple(sorted((a["use"], a["period"], a["use_kind"], float(a["cases"])) for a in alloc
                            if a["plant_code"] == pl and a["use_kind"] in ("pack", "share") and a.get("cases") is not None))
        f = cd / "plan.plant_demand.csv"
        key = (str(cd), f.stat().st_mtime if f.exists() else None, mine)
        if key in _PRODUCTION:
            out[pl] = _PRODUCTION[key]
            continue
        req = _read_csv(cd / "plan.production_requirement.csv")
        typed = {(r["material_code"], r["period"]): float(r["quantity"] or 0) for r in req
                 if r.get("plant_code") == pl and str(r.get("typed") or "").lower() == "true"}
        pack: dict = {}
        share: dict = {}
        for m, per, k, c in mine:
            d = pack if k == "pack" else share
            d.setdefault(m, {})[per] = d.get(m, {}).get(per, 0.0) + c
        rows: dict[tuple, dict] = {}
        dem = _read_csv(f)
        if dem:
            by_m: dict[str, list[dict]] = {}
            for r in dem:
                if r.get("plant_code") == pl:
                    by_m.setdefault(r["material_code"], []).append(r)
            for m, rs in by_m.items():
                rs.sort(key=lambda r: r["week_id"])
                weeks = [r["week_id"] for r in rs]
                period_of = {r["week_id"]: r["period"] for r in rs}
                walked = I.plant([float(r["demand"] or 0) for r in rs], float(rs[0]["safety_stock"] or 0), int(float(rs[0]["review_weeks"] or 1)), weeks, period_of,
                                 typed={per: x for (mm, per), x in typed.items() if mm == m}, pack=pack.get(m), share=share.get(m),
                                 opening=float(rs[0]["opening"] or 0))
                for r in I.by_period(walked, weeks, period_of):
                    rows[(m, r["period"])] = {"quantity": r["receipt"], "proposed": r["proposed"], "without_allocation": r["without_allocation"],
                                              "allocated": r["allocated"], "typed": r["typed"], "finished_stock": r["closing"]}
        else:
            for r in req:
                if r.get("plant_code") != pl:
                    continue
                k = (r["material_code"], r["period"])
                was = float(r["quantity"] or 0)
                x = was if k in typed else share.get(k[0], {}).get(k[1], was + pack.get(k[0], {}).get(k[1], 0.0))
                rows[k] = {"quantity": x, "proposed": x, "without_allocation": was, "allocated": None, "typed": k in typed, "finished_stock": None}
        if len(_PRODUCTION) > 64:
            _PRODUCTION.clear()
        _PRODUCTION[key] = out[pl] = rows
    return out


def _tables(p: dict, pl: str, meta: dict, con=None):
    """How a plant's calculation names its tables in the plan: the structures copy, the plant's consumption copy, the
    plan's own bills in use — and the requirement worked through them where the copies allow (`worked`)."""
    base = _plans_dir() / p["id"] / "copies"
    st, src, cd = base / (p["reads"]["structures"] or "-"), meta["source"], base / meta["copy"]

    def lit(s: str) -> str:
        return "'" + str(s).replace("'", "''") + "'"

    def csvf(d: pathlib.Path, t: str) -> str:
        return f"read_csv_auto({lit((d / (t + '.csv')).as_posix())}, header=true)"

    def T(t: str) -> str:
        if t == "dims.ctl_version":
            return f"(select {lit(src)} version_id, 'purchasing' version_kind, {lit(p['actuals_to'])} from_period, {lit(p['through'])} plan_through)"
        if t == "dims.ref_key_material":
            return f"(select * from {csvf(st, t)} where plant_code = {lit(pl)})"
        if t == "plan.bill_in_use_act":
            return _bills_table([b for b in bills(p["id"]) if b["plant_code"] == pl], src)
        if t == "plan.scheduled_receipt":                  # pulled here at a plant its owner keeps them at, else the main plan's copy (#388 (e))
            if not keeps_orders(p, pl) and (cd / f"{t}.csv").exists():
                return csvf(cd, t)
            return _orders_table(orders_held(p, pl), src)
        if t == "plan.planned_requirement":                # kept here at a plant its owner keeps it at, else the main plan's copy (#387)
            if keeps_requirement(p, pl):
                return _requirement_table([r for r in planned(p["id"]) if r["plant_code"] == pl], src)
            return csvf(cd, t) if (cd / f"{t}.csv").exists() else _requirement_table([], src)
        if t == "plan.material_requirement" and worked(p, cd):
            return f"({B.requirement_sql(T)})"
        if t == "plan.production_requirement":            # the plan's production, worked with its own allocation (#384 (b))
            rows = production(p).get(pl) or {}
            if not rows:
                return csvf(cd, t)
            vals = ", ".join(f"({lit(src)}, {lit(m)}, {lit(pl)}, {lit(per)}, {float(r['quantity'])})" for (m, per), r in sorted(rows.items()))
            return f"(select * from (values {vals}) as t (version_id, material_code, plant_code, period, quantity))"
        if t == "dims.provisional_succession" and "kind" not in _header(st / (t + ".csv")):   # a copy taken before the register, or of none: nothing succeeded
            return '(select null::text kind, null::text provisional_id, null::text successor_id, null::double "share" where false)'
        if t == "dims.ref_bill" and "is_standard" in _header(st / (t + ".csv")) and "is_primary" not in _header(st / (t + ".csv")):
            return f"(select *, is_standard as is_primary from {csvf(st, t)})"   # a copy taken before the bills named it (#367 (d))
        if t in STRUCTURES:
            return csvf(st, t)
        return csvf(cd, t)
    return T


def periods(p: dict) -> dict:
    """The plan's periods as a grid reads them (the shape of `reads.version_periods`): every one after its close, through
    its last, from its copy of the calendar."""
    st = p["reads"]["structures"]
    cal = _read_csv(_plans_dir() / p["id"] / "copies" / (st or "-") / "dims.dim_period.csv")
    ps = [{"period": r["period"], "fiscal_year": int(r["fiscal_year"]), "fiscal_period": int(r["fiscal_period"]), "actual": False}
          for r in cal if p["actuals_to"] < r["period"] <= p["through"]]
    return {"fy": ps[0]["fiscal_year"] if ps else None, "from": p["actuals_to"], "through": p["through"], "periods": ps, "actual": [],
            "plan": [x["period"] for x in ps], "horizon": len(ps), "quarters": 0, "quarter_cols": [], "quarter_of": {}}


def structures(p: dict, table: str) -> list[dict]:
    return _read_csv(_plans_dir() / p["id"] / "copies" / (p["reads"]["structures"] or "-") / f"{table}.csv")


def balance(p: dict, demand: float = 1.0) -> list[dict]:
    """The plan's material balance, plant by plant: `calc.purchases` over the plant's consumption copy, the structures copy
    and the plan's own receipts, with its transfers between plants valued across them (`calc.purchases.settle`). A plant
    with no consumption copy has no rows (not received). Each plant's requirement is worked through the plan's own bills in
    use where its copies allow (`_tables`). `demand`: the requirement read at that many times itself (ambiguity #438 (g))."""
    fill(p)                                             # the planned requirement, filled where the plan first works a plant (#387 (d))
    acts = typed(p["id"])
    moves = [t for t in transfers(p["id"]) if applies(p, t)]
    con = duckdb.connect()
    try:
        def fetch(sql: str) -> list[dict]:
            cur = con.execute(sql)
            cols = [c[0] for c in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]

        runs = []                                       # each plant's balance, its inputs read once
        for pl, cid in p["reads"]["consumption"].items():
            meta = copy_meta(p, cid)
            if not meta or pl not in p["plants"]:
                continue
            src = meta["source"]
            T = _tables(p, pl, meta)
            ty = [{**a, "version_id": src, "act_id": f"plan:{a['input_code']}:{a['plant_code']}:{a.get('source_code') or ''}:{a['period']}"} for a in acts if a["plant_code"] == pl]
            runs.append((pl, P.prepare(fetch, T, src, acts=ty, own=own_sources(p["id"]), own_estimates=own_estimates(p["id"]), allocations=allocation(p["id"]), demand=demand)))

        def run(moves: list[dict]) -> list[dict]:
            return [r for pl, one in runs for r in one(moves) if r["plant_code"] == pl]
        return P.settle(run, moves)
    finally:
        con.close()


# ── the planned requirement: the requirement as its owner holds it (ambiguity #387) ────────────────────────────────────────

def keeps_requirement(p: dict, plant: str) -> bool:
    """Whether the plan keeps the planned requirement at a plant itself: its owner prepares it there (#387 (d), (e))."""
    from . import reads
    try:
        return reads.may_enter(p["owner"], REQ_FACT, plant)
    except Exception:            # noqa: BLE001 — a warehouse before the fact was declared
        return False


def planned(pid: str) -> list[dict]:
    """The planned requirement kept in the plan, a row a material, plant and period."""
    return _read_csv(_plans_dir() / pid / "planned.csv")


def _save_planned(pid: str, rows: list[dict]) -> None:
    (_plans_dir() / pid).mkdir(parents=True, exist_ok=True)
    _write_csv(_plans_dir() / pid / "planned.csv", sorted(rows, key=lambda r: (r["plant_code"], r["input_code"], r["period"])), REQUIREMENT_COLUMNS)


def _requirement_table(rows: list[dict], version: str) -> str:
    """The planned requirement as a table the calculation reads, under the plan's version."""
    if not rows:
        return "(select null::varchar version_id, null::varchar input_code, null::varchar plant_code, null::varchar period, null::double quantity where false)"
    lit = lambda x: "'" + str(x).replace("'", "''") + "'"
    vals = ", ".join(f"({lit(version)}, {lit(r['input_code'])}, {lit(r['plant_code'])}, {lit(r['period'])}, {float(r['quantity'] or 0)!r})" for r in rows)
    return f"(select * from (values {vals}) as t (version_id, input_code, plant_code, period, quantity))"


def calculated(p: dict, plant: str) -> dict[tuple, float]:
    """The requirement at a plant as the plan calculates it now — its production through its bills in use, over its copies:
    {(material, plant, period): quantity}, the plan's periods only. What the planned requirement is filled from, and at policy."""
    meta = copy_meta(p, p["reads"]["consumption"].get(plant))
    if not meta:
        return {}
    con = duckdb.connect()
    try:
        T = _tables(p, plant, meta, con)
        got = con.execute(f"select input_code, period, sum(quantity) from {T('plan.material_requirement')} r where plant_code = ? group by 1, 2", [plant]).fetchall()
    finally:
        con.close()
    keys = {k["input_code"] for k in structures(p, "dims.ref_key_material") if k["plant_code"] == plant}
    return {(m, plant, per): float(x or 0.0) for m, per, x in got if m in keys and p["actuals_to"] < str(per) <= p["through"]}


def fill(p: dict) -> list[dict]:
    """The initial calculation (#387 (d)): at each plant the plan keeps the planned requirement at, has a consumption copy for and
    holds none yet, the planned amount is filled from the plan's own calculation. Nothing already held moves."""
    rows = planned(p["id"])
    if p.get("branch_of"):                             # a branch is forked whole: nothing is worked on it (#430 (a))
        return rows
    have = {r["plant_code"] for r in rows}
    new = []
    for pl in p["plants"]:
        if pl in have or not p["reads"]["consumption"].get(pl) or not keeps_requirement(p, pl):
            continue
        new += [{"input_code": m, "plant_code": pl_, "period": per, "quantity": x, "calculated": x, "adjusted": "", "reason": "",
                 "entered_by": p["owner"], "entered_at": _now()} for (m, pl_, per), x in sorted(calculated(p, pl).items())]
    if new:
        rows += new
        with quiet():                                  # the initial calculation is where the plant's rows begin, not a step (#430 (c))
            _save_planned(p["id"], rows)
    return rows


def adjusted(pid: str, plant: str | None = None) -> list[dict]:
    """The cells of the planned requirement its owner has adjusted, at a plant or every one."""
    return [r for r in planned(pid) if str(r.get("adjusted") or "").lower() == "true" and (plant is None or r["plant_code"] == plant)]


def adjust(pid: str, cells: dict[tuple, float | None], reason: str, who: str) -> None:
    """An adjustment (#387 (d)): the figure typed is the planned amount, kept as typed, with its reason; a cell emptied is the
    calculation again, the amount as last filled."""
    rows = planned(pid)
    by = {(r["input_code"], r["plant_code"], r["period"]): r for r in rows}
    for k, x in cells.items():
        r = by.get(k)
        if r is None:
            r = by[k] = {"input_code": k[0], "plant_code": k[1], "period": k[2], "quantity": 0.0, "calculated": 0.0}
        if x is None:
            r.update({"quantity": r.get("calculated") or 0.0, "adjusted": "", "reason": ""})
        else:
            r.update({"quantity": x, "adjusted": "true", "reason": reason})
        r.update({"entered_by": who, "entered_at": _now()})
    _save_planned(pid, list(by.values()))


def refresh_requirement(pid: str, plant: str, who: str, keep: bool) -> dict:
    """A refresh at a plant, the whole fact (#387 (d), the brief's default 5): the plant's copy of production taken again where
    it came from (a copy shared by request is changed only by asking again), and the planned amount set to the calculation as
    it then stands; what the owner adjusted is kept as typed (`keep`) or overwritten. Overwriting is the initial calculation
    again. Says how many cells moved and how many adjustments were kept or overwritten."""
    p = plan(pid)
    if not may_open(who, p):                       # its keeper, and on a role's My plan every holder (#445 (e))
        raise ValueError("not a plan of yours")
    if not keeps_requirement(p, plant):
        raise ValueError("the planned requirement at this plant is not yours: the plan reads the main plan's")
    c = reads_of(p)["consumption"].get(plant)
    if not c:
        raise ValueError("no consumption at this plant has been received")
    if c.get("source") and c.get("how") != "by request" and not rolled_to(p):     # past a roll it is worked over the copy held (#473 (c))
        take_consumption(p, plant, c["source"], who)
        _save_plan(p)
    now = calculated(p, plant)
    rows = planned(pid)
    old = {(r["input_code"], r["plant_code"], r["period"]): r for r in rows if r["plant_code"] == plant}
    out = [r for r in rows if r["plant_code"] != plant]
    moved = kept = over = 0
    for k in sorted(set(now) | {k for k, r in old.items() if str(r.get("adjusted") or "").lower() == "true"}):
        r = old.get(k) or {}
        x = now.get(k, 0.0)
        if str(r.get("adjusted") or "").lower() == "true":
            if keep:
                out.append({**r, "calculated": x}); kept += 1
                continue
            over += 1
        if not r or (_num(r.get("quantity")) or 0.0) != x:
            moved += 1
        out.append({"input_code": k[0], "plant_code": k[1], "period": k[2], "quantity": x, "calculated": x, "adjusted": "", "reason": "",
                    "entered_by": who, "entered_at": _now()})
    _save_planned(pid, out)
    return {"moved": moved, "kept": kept, "overwritten": over}


# ── the scheduled receipts: the ERP's orders, pulled by whoever plans with them (ambiguity #388) ──────────────────────────────

def keeps_orders(p: dict, plant: str) -> bool:
    """Whether the plan pulls the orders at a plant itself: its owner prepares the scheduled receipts there (#388 (e), (f))."""
    from . import reads
    try:
        return reads.may_enter(p["owner"], ORD_FACT, plant)
    except Exception:            # noqa: BLE001 — a warehouse before the fact was declared
        return False


def close_date(p: dict):
    """The day the plan's actuals close: the end of its last actual period, from its copy of the calendar — none where the copy
    was taken before the calendar carried its days, and the plan then holds no orders of its own until it is refreshed."""
    return next((r.get("period_end") for r in structures(p, "dims.dim_period") if r["period"] == p["actuals_to"]), None)


def orders_held(p: dict, plant: str) -> list[dict]:
    """The orders standing in the plan at a plant, from its own copy of the ERP's (`calc.purchases.standing_orders`, the one rule)."""
    close = close_date(p)
    if not close:
        return []
    rows = [r for r in structures(p, "dims.ref_open_order") if r.get("plant_code") == plant]
    return P.standing_orders(rows, close, P.period_finder(structures(p, "dims.dim_period")))


def _orders_table(rows: list[dict], version: str) -> str:
    """Orders standing as a table the calculation reads, under the plan's version."""
    cols = ["version_id", *P.ORDER_COLUMNS, "period", "delivered"]
    if not rows:
        return "(select " + ", ".join(f"null::{'double' if c == 'quantity' else 'varchar'} {c}" for c in cols) + " where false)"
    lit = lambda x: "null" if x in (None, "") else "'" + str(x).replace("'", "''") + "'"
    vals = ", ".join("(" + ", ".join([lit(version)] + [(repr(float(r[c])) if c == "quantity" else lit("true" if r.get(c) else "") if c == "delivered" else lit(r.get(c))) for c in cols[1:]]) + ")" for r in rows)
    return f"(select * from (values {vals}) as t ({', '.join(cols)}))"


def pulled_not_pushed(p: dict, version: str | None = None) -> list[dict]:
    """The list beside the pull (#388 (g), the brief's default 6): every order line standing in the plan, at a plant its owner pulls
    the orders at, that is new or different from what stands in the main plan there — each beside what the plan plans on the same
    source in the same period. Nothing is netted for the owner."""
    kept = [pl for pl in p["plants"] if keeps_orders(p, pl)]
    if not kept:
        return []
    src = {pl: (copy_meta(p, p["reads"]["consumption"].get(pl)) or {}).get("source") for pl in kept}
    out = []
    bal = None
    for pl in kept:
        v = version or src.get(pl)
        try:
            there = {(r["order_no"], r["line_no"]): r for r in q("select * from plan.scheduled_receipt where version_id = ? and plant_code = ?", v, pl)} if v else {}
        except Exception:        # noqa: BLE001 — a warehouse before the orders stood by plan
            there = {}
        for o in orders_held(p, pl):
            t = there.get((o["order_no"], o["line_no"]))
            if t and abs(float(t["quantity"] or 0) - float(o["quantity"])) < 1e-9 and t["period"] == o["period"]:
                continue
            if bal is None:
                bal = {(r["input_code"], r["plant_code"], r["period"]): r for r in balance(p)}
            r = bal.get((o["input_code"], pl, o["period"])) or {}
            line = next((x for x in r.get("sources") or [] if x["contract_code"] == o.get("source_code")), {})
            out.append({**o, "plant_code": pl, "was": t, "planned": line.get("quantity"), "typed": line.get("typed"), "default": line.get("default"),
                        "held_source": bool(line)})
    return out


# ── the link: what an order line answers, said by whoever keeps the scheduled receipts at its plant (ambiguity #391 (d)) ──
# Kept in the plan the owner pulls the orders into (links.csv, one row a line), pushed on the order line with the orders, and
# read from then on from every push of the orders, in any plan: so a refresh, which replaces the plan's copy of the orders,
# never replaces a link, and a link pushed holds in every plan after. Where nobody has said, the reference the order came
# with gives it.
LINK_FILE = ["order_no", "line_no", "link", "link_reason", "linked_by", "linked_at"]
NO_REQUEST = "none"


def own_links(pid: str) -> dict[tuple[str, str], dict]:
    return {(r["order_no"], r["line_no"]): r for r in _read_csv(_plans_dir() / pid / "links.csv")}


def set_link(p: dict, order: str, line: str, link: str, reason: str, who: str) -> None:
    """The owner says what an order line answers: a request's reference, or none and why it was bought."""
    rows = own_links(p["id"])
    rows[(order, line)] = {"order_no": order, "line_no": line, "link": link, "link_reason": reason, "linked_by": who, "linked_at": _now()}
    _write_csv(_plans_dir() / p["id"] / "links.csv", [rows[k] for k in sorted(rows)], LINK_FILE)


def pushed_links() -> dict[tuple[str, str], dict]:
    """The link last pushed on each order line, in any plan — held by no plan, so it stands in every plan after."""
    out: dict[tuple[str, str], dict] = {}
    for version in standing_all():
        for x in pieces(version):
            if x.get("fact") != ORD_FACT:
                continue
            for o in x.get("orders") or []:
                if o.get("link") in (None, ""):
                    continue
                k = (str(o.get("order_no")), str(o.get("line_no")))
                if k not in out or str(o.get("linked_at") or "") > str(out[k].get("linked_at") or ""):
                    out[k] = {c: o.get(c) for c in LINK_COLUMNS}
    return out


def links_said(p: dict | None, pushed: dict | None = None) -> dict[tuple[str, str], dict]:
    """What has been said of each order line: the plan's own, over the last pushed. A reference alone is not said."""
    out = dict(pushed_links() if pushed is None else pushed)
    if p:
        for k, r in own_links(p["id"]).items():
            out[k] = {c: r.get(c) for c in LINK_COLUMNS} | {"own": True}
    return out


# ── what stands in each IBP plan ─────────────────────────────────────────────────────────────────────────────────────────

# What stands for purchasing in an IBP plan is kept a piece a fact and place (ambiguity #377 (c)): a push replaces whole
# what stood for that fact at that place, and nothing else. A piece is shared/standing/purchasing/<IBP plan>/<fact>--<place>.json
# (place `all` for the whole), with its file of the register beside it. A copy of the older form — <IBP plan>.json, the
# whole of purchasing at once — is read as it stands, and cut into pieces the first time a push meets it (`_cut_old`).
PIECE_FACTS = (ORD_FACT, REQ_FACT, "purchases_under_contract", "purchases_open_market", "material_transfers", "bills_in_use", "supply_allocation")   # the planned requirement first: what is decided in light of it goes after it
PIECE_SAID = {"purchases_under_contract": "planned purchases under contract", "purchases_open_market": "planned purchases on the open market",
              "material_transfers": "transfers between plants", "bills_in_use": "bills in use", "supply_allocation": "the allocation of supply",
              REQ_FACT: "the planned requirement", ORD_FACT: "the scheduled receipts"}
PIECE_LISTS = ("receipts", "transfers", "bills", "allocations", "requirements", "orders")      # what a piece carries, one list a kind of row


def _pieces_dir(version: str) -> pathlib.Path:
    return _standing_dir() / version


def _piece_name(fact: str, place: str) -> str:
    return f"{fact}--{place or 'all'}"


def pieces(version: str) -> list[dict]:
    """The pieces standing in an IBP plan, each a fact at a place, as last pushed."""
    d = _pieces_dir(version)
    return [json.loads(f.read_text()) for f in sorted(d.glob("*.json"))] if d.is_dir() else []


def _whole(version: str, old: dict | None, ps: list[dict]) -> dict | None:
    """The pieces read as one copy — what a plan started from this one carries, and the pages read."""
    if not ps:
        return old
    last = max(ps, key=lambda x: x["at"])
    return {"version": version, "submitter": SUBMITTER, "plan": last.get("plan"), "source": last.get("source"), "note": last.get("note", ""),
            "owner": last.get("owner"), "by": last.get("by"), "at": last["at"], "dropped": [],
            "receipts": [r for x in ps for r in x.get("receipts", [])], "transfers": [t for x in ps for t in x.get("transfers", [])],
            "bills": [b for x in ps for b in x.get("bills", [])], "allocations": [a for x in ps for a in x.get("allocations", [])],
            "requirements": [r for x in ps for r in x.get("requirements", [])], "orders": [o for x in ps for o in x.get("orders", [])],
            "made_against": last.get("made_against"),
            "replaced": None, "carried": next((x["carried"] for x in ps if x.get("carried")), None),
            "pieces": [{k: x.get(k) for k in ("fact", "place", "source", "by", "at", "owner", "note")} for x in ps]}


def standing(version: str) -> dict | None:
    f = _standing_dir() / f"{version}.json"
    return _whole(version, json.loads(f.read_text()) if f.exists() else None, pieces(version))


def standing_all() -> dict[str, dict]:
    d = _standing_dir()
    if not d.is_dir():
        return {}
    keys = sorted({f.stem for f in d.glob("*.json")} | {x.name for x in d.iterdir() if x.is_dir()})
    return {k: x for k in keys if (x := standing(k))}


def _site_bound(fact: str) -> bool:
    """Whether a fact is held a plant at a time: the roles of the type that prepares it each name a site."""
    r = q("""select bool_or(r.site is not null) b from dims.planning_role r join dims.planning_entitlement e on e.type_code = r.type_code
             where e.fact = ? and e.level = 'prepare' and r.live""", fact)
    return bool(r and r[0]["b"])


def _receipt_fact(r: dict, reg: dict) -> str:
    """Which of the two purchase facts a receipt is of: the source says (ambiguity #372 (b)); none is the open market."""
    src = r.get("source_code") or ""
    return "purchases_open_market" if not src or (reg.get(src) or {}).get("kind") == "market" else "purchases_under_contract"


def split(copy: dict, reg: dict | None = None) -> dict[tuple[str, str], dict]:
    """A copy cut into pieces, a fact and place each — the place a plant where the fact is held a plant at a time, else the whole."""
    reg = register_sources() if reg is None else reg
    bound = {f: _site_bound(f) for f in PIECE_FACTS}
    out: dict[tuple[str, str], dict] = {}

    def put(fact: str, plant: str, what: str, row: dict) -> None:
        out.setdefault((fact, plant if bound[fact] else ""), {w: [] for w in PIECE_LISTS})[what].append(row)
    for r in copy.get("receipts") or []:
        put(_receipt_fact(r, reg), r["plant_code"], "receipts", r)
    for t in copy.get("transfers") or []:
        put("material_transfers", t["from_plant"], "transfers", t)
    for b in copy.get("bills") or []:
        put("bills_in_use", b["plant_code"], "bills", b)
    for a in copy.get("allocations") or []:
        put("supply_allocation", a["plant_code"], "allocations", a)
    for r in copy.get("requirements") or []:
        put(REQ_FACT, r["plant_code"], "requirements", r)
    for o in copy.get("orders") or []:
        put(ORD_FACT, o["plant_code"], "orders", o)
    return out


def _cut_old(version: str, who: str) -> None:
    """A copy of the older form standing in an IBP plan, cut once into pieces — each kept as from whoever pushed the whole —
    and the whole taken away. Nothing of it is lost: every row goes into the piece of its fact and place."""
    f = _standing_dir() / f"{version}.json"
    if not f.exists():
        return
    old = json.loads(f.read_text())
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    for (fact, place), rows in split(old).items():
        _place_piece(version, fact, place, {**{k: old.get(k) for k in ("plan", "source", "note", "owner", "by", "at", "made_against", "carried")}, **rows},
                     old.get("by") or who, stamp)
    for x in ACTS.folder.glob(f"standing-{SUBMITTER}-{version}-*.csv") if ACTS.folder.is_dir() else []:
        if re.fullmatch(rf"standing-{SUBMITTER}-{re.escape(version)}-\d{{8}}-.*\.csv", x.name):
            x.unlink()
    for x in BILLS.folder.glob(f"standing-{SUBMITTER}-{version}-*.csv") if BILLS.folder.is_dir() else []:
        if re.fullmatch(rf"standing-{SUBMITTER}-{re.escape(version)}-\d{{8}}-.*\.csv", x.name):
            x.unlink()
    f.unlink()


def _cut_whole(version: str, fact: str, who: str) -> None:
    """A piece standing for the whole of a fact that is now held a plant at a time — the open market, once procurement's — cut
    once into a piece a plant, each kept as from whoever pushed the whole, and the whole taken away. Nothing of it is lost."""
    whole = next((x for x in pieces(version) if x["fact"] == fact and not x.get("place")), None)
    if not whole:
        return
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    by_plant: dict[str, dict] = {}
    for what in PIECE_LISTS:
        for r in whole.get(what) or []:
            pl = r.get("plant_code") or r.get("from_plant") or ""
            by_plant.setdefault(pl, {w: [] for w in PIECE_LISTS})[what].append(r)
    for pl, rows in by_plant.items():
        if pl:
            _place_piece(version, fact, pl, {**{k: whole.get(k) for k in ("plan", "source", "note", "owner", "by", "at", "made_against", "carried")}, **rows},
                         whole.get("by") or who, stamp)
    tag = f"standing-{SUBMITTER}-{version}-{fact}-all-"
    for folder in (ACTS.folder, BILLS.folder, ALLOCATIONS.folder):
        for x in folder.glob(tag + "*.csv") if folder.is_dir() else []:
            x.unlink()
    (_pieces_dir(version) / f"{_piece_name(fact, '')}.json").unlink(missing_ok=True)


def held_by(who: str, version: str | None = None) -> list[tuple[str, str]]:
    """The pieces a person may push — each fact a purchasing plan carries, at each place they prepare it (#377 (c))."""
    from . import reads
    out = []
    for fact in PIECE_FACTS:
        sc = reads.prepares(who, fact)
        if not sc:
            continue
        if not _site_bound(fact):
            out.append((fact, ""))
        else:
            places = sorted(r["plant_code"] for r in q("select distinct plant_code from dims.ref_key_material")) if "ALL" in sc else sorted(sc)
            out += [(fact, pl) for pl in places]
    return out


def whose_piece(k: tuple[str, str], who: str | None) -> str:
    """Whose a fact at a place is to push, said from a plan of another role (#445 (b)): where it is the same person's under
    another role, that role and its My plan; else the role type that owns it."""
    from . import reads
    for r in mat_roles(who):
        if k in set(role_pieces(r["role"])):
            mp = plan(role_side(r["role"])["my_plan"])
            return f"yours as {r['name']}: pushed from that role's My plan, " + (mp["name"] if mp else "which has none yet — make one with New plan")
    return f"{reads.fact_preparer(k[0]).get('type_name') or 'nobody yet'}'s"


def _pushes_of(pid: str, who: str | None = None) -> tuple[list[dict], dict]:
    """Every push a plan carried, from its role's record (#445 (d)) and — pushes made before roles kept one — its keeper's,
    the first first; and the record whose last push is read."""
    p = plan(pid)
    owner = who or (p or {}).get("owner")
    d = role_side(role_of(p)[0]) if p else {"pushes": [], "last": None}
    seen, out = set(), []
    for x in (d.get("pushes") or []) + (side(owner).get("pushes") if owner else []):
        k = (x.get("plan"), x.get("at"), x.get("version"))
        if x.get("plan") == pid and k not in seen:
            seen.add(k)
            out.append(x)
    out.sort(key=lambda x: x.get("at") or "")
    last = d.get("last") if (d.get("last") or {}).get("plan") == pid else (side(owner).get("last") if owner else None)
    return out, last or {}


def sent(pid: str) -> dict | None:
    """The plan's last push (#431 (f), #445 (d)): into which IBP plan, when, by whom, its note, and — where it is the record's
    last push — what it carried; `pushes`, every push the plan carried. None where it carried none."""
    if not plan(pid):
        return None
    mine, last = _pushes_of(pid)
    if not mine:
        return None
    carried = {k: last.get(k) or [] for k in CARRIED} if last.get("plan") == pid and last.get("at") == mine[-1].get("at") else {k: [] for k in CARRIED}
    return {**carried, **mine[-1], "pushes": mine}


def pushes(pid: str, who: str | None = None) -> list[dict]:
    """Every push the plan carried, the first first (#428 (c)) — from its role's record, and its keeper's for pushes made
    before; given who kept it, a plan since removed is read too (#432 (c))."""
    return _pushes_of(pid, who)[0]


def against(pid: str) -> dict | None:
    """What *changed since pushed* is counted against: on a role's My plan, the role's last push (#445 (h)); on any other
    plan, its own last push."""
    p = plan(pid)
    if not p:
        return None
    if is_my_plan(p):
        d = role_side(role_of(p)[0])
        return d.get("last") or side(p["owner"]).get("last")
    return sent(pid)


def sends(p: dict | None) -> set[tuple[str, str]]:
    """The facts and places a push from the plan sends: its role's (#445 (b)); a plan of no role, its keeper's."""
    if not p:
        return set()
    role = role_of(p)[0]
    return set(role_pieces(role)) if role else set(held_by(p.get("owner") or ""))


def _sent_by(pieces: set[tuple[str, str]], fact: str, place: str) -> bool:
    return (fact, place or "") in pieces or (fact, "") in pieces


OTHERS_FILES = {"receipts.csv": "receipts", "transfers.csv": "transfers", "bills.csv": "bills", "allocation.csv": "allocations"}


def _others_rows(p: dict) -> dict[str, list[dict]]:
    """A plan's rows on facts at places its push does not send — another role's, entered in a plan of one's own (#450 (e)):
    {file: those rows}; empty where it holds none."""
    rows = {"receipts": typed(p["id"]), "transfers": transfers(p["id"]), "bills": bills(p["id"]), "allocations": allocation(p["id"])}
    if not any(rows.values()):
        return {}
    mine = sends(p)
    out: dict[str, list[dict]] = {}
    for k, piece in split(rows).items():
        if _sent_by(mine, *k):
            continue
        for fname, what in OTHERS_FILES.items():
            if piece.get(what):
                out.setdefault(fname, []).extend(piece[what])
    return out


def digest(pid: str) -> str:
    """The plan's own files as they stand, as one digest — what *unchanged since its last push* is read against at a cut
    (ambiguity #442 (e)) — leaving out the rows its push does not send (#450 (e)): an entry on another role's fact is never
    waiting to be pushed. A plan holding none reads as its files do."""
    import hashlib
    h = hashlib.sha256()
    root = _plans_dir() / pid
    p = plan(pid)
    others = _others_rows(p) if p else {}
    for f in sorted(x for x in root.rglob("*") if x.is_file() and x.relative_to(root).parts[0] != "at") if root.is_dir() else []:
        h.update(str(f.relative_to(root)).encode())
        name = str(f.relative_to(root))
        if name in others:
            drop = {tuple(_key(name, r)) for r in others[name]}
            h.update(json.dumps([r for r in _read_csv(f) if tuple(_key(name, r)) not in drop], sort_keys=True).encode())
        else:
            h.update(f.read_bytes())
    return h.hexdigest()


def record_push(p: dict, this: dict, carried: dict) -> None:
    """A push added to its keeper's record: into which IBP plan, when, its note, which plan was My plan, the plan's files as
    one digest — and what it carried, kept as the side's last."""
    fix_role(p)
    role = role_of(p)[0]
    d = role_side(role)
    entry = {**this, "plan": p["id"], "plan_name": p["name"], "digest": digest(p["id"]), "role": role}
    d["pushes"] = (d.get("pushes") or []) + [entry]
    d["last"] = {"plan": p["id"], "at": this["at"], "version": this["version"], "by": this.get("by"), **{k: carried.get(k) or [] for k in CARRIED}}
    if role:
        _write_role(d)                                 # the role's record (#445 (d)); a plan of no role keeps its keeper's
    else:
        s_ = side(p["owner"])
        s_["pushes"] = (s_.get("pushes") or []) + [entry]
        s_["last"] = d["last"]
        _write_side(s_)
    if not this.get("cut"):                            # the holder's own push closes History; a cut's taking marks nothing (#444 (f))
        close(p["id"], this.get("by") or p["owner"], this["version"], this["at"])


def _cell(r: dict) -> tuple:
    return (r["input_code"], r["plant_code"], r.get("source_code") or "", r["period"])


def changed(pid: str) -> list[dict]:
    """The plan's receipts new or different since the push they are counted against (`against`; every one, if none) — of the
    facts its push sends, at the places it sends them (#450 (e)): an entry on another role's fact is never counted."""
    last = {_cell(r): (r["quantity"], r["price"]) for r in (against(pid) or {}).get("receipts", [])}
    mine, reg = sends(plan(pid)), register_sources()
    return [r for r in typed(pid) if last.get(_cell(r)) != (r["quantity"], r["price"]) and _sent_by(mine, _receipt_fact(r, reg), r["plant_code"])]


def checked(p: dict | None, rows: list[dict], version: str, fill_: bool = False) -> dict:
    """The push's checks of what a plan holds, row by row, placing nothing (#447 (b)): what a push into `version` would carry of
    each fact, and what it would refuse or leave out, with why — for any plan, a branch among them. `fill_`: the planned
    requirement filled first, as a push does; a reading leaves it as it stands."""
    from . import reads
    v = reads.version(version) or {}
    plan_periods = set(reads.version_periods(version)["plan"]) if v else set()
    keys = {(k["input_code"], k["plant_code"]) for k in q("select input_code, plant_code from dims.ref_key_material")}
    taken, dropped, refused, quotes, refused_k, dropped_k = [], [], [], [], [], []
    reg = register_sources()
    try:
        lines = {(r["contract_code"], r["plant_code"]) for r in q("select contract_code, plant_code from dims.supply_contract_line")}
    except Exception:                      # noqa: BLE001 — a warehouse not yet rebuilt with sources
        lines = set()
    for r in rows:
        cell = (str(r.get("input_code") or "").strip(), str(r.get("plant_code") or "").strip(), str(r.get("period") or "").strip())
        src = str(r.get("source_code") or "").strip()
        where = f"{cell[0] or '—'} at {cell[1] or '—'}{' from ' + src if src else ''} in {cell[2] or '—'}"
        fact_ = _receipt_fact({"source_code": src}, reg)
        _ref = lambda x: (refused.append(x), refused_k.append((fact_, cell[1], x)))
        try:
            qty, pr = _num(r.get("quantity")), _num(r.get("price"))
        except (TypeError, ValueError):
            _ref(f"{where}: not a number"); continue
        if cell[:2] not in keys:
            _ref(f"{where}: not a key material at that plant"); continue
        if p and qty is None and pr is not None and (reg.get(src) or {}).get("state") != "agreed":
            quotes.append(where); continue                  # a price alone is a quote (`_save_receipts`): it buys nothing, so it is left out and stops nothing
        if src:                                             # a planned purchase: a quantity on a source the register holds (#298 (b), (e))
            if src not in reg or (reg[src].get("input_code") != cell[0]) or (src, cell[1]) not in lines:
                _ref(f"{where}: not a source the register holds for that material at that plant"); continue
            if qty is None or qty < 0:
                _ref(f"{where}: a quantity not below zero"); continue
            pr = None
        else:                                               # a receipt from before sources: the open market at its price
            if qty is None or pr is None:
                _ref(f"{where}: a quantity and a price together"); continue
            if qty < 0 or pr <= 0:
                _ref(f"{where}: a quantity not below zero and a price above it"); continue
        if cell[2] not in plan_periods:
            dropped.append(where); dropped_k.append((fact_, cell[1], f"{where}: not a period planned there")); continue
        taken.append({"input_code": cell[0], "plant_code": cell[1], "source_code": src, "period": cell[2], "quantity": qty, "price": pr, "reason": str(r.get("reason") or "").strip()})
    taken, late = _inside_lead(version, taken, reg)
    rests = resting(p["id"]) if p else []
    moved, unmoved = [], []                                 # the plan's transfers between plants go as a fact of their own (#282, #377 (c))
    for t in (transfers(p["id"]) if p else []):
        where = f"{t['input_code']} from {t['from_plant']} to {t['to_plant']} in {t['period']}"
        if not applies(p, t) or (t["input_code"], t["from_plant"]) not in keys or (t["input_code"], t["to_plant"]) not in keys:
            unmoved.append(f"{where}: not in the plan's balance")
        elif t["period"] not in plan_periods:
            unmoved.append(f"{where}: not a period planned there")
        else:
            moved.append({k: t.get(k) for k in TRANSFER_SHEET if k != "freight"})
    held, unheld = [], []                                   # the plan's bills in use, a fact of their own (#289, #293)
    approved = {(b["plant_code"], b["parent_material"], b["bill_code"]) for b in q("select plant_code, parent_material, bill_code from dims.ref_bill "
                                                                                   "where not is_primary")} if _holds("ref_bill") else set()   # any other bill (#392 (h))
    for b in (bills(p["id"]) if p else []):
        where = f"{b['material_code']} at {b['plant_code']} on {b['bill_code']}, {b['from_period']}–{b['to_period']}"
        if (b["plant_code"], b["material_code"], b["bill_code"]) not in approved:
            unheld.append(f"{where}: not another bill of the product at the plant")
        elif not any(b["from_period"] <= x <= b["to_period"] for x in plan_periods):
            unheld.append(f"{where}: no period planned there")
        else:
            held.append({k: b.get(k) for k in BILL_COLUMNS})
    needs, unneeded, ungiven = [], [], []                   # the planned requirement, whole: every material and period at each plant kept (#387 (f))
    if p and fill_:
        fill(p)
    if p:
        for r in planned(p["id"]):
            if r["period"] in plan_periods and (r["input_code"], r["plant_code"]) in keys:
                needs.append({k: r.get(k) for k in REQUIREMENT_COLUMNS if k not in ("entered_by", "entered_at")})
            elif r["period"] in plan_periods:
                unneeded.append(f"{r['input_code']} at {r['plant_code']} in {r['period']}: not a key material at that plant")
    seen_o = []                                             # the orders the plan pulled, every sighting of each line, at each plant it pulls them at (#388 (e))
    if p:                                                   # each line with what its owner said it answers, where one has said (#391 (d))
        said = links_said(p)
        for pl in p["plants"]:
            if keeps_orders(p, pl):
                seen_o += [{**{c: r.get(c) for c in P.ORDER_COLUMNS}, "plant_code": pl,
                            **{c: (said.get((str(r.get("order_no")), str(r.get("line_no")))) or {}).get(c) for c in LINK_COLUMNS}}
                           for r in structures(p, "dims.ref_open_order") if r.get("plant_code") == pl]
    given = []                                              # the plan's allocation of supply, a fact of its own (#302 (e)): its planned periods
    for a in (allocation(p["id"]) if p else []):
        if a["period"] in plan_periods and (a["input_code"], a["plant_code"]) in keys:
            given.append({k: a.get(k) for k in ALLOCATION_COLUMNS if k not in ("entered_by", "entered_at")})
        else:
            ungiven.append(f"{a['input_code']} at {a['plant_code']} in {a['period']}: " + ("not a period planned there" if a["period"] not in plan_periods else "not a key material at that plant"))
    over_lane = lanes_over(p, version, moved) if p else []
    return {"v": v, "plan_periods": plan_periods, "keys": keys, "reg": reg, "taken": taken, "dropped": dropped, "refused": refused, "quotes": quotes,
            "late": late, "rests": rests, "moved": moved, "unmoved": unmoved, "held": held, "unheld": unheld, "needs": needs, "seen_o": seen_o,
            "given": given, "unneeded": unneeded, "ungiven": ungiven, "over_lane": over_lane, "refused_k": refused_k, "dropped_k": dropped_k}


def lanes_over(p: dict, version: str, moved: list[dict]) -> list[str]:
    """Each lane and period where the plan's transfers, with what the main plan already moves on it, are over what the lane
    can carry in a period (#447 (b)) — read in tonnes, for materials kept by weight, as the Transfers page reads it."""
    tonnes = {"t": 1.0, "kg": 0.001}
    try:
        lanes = {(l["from_plant"], l["to_plant"]): float(l["capacity_tonnes"] or 0) for l in q("select from_plant, to_plant, capacity_tonnes from dims.ref_plant_lane")}
        uom = {r["material_code"]: r["base_uom"] for r in q("select material_code, base_uom from dims.dim_input_material")}
        main = q("select input_code, from_plant, to_plant, period, quantity from plan.transfer_act where version_id = ?", version)
    except Exception:                                  # noqa: BLE001 — a warehouse before the lanes
        return []
    by: dict = {}
    for t in list(main) + list(moved):
        u = tonnes.get(uom.get(t["input_code"]) or "")
        k = (t["from_plant"], t["to_plant"], t["period"])
        if u and k[:2] in lanes:
            by[k] = by.get(k, 0.0) + float(t.get("quantity") or 0.0) * u
    return [f"{fr} to {to} in {per}: {x:,.0f} t with the main plan's moves, over the lane's {lanes[(fr, to)]:,.0f} t by {x - lanes[(fr, to)]:,.0f} t"
            for (fr, to, per), x in sorted(by.items()) if x > lanes[(fr, to)] + 0.5 and any((t["from_plant"], t["to_plant"], t["period"]) == (fr, to, per) for t in moved)]


TFACT_ = "material_transfers"


def send(version: str, rows: list[dict], source: str, who: str, p: dict | None = None, note: str = "",
         pick: list[tuple[str, str]] | None = None, by: str | None = None, at_cut: int | None = None) -> tuple[list[dict], bool, dict]:
    """A push into an IBP plan, at the grain of ownership (ambiguity #377 (c)): checked, and if it holds, each fact the sender
    prepares — at each place they prepare it, or those picked — replaces whole what stood there for that fact at that place;
    a receipt standing in that piece and absent from the push is gone, and nothing else moves. Each piece pushed is an act
    of its own (`reviews.pushed`). `source` is a plan's name or "a spreadsheet". Returns the checks, whether it was placed,
    and the copy now standing (or what was refused). At a cut (ambiguity #442 (d), (f)) the push is the holder's own, checked
    as theirs (`who`), and entered by whoever took the cut (`by`), naming the cut (`at_cut`); it joins the holder's pushes."""
    by = by or who
    from . import reads
    if p and p.get("branch_of"):                       # a branch is never pushed (#430 (b))
        return [{"check": "My plan", "ok": False, "says": f"{p['name']} is a branch the agent made — never pushed: adopt a step from it, or fork it as a scenario of your own"}], False, {"receipts": []}
    if p and not is_my_plan(p):                         # only a role's My plan is pushed, whatever page reaches it (#431 (g), #445)
        return [{"check": "My plan", "ok": False, "says": f"{p['name']} is a scenario of yours — swap it in to push it"}], False, {"receipts": []}
    c_ = checked(p, rows, version, fill_=True)               # the one function a push and a reading call (#447 (b))
    v, plan_periods, keys, reg = c_["v"], c_["plan_periods"], c_["keys"], c_["reg"]
    taken, dropped, refused, quotes, late, rests = c_["taken"], c_["dropped"], c_["refused"], c_["quotes"], c_["late"], c_["rests"]
    moved, unmoved, held, unheld, needs, seen_o, given = c_["moved"], c_["unmoved"], c_["held"], c_["unheld"], c_["needs"], c_["seen_o"], c_["given"]
    # pushed at the grain of ownership (ambiguity #377 (c)): each fact at each place the sender prepares it goes whole and
    # replaces whole what stood for it there; a figure that is another role's is not carried by this push
    role = role_of(p)[0] if p else None
    owned = role_pieces(role) if role else held_by(who)      # what goes up from a plan is what its role owns, where it owns it (#445 (b))
    mine = owned if (p and at_cut is not None) else [x for x in owned if x in set(held_by(who))] if p else owned   # at a cut, checked as the role's (#445 (h))
    if pick is not None:
        mine = [x for x in mine if x in pick]
    if not p:                                               # a spreadsheet carries receipts and nothing else
        mine = [x for x in mine if x[0] in ("purchases_under_contract", "purchases_open_market")]
    cut = split({"receipts": taken, "transfers": moved, "bills": held, "allocations": given, "requirements": needs, "orders": seen_o}, reg)
    # a plant's orders go only with the planned purchases they bear on (#388 (h)): every piece of the two purchase facts the sender
    # prepares at that plant goes with them, so the main plan never holds the one without the other
    alone = []
    for f, pl in [x for x in mine if x[0] == ORD_FACT]:
        bear = [x for x in owned if x[0] in ("purchases_under_contract", "purchases_open_market") and x[1] in (pl, "")]
        if p and any(x not in mine for x in bear):
            alone.append(pl)
    # a plant whose planned requirement the plan does not hold (its consumption not received) is not pushed empty
    mine = [x for x in mine if x[0] != REQ_FACT or (cut.get(x) or {}).get("requirements")]
    others = {k: v for k, v in cut.items() if k not in mine and k[0] not in (REQ_FACT, ORD_FACT)}
    not_mine = [f"{sum(len(v[w]) for w in v)} of {PIECE_SAID[k[0]]}{' at ' + k[1] if k[1] else ''} — " + whose_piece(k, who)
                for k, v in sorted(others.items()) if any(v.values())]
    go = {k: cut.get(k, {w: [] for w in PIECE_LISTS}) for k in mine}
    was = standing(version)
    name = reads.plan_codes().get(version, (version, version))[1]
    from . import reviews
    shut = reviews.closed_says(version, "purchases_under_contract")
    since = [r for r in (typed_since(version) if v else [])
             if (r.get("fact"), r["plant_code"]) in go or (r.get("fact"), "") in go or not (was or {}).get("pieces")]
    was_pieces = {(x["fact"], x["place"] or ""): x for x in (was or {}).get("pieces") or []}
    checks = [
        {"check": "the IBP plan is open", "ok": v.get("status") == "open" and v.get("version_kind") != "actual",
         "says": f"{name} is open" if v.get("status") == "open" else f"{name} is {v.get('status', 'unknown')} — what stands in it is no longer replaced"},
        {"check": "the supply review is open", "ok": not shut, "says": shut or f"the supply review is open in {name}"},
        {"check": "what is pushed", "ok": bool(go),
         "says": ("; ".join(f"{PIECE_SAID[f]}{' at ' + pl if pl else ''}: {sum(len(x) for x in go[(f, pl)].values())}"
                            + (f", replacing what {was_pieces[(f, pl)]['by']} pushed {reads.shown(was_pieces[(f, pl)]['at'])}" if (f, pl) in was_pieces
                               else ", replacing the copy standing whole" if was and not was.get("pieces") else ", nothing stood there")
                            for f, pl in sorted(go)) if go else "nothing of this plan is yours to push — each fact goes by whoever prepares it")},
        {"check": "the orders with the purchases they bear on", "ok": not alone,
         "says": ("the scheduled receipts at " + ", ".join(alone) + " go only with the planned purchases you prepare there — tick both") if alone
                 else ("the scheduled receipts go with the planned purchases at " + ", ".join(sorted(pl for f, pl in go if f == ORD_FACT)) if any(f == ORD_FACT for f, _ in go)
                       else "no orders pushed")},
        {"check": "planned purchases on the register's sources", "ok": not refused, "says": "; ".join(refused) if refused else f"{len(taken)} planned purchase{'s' if len(taken) != 1 else ''} from {source}"},
        {"check": "rests only on what procurement holds", "ok": not rests,
         "says": ("the plan rests on what is not yet the register's — match it there first: " + "; ".join(rests)) if rests else "every source named is the register's, at its price"},
        {"check": "periods the IBP plan plans", "ok": True, "flag": bool(dropped), "says": ("left out: " + "; ".join(dropped)) if dropped else "every period is planned there"},
        *([{"check": "too late to order", "ok": True, "flag": True,
            "says": "left out, too late to order — inside the source's lead time and never asked for: " + "; ".join(x for k, x in late if k in go)}]
          if any(k in go for k, _ in late) else []),
        *([{"check": "another's figures", "ok": True, "flag": True, "says": "not carried, pushed by whoever prepares them: " + "; ".join(not_mine)}] if not_mine else []),
        *([{"check": "transfers between plants", "ok": True, "flag": True, "says": "left out: " + "; ".join(unmoved)}] if unmoved else []),
        *([{"check": "bills in use", "ok": True, "flag": True, "says": "left out: " + "; ".join(unheld)}] if unheld else []),
        *([{"check": "what a lane can carry", "ok": True, "flag": True, "says": "over a lane, carried all the same: " + "; ".join(c_["over_lane"])}] if c_["over_lane"] and (TFACT_, "") in go else []),
        *([{"check": "quotes", "ok": True, "flag": True, "says": "a price with no quantity buys nothing and stays in your plan: " + "; ".join(quotes)}] if quotes else []),
        {"check": "changes typed in the IBP plan", "ok": True, "flag": bool(since),
         "says": (f"replaces {len(since)} change{'s' if len(since) != 1 else ''} typed in {name} since the last push: "
                  + "; ".join(f"{r['input_code']} at {r['plant_code']} in {r['period']} by {r['entered_by']}" for r in since[:6])
                  + (f" and {len(since) - 6} more" if len(since) > 6 else "")) if since else "nothing typed there since the last push"},
    ]
    placed = receipts.judge(checks)
    if placed and p:                                     # the plan's own estimates, recorded where the sender prepares them (#304 (g))
        done, left = place_estimates(p, who)
        if done or left:
            checks.append({"check": "expected supply", "ok": True, "flag": bool(left), "says": "; ".join(done + [("left out: " + x) for x in left])})
    now = dt.datetime.now()
    meta = {"plan": p["id"] if p else None, "source": source, "note": note, "owner": p["owner"] if p else None, "by": by, "at": now.isoformat(timespec="seconds"),
            "made_against": ({"actuals_to": p["actuals_to"], "copies": [c for c in reads_of(p)["consumption"].values() if c]} if p else None)}
    if placed:
        _cut_old(version, by)
        for f in {f for f, pl in go if pl}:
            _cut_whole(version, f, by)                   # a fact now held a plant at a time, standing for the whole from before (#388 (b))
        stamp = now.strftime("%Y%m%d-%H%M%S-%f")
        from . import supply_requests as SR
        market_before = SR.planned_in(version) if any(f == "purchases_open_market" for f, _ in go) else None
        for (fact, place), rows in sorted(go.items(), key=lambda kv: (PIECE_FACTS.index(kv[0][0]), kv[0][1])):
            _place_piece(version, fact, place, {**meta, **rows, "dropped": dropped}, by, stamp)
            reviews.pushed(version, fact, place, by, f"from {source}" + (f" — {note}" if note else ""), stamp)
        if market_before is not None:                    # each open-market amount the push changed, kept with what it was (#391, corrected (i))
            SR.record_changes(version, market_before, by)
        if p and any(f == "material_transfers" for f, _ in go):
            carry_freight(p["id"])                      # freight the plan kept before it left there, onto what now stands (#377 (c))
        if p:
            this = {"version": version, "at": meta["at"], "by": by, "note": note, **({"cut": at_cut} if at_cut else {})}
            record_push(p, this, {"receipts": taken, "transfers": moved, "bills": held, "allocations": given,
                                  "requirements": [r for r in needs if (REQ_FACT, r["plant_code"]) in go], "pieces": [list(k) for k in sorted(go)]})
    copy = standing(version) if placed else {"version": version, "receipts": [r for k, x in go.items() for r in x["receipts"]], **meta}
    return checks, placed, copy


def _inside_lead(version: str, taken: list[dict], reg: dict) -> tuple[list[dict], list[tuple[tuple[str, str], str]]]:
    """A push's planned purchases on the open market inside their source's lead time — the send's own test: the day to place
    by on or before the day the plan pushed into stands at — carried only up to what has been asked for on the cell and not
    marked not coming, whether or not an order has come in on it. The rest is left out: never asked for, and now it cannot
    be. Under contract, carried as it stands. Returns what is carried, and what is left out with the piece it falls in."""
    from . import supply_requests as SR
    pos = SR._position(version)
    if not pos or not taken:
        return taken, []
    cal, srcs = SR._periods(), SR._sources()
    asked: dict[tuple, float] = {}
    for r in SR.requests_all().values():
        if not r["not_coming"]:
            asked[SR._cell(r)] = asked.get(SR._cell(r), 0.0) + r["quantity"]
    bound = _site_bound("purchases_open_market")
    keep, late = [], []
    for t in taken:
        if _receipt_fact(t, reg) != "purchases_open_market" or not (t["quantity"] or 0) > 0:
            keep.append(t); continue
        lead = int((srcs.get(t["source_code"]) or {}).get("lead_periods") or 0)
        by = SR.place_by(t["period"], lead, cal)
        if not by or by > pos:
            keep.append(t); continue
        k = SR._cell(t)
        carry = min(t["quantity"], asked.get(k, 0.0))
        asked[k] = asked.get(k, 0.0) - carry
        if t["quantity"] - carry > SR.EPS:
            late.append((("purchases_open_market", t["plant_code"] if bound else ""),
                         f"{t['input_code']} at {t['plant_code']}{' from ' + t['source_code'] if t['source_code'] else ''} in {t['period']}: "
                         f"{t['quantity'] - carry:,.0f}" + (f" of {t['quantity']:,.0f}, {carry:,.0f} asked for and carried" if carry > SR.EPS else "")))
        if carry > SR.EPS:
            keep.append({**t, "quantity": carry})
    return keep, late


def _sides(prefix: str, stamp: str, version: str, moves: list[dict], who: str, at: str) -> list[dict]:
    """A copy's transfers as the register carries them: two rows a transfer, one a side — and a third where logistics kept
    its freight, at the plant it leaves, the amount in the price column (#292)."""
    return [{"act_id": f"{prefix}-{stamp}-T{i:03d}-{side}", "action": action, "version_id": version, "input_code": t["input_code"], "plant_code": t[plant],
             "period": t["period"], "quantity": t["quantity"] if side != "F" else "", "price": t.get("freight") if side == "F" else "",
             "reason": t.get("reason") or "", "entered_by": who, "entered_at": at}
            for i, t in enumerate(moves, start=1) for side, action, plant in (("O", "move_out", "from_plant"), ("I", "move_in", "to_plant"), ("F", "freight", "from_plant"))
            if side != "F" or t.get("freight") not in (None, "")]


def _place_piece(version: str, fact: str, place: str, copy: dict, who: str, stamp: str) -> None:
    """One piece written as what stands in an IBP plan for a fact at a place: its file of the register (the previous one for
    that fact and place removed; a marker row naming the fact and the place, so an empty piece still stands) and its record
    under shared/standing/purchasing/<IBP plan>/."""
    tag = f"standing-{SUBMITTER}-{version}-{fact}-{place or 'all'}-"
    folder = BILLS.folder if fact == "bills_in_use" else ALLOCATIONS.folder if fact == "supply_allocation" else ACTS.folder
    for old in folder.glob(tag + "*.csv") if folder.is_dir() else []:
        old.unlink()
    folder.mkdir(parents=True, exist_ok=True)
    at = copy.get("at") or _now()
    if fact == ORD_FACT:                                 # every sighting of each line, a marker row first naming the plan and the plant (#388 (e))
        folder = ORDERS.folder
        for old in folder.glob(tag + "*.csv") if folder.is_dir() else []:
            old.unlink()
        folder.mkdir(parents=True, exist_ok=True)
        _write_csv(folder / f"{tag}{stamp}.csv", [{"act_id": f"STD-{stamp}-{fact}-{place or 'all'}-000", "version_id": version, "plant_code": place,
                                                   "entered_by": who, "entered_at": at}]
                   + [{"act_id": f"STD-{stamp}-{fact}-{place or 'all'}-{i:05d}", "version_id": version, **o, "entered_by": who, "entered_at": at}
                      for i, o in enumerate(copy.get("orders") or [], start=1)], ORDER_REGISTER)
    elif fact == REQ_FACT:                               # a marker row naming the plan and the plant, so the piece stands whole (#387 (f))
        folder = REQUIREMENTS.folder
        for old in folder.glob(tag + "*.csv") if folder.is_dir() else []:
            old.unlink()
        folder.mkdir(parents=True, exist_ok=True)
        _write_csv(folder / f"{tag}{stamp}.csv", [{"act_id": f"STD-{stamp}-{fact}-{place or 'all'}-000", "version_id": version, "plant_code": place,
                                                   "entered_by": who, "entered_at": at}]
                   + [{"act_id": f"STD-{stamp}-{fact}-{place or 'all'}-{i:05d}", "version_id": version, **r, "entered_by": who, "entered_at": at}
                      for i, r in enumerate(copy.get("requirements") or [], start=1)], REQUIREMENT_REGISTER)
    elif fact == "bills_in_use":
        _write_csv(folder / f"{tag}{stamp}.csv", [{"act_id": f"STD-{stamp}-{fact[:3]}{place}-B000", "version_id": version, "plant_code": place,
                                                   "entered_by": who, "entered_at": at}]          # a marker row, so an empty piece still stands
                                              + [{"act_id": f"STD-{stamp}-{fact[:3]}{place}-B{i:03d}", "version_id": version, **b}
                                               for i, b in enumerate(copy.get("bills") or [], start=1)], BILL_REGISTER)
    elif fact == "supply_allocation":                    # a marker row naming the version, so an empty piece still stands (#302 (e))
        _write_csv(folder / f"{tag}{stamp}.csv", [{"act_id": f"STD-{stamp}-{fact}-{place or 'all'}-000", "version_id": version, "plant_code": place,
                                                   "entered_by": who, "entered_at": at}]
                   + [{"act_id": f"STD-{stamp}-{fact}-{place or 'all'}-{i:03d}", "version_id": version, **a, "entered_by": who, "entered_at": at}
                      for i, a in enumerate(copy.get("allocations") or [], start=1)], ALLOCATION_REGISTER)
    else:
        marker = {"act_id": f"STD-{stamp}-{fact}-{place or 'all'}-000", "action": "stand", "version_id": version, "source_code": fact, "plant_code": place,
                  "reason": copy.get("source") or "", "entered_by": who, "entered_at": at}
        _write_csv(folder / f"{tag}{stamp}.csv",
                   [marker] + [{"act_id": f"STD-{stamp}-{fact}-{place or 'all'}-{i:03d}", "action": "set", "version_id": version, **t, "entered_by": who, "entered_at": at}
                               for i, t in enumerate(copy.get("receipts") or [], start=1)]
                   + _sides(f"STD-{fact}-{place or 'all'}", stamp, version, copy.get("transfers") or [], who, at), ACT_COLUMNS)
    _pieces_dir(version).mkdir(parents=True, exist_ok=True)
    (_pieces_dir(version) / f"{_piece_name(fact, place)}.json").write_text(json.dumps(
        {"version": version, "submitter": SUBMITTER, "fact": fact, "place": place, **{k: copy.get(k) for k in ("plan", "source", "note", "owner", "made_against", "carried")},
         "by": copy.get("by") or who, "at": at, "receipts": copy.get("receipts") or [], "transfers": copy.get("transfers") or [], "bills": copy.get("bills") or [],
         "allocations": copy.get("allocations") or [], "requirements": copy.get("requirements") or [], "orders": copy.get("orders") or [],
         "dropped": copy.get("dropped") or []}, indent=1))


# ── this kind of plan in the list of plans ─────────────────────────────────────────────────────────────────────────────

STAGE = "materials"                                  # the handover purchasing feeds, as the list of plans declares it
KIND = "purchasing"                                  # this module's plan kind in the list of plans (dims.ref_plan_kind)
FIELD = {"quantity": "quantity", "price": "price", "note": "reason"}     # a field the list names → the column a receipt holds it in


def kind() -> dict:
    """This plan kind's row in the list of plans (DEC-20261124-05): its name, the handover it feeds, the right that owns it,
    by copy or by request — with the build's own values where the list is not yet built."""
    r = q("select * from dims.ref_plan_kind where plan_kind = ?", KIND)
    return r[0] if r else {"plan_kind": KIND, "plan_kind_name": "Purchasing plan", "stage": STAGE, "owner_verb": "register.supply_plan.maintain", "taken_by": "copy", "submitter": SUBMITTER}


def figures_of(k: str = KIND) -> list[dict]:
    """The key figures the kind owns and reads, in the list's order."""
    return q("select * from dims.ref_plan_figure where plan_kind = ? order by ord", k)


def sheet_columns() -> list[str]:
    """What a send carries and a seed takes back: the cell, and the fields of the figure the kind owns."""
    owned = next((f for f in figures_of() if f["relation"] == "owns"), None)
    fields = [FIELD.get(x.strip(), x.strip()) for x in (owned or {}).get("fields", "").split(",") if x.strip()] if owned else []
    return ["input_code", "plant_code", "source_code", "period"] + (fields or SHEET_COLUMNS[4:])


def carried(base: str, actuals_to: str, plan_periods: list[str]) -> dict | None:
    """What starting a plan from `base` carries of purchasing (DEC-20261121-02 (a)): the copy standing there, as it stands,
    less each receipt for a period the new plan does not plan — left behind and named: at or before its close, now the
    record; after its last period, past where it runs. None when nothing stands in the base."""
    was = standing(base)
    if not was:
        return None
    ps = set(plan_periods)
    held = [{k: r.get(k) for k in SHEET_COLUMNS} for r in stands(base)]     # the copy and what was typed there since (DEC-20261123-01 point 5)
    keep = [r for r in held if r["period"] in ps]
    left = [{**r, "why": "now the record" if r["period"] <= actuals_to else "past where this plan runs"}
            for r in held if r["period"] not in ps]
    from . import reads
    more = unpushed(base)
    same_close = (reads.version(base) or {}).get("from_period") == actuals_to
    return {"from": base, "was": was, "receipts": keep, "left_behind": left,
            "requirements": [r for r in was.get("requirements", []) if r["period"] in ps] if same_close else [],
            "orders": was.get("orders", []) if same_close else [],         # a later plan takes the orders with its own cut
            "transfers": [{k: t.get(k) for k in TRANSFER_SHEET} for t in was.get("transfers", []) if t["period"] in ps],
            "bills": [b for b in was.get("bills", []) + more["bills"] if any(b["from_period"] <= x <= b["to_period"] for x in ps)],
            "allocations": [a for a in was.get("allocations", []) + more["allocations"] if a["period"] in ps]}


def carry(base: str, new: str, actuals_to: str, plan_periods: list[str], who: str) -> dict | None:
    """The copy standing for purchasing in `base` carried into the new plan `new` as its own standing copy — read-only like
    any other, replaced by the first send to the new plan. Where it came from is kept on it (`carried`); nothing else
    marks it."""
    c = carried(base, actuals_to, plan_periods)
    if not c:
        return None
    was = c["was"]
    origin = was.get("carried") or {}                   # carried again: it still came from whoever first sent it
    now = dt.datetime.now()
    copy = {"version": new, "submitter": SUBMITTER, "plan": None, "source": was["source"], "owner": was.get("owner"),
            "by": who, "at": now.isoformat(timespec="seconds"), "receipts": c["receipts"], "transfers": c["transfers"], "bills": c["bills"],
            "allocations": c["allocations"], "requirements": c["requirements"], "orders": c["orders"], "dropped": [],
            "made_against": was.get("made_against"), "replaced": None,
            "carried": {"from": base, "source": was["source"], "by": origin.get("by") or was.get("by"), "at": origin.get("at") or was.get("at"),
                        "plan": origin.get("plan") or was.get("plan"), "owner": was.get("owner"),
                        "left_behind": [{k: r[k] for k in ("input_code", "plant_code", "period", "quantity", "price", "why")} for r in c["left_behind"]]}}
    stamp = now.strftime("%Y%m%d-%H%M%S-%f")
    for (fact, place), rows in split(copy).items():      # kept a piece a fact and place, as a push keeps it (#377 (c)); carried is not pushed
        _place_piece(new, fact, place, {**copy, **rows}, who, stamp)
    copy = standing(new) or copy
    return copy


def clear(pid: str, rows: set[tuple[str, str]]) -> int:
    """Every receipt typed in the plan for the rows given — a material at a plant — taken out in one act, so each of those
    cells is empty again (DEC-20261121-02 (d)). Returns how many."""
    have = typed(pid)
    keep = [r for r in have if (r["input_code"], r["plant_code"]) not in rows]
    _save_receipts(pid, keep)
    return len(have) - len(keep)


def read_sheet(text: str) -> list[dict]:
    """A spreadsheet of receipts saved as CSV, in the shape a receipt is sent (SHEET_COLUMNS)."""
    return [{k: (r.get(k) or "").strip() for k in sheet_columns()} for r in csv.DictReader(io.StringIO(text))]


# ── by request (DEC-20261121-01 point 5, DEC-20261123-01): anything later than or different from an IBP plan's version 0 ──
#
#   shared/requests/<request>/request.json     the ask — which plan, which plant's consumption, of whom, the message — and
#                                              the answer once given: one copy shared, or declined with a word
#   shared/requests/<request>/copy/            the copy shared, taken when the answer was given and never changed
#
# Asked of the holders of the right of the handover the figure is read from (the list of plans: consumption from production).
# The planner takes the shared copy into the plan, or leaves it; one answer is one copy — for a later one, ask again.

def _requests_dir() -> pathlib.Path:
    return _data() / "shared" / "requests"


def asked_of(figure: str = "consumption") -> dict:
    """The handover a figure is read from and the right whose holders are asked for it."""
    f = next((x for x in figures_of() if x["key_figure"] == figure), None)
    st = (f or {}).get("read_from") or "production"
    r = q("select stage, stage_name, verb from dims.ref_stage where stage = ?", st)
    return r[0] if r else {"stage": st, "stage_name": st.title(), "verb": "delta.supply.enter"}


def request(rid: str | None) -> dict | None:
    f = _requests_dir() / (rid or "-") / "request.json"
    return json.loads(f.read_text()) if rid and re.fullmatch(r"[A-Za-z0-9-]+", rid) and f.exists() else None


def requests_all() -> list[dict]:
    d = _requests_dir()
    out = [json.loads((x / "request.json").read_text()) for x in d.iterdir() if (x / "request.json").exists()] if d.is_dir() else []
    return sorted(out, key=lambda r: r["asked_at"], reverse=True)


def ask(p: dict, plant: str, who: str, message: str) -> dict:
    if plant not in p["plants"]:
        raise ValueError(f"this plan does not buy for {plant}")
    st = asked_of("consumption")
    rid = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    r = {"id": rid, "plan": p["id"], "plan_name": p["name"], "by": who, "figure": "consumption", "plant": plant, "actuals_to": p["actuals_to"],
         "stage": st["stage"], "stage_name": st["stage_name"], "verb": st["verb"], "message": message, "asked_at": _now(), "answer": None}
    (_requests_dir() / rid).mkdir(parents=True, exist_ok=True)
    (_requests_dir() / rid / "request.json").write_text(json.dumps(r, indent=1))
    return r


def answer(rid: str, who: str, source: str | None, says: str) -> dict:
    """The one asked answers: shares one copy of the plant's consumption from an IBP plan and version at the plan's close,
    taken now — or, with no source, declines. Answered once."""
    from . import reads
    r = request(rid)
    if not r:
        raise ValueError("no such request")
    if r.get("answer"):
        raise ValueError("answered already — a later copy is asked for again")
    if source:
        v = reads.version(source)
        if not v or v.get("version_kind") == "actual" or v.get("from_period") != r["actuals_to"]:
            raise ValueError(f"a copy at actuals to {r['actuals_to']} — the plan's close")
        d = _requests_dir() / rid / "copy"
        d.mkdir(parents=True, exist_ok=True)
        for t, (sql, by_plant) in CONSUMPTION.items():
            _write_csv(d / f"{t}.csv", q(sql, source, r["plant"]) if by_plant else q(sql, source), COLUMNS[t])
    r["answer"] = {"by": who, "at": _now(), "shared": source, "says": says}
    (_requests_dir() / rid / "request.json").write_text(json.dumps(r, indent=1))
    return r


def take_shared(pid: str, rid: str, who: str) -> dict:
    """The copy shared in answer to a request taken into the plan, as its plant's consumption — read as by request."""
    p, r = plan(pid), request(rid)
    if not may_open(who, p) or not r or r["plan"] != pid:
        raise ValueError("not a request of this plan of yours")
    if not (r.get("answer") or {}).get("shared"):
        raise ValueError("nothing was shared in answer")
    _one_close(p)
    if r.get("actuals_to") and r["actuals_to"] != p["actuals_to"]:
        raise ValueError(f"the copy shared is at the close of {r['actuals_to']}; this plan has actuals to {p['actuals_to']} — ask again")
    c, d = _new_copy(p, "consumption", who, plant=r["plant"], source=r["answer"]["shared"], how="by request", request=rid,
                     shared_by=r["answer"]["by"], shared_at=r["answer"]["at"])
    for t in CONSUMPTION:
        if (_requests_dir() / rid / "copy" / f"{t}.csv").exists():        # a copy shared before a table was taken has none of it
            (d / f"{t}.csv").write_bytes((_requests_dir() / rid / "copy" / f"{t}.csv").read_bytes())
    (d / "copy.json").write_text(json.dumps(c, indent=1))
    p["reads"]["consumption"][r["plant"]] = c["copy"]
    _save_plan(p)
    return c
