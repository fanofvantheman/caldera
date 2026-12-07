"""The material balance (DEC-20261116-04, DEC-20261120-02 point 7): for each key raw material at a plant, period by
period, a movement table — opening, arrivals from transit, consumption, contracted receipts, additional receipts, closing — in volume, value
and cost basis. The model (models/plan/material_stock.py) and the face's pages call the same function, so the page and
the run never disagree.

Each row has one source (DEC-20261120-02 point 1):
  opening              the ERP at the actuals cutoff in the first plan period (a declared stand-in here); after it, the
                       period before's closing
  consumption          the production plan through the bill (plan.material_requirement), valued at the opening cost
                       basis — the opening value ÷ the opening volume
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


def plan(periods: list[str], requirement: dict[str, float], price: dict[str, float | None], source: str, cover: float,
         opening_quantity: float, opening_cost: float, window: Iterable[str] = (), typed: dict[str, dict] | None = None,
         contracted: dict[str, dict] | None = None, moved: dict[str, dict] | None = None, transit: dict[str, float] | None = None) -> list[dict]:
    """One key material at one plant on one version: a row per period, in order. `requirement` and `price` (the price in
    force, for additional receipts) by period; `contracted` by period — {"quantity": x, "price": y}; `typed` by period —
    {"quantity": x?, "price": y?, "act_id": ...} — the additional receipt; with none, nothing is received. `moved` by
    period — {"out": x, "in": y, "in_value": z} — the transfers to and from other plants: what leaves is valued here, at
    the opening cost basis; what arrives comes with the value it left at. `transit` by period — the stock in transit when
    the plan opened that arrives then, valued at `opening_cost`."""
    typed, contracted, moved, transit = typed or {}, contracted or {}, moved or {}, transit or {}
    window = set(window)
    req = {p: float(requirement.get(p) or 0.0) for p in periods}
    con = {p: (float((contracted.get(p) or {}).get("quantity") or 0.0), (contracted.get(p) or {}).get("price")) for p in periods}
    rows, oq, ov = [], float(opening_quantity or 0.0), float(opening_quantity or 0.0) * float(opening_cost or 0.0)
    for i, p in enumerate(periods):
        nxt = req[periods[i + 1]] if i + 1 < len(periods) else req[p]
        cq, cp = con[p]
        cp = None if cp is None else float(cp)
        q = 0.0
        ahead = [req[x] for x in periods[i + 1:i + 1 + COVER_AHEAD]] or [req[p]]
        target = 0.0 if source == "campaign" else cover * sum(ahead) / len(ahead)      # the cover a closing is held against
        pr = price.get(p)
        t = typed.get(p) or {}
        q_typed, pr_typed = t.get("quantity") is not None, t.get("price") is not None
        if q_typed:
            q = float(t["quantity"])
        if pr_typed:
            pr = float(t["price"])
        # the opening cost basis; with nothing on hand, the period's contracted price, else the price in force
        basis = ov / oq if oq > 1e-9 else (cp if cp is not None else pr)
        cv = cq * cp if cp is not None else 0.0
        av = q * pr if pr is not None else 0.0
        uq = req[p]
        uv = uq * basis if basis is not None else 0.0
        mv = moved.get(p) or {}
        tout, tin = float(mv.get("out") or 0.0), float(mv.get("in") or 0.0)
        toutv, tinv = (tout * basis if basis is not None else 0.0), float(mv.get("in_value") or 0.0)
        tq, tv = tin - tout, tinv - toutv
        xq = float(transit.get(p) or 0.0)
        xv = xq * float(opening_cost or 0.0)
        clq, clv = oq + xq - uq + cq + q + tq, ov + xv - uv + cv + av + tv
        rows.append({"period": p, "requirement": req[p], "opening_quantity": oq, "opening_value": ov, "opening_cost": basis,
                     "consumption_quantity": uq, "consumption_value": uv, "average_cost": basis,
                     "contracted_quantity": cq, "contracted_price": cp, "contracted_value": cv,
                     "additional_quantity": q, "additional_price": pr, "additional_value": av, "cover_target": target,
                     "transit_quantity": xq, "transit_value": xv,
                     "transfer_in_quantity": tin, "transfer_out_quantity": tout, "transfer_quantity": tq, "transfer_value": tv,
                     "transfer_cost": (abs(tv / tq) if abs(tq) > 1e-9 else None) if (tin or tout) else None, "transfer_typed": bool(tin or tout),
                     "purchase_quantity": cq + q, "purchase_value": cv + av, "purchase_price": (cv + av) / (cq + q) if cq + q > 1e-9 else pr,
                     "closing_quantity": clq, "closing_value": clv, "closing_cost": clv / clq if clq > 1e-9 else None,
                     "quantity_typed": q_typed, "price_typed": pr_typed, "typed_act": t.get("act_id"), "short": clq < -1e-9,
                     "below_cover": -1e-9 <= clq < target - 1e-9})
        oq, ov = clq, clv
    return rows


COLUMNS = ["version_id", "input_code", "plant_code", "period", "fiscal_year", "source", "requirement", "opening_quantity", "opening_value",
           "opening_cost", "transit_quantity", "transit_value", "consumption_quantity", "consumption_value", "average_cost", "contracted_quantity", "contracted_price",
           "contracted_value", "additional_quantity", "additional_price", "additional_value",
           "transfer_in_quantity", "transfer_out_quantity", "transfer_quantity", "transfer_value", "transfer_cost", "cover_target",
           "purchase_quantity", "purchase_price", "purchase_value", "closing_quantity", "closing_value", "closing_cost",
           "quantity_typed", "price_typed", "transfer_typed", "typed_act", "short", "below_cover"]
TYPES = {c: "DOUBLE" for c in COLUMNS} | {"version_id": "TEXT", "input_code": "TEXT", "plant_code": "TEXT", "period": "TEXT", "fiscal_year": "INT",
                                          "source": "TEXT", "quantity_typed": "BOOLEAN", "price_typed": "BOOLEAN", "transfer_typed": "BOOLEAN", "typed_act": "TEXT", "short": "BOOLEAN", "below_cover": "BOOLEAN"}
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


def compute_all(fetch, T, version: str | None = None, acts: list[dict] | None = None, moves: list[dict] | None = None) -> list[dict]:
    """Every key material at every plant on every plan (or one plan): the inputs read through `fetch(sql)` with table names
    resolved by `T`, the typed acts given or read from plan.purchase_act. `moves` — the transfers between plants, each
    with the unit value it left at; given none of those values, they are settled here (`settle`)."""
    run = prepare(fetch, T, version, acts)
    return settle(run, moves) if moves and all(m.get("unit_value") is None for m in moves) else run(moves)


def prepare(fetch, T, version: str | None = None, acts: list[dict] | None = None):
    """The inputs of `compute_all` read once; what is returned makes the balance from them for the transfers given, each
    with its unit value, as often as `settle` asks. A transfer applies to the plan it names (`version_id`), or to every
    plan computed where it names none."""
    where = f" and version_id = '{version}'" if version else ""
    versions = fetch(f"select version_id, from_period, plan_through from {T('dims.ctl_version')} where version_kind <> 'actual' and from_period is not null{where}")
    keys = fetch(f"""select k.*, i.campaign_window from {T('dims.ref_key_material')} k
                     join {T('dims.dim_input_material')} i on i.material_code = k.input_code order by k.input_code, k.plant_code""")
    req = {(r["version_id"], r["input_code"], r["plant_code"], r["period"]): r["quantity"] for r in fetch(f"select * from {T('plan.material_requirement')}{' where ' + where[5:] if version else ''}")}
    price = {(r["version_id"], r["input_code"], r["period"]): r["price"] for r in fetch(f"select * from {T('plan.input_price_in_force')}{' where ' + where[5:] if version else ''}")}
    idx = {(r["version_id"], r["assumption_code"], r["period"]): r["value"] for r in fetch(f"select version_id, assumption_code, period, value from {T('plan.assumption_in_force')}")}
    cal = fetch(f"select period, fiscal_year, fiscal_period from {T('dims.dim_period')} order by period")
    typed = acts if acts is not None else fetch(f"select * from {T('plan.purchase_act')}")

    def run(moves: list[dict] | None = None) -> list[dict]:
        out: list[dict] = []
        for v in versions:
            out += one(v, [m for m in moves or [] if m.get("version_id") in (None, v["version_id"])])
        return out

    def one(v: dict, moves: list[dict]) -> list[dict]:
        out: list[dict] = []
        ps = [c for c in cal if v["from_period"] < c["period"] <= v["plan_through"]]
        periods, fp, fy = [c["period"] for c in ps], {c["period"]: c["fiscal_period"] for c in ps}, {c["period"]: c["fiscal_year"] for c in ps}
        if not periods:
            return out
        for k in keys:
            def in_term(p: str) -> bool:
                return k["source"] == "contract" and k["contract_price"] is not None and (not k["contract_through"] or p <= k["contract_through"])
            def pr(p: str):                              # the price in force — what an additional receipt is bought at
                x = price.get((v["version_id"], k["input_code"], p))
                return None if x is None else float(x)
            def contract_pr(p: str):                     # a contract's price, × its index
                i = idx.get((v["version_id"], k["contract_index"], p), 100.0) if k["contract_index"] else 100.0
                return float(k["contract_price"]) * float(i) / 100.0
            rq = {p: float(req.get((v["version_id"], k["input_code"], k["plant_code"], p)) or 0.0) for p in periods}
            window = window_periods(k["campaign_window"], fp) if k["source"] == "campaign" else set()
            if window:                                       # last season's intake: what is needed until the window opens, and a margin
                until = next((i for i, p in enumerate(periods) if p in window), len(periods))
                oq = sum(rq[p] for p in periods[:until]) * (1.0 + OPENING_MARGIN)
            elif k.get("opening_quantity") not in (None, ""):   # declared as a quantity (ambiguity #293)
                oq = float(k["opening_quantity"])
            else:                                            # periods of requirement on hand
                head = [rq[p] for p in periods[:3]]
                oq = float(k["opening_periods"] or 0.0) * (sum(head) / len(head) if head else 0.0)
            xq = float(k.get("transit_periods") or 0.0) * (sum(rq[p] for p in periods[:3]) / len(periods[:3]))
            lands = periods[min(max(int(k.get("transit_arrives") or 1), 1), len(periods)) - 1]
            oc = float(price.get((v["version_id"], k["input_code"], periods[0])) or 0.0) * float(k["opening_cost_factor"] or 1.0)
            ty = {a["period"]: a for a in typed if a["version_id"] == v["version_id"] and a["input_code"] == k["input_code"] and a["plant_code"] == k["plant_code"]}
            # contracted receipts (the ERP's, a declared stand-in): a contract material's through its term at its price, a
            # campaign material's in each window period at the price in force — its crop; a spot material has none
            cq = float(k.get("contract_quantity") or 0.0)
            if k["source"] == "campaign" and k.get("contract_area") not in (None, ""):
                # a crop (ambiguity #286): the plant's contracted area × the yield × the yield assumption in force, a window period its share
                crop = float(k["contract_area"]) * float(k.get("contract_yield") or 0.0) / max(window_length(k["campaign_window"]), 1)
                con = {p: {"quantity": crop * float(idx.get((v["version_id"], k.get("yield_assumption"), p), 100.0)) / 100.0, "price": pr(p)} for p in periods if p in window}
            else:
                con = {p: {"quantity": cq, "price": contract_pr(p)} for p in periods if cq and in_term(p)} if k["source"] == "contract" else \
                      {p: {"quantity": cq, "price": pr(p)} for p in periods if cq and p in window} if k["source"] == "campaign" else {}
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
            for r in plan(periods, rq, {p: pr(p) for p in periods}, k["source"], float(k["cover_periods"] or 0.0), oq, oc,
                          window, ty, con, mv, {lands: xq} if xq else None):
                out.append({**r, "version_id": v["version_id"], "input_code": k["input_code"], "plant_code": k["plant_code"],
                            "fiscal_year": fy[r["period"]], "source": k["source"] if k["source"] != "contract" or in_term(r["period"]) else "spot"})
        return out

    return run
