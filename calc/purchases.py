"""The material balance (DEC-20261116-04, DEC-20261120-02 point 7): for each key raw material at a plant, period by
period, a movement table — opening, arrivals from transit, consumption, contracted receipts, additional receipts, closing — in volume, value
and cost basis. The model (models/plan/material_stock.py) and the face's pages call the same function, so the page and
the run never disagree.

Each row has one source (DEC-20261120-02 point 1):
  opening              the ERP at the actuals cutoff in the first plan period (a declared stand-in here); after it, the
                       period before's closing
  consumption          the planned requirement (plan.planned_requirement, ambiguity #387): what production is planned to
                       draw, as its owner holds it — the production plan through the bill (plan.material_requirement) until
                       its owner adjusts or pushes it — valued at the opening cost basis, the opening value ÷ the opening volume
  at policy            the same balance worked a second time from the calculated requirement, for one reading only: the
                       closing at policy, shown beside the planned closing for reference (#387 (h))
  contracted receipts  the ERP's contracted receipts (a declared stand-in here), at the contract's price
  additional receipts  procurement's: what a buyer typed and nothing else (DEC-20261124-02) — the balance buys nothing
                       of its own; at the price in force unless a price is typed
  transfers            between plants: a quantity of the material leaving one plant and arriving at another in the same
                       period — one act, shown on both balances, out below zero and in above. It leaves at the sending
                       plant's opening cost basis, as consumption does, and arrives at the same value: moving stock makes
                       no cost. Nothing is valued for freight and there is no time in transit
  from transit         stock owned and on its way when the plan opens (title passed, or sent from another plant), in the
                       period it arrives, at the opening's cost (a declared stand-in, ambiguity #283)
  closing              calculated: opening + from transit − consumption + contracted + additional + transfers, volume and value; its cost
                       basis the closing value ÷ the closing volume

The balance does not buy; it alerts (DEC-20261124-02). A closing is marked
  short        below zero
  below cover  below the declared cover — that many periods of the average requirement ahead, over the next
               COVER_AHEAD periods, always forward (a contract or spot material; a campaign material has no cover
               between its windows)
No layers, no batches."""
from __future__ import annotations

from typing import Iterable

SOURCES = ("contract", "spot", "campaign")
COVER_AHEAD = 3              # the periods ahead whose average requirement a cover is counted in


def blocks(periods: list[str], window: set[str]) -> list[list[str]]:
    """The runs of consecutive periods inside the campaign window, in order."""
    out, cur = [], []
    for p in periods:
        if p in window:
            cur.append(p)
        elif cur:
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return out


GRADES = ("on_hand", "confirmed", "firm", "indicative", "speculative")     # most certain first (ambiguity #300, #303 (f))


