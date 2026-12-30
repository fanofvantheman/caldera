"""Requests to buy, sent to the ERP from the main plan, and the orders tied back to the plan (ambiguity #391).

**Sending.** What can be sent is a planned purchase on the open market as it stands pushed in the main plan's working
scenario — the plan every page opens on — less what is already sent on it and has no order yet; never a figure in a plan of
one's own. Sending is an act of its own and moves no figure: it writes the request into the build's outbox (`data/outbox/erp/`,
the stage before an ERP; nothing leaves the machine) and one row of the record of requests. Whoever prepares the planned
purchases on the open market at the plant sends, and marks a request *not coming* when the ERP refuses or drops it.

**The record of requests** is a record of acts around *Planned purchases on the open market* (landing/plan/reg_supply_request,
read here directly, loaded nowhere), held by no plan: a request sent in one plan is there when the next is opened. It keeps the
quantity as sent, the cell it was sent on, when, by whom and from which plan. No status comes back: what is said of a request
is its orders, and *not coming*.

**The link** is said on the order line, a part of the scheduled receipts (`purchasing_plan.links_said`): the request it answers,
or none and why it was bought. Where nobody has said, the reference the order came with gives it.

**The tie-out** is one list (`tie_out`): a line for each open-market order, a line for each contract, plant and period its
orders fall in, a line for each request with no order, and on My plan a line for what can be sent. How each ties out is a
column and a filter. Nothing is netted: the planned amount is the planner's, and until it is lowered the balance counts the
order and the plan both.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`: the reading from the main plan
under Supply. The acts are on My plan (`face/my_plans.py`)."""
from __future__ import annotations

import csv
import datetime as dt
import pathlib

from chassis import receipts
from chassis.landing import LogLanding
from chassis.warehouse import Busy, q
from flask import request

from . import purchasing_plan as W
from . import reads                  # a stamp shown through reads.shown

FACT = "purchases_open_market"                       # what is sent is a step of process around this fact (#391 (a))
CFACT = "supply_contracts"                           # a request for a contract: a step of process around the sources (#400 (b))
REQUEST_COLUMNS = ["act_id", "act", "request_ref", "version_id", "input_code", "plant_code", "source_code", "period", "quantity", "price",
                   "place_by", "reason", "entered_by", "entered_at", "by_agent", "kind", "replaces", "sent"]
# a request is for a purchase on the open market, or for a contract: an anticipated source, sent (ambiguity #400); a row
# written before the kind was kept is a purchase
REQUESTS = LogLanding("plan", "reg_supply_request", REQUEST_COLUMNS)
# each change a push makes to an amount on the open market in a plan, before and after — a record of acts around the fact,
# read here only, so that an amount can be told to have changed since an order came in (ambiguity #391, corrected (i))
CHANGE_COLUMNS = ["act_id", "version_id", "input_code", "plant_code", "source_code", "period", "was", "now", "entered_by", "entered_at"]
CHANGES = LogLanding("plan", "reg_open_market_pushed", CHANGE_COLUMNS)
REASONS = {"base_need": "base need", "building_cover": "building cover", "shortage": "a shortage", "promotion": "a promotion",
           "buying_ahead": "buying ahead of a price"}
# how a line ties out, in the order the filter lists them
TIE = {"to_send": "planned, not yet sent", "held": "ordered, plan not yet lowered", "sent": "sent, no order yet", "as_sent": "ordered as sent", "differently": "ordered differently",
       "never_sent": "ordered, never sent", "drawn": "drawn against plan", "not_coming": "not coming"}
# what the file sent carries, a column each, in the ERP's order of reading
FILE_COLUMNS = ["reference", "material", "material_name", "plant", "plant_name", "quantity", "unit", "needed_in", "needed_from", "needed_to",
                "place_by", "source", "supplier", "price", "reason", "requested_by", "requested_at", "position_at"]
EPS = 1e-9


def _outbox() -> pathlib.Path:
    return W._data() / "outbox" / "erp"


def _num(x) -> float:
    try:
        return float(x) if x not in (None, "") else 0.0
    except (TypeError, ValueError):
        return 0.0


# ── the record of requests ────────────────────────────────────────────────────────────────────────────────────────────────

def requests_all(kind: str | None = "purchase") -> dict[str, dict]:
    """Every request sent, by its reference, with whether its owner has marked it not coming — of one kind (a purchase, a
    contract), or both (None)."""
    out: dict[str, dict] = {}
    for r in REQUESTS.rows():
        ref = r.get("request_ref") or ""
        if r.get("act") == "send" and kind is not None and (r.get("kind") or "purchase") != kind:
            continue
        if r.get("act") == "send":
            out[ref] = {**{k: r.get(k) for k in REQUEST_COLUMNS}, "quantity": _num(r.get("quantity")),
                        "price": _num(r.get("price")) if r.get("price") not in (None, "") else None, "not_coming": None}
        elif r.get("act") == "not_coming" and ref in out:
            out[ref]["not_coming"] = {"by": r.get("entered_by"), "at": r.get("entered_at")}
        elif r.get("act") == "take_back" and ref in out:            # not coming taken back: open again, the mark kept as history
            out[ref]["taken_back"] = {"by": r.get("entered_by"), "at": r.get("entered_at"), "was": out[ref]["not_coming"]}
            out[ref]["not_coming"] = None
    return out


def working_scenario() -> str | None:
    """The main plan's working scenario, as the build holds one: the plan every page opens on (#391 (a))."""
    from . import reads
    return reads.default_version()


def _cell(r: dict) -> tuple[str, str, str, str]:
    return (r["input_code"], r["plant_code"], r.get("source_code") or "", r["period"])


def planned_in(version: str | None, fact: str | None = FACT) -> dict[tuple, float]:
    """The planned purchases pushed in a plan, by material, plant, source and period — of one fact, or both (None)."""
    if not version:
        return {}
    s = W.standing(version) or {}
    reg = W.register_sources()
    out: dict[tuple, float] = {}
    for r in s.get("receipts") or []:
        if fact and W._receipt_fact(r, reg) != fact:
            continue
        k = _cell(r)
        out[k] = out.get(k, 0.0) + _num(r.get("quantity"))
    return out


def order_lines() -> list[dict]:
    """Every order line the ERP is seen to hold, at its latest sighting, cancellations left out."""
    try:
        rows = q("select * from dims.ref_open_order where stands")
    except Busy:
        raise
    except Exception:                                 # noqa: BLE001 — a warehouse not yet built with the orders
        return []
    return [r for r in rows if _num(r.get("quantity")) > EPS]


