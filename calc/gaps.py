"""The gaps of a plan (ambiguity #343, #344): where a material's balance at a plant does not hold, what it costs in each
measure period by period, and whose decision it is. One calculation: the run works it for every IBP plan (`plan.gap`,
ambiguity #373 (b)), and the face works a person's own plan by it as the page opens (`face/gaps.py`). What it reads comes
through the `read` it is given; nothing here opens the warehouse.

A gap on the Material balance is one of three kinds, for one material at one plant:
  short         less than is asked of it — costed by the shares of the shortage where they are entered, and by the
                default cut over the demand lines that draw on it where they are not (`cut`)
  excess        more than can be used within its life — written off at cost (the balance's own excess value)
  above_cover   stock beyond the cover the business declares, in periods of use — in working capital at the closing cost

Every figure is read from the plan as it stands, so it is net of what the plan already holds; it is the local reading
(#343 (g2)): what the gap costs settled at its own object, nothing else in the plan moved. Figures overlap across objects
and are not added. Costs are below zero, working capital held above zero.

Each row says which amount it is (`amount_kind`, ambiguity #425 (c)): `sale_lost` — its net sales and its cost held apart
(`net_sales`, `cost`, each as its effect on profit: the net sales lost below zero, the cost not spent above), `amount` their
sum; `write_off` — excess, and finished stock past its life; `above_cover` — a balance. The statement lines each stands on are
declared as data (dims.ref_gap_amount); which profit a gap is read in is the business's (dims.profit_definition), so `measure`
says only what the fact is valued in: the profit steered by, or working capital.

A fourth kind is on no object of the graph (ambiguity #384 (e), (g)): `past_life`, finished stock passing its life unsold
— cases of a product at a stocking point in the period its life ends, read off the flow by age (calc/inventory.py
`aged`), valued at the standard cost, in gross profit (`past_life`). Its rows have a product and a stocking point and no
input material; `plant_code` carries the stocking point, a plant or a centre. Nothing on the Material balance reads it."""
from __future__ import annotations

import math

KINDS = ("short", "excess", "above_cover")             # the Material balance's; `past_life` is on no object (#384 (g))
PAST_LIFE = "past_life"
LEVELS = ("local decision", "function review", "business review")       # said only where a fact's own names are not to hand (#383 (b))
COVER_AHEAD = 3                    # the periods ahead whose average requirement a cover is read in (as calc.purchases)
CLASS_RANK = {"D": 0, "C": 1, "B": 2, "A": 3}


def shortfall(rows: list[dict]) -> list[float]:
    """The new shortfall each period: how much more of the requirement goes unmet than was unmet at the period's opening."""
    out = []
    for r in rows:
        close, opening = float(r.get("closing_quantity") or 0.0), float(r.get("opening_quantity") or 0.0)
        out.append(max(0.0, max(0.0, -close) - max(0.0, -opening)))
    return out


def cut(short: float, lines: list[dict], order: list[dict]) -> list[tuple[dict, float]]:
    """The default cut of one period's shortfall (#343 (b)): the demand lines drawing on the material — each {cases, per_case
    (the material a case draws), gp_case, customer_class, product_class, brand, priority} — taken in the business's order until
    what is left fits the supply; the last line taken in part. Returns each line cut and the cases cut of it. Brand reads own
    brand or private label, private label first unless the direction says own first; priority reads the business's strategy
    for the line's cell, margin first unless it says share first, a cell not said sorting with margin (ambiguity #456 (e2))."""
    def key(l: dict) -> tuple:
        k = []
        for o in order:
            a = o["attribute"]
            d = (o.get("direction") or "").lower()
            if a == "brand":
                v = 0 if l.get("brand") == "private_label" else 1
                k.append(-v if d.startswith("own") else v)
            elif a == "priority":
                v = 1 if l.get("priority") == "share" else 0
                k.append(-v if d.startswith("share") else v)
            elif a in ("customer_class", "product_class"):
                v = CLASS_RANK.get(l.get(a) or "", -1)
                k.append(v if (o.get("direction") or "").startswith("D") else -v)
            elif a == "margin_per_unit":
                k.append(l["gp_case"] / l["per_case"] if l["per_case"] else math.inf)
            else:
                raise ValueError(f"the cut cannot read {a!r}")       # the supply check refuses it before a run; here too
        return tuple(k)
    out, left = [], short
    for l in sorted((l for l in lines if l["cases"] > 1e-9 and l["per_case"] > 1e-12), key=key):
        if left <= 1e-9:
            break
        take = min(l["cases"], left / l["per_case"])
        out.append((l, take))
        left -= take * l["per_case"]
    return out