def plan(periods: list[str], requirement: dict[str, float], price: dict[str, float | None], source: str, cover: float,
         opening_quantity: float, opening_cost: float, window: Iterable[str] = (), typed: dict[str, dict] | None = None,
         contracted: dict[str, dict] | None = None, moved: dict[str, dict] | None = None, transit: dict[str, float] | None = None,
         intake: dict[str, dict] | None = None, planned: dict[str, dict] | None = None, life: int | None = None,
         layers: list[tuple[int, float]] | None = None, made: dict[str, dict] | None = None, sold: dict[str, float] | None = None,
         days: dict[str, int] | None = None, taken: dict[str, float] | None = None) -> list[dict]:
    """One key material at one plant on one version: a row per period, in order. `requirement` and `price` (the price in
    force) by period. The receipts, most certain first (the movement schedule, ambiguity #303):
      `transit` by period — the stock in transit when the plan opened that arrives then, valued at `opening_cost`
      `contracted` by period — {"quantity", "price"}: the scheduled receipts, orders placed with the supplier
      `intake` by period — {"quantity", "price"}: a crop's expected intake
      `planned` by period — {"contract": [q, value], "market": [q, value], "grades": {grade: q}, "soft": {kind: bool}}:
                the planned purchases, by kind of source, each priced at its source
      `typed` by period — {"quantity", "price"}: a receipt with no source (a plan made before sources), bought on the open
                market at its price or the price in force
    `moved` by period — {"out": x, "in": y, "in_value": z} — the transfers to and from other plants. `life` — how many
    days the material keeps once received — 0, used in the period it arrives; None, unlimited (#307, #308 (a), #336 (a)); `made` by
    period — {"quantity", "value"}: receipts from own production, an intermediate made by the allocation of supply at its
    cost of making — the cost basis the material taken left its own balance at ÷ the yield + the conversion cost (#367 (e));
    `sold` by period — a quantity sold, leaving at the cost basis before life is counted; `taken` by period — a quantity
    taken into making, what the allocation gives a making bill of this material, leaving the same way, so the intermediate's
    cost of making reads the value it leaves at (#367 (e)); `layers` — the opening's days of
    life left at the close, [(days left, share)]; `days` — each period's length in days:
    each period's receipts are a layer arriving at the period's start with the material's full life, usage and transfers
    out take the layer with the least life left first, every layer loses the period's days at its end, and what is left of a
    layer at or below nil days is the excess perishable stock, which leaves the balance at the period's cost basis (#336)."""
    typed, contracted, moved, transit = typed or {}, contracted or {}, moved or {}, transit or {}
    intake, planned, made, sold, taken = intake or {}, planned or {}, made or {}, sold or {}, taken or {}
    window = set(window)
    req = {p: float(requirement.get(p) or 0.0) for p in periods}
    rows, oq, ov = [], float(opening_quantity or 0.0), float(opening_quantity or 0.0) * float(opening_cost or 0.0)
    full = float("inf") if life is None else float(life)               # days of life a receipt arrives with
    days = days or {}
    lay = [[float(a), oq * float(sh)] for a, sh in layers] if layers and oq > 1e-9 else ([[full, oq]] if oq > 1e-9 else [])
    pool = dict.fromkeys(GRADES, 0.0)
    pool["on_hand"] = max(oq, 0.0)
    for i, p in enumerate(periods):
        sq, sp = float((contracted.get(p) or {}).get("quantity") or 0.0), (contracted.get(p) or {}).get("price")
        iq, ip = float((intake.get(p) or {}).get("quantity") or 0.0), (intake.get(p) or {}).get("price")
        sp = None if sp is None else float(sp)
        ip = None if ip is None else float(ip)
        ahead = [req[x] for x in periods[i + 1:i + 1 + COVER_AHEAD]] or [req[p]]
        target = 0.0 if source == "campaign" else cover * sum(ahead) / len(ahead)      # the cover a closing is held against
        pr = price.get(p)
        t = typed.get(p) or {}
        q_typed, pr_typed = t.get("quantity") is not None, t.get("price") is not None
        lq = float(t["quantity"]) if q_typed else 0.0                   # a receipt with no source: the open market
        lp = float(t["price"]) if pr_typed else pr
        pl = planned.get(p) or {}
        pcq, pcv = (pl.get("contract") or (0.0, 0.0))
        bv = float(pl.get("breach") or 0.0)                              # a charge for ending a cycle under its minimum: a cost of purchases (#306 (c))
        pcv += bv
        pmq, pmv = (pl.get("market") or (0.0, 0.0))
        pmq, pmv = pmq + lq, pmv + (lq * lp if lp is not None else 0.0)
        cq, cv = sq + iq, (sq * sp if sp is not None else 0.0) + (iq * ip if ip is not None else 0.0)
        q, av = pcq + pmq, pcv + pmv
        # the opening cost basis; with nothing on hand, the period's scheduled or intake price, else the price in force
        basis = ov / oq if oq > 1e-9 else (cv / cq if cq > 1e-9 else pr)
        uq = req[p]
        uv = uq * basis if basis is not None else 0.0
        mv = moved.get(p) or {}
        tout, tin = float(mv.get("out") or 0.0), float(mv.get("in") or 0.0)
        toutv, tinv = (tout * basis if basis is not None else 0.0), float(mv.get("in_value") or 0.0)
        tq, tv = tin - tout, tinv - toutv
        xq = float(transit.get(p) or 0.0)
        xv = xq * float(opening_cost or 0.0)
        mq, mvv = float((made.get(p) or {}).get("quantity") or 0.0), float((made.get(p) or {}).get("value") or 0.0)
        sq_out = float(sold.get(p) or 0.0)
        sv_out = sq_out * basis if basis is not None else 0.0
        kq_out = float(taken.get(p) or 0.0)                              # taken into making: leaves as a sale does (#367 (e))
        kv_out = kq_out * basis if basis is not None else 0.0
        pre = oq + xq - uq + cq + q + tq + mq - sq_out - kq_out
        # days of life left: what arrives is one layer at full life, what leaves takes the least life left first (#336 (c), (d))
        inflow, out = xq + cq + q + tin + mq, uq + tout + sq_out + kq_out
        dlen = float(days.get(p) or 30)
        xs0 = _aged(lay, inflow, out - kq_out, pre + kq_out, full, life, dlen)[1] if kq_out > 1e-9 else None
        lay, xs = _aged(lay, inflow, out, pre, full, life, dlen)
        xsv = xs * basis if basis is not None else 0.0
        clq, clv = pre - xs, ov + xv - uv + cv + av + tv - xsv + mvv - sv_out - kv_out
        # the grades: receipts join their grade, what leaves takes the most certain first, so the closing rests on the least
        g = pl.get("grades") or {}
        pool["on_hand"] += tin
        pool["confirmed"] += xq + sq
        pool["firm"] += float(g.get("firm") or 0.0)
        pool["indicative"] += iq + float(g.get("indicative") or 0.0) + lq
        pool["speculative"] += float(g.get("speculative") or 0.0)
        pool["indicative"] += mq
        leave = uq + tout + xs + sq_out + kq_out
        for k in GRADES:
            take = min(pool[k], leave); pool[k] -= take; leave -= take
        if clq < 1e-9:
            pool = dict.fromkeys(GRADES, 0.0)
        soft = pl.get("soft") or {}
        rows.append({"period": p, "requirement": req[p], "opening_quantity": oq, "opening_value": ov, "opening_cost": basis,
                     "consumption_quantity": uq, "consumption_value": uv, "average_cost": basis,
                     "contracted_quantity": cq, "contracted_price": cv / cq if cq > 1e-9 else (sp if sp is not None else ip), "contracted_value": cv,
                     "scheduled_quantity": sq, "scheduled_value": sq * sp if sp is not None else 0.0, "intake_quantity": iq, "intake_value": iq * ip if ip is not None else 0.0,
                     "planned_contract_quantity": pcq, "planned_contract_value": pcv, "planned_market_quantity": pmq, "planned_market_value": pmv,
                     "additional_quantity": q, "additional_price": av / q if q > 1e-9 else lp, "additional_value": av, "cover_target": target,
                     "transit_quantity": xq, "transit_value": xv,
                     "transfer_in_quantity": tin, "transfer_out_quantity": tout, "transfer_quantity": tq, "transfer_value": tv,
                     "transfer_cost": (abs(tv / tq) if abs(tq) > 1e-9 else None) if (tin or tout) else None, "transfer_typed": bool(tin or tout),
                     "excess_quantity": xs, "excess_value": xsv, "breach_value": bv, "made_quantity": mq, "made_value": mvv, "sold_quantity": sq_out, "sold_value": sv_out, "taken_quantity": kq_out, "taken_value": kv_out, "excess_before_making": xs if xs0 is None else xs0,
                     "purchase_quantity": cq + q, "purchase_value": cv + av, "purchase_price": (cv + av) / (cq + q) if cq + q > 1e-9 else pr,
                     "closing_quantity": clq, "closing_value": clv, "closing_cost": clv / clq if clq > 1e-9 else None,
                     **{f"closing_{k}": pool[k] for k in GRADES},
                     "contract_soft": bool(soft.get("contract")), "market_soft": bool(soft.get("market")) or pmq > 1e-9,
                     "quantity_typed": q_typed, "price_typed": pr_typed, "typed_act": t.get("act_id"), "short": clq < -1e-9,
                     "below_cover": -1e-9 <= clq < target - 1e-9, "layers": [(l[0], l[1]) for l in lay]})
        oq, ov = clq, clv
        if life == 0:                                                   # used in the period it arrives: nothing carries, a short included (#308 (a))
            oq, ov, lay = 0.0, 0.0, []
    return rows


def _aged(lay: list[list[float]], inflow: float, out: float, pre: float, full: float, life: int | None, dlen: float) -> tuple[list, float]:
    """One period of the life layers: what arrives is a layer at full life, what leaves takes the least life left first, a
    shortfall carried is made good from the least life left, the period's days pass; returns the layers left and what ran
    out of life in the period (#336). The layers given are not changed."""
    lay = [l[:] for l in lay]
    if inflow > 1e-9:
        lay.append([full, inflow])
    lay.sort(key=lambda l: l[0])
    for l in lay:
        take = min(l[1], out); l[1] -= take; out -= take
    lay = [l for l in lay if l[1] > 1e-9]
    held, want = sum(l[1] for l in lay), max(pre, 0.0)
    for l in lay:                                                       # a shortfall carried is made good from the least life left
        if held <= want + 1e-9:
            break
        take = min(l[1], held - want); l[1] -= take; held -= take
    lay = [l for l in lay if l[1] > 1e-9]
    if held < want - 1e-9:
        lay.append([full, want - held])
    xs = 0.0
    for l in lay:                                                       # the period's days pass: a layer at or below nil ran out of life in it
        l[0] -= dlen
    if life is not None:
        xs = sum(l[1] for l in lay if l[0] <= 1e-9)
        lay = [l for l in lay if l[0] > 1e-9]
    return lay, xs


