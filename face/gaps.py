"""The gaps of the plan presenting (ambiguity #343, #344): for an IBP plan the figures the run worked (`plan.gap`, #373 (b)),
for a material plan of a person's own the same calculation (`calc/gaps.py`) worked as the page opens over its own balance
(#319); then, as asked, the freight on the transfers answering each, the limits, and the responses planned in the plan.
A page never works a gap itself: it asks `of_plan`.

Each gap: {object, material, label, plant, plant_name, kind, fact, says, first, last, size: [a figure a period, in the material's
unit], size_total, unit, by: {measure: [a figure a period]},
level, level_name, behind, responses: [{response, name, fact, planned, screen}], moved: {up, down} | None, gone}. Only the Material
balance has gaps in this build.

What a badge offers is the facts of its object (ambiguity #382 (a)): `facts` — each in the measure it is valued in. Impact
(#382 (c)) is each gap against the Reference of the plan presenting, at the fact's grain: the size of each row grown (`up`)
and shrunk (`down`), a period each, never netted; a gap the Reference had and the plan has not stands as `gone`.

Whose decision a gap is (#383): the limits are held by fact. The highest level reached by the gap's own figure, against the
limits of its outcome, or by what a response standing for it commits apart from that figure (the freight on a transfer),
against the limits of the fact it commits in; `behind` is the fact the level was reached on, and the level is named by that
fact's owner and its review.

What a gap is read in (ambiguity #425 (e)): a measure for each definition of profit the business has declared, the one steered
by first, and working capital. A gap's amounts are counted in each definition by the statement lines they stand on
(dims.ref_gap_amount): an amount whose lines a definition takes in whole is counted, one it takes none of left out, one it
takes some of is too coarse for it and named on the measure (`coarse`). A fact valued in *the profit steered by* is read in
whichever definition is named; the freight on a transfer, valued in its own money, is read in that money (`own_money`). A
closed plan reads the definitions it was closed with, where it was closed with any (calc/held.py)."""
from __future__ import annotations

from chassis.warehouse import q

from calc import gaps as G

OBJECT = "balance"                         # the object the gaps of this build are on (#343 (a))
SAYS = {"short": "short of requirement", "excess": "more than can be used, written off", "above_cover": "held above cover"}


OWN_MONEY = {"measure": "own_money", "measure_name": "its own money", "ord": 2000, "worked_from": None, "stock": False}
VALUED = {"working_capital": "working capital", "own_money": "its own money"}      # what a fact is valued in, beside the profit steered by


def _read(version: str | None, relation: str, sql: str) -> list[dict]:
    """A register as a closed plan was closed with, where it was (calc/held.py), else as it stands."""
    from calc import held as H
    path = H.held_as(version, relation) if version else None
    if path:
        return q(sql.replace(relation, f"read_parquet('{path}')"))
    return q(sql)


def definitions(version: str | None = None) -> dict:
    """The definitions of profit a plan is read in — {definition: {name, steered, lines}} — and the lines each amount a gap is
    figured in stands on: {(amount, part): set of lines}. A closed plan closed with none reads what stands."""
    from calc import held as H
    v = version if version and H.held_as(version, "dims.profit_definition") else None
    defs: dict = {}
    for r in _read(v, "dims.profit_definition", "select definition, definition_name, statement_line, steered from dims.profit_definition"):
        d = defs.setdefault(r["definition"], {"name": r["definition_name"], "steered": bool(r["steered"]), "lines": set()})
        if r["statement_line"]:
            d["lines"].add(r["statement_line"])
    amounts: dict = {}
    for r in _read(v, "dims.ref_gap_amount", "select amount, part, part_name, statement_line from dims.ref_gap_amount"):
        amounts.setdefault((r["amount"], r["part"]), {"name": r["part_name"], "lines": set()})["lines"].add(r["statement_line"])
    return {"defs": defs, "amounts": amounts}


def steered_measure(version: str | None = None) -> str | None:
    d = definitions(version)["defs"]
    return next((f"profit_{k}" for k, x in d.items() if x["steered"]), None)


def valued_key(valued_in: str | None, steered: str | None) -> str | None:
    """The measure a fact is read in: the profit steered by's, working capital, or its own money (#425 (e))."""
    return steered if valued_in == "steered" else valued_in


