"""The gaps of the plan presenting (ambiguity #343, #344): what the calculation (`calc/gaps.py`) is worked from, gathered
once — the balance of the plan presenting (the warehouse's for the IBP plan, a material plan's own through the one reading
#319 has), the demand lines a shortage is cut over, the classes and the order of the cut, the cover declared, the limits,
and the responses planned in the plan. A page never works a gap itself: it asks `of_plan`.

Each gap: {object, material, label, plant, plant_name, kind, says, periods, by: {measure: [a figure a period]},
level, behind, responses: [{response, name, fact, planned, screen}]}. Only the Material balance has gaps in this build."""
from __future__ import annotations

from chassis.warehouse import q

from calc import gaps as G

OBJECT = "balance"                         # the object the gaps of this build are on (#343 (a))
SAYS = {"short": "short of requirement", "excess": "more than can be used, written off", "above_cover": "held above cover"}


def measures() -> list[dict]:
    return q("select measure, measure_name, ord, worked_from, stock from dims.ref_gap_measure order by ord")


def responses() -> list[dict]:
    return q("select response, response_name, fact, answers, measure, cost_read, ord from dims.ref_response order by ord")


def object_facts() -> list[str]:
    """The facts the Material balance holds, as far as a gap goes: those its responses enter. A person who prepares one at a
    plant has that plant's gaps as their own (#343 (k))."""
    return sorted({r["fact"] for r in responses()})


def _world(version: str) -> dict:
    """What every cut reads, read once: the bills' lines of the key materials, the plan's standard gross profit by product,
    customer and period, and the classes."""
    bom = q("""select b.plant_code, b.component_material, b.parent_material, b.bill_code, b.quantity_per_case, h.is_primary from dims.ref_bom b
               join dims.ref_bill h using (plant_code, parent_material, bill_code)
               where b.component_material in (select input_code from dims.ref_key_material)""")
    products = sorted({r["parent_material"] for r in bom})
    fin = {}
    if products:
        for r in q(f"""select material_code, account_code, period, sum(cases) c, sum(net_sales) s, sum(coalesce(cogs_std, cogs)) k
                       from plan.finance_plan where version_id = ? and material_code in (select parent_material from dims.ref_bom
                       where component_material in (select input_code from dims.ref_key_material)) group by 1, 2, 3""", version):
            if r["c"]:
                fin.setdefault((r["material_code"], r["period"]), []).append((r["account_code"], float(r["c"]), float(r["s"] or 0) - float(r["k"] or 0)))
    avg = {}
    for (m, _), xs in fin.items():
        a = avg.setdefault(m, {})
        for acc, c, gp in xs:
            e = a.setdefault(acc, [0.0, 0.0]); e[0] += c; e[1] += gp
    return {"bom": bom, "fin": fin, "avg": avg,
            "ccls": {r["account_code"]: r["customer_class"] for r in q("select account_code, customer_class from dims.ref_customer_class")},
            "pcls": {r["material_code"]: r["product_class"] for r in q("select material_code, product_class from dims.ref_product_class")}}


def _lines(w: dict, plant: str, material: str, periods: list[str], production: dict, bills_in_use: list[dict]) -> dict[str, list[dict]]:
    """The demand lines drawing on a material at a plant, period by period: a product for a customer each — the cases the plant
    makes of the product split by the customers' share of its demand, what a case draws of the material through the bill in
    use, the standard gross profit a case, and the two classes."""
    bom = [r for r in w["bom"] if r["component_material"] == material and r["plant_code"] == plant]
    std = {r["parent_material"]: float(r["quantity_per_case"] or 0) for r in bom if r["is_primary"]}
    per_bill = {(r["parent_material"], r["bill_code"]): float(r["quantity_per_case"] or 0) for r in bom}
    products = set(std)
    held = {}                                 # (product, period) → the bill in use, the latest held covering it
    for b in sorted(bills_in_use, key=lambda b: b.get("entered_at") or ""):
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
            per_case = per_bill.get((m, bill), 0.0) if bill else std[m]
            xs = w["fin"].get((m, p)) or [(acc, c, gp) for acc, (c, gp) in (w["avg"].get(m) or {}).items()]
            tot = sum(c for _, c, _ in xs)
            for acc, c, gp in xs:
                if tot > 0 and c > 0:
                    out.setdefault(p, []).append({"product": m, "account": acc, "cases": made * c / tot, "per_case": per_case, "gp_case": gp / c,
                                                  "customer_class": w["ccls"].get(acc), "product_class": w["pcls"].get(m)})
    return out


