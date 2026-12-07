"""Supply contracts (ambiguity #285): each contract's position in a plan — what the balance draws of it, cycle by cycle,
against what it obliges and entitles, or for a crop against what its area was contracted to yield (#286) — two tables, continuous supply and seasonal intake, a contract's cycle a row. Two pages over the same function
(`calc.contracts.position`), beside the two balances they are read from:

- under Purchasing, on one of the planner's own purchasing plans: the position of its balance as typed, so a receipt
  typed on the Material balance moves it at once. A plant the plan was not made for is taken as calling off to schedule.
- under Cost of goods, on the IBP plan: the position of the balance standing there (plan.material_stock), read only.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

from chassis.warehouse import Busy, q

from calc import contracts as C

from . import figures, purchasing_plan
from .figures import Filter, Measure

PAGE = """<h1>{{ title }}<small>{{ (version|plan) if finance else p.name }} · {{ 'the position of the Plan\\'s balance, read only' if finance else 'the position of this plan\\'s balance as it is typed' }}</small></h1>
<div class="cards">{% for c in cards %}<div class="card stat"><span>{{ c.label }}</span><b>{{ c.show }}</b><div class="small muted">{{ c.says }}</div></div>{% endfor %}</div>
<h2>Continuous supply</h2>
{{ grid_choice(g) }}
{{ grid_table(g) }}
<p class="hint">A row is one contract in one fiscal year. Each plant calls off against it period by period, and a year the term covers part of carries that part of the minimum and maximum. Everything a plant the contract delivers to receives of the material draws it down — its scheduled call-off and any additional receipt. The cumulative starts from what was called off in the year before the plan opened, taken at the schedule. <b>Still to take</b> is what remains of the minimum, an obligation; <b>right not yet used</b> is what may still be taken up to the maximum. A period over its limit and a year over its maximum are marked; a year that ends under its minimum is marked at its last period, where the plan reaches it.</p>
<h2>Seasonal intake</h2>
{{ grid_choice(s) }}
{{ grid_table(s) }}
<p class="hint">A row is one crop in one season. The contract is for an area — the hectares contracted for delivery to each plant — and the business takes whatever it yields, in the intake window: there is no minimum to reach and no right left to use. The crop is the area × the yield expected of a hectare at contract × the yield now expected, an assumption of the plan held as a percentage of the contract's and amended on the assumptions page; it is spread evenly over the periods of the window. <b>Bought on top</b> is what the plan buys beside the crop in the window, an additional receipt, and is no part of it. Outside the window nothing more can be had from the contract.</p>
<p class="hint">Nothing is prevented here and no price changes: {% if finance %}the balance is on <a href="{{ url_for('plan.material_stock') }}">Material stock</a>.{% else %}receipts are typed on the <a href="{{ url_for('plan.material_purchases') }}">Material balance</a>.{% endif %}</p>
{{ grid_style() }}"""

NONE = """<h1>Supply contracts<small>a purchasing plan's contract position</small></h1>
<p class="lede">You have no purchasing plan yet. Make one on <a href="{{ url_for('plan.purchasing_plans') }}">My plans</a>; it opens here.</p>"""

WAIT = """<h1>Supply contracts</h1><p class="lede">No contract is declared in the warehouse yet: they are there after the next run.</p>"""


def _q0(x: float) -> str:
    return f"{x:,.0f}"


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    from . import reads

    def view(finance: bool):
        c = ctx_fn(); who = who_fn()
        active = "supply_contracts" if finance else "contracts"
        try:
            contracts = q("select * from dims.ref_supply_contract order by kind, contract_code")
        except Busy:
            raise
        except Exception:                                 # the table is made by a run
            return page(WAIT, title="Supply contracts", active=active)
        cal = q("select period, fiscal_year, fiscal_period from dims.dim_period order by period")
        names = {r["material_code"]: r for r in q("select material_code, material_name, base_uom from dims.dim_input_material")}
        plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
        p, absent = None, set()
        if finance:
            version = c.get("version") or reads.default_version()
            stock = q("select * from plan.material_stock where version_id = ?", version)
            keys = q("select * from dims.ref_key_material")
            vp = reads.version_periods(version)
        else:
            p = purchasing_plan.plan(c.get("purchasing"))
            if not p or p["owner"] != who:
                return page(NONE, title="Supply contracts", active=active)
            version = None
            stock = purchasing_plan.balance(p)
            keys = [{**k, "contract_quantity": purchasing_plan._num(k.get("contract_quantity"))} for k in purchasing_plan.structures(p, "dims.ref_key_material")]
            vp = purchasing_plan.periods(p)
            absent = {x for ct in contracts for x in ct["plants"].split(",")} - set(p["plants"])
            contracts = [ct for ct in contracts if set(ct["plants"].split(",")) & set(p["plants"])]
        by_code = {ct["contract_code"]: ct for ct in contracts}
        every = sorted({x for ct in contracts for x in ct["plants"].split(",")})
        said = lambda ct: ", ".join(plants.get(x, x) + (" (not in this plan: taken as scheduled)" if x in absent else "") for x in ct["plants"].split(","))
        rows: dict = {"continuous": {}, "seasonal": {}}
        for r in C.position(stock, contracts, keys, cal, absent):
            ct = by_code[r["contract_code"]]; nm = names.get(ct["input_code"]) or {}; u = nm.get("base_uom") or ""
            head = {"code": f"{r['contract_code']}~{r['cycle']}", "attrs": {"material": ct["input_code"]}, "by": {}, "marks": set()}
            common = [f"{_q0(r['before'])} {u} received before the plan opens" if r["before"] else "", "" if r["complete"] else "the plan ends before the cycle does", ct["note"] or ""]
            at = {f"at_{pl}": v for pl, v in r["by_plant"].items()}
            if r["kind"] == "seasonal":
                vs = (r["estimate"] / r["at_contract"] - 1.0) if r["at_contract"] and r["complete"] else None
                row = rows["seasonal"].setdefault((r["contract_code"], r["cycle"]), {
                    **head, "label": f"{ct['contract_name']} · FY{r['cycle']} intake {ct['season']}",
                    "level": " · ".join(x for x in [
                        nm.get("material_name") or ct["input_code"],
                        f"{_q0(r['area'])} ha contracted, {ct['yield_per_hectare']:g} {u} a hectare at contract: {_q0(r['at_contract'])} {u}" if r["at_contract"] else "",
                        f"the plan's estimate {_q0(r['estimate'])} {u}" + (f", {vs:+.0%} on the contract's" if vs is not None and abs(vs) > 5e-4 else ", as contracted" if vs is not None else ""),
                        "delivers to " + said(ct), *common] if x), "vs": vs})
                row["by"][r["period"]] = {**r, **at}
                continue
            row = rows["continuous"].setdefault((r["contract_code"], r["cycle"]), {
                **head, "label": f"{ct['contract_name']} · FY{r['cycle']}",
                "level": " · ".join(x for x in [
                    nm.get("material_name") or ct["input_code"], f"takes {_q0(r['minimum'])} to {_q0(r['maximum'])} {u}",
                    f"at most {_q0(r['period_limit'])} a period" if r["period_limit"] else "", "delivers to " + said(ct), *common] if x)})
            says = [x for x in [f"over the period's limit {_q0(r['period_limit'])}" if r["over_limit"] else "", "over the maximum" if r["over_maximum"] else "",
                                f"ends {_q0(r['minimum'] - r['cumulative'])} under the minimum" if r["under_minimum"] else ""] if x]
            row["marks"] |= {k for k in ("over_limit", "over_maximum", "under_minimum") if r[k]}
            row["by"][r["period"]] = {**r, **at, "says": "; ".join(says) or None,
                                      "drawn_cls": "over" if r["over_limit"] else "", "cumulative_cls": "over" if r["over_maximum"] else "",
                                      "remaining_obligation_cls": "near" if r["under_minimum"] else ""}
        by_plant = [Measure(f"at_{pl}", f"at {plants.get(pl, pl)}", total=False) for pl in every]
        cols = figures.columns(vp, actuals=False, quarters=False)
        material = lambda rs: [Filter("material", "material", tuple(sorted({(r["attrs"]["material"], (names.get(r["attrs"]["material"]) or {}).get("material_name") or r["attrs"]["material"]) for r in rs.values()}, key=lambda x: x[1])))]
        g = figures.table("con", list(rows["continuous"].values()),
                          [Measure("drawn", "drawn in the period", total=False), *by_plant, Measure("cumulative", "cumulative", year="last", note="says", total=False),
                           Measure("remaining_obligation", "still to take", year="last", total=False), Measure("remaining_right", "right not yet used", year="last", total=False)],
                          "cumulative", cols, row_head="Continuous supply", filters=material(rows["continuous"]), year_says="plan periods",
                          empty="No continuous contract has a cycle in the periods this plan plans.", movement=True)
        s = figures.table("crop", list(rows["seasonal"].values()),
                          [Measure("drawn", "crop received", total=False), *by_plant, Measure("cumulative", "cumulative", year="last", total=False),
                           Measure("to_come", "crop still to come", year="last", total=False), Measure("on_top", "bought on top", total=False)],
                          "cumulative", cols, row_head="Seasonal intake", filters=material(rows["seasonal"]), year_says="plan periods",
                          empty="No crop has an intake window in the periods this plan plans.", movement=True)
        n = lambda k: sum(1 for r in rows["continuous"].values() if k in r["marks"])
        off = [r for r in rows["seasonal"].values() if r["vs"] is not None and abs(r["vs"]) > 5e-4]
        cards = [{"label": "Contracts", "show": str(len({k[0] for rs in rows.values() for k in rs})), "says": f"{len(rows['continuous'])} supply cycles and {len(rows['seasonal'])} intake seasons in the periods this plan plans"},
                 {"label": "Over the maximum", "show": str(n("over_maximum")), "says": "supply cycles where the plan takes more than the contract entitles"},
                 {"label": "Ending under the minimum", "show": str(n("under_minimum")), "says": "supply cycles the plan leaves with an obligation not taken"},
                 {"label": "Over a period's limit", "show": str(n("over_limit")), "says": "supply cycles with a period taking more than the contract allows in one"},
                 {"label": "Crops off their contract", "show": str(len(off)), "says": "; ".join(f"{r['label'].split(' · ')[0]} {r['vs']:+.0%}" for r in off[:3]) or "every season's estimate is the crop its area was contracted to yield"}]
        return page(figures.MACROS + PAGE, title="Supply contracts", active=active, width="none", finance=finance, version=version, p=p, g=g, s=s, cards=cards)

    @bp.get("/purchasing/contracts")
    def purchasing_contracts():
        try:
            return view(False)
        except Busy as e:
            return busy("Supply contracts", e)

    @bp.get("/costs/supply_contracts")
    def supply_contracts():
        try:
            return view(True)
        except Busy as e:
            return busy("Supply contracts", e)