COLUMNS = ["version_id", "input_code", "plant_code", "period", "fiscal_year", "source", "requirement", "opening_quantity", "opening_value",
           "opening_cost", "transit_quantity", "transit_value", "policy_requirement", "policy_closing_quantity", "consumption_quantity", "consumption_value", "average_cost", "contracted_quantity", "contracted_price",
           "contracted_value", "scheduled_quantity", "scheduled_value", "intake_quantity", "intake_value", "planned_contract_quantity", "planned_contract_value",
           "planned_market_quantity", "planned_market_value", "additional_quantity", "additional_price", "additional_value",
           "transfer_in_quantity", "transfer_out_quantity", "transfer_quantity", "transfer_value", "transfer_cost", "cover_target",
           "excess_quantity", "excess_value", "breach_value", "made_quantity", "made_value", "sold_quantity", "sold_value", "taken_quantity", "taken_value", "purchase_quantity", "purchase_price", "purchase_value", "closing_quantity", "closing_value", "closing_cost",
           *[f"closing_{g}" for g in GRADES], "contract_soft", "market_soft", "quantity_typed", "price_typed", "transfer_typed", "typed_act", "short", "below_cover"]
TYPES = {c: "DOUBLE" for c in COLUMNS} | {"version_id": "TEXT", "input_code": "TEXT", "plant_code": "TEXT", "period": "TEXT", "fiscal_year": "INT",
                                          "source": "TEXT", "quantity_typed": "BOOLEAN", "price_typed": "BOOLEAN", "transfer_typed": "BOOLEAN", "contract_soft": "BOOLEAN", "market_soft": "BOOLEAN", "typed_act": "TEXT", "short": "BOOLEAN", "below_cover": "BOOLEAN"}
OPENING_MARGIN = 0.05        # a campaign material opens with what it needs until its window, and this much over
MONTHS = {"Jul": 1, "Aug": 2, "Sep": 3, "Oct": 4, "Nov": 5, "Dec": 6, "Jan": 7, "Feb": 8, "Mar": 9, "Apr": 10, "May": 11, "Jun": 12}


def window_periods(spec: str | None, fiscal_period: dict[str, int]) -> set[str]:
    """The periods inside an input's campaign window ('Feb-Apr'), by fiscal period, in every year the plan covers."""
    if not spec or "-" not in spec:
        return set()
    a, b = (MONTHS[x.strip()[:3]] for x in spec.split("-", 1))
    fps = set(range(a, b + 1)) if a <= b else set(range(a, 13)) | set(range(1, b + 1))
    return {p for p, fp in fiscal_period.items() if fp in fps}


def window_length(spec: str | None) -> int:
    """The periods in a campaign window ('Feb-Apr' → 3)."""
    return len(window_periods(spec, {str(i): i for i in range(1, 13)}))


def settle(run, moves: list[dict], passes: int = 40) -> list[dict]:
    """The balance with transfers between plants valued. A transfer arrives at the value it left at — the sending plant's
    opening cost basis in the period — and that basis is itself moved by what arrived there before, so the balance is run
    until the values stand still: `run(moves)` gives every row with each move's `unit_value` as given; a pass sets each to
    the basis the sender's row then shows. A basis is the opening's, so it reads only the periods before it and each pass
    fixes one more period that carries a transfer. `moves`: [{input_code, from_plant, to_plant, period, quantity}], each
    with the plan it stands on (`version_id`) where the rows are of more than one."""
    moves = [{**m, "unit_value": m.get("unit_value")} for m in moves]
    rows = run(moves)
    for _ in range(passes if moves else 0):
        basis = {}
        for r in rows:
            basis[(None, r["input_code"], r["plant_code"], r["period"])] = basis[(r["version_id"], r["input_code"], r["plant_code"], r["period"])] = r["opening_cost"]
        new = [{**m, "unit_value": basis.get((m.get("version_id"), m["input_code"], m["from_plant"], m["period"]))} for m in moves]
        if new == moves:
            break
        moves, rows = new, run(new)
    return rows


def compute_all(fetch, T, version: str | None = None, acts: list[dict] | None = None, moves: list[dict] | None = None,
                allocations: list[dict] | None = None) -> list[dict]:
    """Every key material at every plant on every plan (or one plan): the inputs read through `fetch(sql)` with table names
    resolved by `T`, the typed acts given or read from plan.purchase_act. `moves` — the transfers between plants, each
    with the unit value it left at; given none of those values, they are settled here (`settle`). `allocations` — the
    allocation of supply standing in each plan, each naming it (plan.allocation_act, ambiguity #302 (e))."""
    run = prepare(fetch, T, version, acts, allocations=allocations)
    return settle(run, moves) if moves and all(m.get("unit_value") is None for m in moves) else run(moves)


def _day(x):
    import datetime as _dt
    return x if isinstance(x, _dt.date) else _dt.date.fromisoformat(str(x)[:10])


# `request_ref`: the reference of the request to buy the order answers, where it carries one (ambiguity #391 (c)) — the ERP's
# word on the order line, as the other columns are; what the plan says the line answers is the link, kept apart from it
ORDER_COLUMNS = ["order_no", "line_no", "supplier", "source_code", "input_code", "plant_code", "quantity", "ordered_on", "delivered_on",
                 "delivered_quantity", "due_date", "seen_on", "request_ref"]