def held_above(rows: list[dict], periods_of_use: float | None) -> list[float]:
    """Stock held above the declared cover each period, at the closing cost — working capital, at or above zero."""
    if periods_of_use is None:
        return [0.0] * len(rows)
    req = [float(r.get("requirement") or 0.0) for r in rows]
    out = []
    for i, r in enumerate(rows):
        ahead = req[i + 1:i + 1 + COVER_AHEAD] or [req[i]]
        limit = periods_of_use * sum(ahead) / len(ahead)
        q = float(r.get("closing_quantity") or 0.0)
        cost = (float(r["closing_value"]) / q) if q > 1e-9 and r.get("closing_value") is not None else 0.0
        out.append(max(0.0, q - limit) * cost)
    return out


def windows(periods: list[str], fiscal_year: dict[str, int]) -> dict[str, list[int]]:
    """The four windows, as indices into the plan's periods (#343 (h)): next month the first plan period, next half the next
    six, financial year what is left of the first period's financial year, total the horizon."""
    n = len(periods)
    fy = fiscal_year.get(periods[0]) if periods else None
    return {"month": list(range(min(1, n))), "half": list(range(min(6, n))),
            "year": [i for i, p in enumerate(periods) if fiscal_year.get(p) == fy], "total": list(range(n))}


def over(series: list[float], idx: list[int], stock: bool) -> float:
    """A measure over some periods: a flow summed; a balance at its largest (by size) — stock is not added across periods."""
    xs = [series[i] for i in idx if i < len(series)]
    if not xs:
        return 0.0
    return max(xs, key=abs) if stock else sum(xs)


def profile(series: list[float], stock: bool) -> list[float]:
    """One mark a rolling quarter: a run of three periods from the first."""
    return [over(series, list(range(i, min(i + 3, len(series)))), stock) for i in range(0, len(series), 3)]


def level(readings: list[tuple[str, float]], limits: dict[str, tuple[float, float]]) -> tuple[int, str | None]:
    """Whose decision (#343 (f), #383 (b), (d)): the highest level reached by any reading — (fact, its size over the horizon, in
    the measure the fact is valued in) — against that fact's own limits (its owner's, its review's); readings never added. A
    fact with no limits declared is not judged. Returns the level (0 its owner's, 1 its review's, 2 the reviews after) and
    the fact it is reached on (the first given)."""
    best, why = 0, None
    for f, x in readings:
        v = abs(x or 0.0)
        if v < 0.5 or f not in limits:
            continue
        lo, hi = limits[f]
        lv = 0 if v <= lo else 1 if v <= hi else 2
        if why is None or lv > best:
            best, why = lv, f
    return best, why


def worked(by: dict[str, list[float]], measures: list[dict]) -> dict[str, list[float]]:
    """The measures worked from others, where one is (none since ambiguity #425 (e): the business's definitions are each their
    own lines)."""
    out = dict(by)
    for m in measures:
        if m.get("worked_from"):
            parts = [out.get(x) or [] for x in m["worked_from"].split("+")]
            n = max((len(p) for p in parts), default=0)
            out[m["measure"]] = [sum((p[i] if i < len(p) else 0.0) for p in parts) for i in range(n)]
    return out


# ── the gaps of a plan, from what it holds (ambiguity #373 (b)) ─────────────────────────────────────────────────────────
# Read through `read(sql, *params) -> list[dict]`: the face's warehouse reader, or the run's (`plan.gap`, models/plan/gap.py),
# which resolves the tables it names. A plan's own inputs — a material plan's bills, allocation and production — come as
# `own`; without them, what stands in the IBP plan is read.