def link_of(o: dict, said: dict) -> dict:
    """What an order line answers: what its owner said, else the reference it came with, else nothing yet."""
    k = (str(o.get("order_no")), str(o.get("line_no")))
    s = said.get(k)
    if s and s.get("link"):
        return {**s, "by_reference": False}
    if o.get("request_ref"):
        return {"link": o["request_ref"], "link_reason": "", "linked_by": None, "linked_at": None, "by_reference": True}
    return {"link": None, "by_reference": False}


def answered(said: dict, lines: list[dict] | None = None) -> dict[str, list[dict]]:
    """The order lines each request has, by the link on each line."""
    out: dict[str, list[dict]] = {}
    for o in order_lines() if lines is None else lines:
        ln = link_of(o, said)
        if ln.get("link") and ln["link"] != W.NO_REQUEST:
            out.setdefault(ln["link"], []).append(o)
    return out


def open_sent(reqs: dict[str, dict], has: dict[str, list]) -> dict[tuple, float]:
    """What is sent on each cell and has no order yet — not marked not coming."""
    out: dict[tuple, float] = {}
    for ref, r in reqs.items():
        if r["not_coming"] or has.get(ref):
            continue
        k = _cell(r)
        out[k] = out.get(k, 0.0) + r["quantity"]
    return out