def measures(version: str | None = None) -> list[dict]:
    """A measure for each definition declared, the one steered by first, then working capital and own money."""
    d = definitions(version)["defs"]
    out = [{"measure": f"profit_{k}", "measure_name": x["name"], "ord": 0 if x["steered"] else 1, "worked_from": None, "stock": False,
            "steered": x["steered"], "definition": k} for k, x in d.items()]
    out.sort(key=lambda m: (m["ord"], m["measure_name"]))
    return out + [{"measure": "working_capital", "measure_name": "working capital", "ord": 1000, "worked_from": None, "stock": True}, OWN_MONEY]


def counted(defs: dict, amounts: dict, parts: list[tuple[tuple, float]]) -> tuple[dict[str, float], dict[str, set]]:
    """Each part of a gap's amount counted in each definition by the lines it stands on (#425 (c), (d)): {measure: amount}, and
    the parts too coarse for a definition — {measure: part names}."""
    got, coarse = {}, {}
    for key, value in parts:
        a = amounts.get(key) or {}
        lines = a.get("lines") or set()
        for k, d in defs.items():
            m = f"profit_{k}"
            if lines and lines <= d["lines"]:
                got[m] = got.get(m, 0.0) + float(value or 0.0)
            elif lines & d["lines"]:
                coarse.setdefault(m, set()).add(a.get("name") or key[0])
    return got, coarse


def parts_of(d: dict, amounts: dict) -> list[tuple[tuple, float]]:
    """The parts of a gap row's amount, each with its lines' key: a sale lost's net revenue and cost apart; one written before
    the two were held apart (a closed plan's), as one figure over both."""
    ak = d.get("amount_kind") or {"short": "sale_lost", "excess": "write_off", "past_life": "write_off", "above_cover": "above_cover"}.get(d.get("kind") or "")
    if ak == "sale_lost":
        if d.get("net_sales") is not None and d.get("cost") is not None and not (isinstance(d.get("net_sales"), float) and d["net_sales"] != d["net_sales"]):
            return [(("sale_lost", "net_sales"), d["net_sales"]), (("sale_lost", "cost"), d["cost"])]
        both = (amounts.get(("sale_lost", "net_sales")) or {}).get("lines", set()) | (amounts.get(("sale_lost", "cost")) or {}).get("lines", set())
        amounts.setdefault(("sale_lost", "whole"), {"name": "a sale lost, held as one figure", "lines": both})
        return [(("sale_lost", "whole"), d.get("amount"))]
    if ak == "write_off":
        return [(("write_off", "amount"), d.get("amount"))]
    return []


def responses(version: str | None = None) -> list[dict]:
    """The responses, each with the measure what it commits is read in (#425 (e))."""
    st = steered_measure(version)
    return [{**r, "measure": valued_key(r["measure"], st)}
            for r in q("select response, response_name, fact, answers, measure, cost_read, ord, commits from dims.ref_response order by ord")]


def limits() -> dict[str, tuple[float, float]]:
    """Each fact's limits (#383 (a)): its owner's alone, its review's."""
    return {r["fact"]: (float(r["owner_up_to"]), float(r["review_up_to"])) for r in q("select * from dims.ref_delegation_limit")}


def judges(version: str | None = None) -> dict[str, dict]:
    """Each fact a gap is judged on → what its levels are called (#383 (b)): its owner's decision, the review it names, the
    reviews after; and the measure it is read in — the profit steered by's, for a fact valued in it (#425 (e))."""
    st = steered_measure(version)
    rows = q("""select f.fact, f.fact_name, f.valued_in, t.type_name, r.review_name from dims.ref_fact f
                left join dims.planning_entitlement e on e.fact = f.fact and e.level = 'prepare'
                left join dims.planning_role_type t on t.type_code = e.type_code
                left join dims.ref_review r on r.review = f.review""")
    return {r["fact"]: {"name": r["fact_name"], "measure": valued_key(r["valued_in"], st),
                        "levels": [f"{r['type_name'].lower()}'s decision" if r.get("type_name") else G.LEVELS[0],
                                   r.get("review_name") or G.LEVELS[1], G.LEVELS[2]]} for r in rows}


