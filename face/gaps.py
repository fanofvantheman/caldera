"""The gaps of the plan presenting (ambiguity #343, #344): for an IBP plan the figures the run worked (`plan.gap`, #373 (b)),
for a material plan of a person's own the same calculation (`calc/gaps.py`) worked as the page opens over its own balance
(#319); then, as asked, the freight on the transfers answering each, the limits, and the responses planned in the plan.
A page never works a gap itself: it asks `of_plan`.

Each gap: {object, material, label, plant, plant_name, kind, fact, says, periods, by: {measure: [a figure a period]},
level, level_name, behind, responses: [{response, name, fact, planned, screen}], moved: {up, down} | None, gone}. Only the Material
balance has gaps in this build.

What a badge offers is the facts of its object (ambiguity #382 (a)): `facts` — each in the measure it is valued in. Impact
(#382 (c)) is each gap against the Reference of the plan presenting, at the fact's grain: the size of each row grown (`up`)
and shrunk (`down`), a period each, never netted; a gap the Reference had and the plan has not stands as `gone`.

Whose decision a gap is (#383): the limits are held by fact. The highest level reached by the gap's own figure, against the
limits of its outcome, or by what a response standing for it commits apart from that figure (the freight on a transfer),
against the limits of the fact it commits in; `behind` is the fact the level was reached on, and the level is named by that
fact's owner and its review."""
from __future__ import annotations

from chassis.warehouse import q

from calc import gaps as G

OBJECT = "balance"                         # the object the gaps of this build are on (#343 (a))
SAYS = {"short": "short of requirement", "excess": "more than can be used, written off", "above_cover": "held above cover"}


def measures() -> list[dict]:
    return q("select measure, measure_name, ord, worked_from, stock from dims.ref_gap_measure order by ord")


def responses() -> list[dict]:
    return q("select response, response_name, fact, answers, measure, cost_read, ord, commits from dims.ref_response order by ord")


def limits() -> dict[str, tuple[float, float]]:
    """Each fact's limits (#383 (a)): its owner's alone, its review's."""
    return {r["fact"]: (float(r["owner_up_to"]), float(r["review_up_to"])) for r in q("select * from dims.ref_delegation_limit")}


def judges() -> dict[str, dict]:
    """Each fact a gap is judged on → what its levels are called (#383 (b)): its owner's decision, the review it names, the
    reviews after; and the measure it is valued in."""
    rows = q("""select f.fact, f.fact_name, f.valued_in, t.type_name, r.review_name from dims.ref_fact f
                left join dims.planning_entitlement e on e.fact = f.fact and e.level = 'prepare'
                left join dims.planning_role_type t on t.type_code = e.type_code
                left join dims.ref_review r on r.review = f.review""")
    return {r["fact"]: {"name": r["fact_name"], "measure": r["valued_in"],
                        "levels": [f"{r['type_name'].lower()}'s decision" if r.get("type_name") else G.LEVELS[0],
                                   r.get("review_name") or G.LEVELS[1], G.LEVELS[2]]} for r in rows}


def object_facts() -> list[str]:
    """The facts the Material balance holds, as far as a gap goes: those its responses enter. A person who prepares one at a
    plant has that plant's gaps as their own (#343 (k))."""
    return sorted({r["fact"] for r in responses()})


def _kind_fact() -> dict[str, str]:
    """Each kind of gap → the outcome it is a figure of (dims.ref_fact.gap_kind)."""
    return {r["gap_kind"]: r["fact"] for r in q("select fact, gap_kind from dims.ref_fact where gap_kind is not null")}


def facts() -> list[dict]:
    """The facts the Material balance's badge offers (#382 (a)): the outcomes the register gives a kind of gap, in its order."""
    return [{"fact": r["fact"], "name": r["fact_name"], "kind": r["gap_kind"], "measure": r["valued_in"]}
            for r in q("select fact, fact_name, gap_kind, valued_in from dims.ref_fact where gap_kind is not null order by ord, fact")]