def of_plan(version: str, rows: list[dict] | None = None, plan: dict | None = None) -> dict:
    """Every gap of the plan presenting, with the periods, the windows and the measures they are read in. `rows`: the balance of
    the material plan presenting (`purchasing_plan.balance`), with `plan` that plan; None: what stands in the IBP plan."""
    from . import purchasing_plan as W
    rows = rows if rows is not None else q("select * from plan.material_stock where version_id = ? order by input_code, plant_code, period", version)
    ms = measures()
    names = [m["measure"] for m in ms]
    stock = {m["measure"]: bool(m["stock"]) for m in ms}
    limits = {r["measure"]: (float(r["local_up_to"]), float(r["function_up_to"])) for r in q("select * from dims.ref_delegation_limit")}
    missing = [m for m in names if m not in limits]
    if missing:                               # the supply check refuses such a world before a run; a page refuses it too
        raise ValueError(f"no delegation limits declared for {', '.join(missing)}")
    order = q("select attribute, direction from dims.ref_cut_order order by ord")
    cover = {(r["input_code"], r["plant_code"]): float(r["periods_of_use"]) for r in q("select * from dims.ref_cover_held")}
    resp = responses()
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
        freight = [{**f, "amount": f.get("amount")} for f in W.freight(plan["id"]).values()]
        production, original = {}, {}
        for pl, cid in plan["reads"]["consumption"].items():
            for r in W._read_csv(W._plans_dir() / plan["id"] / "copies" / cid / "plan.production_requirement.csv"):
                if r.get("plant_code") == pl:
                    original[(pl, r["material_code"], r["period"])] = float(r.get("quantity") or 0)
        production = dict(original)
        for a in alloc:
            if a["use_kind"] == "share" and a.get("cases") is not None:
                production[(a["plant_code"], a["use"], a["period"])] = float(a["cases"])
            elif a["use_kind"] == "pack" and a.get("cases") is not None:
                k = (a["plant_code"], a["use"], a["period"]); production[k] = production.get(k, 0.0) + float(a["cases"])
    else:
        bills_in_use = q("select * from plan.bill_in_use_act where version_id = ?", version)
        alloc = []
        freight = q("select input_code, from_plant, to_plant, period, amount from plan.transfer_freight where version_id = ?", version)
        production = {(r["plant_code"], r["material_code"], r["period"]): float(r["quantity"] or 0)
                      for r in q("select plant_code, material_code, period, quantity from plan.production_requirement where version_id = ?", version)}
        original = production
    world = _world(version)
    labels = {r["material_code"]: r["material_name"] for r in q("select material_code, material_name from dims.dim_input_material")}
    plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
    gaps = []
    for (mat, pl), rs in sorted(by_mp.items()):
        rs = sorted(rs, key=lambda r: r["period"])
        idx = {r["period"]: i for i, r in enumerate(rs)}
        n = len(rs)
        zero = lambda: [0.0] * n
        found = {}
        # short: the shares entered, then the default cut over what is left
        sf = G.shortfall(rs)
        gp = zero()
        shared = {(a["use"], a["period"]) for a in alloc if a["use_kind"] == "share" and a["input_code"] == mat and a["plant_code"] == pl}
        lines = _lines(world, pl, mat, [r["period"] for r in rs], {(m, p): x for (pp, m, p), x in production.items() if pp == pl}, bills_in_use) if any(sf) or shared else {}
        for (m, p) in shared:
            if p in idx:
                lost = original.get((pl, m, p), 0.0) - production.get((pl, m, p), 0.0)
                ls = [l for l in lines.get(p, []) if l["product"] == m] or [l for l in _lines(world, pl, mat, [p], {(m, p): max(lost, 0.0)}, bills_in_use).get(p, [])]
                tot = sum(l["cases"] for l in ls)
                gp[idx[p]] -= sum(l["gp_case"] * l["cases"] / tot * max(lost, 0.0) for l in ls) if tot else 0.0
        for i, r in enumerate(rs):
            if sf[i] > 1e-9:
                ls = [l for l in lines.get(r["period"], []) if (l["product"], r["period"]) not in shared]
                drawn = sum(l["cases"] * l["per_case"] for l in ls)
                scale = (float(r.get("requirement") or 0) / drawn) if drawn > 1e-9 and r.get("requirement") else 1.0
                ls = [{**l, "per_case": l["per_case"] * scale} for l in ls]      # the lines draw what the balance requires
                gp[i] -= sum(l["gp_case"] * c for l, c in G.cut(sf[i], ls, order))
        if any(abs(x) > 0.5 for x in gp) or any(sf):
            fr = zero()
            for f in freight:
                if f["input_code"] == mat and f["to_plant"] == pl and f["period"] in idx and f.get("amount") not in (None, ""):
                    fr[idx[f["period"]]] -= float(f["amount"])
            found["short"] = {"gross_profit": gp, "opex": fr, "working_capital": zero(), "depreciation": zero(),
                              "first": next((rs[i]["period"] for i in range(n) if sf[i] > 1e-9 or abs(gp[i]) > 0.5), None)}
        ex = [-float(r.get("excess_value") or 0.0) for r in rs]
        if any(x < -0.5 for x in ex):
            found["excess"] = {"gross_profit": ex, "opex": zero(), "working_capital": zero(), "depreciation": zero(),
                               "first": next((rs[i]["period"] for i in range(n) if ex[i] < -0.5), None)}
        wc = G.held_above(rs, cover.get((mat, pl)))
        if any(x > 0.5 for x in wc):
            fr = zero()
            for f in freight:
                if f["input_code"] == mat and f["from_plant"] == pl and f["period"] in idx and f.get("amount") not in (None, ""):
                    fr[idx[f["period"]]] -= float(f["amount"])
            found["above_cover"] = {"gross_profit": zero(), "opex": fr, "working_capital": wc, "depreciation": zero(),
                                    "first": next((rs[i]["period"] for i in range(n) if wc[i] > 0.5), None)}
        for kind, by in found.items():
            first = by.pop("first")
            # to a common period axis: a plant's balance can start later than the plan's first period
            full = {m: [0.0] * len(periods) for m in by}
            for m, xs in by.items():
                for i, r in enumerate(rs):
                    full[m][periods.index(r["period"])] = xs[i]
            full = G.worked(full, ms)
            tot = {m: G.over(full[m], list(range(len(periods))), stock[m]) for m in names}
            lv, behind = G.level(tot, limits, names)
            planned = _planned(world, mat, pl, rs, bills_in_use, alloc)
            gaps.append({"object": OBJECT, "material": mat, "label": labels.get(mat, mat), "plant": pl, "plant_name": plants.get(pl, pl),
                         "kind": kind, "says": SAYS[kind], "first": first, "by": {m: [round(x) for x in full[m]] for m in names},
                         "total": {m: round(tot[m]) for m in names}, "level": lv, "behind": behind,
                         "responses": [{"response": r["response"], "name": r["response_name"], "fact": r["fact"], "measure": r["measure"],
                                        "planned": r["response"] in planned} for r in resp if kind in (r["answers"] or "").split(",")]})
    return {"periods": periods, "windows": G.windows(periods, fy), "fy_end": [i for i in range(1, len(periods)) if fy.get(periods[i]) != fy.get(periods[i - 1])],
            "measures": [{"measure": m["measure"], "name": m["measure_name"], "stock": bool(m["stock"]), "limits": limits[m["measure"]]} for m in ms],
            "levels": list(G.LEVELS), "gaps": gaps}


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