def _when(x) -> dt.datetime | None:
    """A moment as the records write it — an ISO time, or a file's stamp (yyyymmdd-hhmmss-ffffff) — or a day, at its start."""
    x = str(x or "").strip()
    for f in ("%Y%m%d-%H%M%S-%f", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(x[:26] if "%f" in f else x[:19] if "%S" in f else x[:10], f)
        except ValueError:
            continue
    return None


def record_changes(version: str, before: dict[tuple, float], who: str) -> int:
    """After a push: each amount on the open market the push changed in the plan, kept with what it was (#391, corrected (i)).
    A push that leaves an amount as it was records nothing for it — a push alone is no sign of a change."""
    after = planned_in(version)
    at = dt.datetime.now()
    rows = [{"act_id": f"OMP-{at.strftime('%Y%m%d-%H%M%S-%f')}-{i:04d}", "version_id": version, "input_code": k[0], "plant_code": k[1], "source_code": k[2],
             "period": k[3], "was": f"{before.get(k, 0.0):g}", "now": f"{after.get(k, 0.0):g}", "entered_by": who, "entered_at": at.isoformat(timespec="microseconds")}
            for i, k in enumerate(sorted(set(before) | set(after))) if abs(before.get(k, 0.0) - after.get(k, 0.0)) > EPS]
    if rows:
        CHANGES.place(rows, who)
    return len(rows)


def amount_then(version: str, cell: tuple, at: dt.datetime | None, now: float, changes: list[dict] | None = None) -> float:
    """The amount pushed on a cell as it stood at a moment: what the first change after it says it was; with none after it,
    what stands now. Before the first change recorded, what stands now is what stood."""
    rows = CHANGES.rows() if changes is None else changes
    after = sorted((w, r) for r in rows if r.get("version_id") == version and _cell(r) == cell and (w := _when(r.get("entered_at"))) and (at is None or w > at))
    return _num(after[0][1].get("was")) if after else now


def answered_at(ref: str, lines: list[dict], said: dict, seen: dict | None = None) -> dt.datetime | None:
    """The moment a request was first seen to have an order: the first sighting of a line carrying its reference, or the link
    said on a line and pushed, whichever came first."""
    seen = _sightings() if seen is None else seen
    ts = []
    for o in lines:
        k = (str(o.get("order_no")), str(o.get("line_no")))
        if (o.get("request_ref") or "") == ref:
            ts.append(seen.get((k, ref)) or _when(o.get("seen_on")))
        s = said.get(k) or {}
        if s.get("link") == ref:
            ts.append(_when(s.get("linked_at")))
    ts = [t for t in ts if t]
    return min(ts) if ts else None


def still_both(r: dict | None, lines: list[dict], said: dict, now: float, held: dict) -> bool:
    """Whether the balance counts an order and a planned amount for the same need. With no request to go by, while anything is
    planned there; with one, until the planned amount is lower than it was in the plan it was sent from when its order came in —
    what is left after lowering is a need of its own. `held` keeps what is read once a list."""
    if now <= EPS:
        return False
    if not r:
        return True
    if not held:
        held.update(changes=CHANGES.rows(), seen=_sightings(), planned={})
    v, k = r["version_id"], _cell(r)
    if v not in held["planned"]:
        held["planned"][v] = planned_in(v)
    stood = held["planned"][v]
    then = amount_then(v, k, answered_at(r["request_ref"], lines, said, held["seen"]), stood.get(k, 0.0), held["changes"])
    return now >= then - EPS


def _sightings() -> dict[tuple, dt.datetime]:
    """The first moment each order line was seen carrying each reference, from the record of the ERP's orders seen during the cycle."""
    out: dict[tuple, dt.datetime] = {}
    for r in W.SEEN.rows():
        ref = r.get("request_ref") or ""
        if not ref:
            continue
        t = _when(str(r.get("source_file") or "")[:22]) or _when(r.get("seen_on"))
        k = ((str(r.get("order_no")), str(r.get("line_no"))), ref)
        if t and (k not in out or t < out[k]):
            out[k] = t
    return out


def _position(version: str | None) -> str | None:
    """The day a plan's position stands at: the end of its last actual period."""
    from . import reads
    v = reads.version(version) or {} if version else {}
    r = q("select period_end from dims.dim_period where period = ?", v.get("from_period")) if v.get("from_period") else []
    return str(r[0]["period_end"])[:10] if r else None


def sendable(version: str | None, reqs: dict | None = None, said: dict | None = None, plants: set[str] | None = None) -> list[dict]:
    """What can be sent from a plan: the planned purchase on the open market pushed there, less what is sent on it and has no
    order yet, so the same amount is not asked for twice. Read only from the main plan; a plan of one's own sends nothing.

    Two things hold an amount back, and each line says which (`held`): an order has come in on a request sent on the cell and
    the planned amount pushed there is what it was when the order came in — lower it and push first (#391, corrected (i)); or
    the period is inside the source's lead time, its place-by day on or before the plan's position (corrected (iii))."""
    reqs = requests_all() if reqs is None else reqs
    said = W.pushed_links() if said is None else said
    lines = order_lines()
    has = answered(said, lines)
    sent = open_sent(reqs, has)
    changes, seen = CHANGES.rows(), _sightings()
    srcs, cal, pos = _sources(), None, None
    out = []
    for k, x in sorted(planned_in(version).items()):
        if plants is not None and k[1] not in plants:
            continue
        left = x - sent.get(k, 0.0)
        if left <= EPS:
            continue
        row = {"input_code": k[0], "plant_code": k[1], "source_code": k[2], "period": k[3], "planned": x, "sent_open": sent.get(k, 0.0),
               "quantity": left, "held": None}
        done = [ref for ref, r in reqs.items() if _cell(r) == k and has.get(ref)]
        if done:
            ats = [answered_at(ref, has[ref], said, seen) for ref in done]
            at = max((t for t in ats if t), default=None)
            then = amount_then(version, k, at, x, changes)
            if abs(then - x) <= EPS:
                row["held"] = "ordered"
                row["ordered_on"] = ", ".join(done)
                row["then"] = then
        if not row["held"]:
            if cal is None:
                cal, pos = _periods(), _position(version)
            by = place_by(k[3], int((srcs.get(k[2]) or {}).get("lead_periods") or 0), cal)
            row["place_by"] = by
            if by and pos and by <= pos:
                row["held"] = "late"
                row["position_at"] = pos
        out.append(row)
    return out


def _sources() -> dict[str, dict]:
    """Each source of supply by code, with its supplier and lead time."""
    try:
        return {r["contract_code"]: r for r in q("select * from dims.supply_contract")}
    except Busy:
        raise
    except Exception:                                 # noqa: BLE001 — a warehouse not yet built with sources
        return {}


def _periods() -> list[dict]:
    return q("select period, period_start, period_end from dims.dim_period order by period")


def place_by(period: str, lead: int, cal: list[dict] | None = None) -> str | None:
    """The day a quantity needed in a period must be placed by: the start of the period its lead time reaches back to (#298 (c))."""
    cal = cal or _periods()
    ps = [c["period"] for c in cal]
    if period not in ps:
        return None
    at = cal[max(0, ps.index(period) - max(0, int(lead or 0)))]
    return str(at["period_start"])[:10]


def send(who: str, version: str, cell: tuple[str, str, str, str], reason: str) -> tuple[list[dict], bool, dict | None]:
    """One request sent from the main plan's working scenario, on one cell: checked, and if it holds, the file written to the
    outbox and the act recorded. Moves no figure in any plan."""
    from . import reads, reviews
    i, pl, src, per = cell
    working = working_scenario()
    v = reads.version(version) or {}
    reqs = requests_all()
    line = next((x for x in sendable(version, reqs) if (x["input_code"], x["plant_code"], x["source_code"], x["period"]) == cell), None) if version == working else None
    offer = line if line and not line["held"] else None
    name = reads.plan_codes().get(version, (version, version))[1] if version else "no plan"
    checks = [
        reads.entering(who, FACT, pl),
        {"check": "sent by a person", "ok": not reviews.is_agent(who) or reviews.agent_may("send"),
         "says": "an agent may not send a request" if reviews.is_agent(who) else f"sent by {who}"},
        {"check": "from the main plan", "ok": bool(version) and version == working and v.get("status") == "open",
         "says": f"from {name}, the plan everyone works in" if version == working else f"{name} is not the plan everyone works in — a request goes from that plan only"},
        {"check": "pushed there", "ok": cell in planned_in(version),
         "says": "a planned purchase on the open market pushed there" if cell in planned_in(version) else "nothing on the open market is pushed there on that material, plant, source and period — push it first"},
        {"check": "not yet asked for", "ok": bool(offer),
         "says": f"{offer['quantity']:,.0f} to ask for" if offer
                 else (f"an order has come in on {line['ordered_on']}, sent on this, and the planned amount is still {line['then']:,.0f} as it was then — lower the planned amount and push before more is asked for")
                 if line and line["held"] == "ordered"
                 else (f"inside the source's lead time: it would have to be placed by {line['place_by']}, on or before the day the plan stands at ({line['position_at']})")
                 if line and line["held"] == "late"
                 else "everything planned there is already sent and has no order yet"},
        {"check": "why it is bought", "ok": reason in REASONS, "says": REASONS.get(reason, "choose a reason from the list")},
    ]
    placed = receipts.judge(checks)
    if not placed:
        return checks, False, None
    s = _sources().get(src) or {}
    receipt = next((r for r in (W.standing(version) or {}).get("receipts") or [] if _cell(r) == cell), {})
    price = s.get("price") if s.get("price") not in (None, "") else receipt.get("price")
    if price in (None, ""):
        r = q("select price from plan.input_price_in_force where version_id = ? and input_code = ? and period = ?", version, i, per)
        price = r[0]["price"] if r else None
    cal = _periods()
    span = next((c for c in cal if c["period"] == per), {})
    at = dt.datetime.now()
    day = at.strftime("%y%m%d")
    n = 1 + sum(1 for ref in requests_all(None) if ref.startswith(f"RQ-{day}-"))
    ref = f"RQ-{day}-{n:03d}"
    by = place_by(per, int(s.get("lead_periods") or 0), cal)
    mat = (q("select material_name, base_uom from dims.dim_input_material where material_code = ?", i) or [{}])[0]
    plant = (q("select node_name from dims.dim_node where node_code = ?", pl) or [{}])[0]
    close = next((c["period_end"] for c in cal if c["period"] == v.get("from_period")), None)
    row = {"reference": ref, "material": i, "material_name": mat.get("material_name") or i, "plant": pl, "plant_name": plant.get("node_name") or pl,
           "quantity": f"{offer['quantity']:g}", "unit": mat.get("base_uom") or "", "needed_in": per.replace("P", " P", 1),
           "needed_from": str(span.get("period_start") or "")[:10], "needed_to": str(span.get("period_end") or "")[:10], "place_by": by or "",
           "source": src, "supplier": s.get("supplier") or "", "price": "" if price in (None, "") else f"{float(price):g}", "reason": REASONS[reason],
           "requested_by": who, "requested_at": at.isoformat(timespec="seconds"), "position_at": str(close or "")[:10]}
    _outbox().mkdir(parents=True, exist_ok=True)
    path = _outbox() / f"{ref}.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FILE_COLUMNS)
        w.writeheader()
        w.writerow(row)
    REQUESTS.place([{"act_id": f"SRQ-{at.strftime('%Y%m%d-%H%M%S-%f')}", "act": "send", "request_ref": ref, "version_id": version, "input_code": i,
                     "plant_code": pl, "source_code": src, "period": per, "quantity": offer["quantity"], "price": row["price"], "place_by": by or "",
                     "reason": reason, "entered_by": who, "entered_at": row["requested_at"], "by_agent": "true" if reviews.is_agent(who) else "false", "kind": "purchase"}], who)
    checks.append({"check": "written for the ERP", "ok": True, "says": f"{ref}: {offer['quantity']:,.0f} {row['unit']} of {row['material_name']} at {row['plant_name']}, "
                                                                     f"needed in {row['needed_in']}, place by {by or '—'} — {path.name}"})
    return checks, True, {**row, "file": str(path)}


def not_coming(who: str, ref: str) -> tuple[list[dict], bool]:
    """Its owner marks a request refused or dropped: what is sent on it may be asked for again."""
    from . import reads, reviews
    r = requests_all(None).get(ref)
    checks = [{"check": "a request sent", "ok": bool(r), "says": ref if r else f"no request {ref}"}]
    if r and (r.get("kind") or "purchase") == "contract":
        checks += [reads.entering(who, CFACT),
                   {"check": "not marked already", "ok": not r["not_coming"], "says": "marked not coming before" if r["not_coming"] else "asked for, no contract yet"}]
    elif r:
        checks += [reads.entering(who, FACT, r["plant_code"]),
                   {"check": "not marked already", "ok": not r["not_coming"], "says": "marked not coming before" if r["not_coming"] else "sent, no order yet" if not answered(W.pushed_links()).get(ref) else "it has an order"}]
    placed = receipts.judge(checks)
    if placed:
        at = dt.datetime.now()
        REQUESTS.place([{"act_id": f"SRQ-{at.strftime('%Y%m%d-%H%M%S-%f')}", "act": "not_coming", "request_ref": ref, "version_id": r["version_id"],
                         "input_code": r["input_code"], "plant_code": r["plant_code"], "source_code": r["source_code"], "period": r["period"],
                         "entered_by": who, "entered_at": at.isoformat(timespec="seconds"), "by_agent": "true" if reviews.is_agent(who) else "false"}], who)
    return checks, placed


def take_back(who: str, ref: str) -> tuple[list[dict], bool]:
    """Whoever may mark a request not coming takes that back — the ERP holds it after all: a further act on the record, and
    the request counts as open again. Nothing is removed."""
    from . import reads, reviews
    reqs = requests_all(None)
    r = reqs.get(ref)
    checks = [{"check": "a request sent", "ok": bool(r), "says": ref if r else f"no request {ref}"}]
    if r and (r.get("kind") or "purchase") == "contract":
        checks += [reads.entering(who, CFACT),
                   {"check": "marked not coming", "ok": bool(r["not_coming"]), "says": f"marked not coming by {r['not_coming']['by']}" if r["not_coming"] else "it is not marked not coming"}]
    elif r:
        reqs = {k: x for k, x in reqs.items() if (x.get("kind") or "purchase") == "purchase"}
        twin = [x for k, x in reqs.items() if k != ref and _cell(x) == _cell(r) and not x["not_coming"] and not answered(W.pushed_links()).get(k)]
        checks += [reads.entering(who, FACT, r["plant_code"]),
                   {"check": "marked not coming", "ok": bool(r["not_coming"]), "says": f"marked not coming by {r['not_coming']['by']}" if r["not_coming"] else "it is not marked not coming"}]
        if twin:
            checks.append({"check": "asked for again since", "ok": True, "flag": True,
                           "says": "also open on the same material, plant, source and period: " + ", ".join(f"{x['request_ref']} ({x['quantity']:,.0f})" for x in twin)
                                   + " — if the ERP holds only one, mark the other not coming"})
    placed = receipts.judge(checks)
    if placed:
        at = dt.datetime.now()
        REQUESTS.place([{"act_id": f"SRQ-{at.strftime('%Y%m%d-%H%M%S-%f')}", "act": "take_back", "request_ref": ref, "version_id": r["version_id"],
                         "input_code": r["input_code"], "plant_code": r["plant_code"], "source_code": r["source_code"], "period": r["period"],
                         "entered_by": who, "entered_at": at.isoformat(timespec="seconds"), "by_agent": "true" if reviews.is_agent(who) else "false"}], who)
    return checks, placed


# ── the tie-out: one list ─────────────────────────────────────────────────────────────────────────────────────────────────

def tie_out(orders: list[dict], said: dict, reqs: dict[str, dict], plants: set[str], planned_now, to_send: list[dict] | None = None,
            main: dict | None = None) -> list[dict]:
    """The list, one table. `orders` — the order lines standing in the plan read, at `plants`; `said` — the links said;
    `planned_now(cell)` — the planned amount now on a material, plant, source and period, with how it stands; `to_send` — what
    can be sent, where the reader may; `main` — each order line as it stands in the main plan, where the reader pushes them."""
    reg = _sources()
    market = lambda src: not src or (reg.get(src) or {}).get("kind") == "market"
    has = answered(said)
    for o in orders:                                  # the lines in the plan read, whatever the warehouse holds yet
        ln = link_of(o, said)
        if ln.get("link") and ln["link"] != W.NO_REQUEST and not any(x["order_no"] == o["order_no"] and x["line_no"] == o["line_no"] for x in has.get(ln["link"], [])):
            has.setdefault(ln["link"], []).append(o)
    rows: list[dict] = []
    read: dict = {}

    def in_main(o: dict) -> str | None:
        if main is None:
            return None
        t = main.get((o["order_no"], o["line_no"]))
        return "new" if not t else "as pushed" if abs(_num(t["quantity"]) - _num(o["quantity"])) < EPS and t["period"] == o["period"] else "changed"

    groups: dict[tuple, list[dict]] = {}
    for o in orders:
        if o["plant_code"] not in plants:
            continue
        if not market(o.get("source_code")):
            groups.setdefault((o.get("source_code") or "", o["plant_code"], o["period"]), []).append(o)
            continue
        ln = link_of(o, said)
        cell = (o["input_code"], o["plant_code"], o.get("source_code") or "", o["period"])
        pn = planned_now(cell)
        r = reqs.get(ln.get("link") or "")
        row = {"kind": "order", "order_no": o["order_no"], "line_no": o["line_no"], "orders": [o], "input_code": o["input_code"], "plant_code": o["plant_code"],
               "source_code": o.get("source_code") or "", "supplier": o.get("supplier"), "period": o["period"], "ordered": _num(o["quantity"]),
               "delivered": o.get("delivered"), "planned": pn, "link": ln, "request": r, "in_main": in_main(o), "diff": [],
               "counts_both": still_both(r, has.get(r["request_ref"], []) if r else [], said, _num((pn or {}).get("quantity")), read)}
        if r:
            total = sum(_num(x["quantity"]) for x in has.get(r["request_ref"], []))
            if abs(total - r["quantity"]) > EPS:
                row["diff"].append(f"{total - r['quantity']:+,.0f} on what was sent" + (" (with its other orders)" if len(has.get(r['request_ref'], [])) > 1 else ""))
            if o["period"] != r["period"]:
                row["diff"].append(f"period {r['period'].replace('P', ' P', 1)} → {o['period'].replace('P', ' P', 1)}")
            if (o.get("source_code") or "") != (r.get("source_code") or ""):
                row["diff"].append(f"source {r.get('source_code') or 'none'} → {o.get('source_code') or 'none'}")
            row["tie"] = "differently" if row["diff"] else "as_sent"
            row["reason"] = r.get("reason")
        else:
            row["tie"] = "never_sent"
            row["reason"] = ln.get("link_reason") if ln.get("link") == W.NO_REQUEST else None
            if ln.get("link") and ln["link"] != W.NO_REQUEST:
                row["diff"].append(f"answers {ln['link']}, which is not on record")
        rows.append(row)
    for (src, pl, per), os_ in sorted(groups.items()):
        ins = {in_main(o) for o in os_} - {None}
        rows.append({"kind": "contract", "orders": os_, "input_code": os_[0]["input_code"], "plant_code": pl, "source_code": src, "supplier": os_[0].get("supplier"),
                     "period": per, "ordered": sum(_num(o["quantity"]) for o in os_), "planned": planned_now((os_[0]["input_code"], pl, src, per)),
                     "tie": "drawn", "diff": [], "reason": None, "link": None, "request": None, "counts_both": False,
                     "in_main": None if not ins else "as pushed" if ins == {"as pushed"} else "new" if ins == {"new"} else "changed"})
    for ref, r in sorted(reqs.items()):
        if r["plant_code"] not in plants or has.get(ref):
            continue
        cell = _cell(r)
        pn = planned_now(cell)
        diff = []
        if pn is not None and abs(_num(pn.get("quantity")) - r["quantity"]) > EPS:
            diff.append(f"planned now {_num(pn.get('quantity')) - r['quantity']:+,.0f} on what was sent")
        rows.append({"kind": "request", "orders": [], "input_code": r["input_code"], "plant_code": r["plant_code"], "source_code": r.get("source_code") or "",
                     "supplier": (reg.get(r.get("source_code") or "") or {}).get("supplier"), "period": r["period"], "ordered": None, "planned": pn,
                     "request": r, "tie": "not_coming" if r["not_coming"] else "sent", "diff": diff, "reason": r.get("reason"), "link": None,
                     "in_main": None, "counts_both": False})
    for x in to_send or []:
        cell = (x["input_code"], x["plant_code"], x["source_code"], x["period"])
        rows.append({"kind": "to_send", "orders": [], "input_code": x["input_code"], "plant_code": x["plant_code"], "source_code": x["source_code"],
                     "supplier": (reg.get(x["source_code"]) or {}).get("supplier"), "period": x["period"], "ordered": None, "planned": planned_now(cell),
                     "to_send": x, "request": None, "tie": "held" if x.get("held") == "ordered" else "to_send", "diff": [], "reason": None, "link": None,
                     "in_main": None, "counts_both": False})
    order = list(TIE)
    rows.sort(key=lambda r: (order.index(r["tie"]), r["input_code"], r["plant_code"], r["period"], r.get("order_no") or ""))
    return rows


def filtered(rows: list[dict], args) -> tuple[list[dict], dict]:
    """The list under its filters — how it ties out, the material, the plant — each a filter of its own."""
    f = {"tie": args.get("tie") or "", "material": args.get("material") or "", "plant": args.get("plant") or ""}
    out = [r for r in rows if (not f["tie"] or r["tie"] == f["tie"]) and (not f["material"] or r["input_code"] == f["material"])
           and (not f["plant"] or r["plant_code"] == f["plant"])]
    return out, f


# One table for both pages: actions first where the reader may act (My plan), none on the reading from the main plan.
TABLE = """{% macro tie_table(rows, all_rows, f, acts, anchor, keep) %}
<form class="row filters" method="get" action="{{ request.path }}#{{ anchor }}">{% for k, v in keep.items() %}<input type="hidden" name="{{ k }}" value="{{ v }}">{% endfor %}
<label class="small">How it ties out <select name="tie" onchange="this.form.submit()"><option value="">all</option>{% for k, w in tie_said.items() %}<option value="{{ k }}" {{ 'selected' if f.tie == k }}>{{ w }} ({{ all_rows|selectattr('tie', 'equalto', k)|list|length }})</option>{% endfor %}</select></label>
<label class="small">{{ dim('material', 'material') }} <select name="material" onchange="this.form.submit()"><option value="">all</option>{% for m in all_rows|map(attribute='input_code')|unique|sort %}<option value="{{ m }}" {{ 'selected' if f.material == m }}>{{ names.get(m, m) }}</option>{% endfor %}</select></label>
<label class="small">{{ dim('site', 'plant') }} <select name="plant" onchange="this.form.submit()"><option value="">all</option>{% for pl in all_rows|map(attribute='plant_code')|unique|sort %}<option value="{{ pl }}" {{ 'selected' if f.plant == pl }}>{{ plants.get(pl, pl) }}</option>{% endfor %}</select></label>
<noscript><button class="act">Show</button></noscript></form>
<table class="tie"><thead><tr>{% if acts %}<th></th>{% endif %}<th>How it ties out</th><th>Order</th><th>{{ dim('material', 'material') }}</th><th>{{ dim('site', 'plant') }}</th><th>Source</th><th>{{ dim('period', 'period') }}</th><th class="n">Sent</th><th class="n">Ordered</th><th class="n">Planned now</th><th>Difference</th><th>Why bought</th>{% if keep.purchasing is defined %}<th>In the main plan</th>{% endif %}</tr></thead><tbody>
{% for r in rows %}<tr>
{% if acts %}<td class="acts">{% if r.kind == 'to_send' and r.to_send.held %}{% if r.lower %}<a class="button act" href="{{ r.lower }}">Lower</a>{% endif %}
{% elif r.kind == 'to_send' and r.may_send %}<form class="inline" method="post" action="{{ url_for('plan.supply_request_send') }}"><input type="hidden" name="cell" value="{{ r.input_code }}|{{ r.plant_code }}|{{ r.source_code }}|{{ r.period }}"><input type="hidden" name="back" value="{{ back }}"><select name="reason" required><option value="">why…</option>{% for k, w in reasons.items() %}<option value="{{ k }}">{{ w }}</option>{% endfor %}</select> <button class="act">Send</button></form>
{% elif r.kind == 'order' %}{% if r.may_link %}<details><summary class="button act">Link</summary><form method="post" action="{{ url_for('plan.supply_order_link') }}"><input type="hidden" name="order" value="{{ r.order_no }}|{{ r.line_no }}"><input type="hidden" name="back" value="{{ back }}">
<select name="link">{% for x in r.choices %}<option value="{{ x.request_ref }}" {{ 'selected' if r.link.link == x.request_ref }}>answers {{ x.request_ref }} — {{ '{:,.0f}'.format(x.quantity) }} in {{ per(x.period) }}</option>{% endfor %}<option value="none" {{ 'selected' if r.link.link == 'none' }}>answers no request</option></select>
<select name="reason"><option value="">why bought, if no request…</option>{% for k, w in reasons.items() %}<option value="{{ k }}" {{ 'selected' if r.link.link_reason == k }}>{{ w }}</option>{% endfor %}</select> <button class="act">Say</button></form></details>{% endif %}{% if r.lower %}<a class="button act" href="{{ r.lower }}">Lower</a>{% endif %}
{% elif r.kind == 'request' and r.tie == 'sent' and r.may_send %}<form class="inline" method="post" action="{{ url_for('plan.supply_request_not_coming') }}"><input type="hidden" name="ref" value="{{ r.request.request_ref }}"><input type="hidden" name="back" value="{{ back }}"><button class="act" title="the ERP refused or dropped it: what was sent may be asked for again">Not coming</button></form>{% if r.lower %} <a class="button act" href="{{ r.lower }}">Lower</a>{% endif %}
{% elif r.kind == 'request' and r.tie == 'not_coming' and r.may_send %}<form class="inline" method="post" action="{{ url_for('plan.supply_request_take_back') }}"><input type="hidden" name="ref" value="{{ r.request.request_ref }}"><input type="hidden" name="back" value="{{ back }}"><button class="act" title="the ERP holds it after all: it counts as sent again">Take back</button></form>{% endif %}</td>{% endif %}
<td><b>{{ tie_said[r.tie] }}</b>{% if r.kind == 'order' and r.link.link %}<div class="small muted">{% if r.link.by_reference %}by the reference on the order{% elif r.link.own %}said by you{% if not r.link_pushed %} — goes with the next push{% endif %}{% else %}said by {{ r.link.linked_by }}{% endif %}</div>{% endif %}</td>
<td class="small">{% if r.kind == 'contract' %}{% for o in r.orders %}{{ o.order_no }}/{{ o.line_no }}{{ ', ' if not loop.last }}{% endfor %}<div class="muted">{{ r.orders|length }} call-off{{ '' if r.orders|length == 1 else 's' }}</div>{% elif r.orders %}{{ r.order_no }}/{{ r.line_no }}{% if r.delivered %}<div class="muted">delivered</div>{% endif %}{% elif r.request %}<span class="muted">none</span>{% endif %}</td>
<td>{{ names.get(r.input_code, r.input_code) }}</td><td>{{ plants.get(r.plant_code, r.plant_code) }}</td>
<td class="small">{{ r.supplier or '' }}<div class="muted">{{ r.source_code or 'open market' }}</div></td><td>{{ per(r.period) }}</td>
<td class="n">{% if r.request %}{{ '{:,.0f}'.format(r.request.quantity) }}<div class="small muted">{{ r.request.request_ref }} · {{ when(r.request.entered_at) }} by {{ r.request.entered_by }} · from {{ r.request.version_id|plan }}{% if r.request.period != r.period %} · for {{ per(r.request.period) }}{% endif %}{% if r.request.not_coming %} · marked not coming by {{ r.request.not_coming.by }}{% elif r.request.taken_back %} · not coming taken back by {{ r.request.taken_back.by }}{% endif %}</div>{% elif r.to_send %}<span class="muted">{{ 'held' if r.to_send.held else 'to send' }}</span> {{ '{:,.0f}'.format(r.to_send.quantity) }}<div class="small muted">pushed in {{ r.to_send.version|plan }}: {{ '{:,.0f}'.format(r.to_send.planned) }}{% if r.to_send.sent_open %}, {{ '{:,.0f}'.format(r.to_send.sent_open) }} sent with no order yet{% endif %}</div>{% else %}<span class="muted">—</span>{% endif %}</td>
<td class="n">{{ '{:,.0f}'.format(r.ordered) if r.ordered is not none else '' }}</td>
<td class="n">{% if r.planned %}{{ '{:,.0f}'.format(r.planned.quantity) }}{% if r.planned.said %}<div class="small muted">{{ r.planned.said }}</div>{% endif %}{% else %}<span class="muted">—</span>{% endif %}</td>
<td class="small">{{ r.diff|join('; ') }}{% if r.counts_both %}<div class="warn-text">the balance counts this order and the planned amount both until you lower it</div>{% endif %}{% if r.to_send and r.to_send.held == 'ordered' %}<div class="warn-text">an order has come in on {{ r.to_send.ordered_on }}, sent on this; the planned amount is as it was then — lower it and push before more is asked for</div>{% elif r.to_send and r.to_send.held == 'late' %}<div class="warn-text">inside the source's lead time — it would have to be placed by {{ r.to_send.place_by }}, and the plan stands at {{ r.to_send.position_at }}</div>{% elif r.to_send and r.to_send.place_by %}<div class="muted">place by {{ r.to_send.place_by }}</div>{% endif %}</td>
<td class="small">{{ reasons.get(r.reason, r.reason or '') }}</td>
{% if keep.purchasing is defined %}<td class="small">{% if r.in_main == 'new' %}<b>new</b>{% elif r.in_main == 'changed' %}<b>changed</b>{% elif r.in_main %}{{ r.in_main }}{% else %}<span class="muted">—</span>{% endif %}</td>{% endif %}
</tr>{% else %}<tr><td colspan="13" class="muted">Nothing under these filters.</td></tr>{% endfor %}
</tbody></table>
<style>table.tie td{vertical-align:top} table.tie details summary{list-style:none;cursor:pointer;display:inline-block} table.tie details[open] form{margin-top:.4rem;display:flex;flex-wrap:wrap;gap:.3rem}
table.tie td.acts{white-space:nowrap} .warn-text{font-weight:600} form.filters{gap:1rem;margin:.4rem 0 .6rem}</style>
{% endmacro %}"""


def common() -> dict:
    """What both pages give the table."""
    from .purchases import per, when
    return {"tie_said": TIE, "reasons": REASONS, "per": per, "when": when,
            "plants": {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")},
            "names": {r["material_code"]: r["material_name"] for r in q("select material_code, material_name from dims.dim_input_material")}}


def main_plan_rows(version: str) -> list[dict]:
    """The list as the main plan reads it: the orders standing there, the links pushed, every request, and what can be sent
    from it if it is the plan everyone works in. Read only."""
    try:
        orders = q("select * from plan.scheduled_receipt where version_id = ?", version)
    except Busy:
        raise
    except Exception:                                 # noqa: BLE001 — a warehouse before the orders stood by plan
        orders = []
    said = W.pushed_links()
    reqs = requests_all()
    both = planned_in(version, None)
    plants = {r["plant_code"] for r in q("select distinct plant_code from dims.ref_key_material")}

    def planned_now(cell):
        x = both.get(cell)
        return None if x is None else {"quantity": x, "said": "pushed"}
    to_send = [{**x, "version": version} for x in sendable(version, reqs, said)] if version == working_scenario() else []
    return tie_out(orders, said, reqs, plants, planned_now, to_send)


PAGE = TABLE + """<h1>Orders against plan<small>{{ version|planfull }} · each order tied back to the plan, and each request sent to the ERP · read only</small></h1>
<div class="cards">{% for k, w in tie_said.items() %}<div class="card stat"><span>{{ w|capitalize }}</span><b>{{ all_rows|selectattr('tie', 'equalto', k)|list|length }}</b></div>{% endfor %}</div>
{% if not working %}<p class="hint">Requests go to the ERP from {{ working_id|planfull if working_id else 'the plan everyone works in' }} only; this plan shows what was sent from any plan, and nothing to send.</p>{% endif %}
{{ tie_table(rows, all_rows, f, False, 'list', keep) }}
<p class="hint" id="list">Open-market orders show a line each; orders on a contract show one line for each contract, plant and period, and need nothing from the planner. A request is kept as it was sent — the quantity, the period, when, by whom and from which plan — whichever plan is open now. What an order answers is said by whoever plans with the orders at its plant, and goes into the plan when they push the orders; until someone says, the reference the order came with says it. Nothing is netted: the planned amount stays as the planner left it, and until they lower it the balance counts the order and the plan both. Requests are sent and orders linked on My plan.</p>"""


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    from . import reads

    @bp.get("/supply/orders")
    def orders_against_plan():
        try:
            version = ctx_fn().get("version") or reads.default_version()
            rows = main_plan_rows(version) if version else []
            shown, f = filtered(rows, request.args)
            w = working_scenario()
            return page(PAGE, title="Orders against plan", active="orders_against_plan", width="1280px", version=version, rows=shown, all_rows=rows, f=f,
                        keep={}, back="", working=version == w, working_id=w, **common())
        except Busy as e:
            return busy("Orders against plan", e)


# ── a request for a contract: an anticipated source, sent (ambiguity #400) ───────────────────────────────────────────────────

# how a source ties out to what was asked of the ERP, a column and a filter on Sources of supply, in the order the filter lists them
SOURCE_TIE = {"not_asked": "not asked for", "asked": "asked for, no contract yet", "as_asked": "agreed as asked", "differently": "agreed differently",
              "not_coming": "not coming"}
# the file for a contract: one value a row — what it is (a term, where it delivers, a field of a crop, an amount planned), the item
# it belongs to, the plant and period where it has one, the attribute, the value
CONTRACT_FILE_COLUMNS = ["reference", "source", "what", "item", "plant", "period", "attribute", "value", "requested_by", "requested_at", "position_at"]
SAID = {"contract_name": "name", "input_code": "material", "term_from": "from", "term_through": "through", "price_index": "moving with",
        "minimum_quantity": "at least a year", "maximum_quantity": "at most a year", "period_limit": "at most a period", "region": "grown in",
        "yield_per_hectare": "yield a hectare"}


def _fmt(x) -> str:
    if x in (None, "", "bad"):
        return ""
    try:
        return f"{float(x):g}"
    except (TypeError, ValueError):
        return str(x)


def contract_requests() -> dict[str, dict]:
    """Every request for a contract, by reference, with what it sent and the request that replaced it, if any (#400 (c))."""
    import json
    reqs = requests_all("contract")
    for r in sorted(reqs.values(), key=lambda r: str(r.get("entered_at"))):
        old = reqs.get(r.get("replaces") or "")
        if old:
            old["replaced_by"] = r["request_ref"]
        try:
            r["terms"] = json.loads(r.get("sent") or "{}")
        except ValueError:
            r["terms"] = {}
    return reqs


def standing_request(code: str, reqs: dict[str, dict]) -> dict | None:
    """The one request standing on a source: the latest sent on it and not replaced, marked not coming or not."""
    on = [r for r in reqs.values() if r.get("source_code") == code and not r.get("replaced_by")]
    return max(on, key=lambda r: str(r.get("entered_at")), default=None)


def resolve_ref(ct: dict, reqs: dict[str, dict], named: set[str]) -> str:
    """The reference an ERP contract given as `open` takes (a story's row, #400 (g), as an order does, #391 (h)): the oldest
    request for a contract standing at the same material with a plant in common, not marked not coming, that no other contract
    names. None standing: it carries none, and is matched as any other."""
    pls = {x for x in (ct.get("plants") or "").split(",") if x}
    can = [r for r in reqs.values() if not r.get("replaced_by") and not r["not_coming"] and r.get("input_code") == ct.get("input_code")
           and pls & {x for x in (r.get("plant_code") or "").split(",") if x} and r["request_ref"] not in named]
    return min(can, key=lambda r: str(r.get("entered_at")))["request_ref"] if can else ""


def what_is_sent(src: dict, lines: list[dict], held_by: dict[str, str]) -> dict:
    """What a request for a contract carries of its source (#400 (a)): each attribute the world declares the ERP's that the
    source's kind has, where it delivers, and for a crop its fields. Planning's attributes and the crop's estimate are not sent."""
    from .contracts import FOR_KIND
    kind = src.get("kind") or ""
    erp = [k for k, h in held_by.items() if h == "erp" and k != "plants" and (k in FOR_KIND.get(kind, set()) or k in ("input_code", "kind"))]
    deliver = {x["plant_code"]: _fmt(x.get("area") if kind == "seasonal" else x.get("call_off_quantity")) for x in lines if x["contract_code"] == src["contract_code"]}
    fields = []
    if kind == "seasonal":
        try:
            els = q("select element_code, variety, region, plant_code, area from dims.contract_element where contract_code = ? order by element_code", src["contract_code"])
        except Busy:
            raise
        except Exception:                             # noqa: BLE001 — a warehouse before the fields
            els = []
        fields = [{"element": e["element_code"], "variety": e.get("variety") or "", "region": e.get("region") or "", "plant": e["plant_code"], "area": _fmt(e.get("area"))}
                  for e in els] or [{"element": f"{src['contract_code']}-{pl}", "variety": "", "region": src.get("region") or "", "plant": pl, "area": a}
                                    for pl, a in sorted(deliver.items())]       # a crop with no field of its own: one a line, its plant's hectares (#304 (a))
    return {"terms": {k: _fmt(src.get(k)) for k in sorted(erp)}, "delivers": {pl: deliver[pl] for pl in sorted(deliver)} if "plants" in held_by else {}, "fields": fields}


def _same(a: str, b: str) -> bool:
    """Two values the same — a figure left empty is none of it, as a minimum not given is none."""
    a, b = (a or "").strip() or "0" if _numeric(a, b) else a, (b or "").strip() or "0" if _numeric(a, b) else b
    try:
        return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        return (a or "").strip().lower() == (b or "").strip().lower()


def _numeric(*xs) -> bool:
    """Whether the values given that are not empty are all figures, and at least one is."""
    vs = [str(x).strip() for x in xs if str(x or "").strip()]
    try:
        return bool(vs) and all(float(v) == float(v) for v in vs)
    except ValueError:
        return False


def differs(sent: dict, now: dict) -> list[str]:
    """Each attribute the ERP holds that differs between what was sent and the source now, from what to what (#400 (e), as
    #334 (g) says it)."""
    out = [f"{SAID.get(k, k.replace('_', ' '))} {v or '—'} → {now['terms'].get(k) or '—'}" for k, v in (sent.get("terms") or {}).items()
           if k in now["terms"] and not _same(v, now["terms"].get(k, ""))]
    a, b = sent.get("delivers") or {}, now.get("delivers") or {}
    for pl in sorted(set(a) | set(b)):
        if pl not in b:
            out.append(f"{pl}: not delivered to")
        elif pl not in a:
            out.append(f"{pl}: delivered to, {b[pl] or '—'}")
        elif not _same(a[pl], b[pl]):
            out.append(f"{pl} {a[pl] or '—'} → {b[pl] or '—'}")
    return out


def source_ties(contracts: list[dict], lines: list[dict], prov: list[dict], held_by: dict[str, str], reqs: dict[str, dict] | None = None) -> dict[str, dict]:
    """How each source ties out to what was asked of the ERP (#400 (e)): an anticipated source never sent, sent and waiting, or
    not coming; an agreed one that succeeds a source a request was sent on, agreed as asked or differently. An agreed source
    that answers no request has nothing to say."""
    reqs = contract_requests() if reqs is None else reqs
    succ: dict[str, list[str]] = {}
    for r in prov:
        if r.get("state") == "succeeded" and r.get("successor_id"):
            succ.setdefault(r["successor_id"], []).append(r["provisional_id"])
    out: dict[str, dict] = {}
    for ct in contracts:
        code = ct["contract_code"]
        if ct.get("state") == "anticipated":
            r = standing_request(code, reqs)
            if not r:
                out[code] = {"tie": "not_asked", "request": None, "diff": []}
            else:
                out[code] = {"tie": "not_coming" if r["not_coming"] else "asked", "request": r,
                             "diff": differs(r["terms"], what_is_sent(ct, lines, held_by))}       # changed on the source since it was sent
        elif ct.get("state") == "agreed":
            rs = [x for x in (standing_request(a, reqs) for a in succ.get(code, [])) if x and not x["not_coming"]]
            if rs:
                r = max(rs, key=lambda x: str(x.get("entered_at")))
                d = differs(r["terms"], what_is_sent(ct, lines, held_by))
                out[code] = {"tie": "differently" if d else "as_asked", "request": r, "diff": d}
    return out


def send_contract(who: str, code: str) -> tuple[list[dict], bool, dict | None]:
    """A request for a contract (#400): an anticipated source sent, with what the main plan's working scenario plans on it by
    plant and period. One request stands open a source; sending again names the one it replaces. Moves no figure."""
    import json
    from . import reads, reviews
    from .contracts import holders, on_file
    contracts, lines, _ = on_file()
    src = next((c for c in contracts if c["contract_code"] == code), None)
    reqs = contract_requests()
    was = standing_request(code, reqs)
    working = working_scenario()
    checks = [reads.entering(who, CFACT),
              {"check": "sent by a person", "ok": not reviews.is_agent(who) or reviews.agent_may("send"),
               "says": "an agent may not send a request" if reviews.is_agent(who) else f"sent by {who}"},
              {"check": "a source procurement expects", "ok": bool(src) and src.get("state") == "anticipated",
               "says": f"{code}, anticipated" if src and src.get("state") == "anticipated"
                       else f"{code} is the ERP's already" if src and src.get("state") == "agreed"
                       else f"{code} is the open market — a purchase there is asked for from My plan" if src and src.get("kind") == "market"
                       else f"{code or 'no source'} is not a source procurement keeps — a planner's sketch is taken on first"}]
    if was:
        checks.append({"check": "asked for before", "ok": True, "flag": True,
                       "says": f"replaces {was['request_ref']}, sent {reads.shown(was.get('entered_at'))[:10]} by {was.get('entered_by')}" + (" and marked not coming" if was["not_coming"] else "")})
    placed = receipts.judge(checks)
    if not placed:
        return checks, False, None
    sent = what_is_sent(src, lines, holders())
    planned = sorted((k[1], k[3], x) for k, x in planned_in(working, None).items() if k[2] == code) if working else []
    at = dt.datetime.now()
    day = at.strftime("%y%m%d")
    ref = f"RQ-{day}-{1 + sum(1 for x in requests_all(None) if x.startswith(f'RQ-{day}-')):03d}"
    pos = _position(working) or ""
    base = {"reference": ref, "source": code, "requested_by": who, "requested_at": at.isoformat(timespec="seconds"), "position_at": pos}
    rows = [{**base, "what": "term", "attribute": k, "value": v} for k, v in sent["terms"].items()]
    rows += [{**base, "what": "delivers to", "plant": pl, "attribute": "hectares" if src["kind"] == "seasonal" else "call-off a period", "value": v} for pl, v in sent["delivers"].items()]
    rows += [{**base, "what": "field", "item": f["element"], "plant": f["plant"], "attribute": a, "value": f[a]} for f in sent["fields"] for a in ("variety", "region", "area")]
    rows += [{**base, "what": "planned", "plant": pl, "period": per, "attribute": "quantity", "value": _fmt(x)} for pl, per, x in planned] \
        or [{**base, "what": "planned", "attribute": "quantity", "value": "nothing is planned on it yet"}]
    _outbox().mkdir(parents=True, exist_ok=True)
    path = _outbox() / f"{ref}.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CONTRACT_FILE_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    REQUESTS.place([{"act_id": f"SRQ-{at.strftime('%Y%m%d-%H%M%S-%f')}", "act": "send", "request_ref": ref, "version_id": working or "", "input_code": src["input_code"],
                     "plant_code": src.get("plants") or "", "source_code": code, "period": "", "quantity": _fmt(sum(x for _, _, x in planned)), "price": sent["terms"].get("price", ""),
                     "place_by": "", "reason": "", "entered_by": who, "entered_at": base["requested_at"], "by_agent": "false", "kind": "contract",
                     "replaces": was["request_ref"] if was else "", "sent": json.dumps(sent)}], who)
    checks.append({"check": "written for the ERP", "ok": True,
                   "says": f"{ref}: {src.get('contract_name') or code} — {len(sent['terms'])} terms, {len(sent['delivers'])} plant{'s' if len(sent['delivers']) != 1 else ''}"
                           + (f", {len(sent['fields'])} field{'s' if len(sent['fields']) != 1 else ''}" if sent["fields"] else "")
                           + (f", {len(planned)} amounts planned" if planned else ", nothing planned on it yet") + f" — {path.name}"})
    return checks, True, {"reference": ref, "file": str(path)}