def world(read, version: str) -> dict:
    """What every cut reads, read once: the bills' lines of the key materials, the plan's standard gross profit by product,
    customer and period, and the classes."""
    bom = read("""select b.plant_code, b.component_material, b.parent_material, b.bill_code, b.quantity_per_case, h.is_primary from dims.ref_bom b
                  join dims.ref_bill h using (plant_code, parent_material, bill_code)
                  where b.component_material in (select input_code from dims.ref_key_material)""")
    # a finished good bought in draws on itself, a case a case: short of it, it is the sale that is lost (ambiguity #474 (d))
    bought = {r["material_code"]: r["plant_code"] for r in read("select material_code, plant_code from dims.product_source where source = 'bought'")}
    bom += [{"plant_code": pl, "component_material": m, "parent_material": m, "bill_code": None, "quantity_per_case": 1.0, "is_primary": True} for m, pl in bought.items()]
    fin = {}
    if bom:
        for r in read("""select material_code, account_code, period, sum(cases) c, sum(net_sales) s, sum(coalesce(cogs_std, cogs)) k
                         from plan.finance_plan where version_id = ? and material_code in (select parent_material from dims.ref_bom
                         where component_material in (select input_code from dims.ref_key_material) union select input_code from dims.ref_key_material) group by 1, 2, 3""", version):
            if r["c"]:
                fin.setdefault((r["material_code"], r["period"]), []).append((r["account_code"], float(r["c"]), float(r["s"] or 0), float(r["k"] or 0)))
    avg = {}
    for (m, _), xs in fin.items():
        a = avg.setdefault(m, {})
        for acc, c, ns, k in xs:
            e = a.setdefault(acc, [0.0, 0.0, 0.0]); e[0] += c; e[1] += ns; e[2] += k
    try:                                       # the business's priority by cell (ambiguity #456 (b)); none where the register is not built
        cells = read("select channel, sub_channel, category_code, priority from dims.strategy_priority")
    except Exception:                          # noqa: BLE001
        cells = []
    return {"bom": bom, "fin": fin, "avg": avg,
            "ccls": {r["account_code"]: r["customer_class"] for r in read("select account_code, customer_class from dims.ref_customer_class")},
            "pcls": {r["material_code"]: r["product_class"] for r in read("select material_code, product_class from dims.ref_product_class")},
            "mat": {r["material_code"]: (r["branded"], r["category_code"]) for r in read("select material_code, branded, category_code from dims.dim_material")},
            "acc": {r["account_code"]: (r["channel"], r["sub_channel"]) for r in read("select account_code, channel, sub_channel from dims.dim_account")},
            "cells": {(c["channel"], c["sub_channel"] or "", c["category_code"]): c["priority"] for c in cells}}


def priority_of(cells: dict, channel: str | None, sub_channel: str | None, category: str | None) -> str | None:
    """The business's priority for a sale (ambiguity #456 (b)): the cell of its account's channel and sub-channel in its
    product's category, else its channel's; None where none is said. A cell selects; nothing is keyed on it."""
    ch, sc = (channel or "").lower(), (sub_channel or "").lower()
    if sc and (ch, sc, category) in cells:
        return cells[(ch, sc, category)]
    return cells.get((ch, "", category))


def demand_lines(w: dict, plant: str, material: str, periods: list[str], production: dict, bills_in_use: list[dict]) -> dict[str, list[dict]]:
    """The demand lines drawing on a material at a plant, period by period: a product for a customer each — the cases the plant
    makes of the product split by the customers' share of its demand, what a case draws of the material through the bill in
    use, the standard gross profit a case, and the two classes. The products are those any bill of theirs draws on the
    material, each drawn in a period through the bill in use there, the primary where none is held; a product whose bill in
    use does not draw on the material draws none (ambiguity #438 (b)) — as the balance works the requirement."""
    bom = [r for r in w["bom"] if r["component_material"] == material and r["plant_code"] == plant]
    std = {r["parent_material"]: float(r["quantity_per_case"] or 0) for r in bom if r["is_primary"]}
    per_bill = {(r["parent_material"], r["bill_code"]): float(r["quantity_per_case"] or 0) for r in bom}
    products = {r["parent_material"] for r in bom}
    held = {}                                 # (product, period) → the bill in use, the latest held covering it
    for b in sorted(bills_in_use, key=lambda b: str(b.get("entered_at") or "")):
        if b["plant_code"] == plant and b["material_code"] in products:
            for p in periods:
                if (b.get("from_period") or "") <= p <= (b.get("to_period") or "9999"):
                    held[(b["material_code"], p)] = b["bill_code"]
    out: dict[str, list[dict]] = {}
    for p in periods:
        for m in products:
            made = float(production.get((m, p)) or 0.0)
            if made <= 1e-9:
                continue
            bill = held.get((m, p))
            per_case = per_bill.get((m, bill), 0.0) if bill else std.get(m, 0.0)
            if per_case <= 1e-12:
                continue
            xs = w["fin"].get((m, p)) or [(acc, c, ns, k) for acc, (c, ns, k) in (w["avg"].get(m) or {}).items()]
            tot = sum(x[1] for x in xs)
            for acc, c, ns, k in xs:
                if tot > 0 and c > 0:
                    out.setdefault(p, []).append({"product": m, "account": acc, "cases": made * c / tot, "per_case": per_case, "gp_case": (ns - k) / c,
                                                  "ns_case": ns / c, "cost_case": k / c,
                                                  "customer_class": w["ccls"].get(acc), "product_class": w["pcls"].get(m),
                                                  "brand": (w.get("mat", {}).get(m) or (None, None))[0],
                                                  "priority": priority_of(w.get("cells") or {}, *(w.get("acc", {}).get(acc) or (None, None)),
                                                                          (w.get("mat", {}).get(m) or (None, None))[1])})
    return out