def standing_orders(sightings: list[dict], close, period_of) -> list[dict]:
    """The orders that stand in a plan, from the sightings of them it holds (ambiguity #388 (e)) — the one rule the main plan, a
    plan of one's own and a push all read by. Each order line at its latest sighting: a line whose latest quantity is nothing is
    cancelled and leaves; one delivered on or before the plan's close (`close`, a date) is in the opening stock and is not read;
    one delivered after it stays, in the period it arrived and at what was delivered; else it counts at its quantity in the
    period its due date falls in. `period_of(date)` gives a date's period. Each line returned carries `quantity` and `period`
    as it counts, its first due date and how often its date has moved."""
    lines: dict[tuple, list[dict]] = {}
    for o in sightings:
        lines.setdefault((str(o["order_no"]), str(o["line_no"])), []).append(o)
    out = []
    for k, xs in sorted(lines.items()):
        xs = sorted(xs, key=lambda o: str(o.get("seen_on") or ""))
        o = xs[-1]
        qty = float(o.get("quantity") or 0.0) if o.get("quantity") not in (None, "") else 0.0
        if qty <= 1e-12:
            continue                                         # cancelled: it leaves
        dues = [str(x.get("due_date"))[:10] for x in xs if x.get("due_date") not in (None, "")]
        moved = sum(1 for a, b in zip(dues, dues[1:]) if a != b)
        if o.get("delivered_on") not in (None, ""):
            d = _day(o["delivered_on"])
            if d <= _day(close):
                continue                                     # received by the close: it is in the opening stock
            got = o.get("delivered_quantity")
            at, q = period_of(d), float(got) if got not in (None, "") else qty
        else:
            at, q = (period_of(_day(o["due_date"])) if o.get("due_date") not in (None, "") else None), qty
        if at is None:
            continue
        out.append({**{c: o.get(c) for c in ORDER_COLUMNS}, "order_no": k[0], "line_no": k[1], "quantity": q, "period": at,
                    "ordered_quantity": qty, "first_due": dues[0] if dues else None, "times_moved": moved, "delivered": o.get("delivered_on") not in (None, "")})
    return out


def period_finder(calendar: list[dict]):
    """A date's period, over rows of the calendar each with its start and end."""
    spans = sorted((_day(c["period_start"]), _day(c["period_end"]), c["period"]) for c in calendar if c.get("period_start") not in (None, ""))

    def of(d) -> str | None:
        d = _day(d)
        return next((p for a, b, p in spans if a <= d <= b), None)
    return of


def _maybe(fetch, sql: str) -> list[dict]:
    """A table the calculation reads where it is held — a purchasing plan's copy older than sources, or a warehouse before
    its rebuild, does not hold it, and the balance is worked without it."""
    try:
        return fetch(sql)
    except Exception:            # noqa: BLE001 — any engine's "no such table or column"
        return []


def sources_of(fetch, T, own: list[dict] | None = None) -> list[dict]:
    """The sources of supply a planned purchase can name, a row a source × plant it delivers to (ambiguity #298, #303 (a)):
    the register's continuous contracts and open-market sources — a crop's contract is its expected intake, not a source
    typed against — and the plan's own (`own`: a source the planner added, state *own*, or a price changed on one of the
    register's, `price_changed`). A key material with no open-market source is given one, at the price in force."""
    rows = _maybe(fetch, f"""select c.*, l.plant_code, l.call_off_quantity
                            from {T('dims.supply_contract')} c join {T('dims.supply_contract_line')} l on l.contract_code = c.contract_code
                            where c.kind in ('continuous', 'market')""")
    out = [dict(r) for r in rows]
    for o in own or []:
        hit = [r for r in out if r["contract_code"] == o["contract_code"]]
        if hit:                                                   # a price changed in the plan on one of the register's
            for r in hit:
                if o.get("price") not in (None, ""):
                    r["price"], r["price_changed"] = float(o["price"]), True
        else:
            for pl in str(o.get("plants") or "").split(","):
                if pl:
                    out.append({**o, "kind": o.get("kind") or "continuous", "state": "own", "plant_code": pl, "call_off_quantity": None})
    return out