def _sizes(rows: list[dict], periods: list[str]) -> dict[tuple, dict[tuple, float]]:
    """(material, plant, fact) → (product, customer, period) → the size of the gap there, on the plan's periods only."""
    idx = set(periods)
    out: dict[tuple, dict[tuple, float]] = {}
    for r in rows:
        if r["period"] in idx:
            k = (r.get("material_code") or "", r.get("account_code") or "", r["period"])
            e = out.setdefault((r["input_code"], r["plant_code"], r["fact"]), {})
            e[k] = e.get(k, 0.0) + abs(float(r.get("amount") or 0.0))
    return out


def _moved(now: dict[tuple, float], was: dict[tuple, float], periods: list[str]) -> dict:
    """At the fact's grain, a period each: the rows grown (up) and shrunk (down), summed apart (#382 (c))."""
    up, down = [0.0] * len(periods), [0.0] * len(periods)
    pos = {p: i for i, p in enumerate(periods)}
    for k in set(now) | set(was):
        d = now.get(k, 0.0) - was.get(k, 0.0)
        if d > 0.5:
            up[pos[k[2]]] += d
        elif d < -0.5:
            down[pos[k[2]]] += d
    return {"up": [round(x) for x in up], "down": [round(x) for x in down]}


def of_plan(version: str, rows: list[dict] | None = None, plan: dict | None = None, reference: str | None = None) -> dict:
    """Every gap of the plan presenting, with the periods, the windows and the measures they are read in. `rows`: the balance of
    the material plan presenting (`purchasing_plan.balance`), with `plan` that plan; None: the IBP plan, whose gaps are the
    figures the run worked (plan.gap, ambiguity #373 (b)) — a closed plan's as it closed. Whose decision each is, and what
    stands as a response, is read as asked."""
    from . import purchasing_plan as W
    rows = rows if rows is not None else q("select * from plan.material_stock where version_id = ? order by input_code, plant_code, period", version)
    ms = measures()
    names = [m["measure"] for m in ms]
    stock = {m["measure"]: bool(m["stock"]) for m in ms}
    lim, judge = limits(), judges()
    resp = responses()
    fact_of = _kind_fact()
    missing = sorted((set(fact_of.values()) | {r["commits"] for r in resp if r.get("commits")}) - set(lim))
    if missing:                               # the supply check refuses such a world before a run; a page refuses it too
        raise ValueError(f"no delegation limits declared for {', '.join(missing)}")
    known = {"alternate_bill", "call_off", "buy", "transfer_in", "transfer_out", "shares", "make", "pack", "sell"}
    if any(r["response"] not in known for r in resp):  # a response is planned by a test of its own here: one without is refused
        raise ValueError(f"no way to read whether {', '.join(r['response'] for r in resp if r['response'] not in known)} is planned")
    by_mp: dict[tuple, list[dict]] = {}
    for r in rows:
        by_mp.setdefault((r["input_code"], r["plant_code"]), []).append(r)
    periods = sorted({r["period"] for r in rows})
    fy = {r["period"]: int(r["fiscal_year"]) for r in q("select period, fiscal_year from dims.dim_period")}
    # what the plan holds of its own: bills in use, the allocation, the freight on transfers, production by product at each plant
    if plan:
        bills_in_use, alloc = W.bills(plan["id"]), W.allocation(plan["id"])
        freight = list(W.freight_worked(plan["id"]).values())          # what stands: typed over worked (#375)
        production, original, typed_at = {}, {}, set()
        for pl, cid in plan["reads"]["consumption"].items():
            for r in W._read_csv(W._plans_dir() / plan["id"] / "copies" / cid / "plan.production_requirement.csv"):
                if r.get("plant_code") == pl:       # before the main plan's own allocation, where the copy holds one (#302 (e))
                    original[(pl, r["material_code"], r["period"])] = float(r.get("before_allocation") or r.get("quantity") or 0)
                    if str(r.get("typed") or "").lower() == "true":
                        typed_at.add((pl, r["material_code"], r["period"]))
        production = dict(original)
        for a in alloc:                             # a typed production figure stands over the allocation, as in the plan's copy
            k = (a["plant_code"], a["use"], a["period"])
            if k in typed_at:
                continue
            if a["use_kind"] == "share" and a.get("cases") is not None:
                production[k] = float(a["cases"])
            elif a["use_kind"] == "pack" and a.get("cases") is not None:
                production[k] = production.get(k, 0.0) + float(a["cases"])
        detail = G.figures(q, version, rows, {"bills_in_use": bills_in_use, "alloc": alloc, "production": production, "original": original})
    else:
        bills_in_use, alloc = q("select * from plan.bill_in_use_act where version_id = ?", version), q("select * from plan.allocation_act where version_id = ?", version)
        freight = q("select input_code, from_plant, to_plant, period, amount from plan.transfer_freight where version_id = ?", version)
        kinds = {f: k for k, f in _kind_fact().items()}
        detail = [{**r, "kind": kinds[r["fact"]]} for r in q("select * from plan.gap where version_id = ?", version) if r["fact"] in kinds]
    world = {"bom": q("""select b.plant_code, b.component_material, b.parent_material from dims.ref_bom b
                         where b.component_material in (select input_code from dims.ref_key_material)""")}
    labels = {r["material_code"]: r["material_name"] for r in q("select material_code, material_name from dims.dim_input_material")}
    plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
    measure_of = {"short": "gross_profit", "excess": "gross_profit", "above_cover": "working_capital"}
    found_all: dict[tuple, dict] = {}
    for d in detail:
        found_all.setdefault((d["input_code"], d["plant_code"], d["kind"]), []).append(d)
    gaps = []
    for (mat, pl), rs in sorted(by_mp.items()):
        rs = sorted(rs, key=lambda r: r["period"])
        idx = {r["period"]: i for i, r in enumerate(rs)}
        n = len(rs)
        zero = lambda: [0.0] * n
        for kind in G.KINDS:
            ds = [d for d in found_all.get((mat, pl, kind), []) if d["period"] in idx]
            if not ds:
                continue
            by = {m: zero() for m in ("gross_profit", "opex", "working_capital", "depreciation")}
            for d in ds:
                by[d.get("measure") or measure_of[kind]][idx[d["period"]]] += float(d.get("amount") or 0.0)
            # the freight on a transfer answering the gap: in to a plant short, out of a plant above cover — read from the plan as it stands
            end = "to_plant" if kind == "short" else "from_plant" if kind == "above_cover" else None
            if end:
                for f in freight:
                    if f["input_code"] == mat and f[end] == pl and f["period"] in idx and f.get("amount") not in (None, ""):
                        by["opex"][idx[f["period"]]] -= float(f["amount"])
            first = min(d["period"] for d in ds)
            # to a common period axis: a plant's balance can start later than the plan's first period
            full = {m: [0.0] * len(periods) for m in by}
            for m, xs in by.items():
                for i, r in enumerate(rs):
                    full[m][periods.index(r["period"])] = xs[i]
            full = G.worked(full, ms)
            tot = {m: G.over(full[m], list(range(len(periods))), stock[m]) for m in names}
            # whose decision (#383 (d)): the gap's own figure against its outcome's limits; what a response commits apart from
            # it against the limits of the fact it commits in
            of = fact_of[kind]
            readings = [(of, tot.get(judge[of]["measure"]) or 0.0)]
            readings += [(c, tot.get(judge[c]["measure"]) or 0.0)
                         for c in dict.fromkeys(r["commits"] for r in resp if r.get("commits") and kind in (r["answers"] or "").split(","))]
            lv, behind = G.level(readings, lim)
            planned = _planned(world, mat, pl, rs, bills_in_use, alloc)
            gaps.append({"object": OBJECT, "material": mat, "label": labels.get(mat, mat), "plant": pl, "plant_name": plants.get(pl, pl),
                         "kind": kind, "says": SAYS[kind], "first": first, "by": {m: [round(x) for x in full[m]] for m in names},
                         "total": {m: round(tot[m]) for m in names}, "level": lv, "behind": behind,
                         "level_name": judge.get(behind or of, {}).get("levels", list(G.LEVELS))[lv],
                         "responses": [{"response": r["response"], "name": r["response_name"], "fact": r["fact"], "measure": r["measure"],
                                        "planned": r["response"] in planned} for r in resp if kind in (r["answers"] or "").split(",")]})
    # impact (#382 (c)): each gap against the Reference, at the fact's grain; a gap the Reference had and the plan has not, gone
    if reference:
        now = _sizes([{**d, "fact": d.get("fact") or fact_of.get(d["kind"])} for d in detail], periods)
        was = _sizes(q("select * from plan.gap where version_id = ?", reference), periods)
        kind_of = {f: k for k, f in fact_of.items()}
        have = {(g["material"], g["plant"], g["kind"]) for g in gaps}
        for (mat, pl, f), w in sorted(was.items()):
            k = kind_of.get(f)
            if k and (mat, pl, k) not in have and any(v > 0.5 for v in w.values()):
                gaps.append({"object": OBJECT, "material": mat, "label": labels.get(mat, mat), "plant": pl, "plant_name": plants.get(pl, pl),
                             "kind": k, "says": SAYS[k], "first": None, "by": {m: [0] * len(periods) for m in names}, "total": {m: 0 for m in names},
                             "level": 0, "behind": None, "level_name": judge.get(f, {}).get("levels", list(G.LEVELS))[0], "responses": [], "gone": True})
        for g in gaps:
            f = fact_of.get(g["kind"])
            g["moved"] = _moved(now.get((g["material"], g["plant"], f), {}), was.get((g["material"], g["plant"], f), {}), periods)
    for g in gaps:
        g["fact"] = fact_of.get(g["kind"])
        g.setdefault("gone", False)
        g.setdefault("moved", None)
    gaps.sort(key=lambda g: (g["material"], g["plant"], G.KINDS.index(g["kind"])))
    return {"periods": periods, "windows": G.windows(periods, fy), "fy_end": [i for i in range(1, len(periods)) if fy.get(periods[i]) != fy.get(periods[i - 1])],
            "measures": [{"measure": m["measure"], "name": m["measure_name"], "stock": bool(m["stock"])} for m in ms],
            "judged": {f: {"name": j["name"], "measure": j["measure"], "limits": lim[f]} for f, j in judge.items() if f in lim},
            "levels": list(G.LEVELS), "gaps": gaps, "facts": facts(), "reference": reference}