def own_of_ibp(read, version: str) -> dict:
    """What the IBP plan holds of its own that a gap reads: the bills in use as entered, production by product at each plant
    as it stands — the allocation a term of the flow (ambiguity #384 (a)) — and what the flow alone would propose, which a
    share is read against, and that allocation."""
    production, original = {}, {}
    for r in read("select * from plan.production_requirement where version_id = ?", version):
        k = (r["plant_code"], r["material_code"], r["period"])
        production[k] = float(r["quantity"] or 0)
        original[k] = float(r["without_allocation"] if r.get("without_allocation") is not None else r["quantity"] or 0)
    for r in read("""select d.plant_code, d.material_code, d.period, sum(d.demand) asked from plan.plant_demand d join dims.product_source s
                     on s.material_code = d.material_code and s.plant_code = d.plant_code and s.source = 'bought' where d.version_id = ? group by all""", version):
        production[(r["plant_code"], r["material_code"], r["period"])] = original[(r["plant_code"], r["material_code"], r["period"])] = float(r["asked"] or 0)
    return {"bills_in_use": read("select * from plan.bill_in_use_act where version_id = ?", version),
            "alloc": read("select * from plan.allocation_act where version_id = ?", version),
            "production": production, "original": original}


def figures(read, version: str, balance: list[dict], own: dict | None = None) -> list[dict]:
    """The figures of a plan's gaps (#373 (b)): a row a kind of gap, material, plant, product, customer and period — the
    quantity in the fact's unit and the amount in the measure it is valued in. `short`: the cases lost, a line a product for a
    customer, costed in gross profit — the shares entered, then the default cut over what is left; a period short with no line
    to cut has a row of its own, nothing lost costed. `excess`: what will be written off, at cost. `above_cover`: what is held
    beyond the cover, in working capital at the closing cost. Product and customer are empty for the two that have none."""
    own = own or own_of_ibp(read, version)
    order = read("select attribute, direction from dims.ref_cut_order order by ord")
    cover = {(r["input_code"], r["plant_code"]): float(r["periods_of_use"]) for r in read("select * from dims.ref_cover_held")}
    bills_in_use, alloc, production, original = own["bills_in_use"], own["alloc"], own["production"], own["original"]
    w = world(read, version)
    by_mp: dict[tuple, list[dict]] = {}
    for r in balance:
        by_mp.setdefault((r["input_code"], r["plant_code"]), []).append(r)
    out = []
    row = lambda kind, mat, pl, period, quantity, measure, amount, product=None, customer=None, amount_kind=None, net_sales=None, cost=None: out.append(
        {"kind": kind, "input_code": mat, "plant_code": pl, "material_code": product, "account_code": customer, "period": period,
         "quantity": quantity, "measure": measure, "amount": amount, "amount_kind": amount_kind, "net_sales": net_sales, "cost": cost})

    def lost(mat, pl, period, l, c):           # a sale lost: its net sales and its cost held apart, each as its effect on profit (#425 (c))
        row("short", mat, pl, period, c, "steered", -l["gp_case"] * c, l["product"], l["account"], "sale_lost", -l["ns_case"] * c, l["cost_case"] * c)
    for (mat, pl), rs in sorted(by_mp.items()):
        rs = sorted(rs, key=lambda r: r["period"])
        idx = {r["period"]: i for i, r in enumerate(rs)}
        sf = shortfall(rs)
        shared = {(a["use"], a["period"]) for a in alloc if a["use_kind"] == "share" and a["input_code"] == mat and a["plant_code"] == pl}
        lines = demand_lines(w, pl, mat, [r["period"] for r in rs], {(m, p): x for (pp, m, p), x in production.items() if pp == pl}, bills_in_use) if any(sf) or shared else {}
        costed = set()
        for (m, p) in sorted(shared):
            if p in idx:
                gone = max(original.get((pl, m, p), 0.0) - production.get((pl, m, p), 0.0), 0.0)
                ls = [l for l in lines.get(p, []) if l["product"] == m] or [l for l in demand_lines(w, pl, mat, [p], {(m, p): gone}, bills_in_use).get(p, [])]
                tot = sum(l["cases"] for l in ls)
                for l in ls:
                    if tot and gone > 1e-9:
                        c = l["cases"] / tot * gone
                        lost(mat, pl, p, l, c); costed.add(p)
        for i, r in enumerate(rs):
            if sf[i] > 1e-9:
                ls = [l for l in lines.get(r["period"], []) if (l["product"], r["period"]) not in shared]
                drawn = sum(l["cases"] * l["per_case"] for l in ls)
                scale = (float(r.get("requirement") or 0) / drawn) if drawn > 1e-9 and r.get("requirement") else 1.0
                ls = [{**l, "per_case": l["per_case"] * scale} for l in ls]      # the lines draw what the balance requires
                for l, c in cut(sf[i], ls, order):
                    lost(mat, pl, r["period"], l, c); costed.add(r["period"])
                if r["period"] not in costed:
                    row("short", mat, pl, r["period"], None, "steered", 0.0, amount_kind="sale_lost", net_sales=0.0, cost=0.0)
        for r in rs:
            if float(r.get("excess_value") or 0.0) > 0.5:
                row("excess", mat, pl, r["period"], float(r.get("excess_quantity") or 0.0), "steered", -float(r["excess_value"]), amount_kind="write_off")
        wc = held_above(rs, cover.get((mat, pl)))
        for i, r in enumerate(rs):
            if wc[i] > 0.5:
                q = float(r.get("closing_quantity") or 0.0)
                cost = (float(r["closing_value"]) / q) if q > 1e-9 and r.get("closing_value") is not None else 0.0
                row("above_cover", mat, pl, r["period"], wc[i] / cost if cost else None, "working_capital", wc[i], amount_kind="above_cover")
    return out