def yours(who: str | None, gaps: list[dict]) -> bool:
    """Whose a gap is, by one rule in one place (#454 (a)): a person's where a response registered for its kind enters a fact
    they prepare, through any role they hold, at the gap's plant (CH, 2026-12-30: gaps related to facts they own). Marks each
    gap `mine`; returns whether the person prepares any fact a response enters — who prepares none is shown no list. The
    graph's mark, its Your gaps, My plans and the ask all read this."""
    from . import reads
    resp = responses()
    seen: dict = {}

    def enters(fact: str, plant: str) -> bool:
        if (fact, plant) not in seen:
            seen[(fact, plant)] = bool(who) and reads.may_enter(who, fact, plant)
        return seen[(fact, plant)]
    for g in gaps:
        g["mine"] = any(g["kind"] in (r["answers"] or "").split(",") and enters(r["fact"], g["plant"]) for r in resp)
    return bool(who) and any(reads.may_enter(who, f) for f in {r["fact"] for r in resp})


def _kind_fact() -> dict[str, str]:
    """Each kind of gap on the Material balance → the outcome it is a figure of (dims.ref_fact.gap_kind). Finished stock passing
    its life (ambiguity #384 (e)) has a kind of its own on no object of the graph (#384 (g)): its rows of plan.gap are passed
    over here — read on the Supply plan and in the Fact library."""
    return {r["gap_kind"]: r["fact"] for r in q("select fact, gap_kind from dims.ref_fact where gap_kind is not null") if r["gap_kind"] in G.KINDS}


def facts(version: str | None = None) -> list[dict]:
    """The facts the Material balance's badge offers (#382 (a)): the outcomes the register gives one of its kinds of gap, in its order."""
    st = steered_measure(version)
    return [{"fact": r["fact"], "name": r["fact_name"], "kind": r["gap_kind"], "measure": valued_key(r["valued_in"], st)}
            for r in q("select fact, fact_name, gap_kind, valued_in from dims.ref_fact where gap_kind is not null order by ord, fact") if r["gap_kind"] in G.KINDS]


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
    ms = measures(version)
    names = [m["measure"] for m in ms]
    stock = {m["measure"]: bool(m["stock"]) for m in ms}
    lim, judge = limits(), judges(version)
    resp = responses(version)
    dd = definitions(version)
    defs, amounts = dd["defs"], dd["amounts"]
    coarse_all: dict[str, set] = {}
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
        production, original = {}, {}
        for pl, made in W.production(plan).items():     # worked with the plan's own allocation, as the run works the main plan's (#384 (b))
            for (m, per), r in made.items():
                production[(pl, m, per)] = float(r["quantity"] or 0)
                original[(pl, m, per)] = float(r["without_allocation"] if r.get("without_allocation") is not None else r["quantity"] or 0)
        detail = G.figures(q, version, rows, {"bills_in_use": bills_in_use, "alloc": alloc, "production": production, "original": original})
    else:
        bills_in_use, alloc = q("select * from plan.bill_in_use_act where version_id = ?", version), q("select * from plan.allocation_act where version_id = ?", version)
        freight = q("select input_code, from_plant, to_plant, period, amount from plan.transfer_freight where version_id = ?", version)
        kinds = {f: k for k, f in _kind_fact().items()}
        detail = [{**r, "kind": kinds[r["fact"]]} for r in q("select * from plan.gap where version_id = ?", version) if r["fact"] in kinds]
    world = {"bom": q("""select b.plant_code, b.component_material, b.parent_material from dims.ref_bom b
                         where b.component_material in (select input_code from dims.ref_key_material)""")}
    labels, units = {}, {}
    for r in q("select material_code, material_name, base_uom from dims.dim_input_material"):
        labels[r["material_code"]], units[r["material_code"]] = r["material_name"], r["base_uom"] or ""
    plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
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
            by = {m: zero() for m in names}
            for d in ds:                        # each amount counted in each definition by the lines it stands on (#425 (c), (d))
                if kind == "above_cover":
                    by["working_capital"][idx[d["period"]]] += float(d.get("amount") or 0.0)
                    continue
                got, coarse = counted(defs, amounts, parts_of(d, amounts))
                for m, x in got.items():
                    by[m][idx[d["period"]]] += x
                for m, xs in coarse.items():
                    coarse_all.setdefault(m, set()).update(xs)
            # the freight on a transfer answering the gap: in to a plant short, out of a plant above cover — read from the plan as it
            # stands; on its own line, so counted where a definition takes it in, and read in its own money (#425 (e))
            end = "to_plant" if kind == "short" else "from_plant" if kind == "above_cover" else None
            if end:
                for f in freight:
                    if f["input_code"] == mat and f[end] == pl and f["period"] in idx and f.get("amount") not in (None, ""):
                        x = -float(f["amount"])
                        by["own_money"][idx[f["period"]]] += x
                        got, coarse = counted(defs, amounts, [(("transfer_freight", "amount"), x)])
                        for m, y in got.items():
                            by[m][idx[f["period"]]] += y
            first, last = min(d["period"] for d in ds), max(d["period"] for d in ds)
            # its size, a period each, in the material's own unit (#454 (h)): the new shortfall of the balance for a shortage,
            # what is written off, what is held above cover — figures the calculation has already; nothing new is worked
            size = [0.0] * len(periods)
            if kind == "short":
                for r, x in zip(rs, G.shortfall(rs)):
                    size[periods.index(r["period"])] += x
            else:
                for d in ds:
                    size[periods.index(d["period"])] += float(d.get("quantity") or 0.0)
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
                         "kind": kind, "says": SAYS[kind], "first": first, "last": last, "size": [round(x, 3) for x in size],
                         "size_total": round(max(size) if kind == "above_cover" else sum(size), 3), "unit": units.get(mat, ""), "by": {m: [round(x) for x in full[m]] for m in names},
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
            "measures": [{"measure": m["measure"], "name": m["measure_name"], "stock": bool(m["stock"]), "steered": bool(m.get("steered")),
                          "coarse": sorted(coarse_all.get(m["measure"], ()))} for m in ms],
            "judged": {f: {"name": j["name"], "measure": j["measure"], "limits": lim[f]} for f, j in judge.items() if f in lim},
            "levels": list(G.LEVELS), "gaps": gaps, "facts": facts(version), "reference": reference,
            "detail": detail, "version": version}          # the figures by product, customer and period: a case counted once across materials (#446 (a))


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