def _planned(world: dict, mat: str, pl: str, rs: list[dict], bills_in_use: list[dict], alloc: list[dict]) -> set[str]:
    """The responses standing in the plan for a gap (#343 (m)): a row of the fact each enters, for its material and plant in the
    horizon. Each response's own test; a response this does not know is refused in `of_plan`."""
    first = rs[0]["period"] if rs else ""
    uses = {r["parent_material"] for r in world["bom"] if r["component_material"] == mat and r["plant_code"] == pl}
    kinds = {a["use_kind"] for a in alloc if a["input_code"] == mat and a["plant_code"] == pl}
    out = set()
    if any(b["plant_code"] == pl and b["material_code"] in uses and (b.get("to_period") or "9999") >= first for b in bills_in_use):
        out.add("alternate_bill")
    if any(float(r.get("planned_contract_quantity") or 0) > 1e-9 for r in rs):      # a contract's call-off nobody typed among them (ambiguity #372 (e))
        out.add("call_off")
    if any(float(r.get("planned_market_quantity") or 0) > 1e-9 for r in rs):
        out.add("buy")
    if any(float(r.get("transfer_in_quantity") or 0) > 1e-9 for r in rs):
        out.add("transfer_in")
    if any(float(r.get("transfer_out_quantity") or 0) > 1e-9 for r in rs):
        out.add("transfer_out")
    for k, code in (("share", "shares"), ("make", "make"), ("pack", "pack"), ("sell", "sell")):
        if k in kinds:
            out.add(code)
    if any(float(r.get("sold_quantity") or 0) > 1e-9 for r in rs):
        out.add("sell")
    return out