def past_life(read, version: str) -> list[dict]:
    """Finished stock passing its life unsold (#384 (e)): a row a product, stocking point and period — the cases, and their
    standard cost in gross profit, below zero. The standard is the one the business plan of the period's fiscal year set for
    the product at its primary plant (or, where none is set there, at any plant); a year with none set reads the latest set
    before it, else the earliest. Nothing is written off: the cases stay in the flow."""
    rows = read("select node_code, material_code, period, fiscal_year, past_life from plan.inventory_flow where version_id = ? and past_life > 0", version)
    if not rows:
        return []
    std: dict[str, dict[int, dict[str, float]]] = {}
    for r in read("select material_code, plant_code, fiscal_year, std_cost from plan.standard_cost where std_cost is not null"):
        std.setdefault(r["material_code"], {}).setdefault(int(r["fiscal_year"]), {})[r["plant_code"]] = float(r["std_cost"])
    home = {r["material_code"]: r["plant_code"] for r in read("select material_code, plant_code from dims.ref_route where is_primary")}

    def cost(m: str, fy: int) -> float | None:
        years = std.get(m) or {}
        if not years:
            return None
        y = max((x for x in years if x <= fy), default=min(years))
        at = years[y]
        return at.get(home.get(m)) if home.get(m) in at else next(iter(at.values()))
    out = []
    for r in rows:
        c, q = cost(r["material_code"], int(r["fiscal_year"])), float(r["past_life"])
        out.append({"kind": PAST_LIFE, "input_code": None, "plant_code": r["node_code"], "material_code": r["material_code"], "account_code": None,
                    "period": r["period"], "quantity": q, "measure": "steered", "amount": -q * c if c is not None else None, "amount_kind": "write_off",
                    "net_sales": None, "cost": None})
    return out