PRIORITY_READ = {"share": "share — read in cases and net revenue", "margin": "margin — read in profit", None: "not said — read in profit"}


def lost_by_priority(gz: dict | None, keys) -> list[dict]:
    """The sales a shortage loses, by the business's priority for their cell (ambiguity #456 (e1)): for the gaps of `keys` —
    (material, plant) — the lines lost, each in the cell of its account's channel and sub-channel and its product's category,
    summed by priority: cases, net revenue and the profit steered by, each lost. Where share is the priority the reading is cases
    and net revenue, where margin is it is profit, where none is said it is profit and says so; the three stand side by side and
    are never added. Nothing new is worked: the lines are the gap's own figures (plan.gap, or as the page works them)."""
    from calc.gaps import priority_of
    if not gz:
        return []
    keys = set(keys)
    lines = [d for d in gz.get("detail") or [] if (d.get("kind") or "") == "short" and (d["input_code"], d["plant_code"]) in keys and d.get("account_code")]
    if not lines:
        return []
    dd = definitions(gz.get("version"))
    steered = next((m["measure"] for m in gz.get("measures") or [] if m.get("steered")), None)
    cells = {(c["channel"], c["sub_channel"] or "", c["category_code"]): c["priority"] for c in _cells()}
    acc = {r["account_code"]: (r["channel"], r["sub_channel"]) for r in q("select account_code, channel, sub_channel from dims.dim_account")}
    cat = {r["material_code"]: r["category_code"] for r in q("select material_code, category_code from dims.dim_material")}
    out: dict = {}
    for d in lines:
        p = priority_of(cells, *(acc.get(d["account_code"]) or (None, None)), cat.get(d["material_code"]))
        got, _ = counted(dd["defs"], dd["amounts"], parts_of(d, dd["amounts"]))
        e = out.setdefault(p, {"priority": p, "reads": PRIORITY_READ[p], "cases": 0.0, "net_sales": 0.0, "profit": 0.0})
        e["cases"] += float(d.get("quantity") or 0.0)
        e["net_sales"] -= float(d.get("net_sales") or 0.0)
        e["profit"] -= float(got.get(steered) or 0.0) if steered else 0.0
    return [{**e, "cases": round(e["cases"]), "net_sales": round(e["net_sales"]), "profit": round(e["profit"])}
            for e in (out[k] for k in ("share", "margin", None) if k in out)]


def _cells() -> list[dict]:
    try:
        return q("select channel, sub_channel, category_code, priority from dims.strategy_priority")
    except Exception:                          # noqa: BLE001 — a warehouse not yet built with the register
        return []