def prepare(fetch, T, version: str | None = None, acts: list[dict] | None = None, own: list[dict] | None = None,
            own_estimates: dict[str, dict] | None = None, allocations: list[dict] | None = None, demand: float = 1.0):
    """The inputs of `compute_all` read once; what is returned makes the balance from them for the transfers given, each
    with its unit value, as often as `settle` asks. A transfer applies to the plan it names (`version_id`), or to every
    plan computed where it names none. `acts`: the planned purchases, each naming its source (`source_code`) — one naming
    none is a receipt from before sources, bought on the open market; `own`: the plan's own sources (`sources_of`);
    `own_estimates`: the plan's own estimates of expected supply, {element: {"quantity", "shift_periods"}}, read over the
    standing ones (ambiguity #299, #304 (d)). `demand`: the requirement read at that many times itself in every period, the
    calculated and the planned alike — a reading of the balance at another demand, nothing else moved and no production walked
    again (ambiguity #438 (g)). The opening and what is in transit are on hand at the cut, so they are read off the requirement
    at plan and do not move with `demand`."""
    where = f" and version_id = '{version}'" if version else ""
    versions = fetch(f"select version_id, from_period, plan_through from {T('dims.ctl_version')} where version_kind <> 'actual' and from_period is not null{where}")
    keys = fetch(f"""select k.*, i.campaign_window from {T('dims.ref_key_material')} k
                     join {T('dims.dim_input_material')} i on i.material_code = k.input_code order by k.input_code, k.plant_code""")
    req = {(r["version_id"], r["input_code"], r["plant_code"], r["period"]): r["quantity"] for r in fetch(f"select * from {T('plan.material_requirement')}{' where ' + where[5:] if version else ''}")}
    # the planned requirement (ambiguity #387): where a plan holds it at a plant, the balance there is worked from it, a cell it
    # does not hold being nothing; where it holds none there, from the calculation, which is what it then reads
    planned_req: dict[tuple, float] = {}
    planned_at: set[tuple] = set()
    for r in _maybe(fetch, f"select version_id, input_code, plant_code, period, quantity from {T('plan.planned_requirement')}{' where ' + where[5:] if version else ''}"):
        planned_req[(r["version_id"], r["input_code"], r["plant_code"], r["period"])] = r["quantity"]
        planned_at.add((r["version_id"], r["plant_code"]))
    on_hand_req = req                                  # the opening and what is in transit are stock at the cut: read at plan, never at demand
    if demand != 1.0:
        req = {k: float(v or 0.0) * demand for k, v in req.items()}
        planned_req = {k: float(v or 0.0) * demand for k, v in planned_req.items()}
    price = {(r["version_id"], r["input_code"], r["period"]): r["price"] for r in fetch(f"select * from {T('plan.input_price_in_force')}{' where ' + where[5:] if version else ''}")}
    idx = {(r["version_id"], r["assumption_code"], r["period"]): r["value"] for r in fetch(f"select version_id, assumption_code, period, value from {T('plan.assumption_in_force')}")}
    cal = fetch(f"select period, fiscal_year, fiscal_period from {T('dims.dim_period')} order by period")
    typed = acts if acts is not None else fetch(f"select * from {T('plan.purchase_act')}")
    srcs = sources_of(fetch, T, own)
    from calc import provisional as PV                 # a source succeeded by the ERP's reads as its successors (ambiguity #329 (b), #334 (c))
    succ = PV.succession(fetch, T)
    # the scheduled receipts: the orders standing in each plan as the plan holds them (plan.scheduled_receipt, ambiguity #388 (e)); a
    # copy or a warehouse from before it, the ERP's open orders as they were read
    orders: dict[tuple, list[dict]] = {}
    try:
        held = fetch(f"select * from {T('plan.scheduled_receipt')}{' where ' + where[5:] if version else ''}")
    except Exception:            # noqa: BLE001 — not held: a copy or a warehouse from before it
        held = None
    for o in held if held is not None else [{**o, "version_id": None} for o in _maybe(fetch, f"select * from {T('dims.ref_open_order')} where stands and delivered_on is null and period is not null")]:
        orders.setdefault((o.get("version_id"), o["input_code"], o["plant_code"]), []).append(o)
    layered: dict[tuple, list] = {}
    for r in _maybe(fetch, f"select input_code, plant_code, days_left, share from {T('dims.ref_stock_layer')}"):
        layered.setdefault((r["input_code"], r["plant_code"]), []).append((int(r["days_left"] or 0), float(r["share"] or 0.0)))
    opens = {(r["item_code"], r["node_code"], r["period"]): float(r["quantity"]) for r in _maybe(fetch, f"select item_code, node_code, period, quantity from {T('dims.ref_opening_stock')}")}
    life = {r["material_code"]: r["life_days"] for r in _maybe(fetch, f"select material_code, life_days from {T('dims.dim_input_material')}")}
    span = {r["period"]: (_day(r["period_end"]) - _day(r["period_start"])).days + 1
            for r in _maybe(fetch, f"select period, period_start, period_end from {T('dims.dim_period')}")}
    # the allocation of supply (ambiguity #302, #307, #308 (d)): making an intermediate, a sale — a planner's own plan's, or
    # what stands in the main plan (#302 (e))
    making = {r["bill_code"]: r for r in _maybe(fetch, f"select * from {T('dims.ref_making_bill')}")}
    alloc_all = allocations or []
    # expected supply (ambiguity #299, #304): each element's standing estimate, the plan's own over it
    standing = {r["element_code"]: r for r in _maybe(fetch, f"select element_code, quantity, shift_periods, recorded_on from {T('plan.supply_estimate')} where stands")}
    elements: dict[tuple, list[dict]] = {}
    for e in _maybe(fetch, f"select * from {T('dims.contract_element')} order by contract_code, element_code"):
        elements.setdefault((e["input_code"], e["plant_code"]), []).append(e)
    order = [c["period"] for c in cal]
    fx = {r["currency"]: r for r in _maybe(fetch, f"select currency, rate_assumption, quoted from {T('dims.ref_currency')}")}
    calloff_all: dict[str, float] = {}                 # a contract's call-off over every plant it delivers to — a plant's share of its band
    for s_ in srcs:
        calloff_all[s_["contract_code"]] = calloff_all.get(s_["contract_code"], 0.0) + float(s_.get("call_off_quantity") or 0.0)

    def run(moves: list[dict] | None = None) -> list[dict]:
        out: list[dict] = []
        for v in versions:
            out += one(v, [m for m in moves or [] if m.get("version_id") in (None, v["version_id"])])
        return out

    def one(v: dict, moves: list[dict]) -> list[dict]:
        out: list[dict] = []
        # the allocation applies to the plan it names (the main plan's, plan.allocation_act — ambiguity #302 (e)), or to every
        # plan computed where it names none (a purchasing plan's own)
        alloc = [a_ for a_ in alloc_all if a_.get("version_id") in (None, "", v["version_id"])]
        ps = [c for c in cal if v["from_period"] < c["period"] <= v["plan_through"]]
        periods, fp, fy = [c["period"] for c in ps], {c["period"]: c["fiscal_period"] for c in ps}, {c["period"]: c["fiscal_year"] for c in ps}
        if not periods:
            return out
        # an intermediate's cost of making reads the cost basis the material taken left its own balance at (#367 (e)), so a
        # material made from another at a plant is worked after it; the rows come out in the keys' order all the same
        feeds: dict[tuple, set] = {}
        for b in making.values():
            feeds.setdefault((b["output_code"], b["plant_code"]), set()).add((b["input_code"], b["plant_code"]))

        def depth(x: tuple, seen: tuple = ()) -> int:
            return 0 if x in seen else max((1 + depth(y, seen + (x,)) for y in feeds.get(x, ())), default=0)
        left_at: dict[tuple, float | None] = {}          # (material, plant, period) → the cost basis it left its balance at
        tie: dict[tuple, dict] = {}                      # (making bill, period) → what left the source and what arrived (#367 (e))
        pos = {(k["input_code"], k["plant_code"]): i for i, k in enumerate(keys)}
        for k in sorted(keys, key=lambda k: depth((k["input_code"], k["plant_code"]))):
            def in_term(p: str) -> bool:
                return k["source"] == "contract" and k["contract_price"] is not None and (not k["contract_through"] or p <= k["contract_through"])
            def pr(p: str):                              # the price in force
                x = price.get((v["version_id"], k["input_code"], p))
                return None if x is None else float(x)
            at_policy = {p: float(req.get((v["version_id"], k["input_code"], k["plant_code"], p)) or 0.0) for p in periods}
            at_plan = {p: float(on_hand_req.get((v["version_id"], k["input_code"], k["plant_code"], p)) or 0.0) for p in periods}
            rq = ({p: float(planned_req.get((v["version_id"], k["input_code"], k["plant_code"], p)) or 0.0) for p in periods}
                  if (v["version_id"], k["plant_code"]) in planned_at else dict(at_policy))
            season = window_periods(k["campaign_window"], fp)       # the material's season: every source closed outside it (#298 (f))
            window = season if k["source"] == "campaign" else set()
            lf0 = life.get(k["input_code"])
            if lf0 not in (None, "") and int(lf0) == 0:      # used in the period it arrives: nothing is held when the plan opens (#308 (a))
                oq = 0.0
            elif (k["input_code"], k["plant_code"], v["from_period"]) in opens:       # the world says what stands at the plan's close (#471 (o))
                oq = opens[(k["input_code"], k["plant_code"], v["from_period"])]
            elif window:                                       # last season's intake: what is needed until the window opens, and a margin
                until = next((i for i, p in enumerate(periods) if p in window), len(periods))
                oq = sum(at_plan[p] for p in periods[:until]) * (1.0 + OPENING_MARGIN)
            elif k.get("opening_quantity") not in (None, ""):   # declared as a quantity (ambiguity #293)
                oq = float(k["opening_quantity"])
            else:                                            # periods of requirement on hand
                head = [at_plan[p] for p in periods[:3]]
                oq = float(k["opening_periods"] or 0.0) * (sum(head) / len(head) if head else 0.0)
            # the opening's stand-ins are the stock at the cut, read off the calculation: an adjustment to the planned amount moves none
            xq = float(k.get("transit_periods") or 0.0) * (sum(at_plan[p] for p in periods[:3]) / len(periods[:3]))
            lands = periods[min(max(int(k.get("transit_arrives") or 1), 1), len(periods)) - 1]
            oc = float(price.get((v["version_id"], k["input_code"], periods[0])) or 0.0) * float(k["opening_cost_factor"] or 1.0)
            mine = [a for a in typed if a["version_id"] == v["version_id"] and a["input_code"] == k["input_code"] and a["plant_code"] == k["plant_code"]]
            loose = {a["period"]: a for a in mine if not a.get("source_code")}          # from before sources: the open market
            named: dict[tuple, dict] = {}                # each quantity on the source it resolves to, divided among successors by share
            for a in mine:
                if not a.get("source_code"):
                    continue
                for to, share in PV.resolve(succ, "source", a["source_code"]):
                    k_ = (to, a["period"])
                    qa = float(a["quantity"] or 0.0) * share if a.get("quantity") not in (None, "") else None
                    if k_ in named and named[k_].get("quantity") not in (None, "") and qa is not None:
                        named[k_] = {**named[k_], "quantity": float(named[k_]["quantity"]) + qa}
                    else:
                        named[k_] = {**a, "source_code": to, "quantity": qa}
            # the scheduled receipts: the ERP's open orders, at their source's price (#303 (e))
            here = [o for o in orders.get((v["version_id"], k["input_code"], k["plant_code"]), orders.get((None, k["input_code"], k["plant_code"]), [])) if o["period"] in fp]
            at = [s_ for s_ in srcs if s_["input_code"] == k["input_code"] and s_["plant_code"] == k["plant_code"]]
            if not srcs and k["source"] == "contract" and k.get("contract_code") and k.get("contract_quantity"):
                # a copy or a warehouse from before sources: the material's contract read as its one agreed source, as it was
                at.append({"contract_code": k["contract_code"], "contract_name": k["contract_code"], "kind": "continuous", "state": "agreed",
                           "price": k["contract_price"], "price_index": k["contract_index"], "term_through": k["contract_through"], "lead_periods": 0,
                           "call_off_quantity": k["contract_quantity"], "input_code": k["input_code"], "plant_code": k["plant_code"]})
            if not any(s_["kind"] == "market" for s_ in at):
                at.append({"contract_code": "MKT-" + k["input_code"], "contract_name": "Open market", "kind": "market", "state": "market", "price": None,
                           "price_index": None, "lead_periods": 1, "input_code": k["input_code"], "plant_code": k["plant_code"]})

            def in_home(x: float, s_: dict, p: str) -> float:
                """A price in the source's currency read in the business's own, through the rate in force (#306 (e))."""
                c = fx.get(s_.get("currency") or "")
                if not c:
                    return x
                r = idx.get((v["version_id"], c["rate_assumption"], p))
                if not r:
                    return x
                return x / float(r) if c["quoted"] == "foreign_per_home" else x * float(r)

            def src_price(s_: dict, p: str):
                if s_.get("price") in (None, ""):
                    return pr(p)
                i = idx.get((v["version_id"], s_["price_index"], p), 100.0) if s_.get("price_index") else 100.0
                return in_home(float(s_["price"]) * float(i) / 100.0, s_, p)

            fp_all = {c["period"]: c for c in cal}
            band: dict[str, dict] = {}                       # each agreed continuous source's cycle as it runs (#300, #306 (b))

            def cycle_of(s_: dict, p: str) -> dict | None:
                """The source's cycle that the period falls in, opened when first met: its band at this plant's share — carried
                from the cycle before — and its cumulative from the periods before the plan, taken at the call-off."""
                if s_["state"] != "agreed" or s_["kind"] != "continuous" or s_.get("minimum_quantity") in (None, "") or s_.get("maximum_quantity") in (None, ""):
                    return None
                fy_ = fp_all[p]["fiscal_year"]
                b = band.get(s_["contract_code"])
                if b and b["fy"] == fy_:
                    return b
                ps_ = [c["period"] for c in cal if c["fiscal_year"] == fy_]
                term = [x for x in ps_ if (not s_.get("term_from") or x >= s_["term_from"]) and (not s_.get("term_through") or x <= s_["term_through"])]
                if not term:
                    return None
                share = (float(s_.get("call_off_quantity") or 0.0) / calloff_all[s_["contract_code"]]) if calloff_all.get(s_["contract_code"]) else 1.0
                share *= len(term) / len(ps_)
                lo = float(s_["minimum_quantity"]) * share + (b["carry_lo"] if b else 0.0)
                hi = float(s_["maximum_quantity"]) * share + (b["carry_hi"] if b else 0.0)
                before = float(s_.get("call_off_quantity") or 0.0) * sum(1 for x in term if x < periods[0])
                band[s_["contract_code"]] = {"fy": fy_, "lo": lo, "hi": hi, "cum": before, "last": term[-1], "carry_lo": 0.0, "carry_hi": 0.0}
                return band[s_["contract_code"]]
            by_code = {s_["contract_code"]: s_ for s_ in at}
            sched: dict[str, dict] = {}
            for o in here:
                x = sched.setdefault(o["period"], {"quantity": 0.0, "value": 0.0})
                op = src_price(by_code[o["source_code"]], o["period"]) if o.get("source_code") in by_code else pr(o["period"])
                x["quantity"] += float(o["quantity"] or 0.0); x["value"] += float(o["quantity"] or 0.0) * (op or 0.0)
            con = {p: {"quantity": x["quantity"], "price": x["value"] / x["quantity"] if x["quantity"] else None} for p, x in sched.items()}
            ordered = {(o.get("source_code"), o["period"]) for o in here}
            intake = {}
            fields: list[dict] = []
            if elements.get((k["input_code"], k["plant_code"])):
                # expected intake (ambiguity #299 (e)): over the elements delivering here, the estimate standing — the plan's own
                # over it — spread evenly over its variety's window, moved by its shift; the season the plan opens in or before
                # the first it reaches takes the estimate, a later one what was contracted
                for e in elements[(k["input_code"], k["plant_code"])]:
                    mine = (own_estimates or {}).get(e["element_code"])
                    st_ = mine or standing.get(e["element_code"]) or {}
                    est = float(st_["quantity"]) if st_.get("quantity") not in (None, "") else float(e["contracted_quantity"] or 0.0)
                    shift = int(float(st_.get("shift_periods") or 0))
                    wn = window_length(e["intake_window"]) or 1
                    inside = sorted(window_periods(e["intake_window"], {c["period"]: int(c["fiscal_period"]) for c in cal}))
                    by_year: dict = {}
                    for x in inside:
                        by_year.setdefault(next(c["fiscal_year"] for c in cal if c["period"] == x), []).append(x)
                    per_: dict[str, float] = {}
                    first = True
                    for fy_, xs in sorted(by_year.items()):
                        if xs[-1] <= periods[0] and not any(x in fp for x in xs):
                            continue
                        q_ = est if first else float(e["contracted_quantity"] or 0.0)
                        first = False
                        for x in xs:
                            j = order.index(x) + shift
                            if 0 <= j < len(order) and order[j] in fp:
                                per_[order[j]] = per_.get(order[j], 0.0) + q_ / wn
                    for p_, x in per_.items():
                        intake.setdefault(p_, {"quantity": 0.0, "price": pr(p_)})["quantity"] += x
                    fields.append({**{c_: e.get(c_) for c_ in ("contract_code", "element_code", "element_name", "area", "variety", "variety_name", "region",
                                                               "supplier", "yield_per_hectare", "contracted_quantity", "intake_window")},
                                   "estimate": est, "shift": shift, "mine": bool(mine), "by": per_})
            elif k["source"] == "campaign" and k.get("contract_area") not in (None, ""):
                # a crop (ambiguity #286): the plant's contracted area × the yield × the yield assumption in force, a window period its share
                crop = float(k["contract_area"]) * float(k.get("contract_yield") or 0.0) / max(window_length(k["campaign_window"]), 1)
                intake = {p: {"quantity": crop * float(idx.get((v["version_id"], k.get("yield_assumption"), p), 100.0)) / 100.0, "price": pr(p)} for p in periods if p in window}
            elif k["source"] == "campaign" and k.get("contract_quantity"):
                intake = {p: {"quantity": float(k["contract_quantity"]), "price": pr(p)} for p in periods if p in window}
            # the planned purchases: a quantity on a source in the period it arrives; an agreed continuous contract's call-off
            # stands where nothing is typed on it and no order of it arrives (#303 (c)); nothing outside the season
            planned: dict[str, dict] = {}
            lines: dict[str, list] = {}
            for p in periods:
                pl = planned.setdefault(p, {"contract": [0.0, 0.0], "market": [0.0, 0.0], "grades": {}, "soft": {}, "breach": 0.0})
                for s_ in at:
                    a = named.get((s_["contract_code"], p))
                    term = (not s_.get("term_from") or p >= s_["term_from"]) and (not s_.get("term_through") or p <= s_["term_through"])
                    default = float(s_.get("call_off_quantity") or 0.0) if (s_["state"] == "agreed" and s_["kind"] == "continuous" and term
                                                                            and (s_["contract_code"], p) not in ordered) else 0.0
                    qy = float(a["quantity"] or 0.0) if a and a.get("quantity") not in (None, "") else default
                    if season and p not in season:
                        qy = 0.0
                    sp_ = src_price(s_, p)
                    grade = "firm" if s_["state"] == "agreed" else ("speculative" if s_["state"] == "own" else "indicative")
                    kind = "market" if s_["kind"] == "market" else "contract"
                    parts = [(qy, sp_, grade, kind)]
                    opt_q = over_q = 0.0
                    outside = False
                    cy = cycle_of(s_, p)
                    if cy:                                   # to the minimum first, then the optional volume, then beyond the maximum (#306 (b))
                        cy["cum"] += sum(float(o["quantity"] or 0.0) for o in here if o.get("source_code") == s_["contract_code"] and o["period"] == p)
                        to_min = min(qy, max(0.0, cy["lo"] - cy["cum"]))
                        room = max(0.0, cy["hi"] - max(cy["cum"], cy["lo"]))
                        opt_q = min(qy - to_min, room)
                        over_q = max(0.0, qy - to_min - opt_q)
                        i_ = periods.index(p)
                        outside = opt_q > 1e-9 and ((s_.get("option_notice_periods") not in (None, "") and i_ < int(s_["option_notice_periods"]))
                                                    or (s_.get("option_last_period") not in (None, "") and int(fp_all[p]["fiscal_period"]) > int(s_["option_last_period"])))
                        op = in_home(float(s_["option_price"]), s_, p) if s_.get("option_price") not in (None, "") else sp_
                        parts = [(to_min, sp_, "firm", "contract"), (opt_q, op, "indicative" if outside else "firm", "contract")]
                        if over_q > 1e-9:
                            parts.append((over_q, in_home(float(s_["over_max_price"]), s_, p), "indicative", "contract") if s_.get("over_max_price") not in (None, "")
                                         else (over_q, pr(p), "indicative", "market"))
                        cy["cum"] += qy
                        if p == cy["last"]:                  # the cycle ends inside the plan: a shortfall charged, and carried as declared
                            short = max(0.0, cy["lo"] - cy["cum"])
                            if short > 1e-9 and s_.get("shortfall_charge") not in (None, ""):
                                pl["breach"] += short * float(s_["shortfall_charge"])
                            cy["carry_lo"] = short if str(s_.get("carry_shortfall")).lower() in ("true", "1", "y") else 0.0
                            cy["carry_hi"] = max(0.0, cy["hi"] - cy["cum"]) if str(s_.get("carry_unused")).lower() in ("true", "1", "y") else 0.0
                    for q_, pr_, g_, k_ in parts:
                        if q_ <= 1e-12:
                            continue
                        pl[k_][0] += q_; pl[k_][1] += q_ * (pr_ or 0.0)
                        pl["grades"][g_] = pl["grades"].get(g_, 0.0) + q_
                        if g_ != "firm":
                            pl["soft"][k_] = True
                    lines.setdefault(s_["contract_code"], []).append({"period": p, "quantity": qy, "typed": bool(a), "default": default, "price": sp_,
                                                                      "closed": bool(season and p not in season), "act_id": (a or {}).get("act_id"),
                                                                      "optional": opt_q, "over": over_q, "outside": outside})
            mv: dict[str, dict] = {}
            for m in moves:
                if m["input_code"] != k["input_code"] or m["period"] not in fp:
                    continue
                x = mv.setdefault(m["period"], {"out": 0.0, "in": 0.0, "in_value": 0.0})
                if m["from_plant"] == k["plant_code"]:
                    x["out"] += float(m["quantity"])
                if m["to_plant"] == k["plant_code"]:
                    x["in"] += float(m["quantity"])
                    x["in_value"] += float(m["quantity"]) * float(m.get("unit_value") or 0.0)
            lf = life.get(k["input_code"])
            made: dict[str, dict] = {}
            sold: dict[str, float] = {}
            taken: dict[str, float] = {}
            for a_ in alloc:
                if a_.get("plant_code") != k["plant_code"] or a_.get("period") not in fp:
                    continue
                q_ = float(a_.get("quantity") or 0.0)
                if a_.get("use_kind") == "make":
                    b_ = making.get(a_.get("use"))
                    if b_ and b_["input_code"] == k["input_code"] and b_["plant_code"] == k["plant_code"]:
                        taken[a_["period"]] = taken.get(a_["period"], 0.0) + q_       # taken into making, off this balance (#367 (e))
                    if b_ and b_["output_code"] == k["input_code"] and b_["plant_code"] == k["plant_code"]:
                        y_ = float(b_["yield_pct"] or 100.0) / 100.0
                        # the cost basis the material taken left its own balance at in the period; where it has no balance
                        # at the plant, its price in force, as a balance with nothing on hand is valued
                        left = left_at.get((b_["input_code"], b_["plant_code"], a_["period"]))
                        left = price.get((v["version_id"], b_["input_code"], a_["period"])) if left is None else left
                        made_at = (float(left) / y_ if left is not None else 0.0) + float(b_.get("conversion_cost") or 0.0)    # its cost of making (#308 (d), #367 (e))
                        x = made.setdefault(a_["period"], {"quantity": 0.0, "value": 0.0})
                        x["quantity"] += q_ * y_; x["value"] += q_ * y_ * made_at
                        t_ = tie.setdefault((b_["bill_code"], a_["period"]), {"taken": 0.0, "taken_value": 0.0, "made": 0.0, "made_value": 0.0})
                        t_["made"] += q_ * y_; t_["made_value"] += q_ * y_ * made_at
                elif a_.get("use_kind") == "sell" and a_.get("input_code") == k["input_code"]:
                    sold[a_["period"]] = sold.get(a_["period"], 0.0) + q_
            def worked(r_: dict) -> list[dict]:
                return plan(periods, r_, {p: pr(p) for p in periods}, k["source"], float(k["cover_periods"] or 0.0), oq, oc,
                            window, {p: a for p, a in loose.items() if not (season and p not in season)}, con, mv, {lands: xq} if xq else None,
                            intake=intake, planned=planned, life=int(lf) if lf not in (None, "") else None, layers=layered.get((k["input_code"], k["plant_code"])),
                            made=made, sold=sold, days=span, taken=taken)
            rows = worked(rq)
            # the closing at policy: the same balance worked from the calculated requirement, read for its closing alone (#387 (h))
            policy = rows if all(abs(rq[p] - at_policy[p]) < 1e-12 for p in periods) else worked(at_policy)
            for r, r2 in zip(rows, policy):
                r["policy_requirement"], r["policy_closing_quantity"] = at_policy[r["period"]], r2["closing_quantity"]
            for r in rows:
                left_at[(k["input_code"], k["plant_code"], r["period"])] = r["opening_cost"]
                out.append({**r, "version_id": v["version_id"], "input_code": k["input_code"], "plant_code": k["plant_code"],
                            "fiscal_year": fy[r["period"]], "source": k["source"] if k["source"] != "contract" or in_term(r["period"]) else "spot",
                            "sources": [{**{x: s_.get(x) for x in ("contract_code", "contract_name", "supplier", "kind", "state", "lead_periods", "price_changed",
                                                                  "minimum_quantity", "maximum_quantity", "period_limit")},
                                         **next((l for l in lines.get(s_["contract_code"], []) if l["period"] == r["period"]), {})} for s_ in at],
                            "orders": [o for o in here if o["period"] == r["period"]], "season": sorted(season), "life": lf,
                            "fields": [{**{x: f_[x] for x in f_ if x != "by"}, "quantity": f_["by"].get(r["period"], 0.0)} for f_ in fields]})
            # what this balance's row carries as taken into making, divided between the bills by what each was given (#367 (e))
            by_row = {r["period"]: r for r in rows}
            for a_ in alloc:
                b_ = making.get(a_.get("use")) if a_.get("use_kind") == "make" else None
                if b_ and a_.get("plant_code") == k["plant_code"] and a_.get("period") in fp and b_["input_code"] == k["input_code"] and b_["plant_code"] == k["plant_code"]:
                    t_ = tie.setdefault((b_["bill_code"], a_["period"]), {"taken": 0.0, "taken_value": 0.0, "made": 0.0, "made_value": 0.0})
                    r_, given = by_row[a_["period"]], taken.get(a_["period"]) or 0.0
                    share = float(a_.get("quantity") or 0.0) / given if given > 1e-12 else 0.0
                    t_["taken"] += share * float(r_["taken_quantity"]); t_["taken_value"] += share * float(r_["taken_value"])
        # the build refuses a making whose two rows do not tie (#367 (e)): for a making bill at its plant in a period, the
        # quantity taken × the yield is the quantity received from own production, and the value received is the value
        # taken plus the conversion cost
        for (bc, p), t_ in sorted(tie.items()):
            b_ = making[bc]
            y_, conv = float(b_["yield_pct"] or 100.0) / 100.0, float(b_.get("conversion_cost") or 0.0)
            want_q, want_v = t_["taken"] * y_, t_["taken_value"] + t_["made"] * conv
            if abs(want_q - t_["made"]) > 1e-6 * max(1.0, abs(want_q)) or abs(want_v - t_["made_value"]) > 1e-6 * max(1.0, abs(want_v)):
                raise ValueError(f"{v['version_id']} {bc} at {b_['plant_code']} in {p}: taken into making {t_['taken']:,.3f} at {t_['taken_value']:,.2f} "
                                 f"does not tie to the receipts from own production {t_['made']:,.3f} at {t_['made_value']:,.2f} "
                                 f"(yield {y_:.0%}, conversion {conv:,.2f})")
        out.sort(key=lambda r: pos[(r["input_code"], r["plant_code"])])
        return out

    return run
