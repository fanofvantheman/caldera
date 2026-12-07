"""Supply contracts (ambiguity #285): each contract's position in a plan — what the balance draws of it, cycle by cycle,
against what it obliges and entitles — as one table, a contract's cycle a row. Two pages over the same function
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

KIND_SAYS = {"continuous": "continuous supply", "seasonal": "seasonal intake"}

PAGE = """<h1>{{ title }}<small>{{ (version|plan) if finance else p.name }} · {{ 'the position of the Plan\\'s balance, read only' if finance else 'the position of this plan\\'s balance as it is typed' }}</small></h1>
<div class="cards">{% for c in cards %}<div class="card stat"><span>{{ c.label }}</span><b>{{ c.show }}</b><div class="small muted">{{ c.says }}</div></div>{% endfor %}</div>
{{ grid_choice(g) }}
{{ grid_table(g) }}
<p class="hint">A row is one contract in one of its cycles. A <b>continuous supply</b> contract runs through its term and its cycle is the fiscal year: each plant calls off against it period by period, and a year the term covers part of carries that part of the minimum and maximum. A <b>seasonal intake</b> contract is for a crop: its cycle is the intake window, what is contracted arrives then whether or not it is needed then, and what is not taken in the window cannot be bought later. Everything a plant the contract delivers to receives of the material in the cycle draws it down — its scheduled call-off and any additional receipt. The cumulative starts from what was called off in the cycle before the plan opened, taken at the schedule. <b>Still to take</b> is what remains of the minimum, an obligation; <b>right not yet used</b> is what may still be taken up to the maximum. A period over its limit and a cycle over its maximum are marked; a cycle that ends under its minimum is marked at its last period, where the plan reaches it. Nothing is prevented here and no price changes: {% if finance %}the balance is on <a href="{{ url_for('plan.material_stock') }}">Material stock</a>.{% else %}receipts are typed on the <a href="{{ url_for('plan.material_purchases') }}">Material balance</a>.{% endif %}</p>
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
        rows: dict = {}
        for r in C.position(stock, contracts, keys, cal, absent):
            ct = by_code[r["contract_code"]]; nm = names.get(ct["input_code"]) or {}; u = nm.get("base_uom") or ""
            cycle = f"FY{r['cycle']}" + (f" intake {ct['season']}" if ct["kind"] == "seasonal" else "")
            row = rows.setdefault((r["contract_code"], r["cycle"]), {
                "code": f"{r['contract_code']}~{r['cycle']}", "label": f"{ct['contract_name']} · {cycle}",
                "level": " · ".join(x for x in [
                    nm.get("material_name") or ct["input_code"], KIND_SAYS[ct["kind"]],
                    f"takes {_q0(r['minimum'])} to {_q0(r['maximum'])} {u}", f"at most {_q0(r['period_limit'])} a period" if r["period_limit"] else "",
                    "delivers to " + ", ".join(plants.get(x, x) + (" (not in this plan: at schedule)" if x in absent else "") for x in ct["plants"].split(",")),
                    f"{_q0(r['before'])} {u} called off before the plan opens" if r["before"] else "",
                    "" if r["complete"] else "the plan ends before the cycle does", ct["note"] or ""] if x),
                "attrs": {"kind": ct["kind"], "material": ct["input_code"]}, "by": {}, "marks": set()})
            says = [x for x in [f"over the period's limit {_q0(r['period_limit'])}" if r["over_limit"] else "", "over the maximum" if r["over_maximum"] else "",
                                f"ends {_q0(r['minimum'] - r['cumulative'])} under the minimum" if r["under_minimum"] else ""] if x]
            row["marks"] |= {k for k in ("over_limit", "over_maximum", "under_minimum") if r[k]}
            row["by"][r["period"]] = {**r, **{f"at_{pl}": v for pl, v in r["by_plant"].items()}, "says": "; ".join(says) or None,
                                      "drawn_cls": "over" if r["over_limit"] else "", "cumulative_cls": "over" if r["over_maximum"] else "",
                                      "remaining_obligation_cls": "near" if r["under_minimum"] else ""}
        measures = [Measure("drawn", "drawn in the period", total=False)] + \
                   [Measure(f"at_{pl}", f"at {plants.get(pl, pl)}", total=False) for pl in every] + \
                   [Measure("cumulative", "cumulative", year="last", note="says", total=False),
                    Measure("remaining_obligation", "still to take", year="last", total=False),
                    Measure("remaining_right", "right not yet used", year="last", total=False)]
        filters = [Filter("kind", "kind", tuple((k, v) for k, v in KIND_SAYS.items() if any(r["attrs"]["kind"] == k for r in rows.values()))),
                   Filter("material", "material", tuple(sorted({(r["attrs"]["material"], (names.get(r["attrs"]["material"]) or {}).get("material_name") or r["attrs"]["material"]) for r in rows.values()}, key=lambda x: x[1])))]
        g = figures.table("con", list(rows.values()), measures, "cumulative", figures.columns(vp, actuals=False, quarters=False), row_head="Supply contracts",
                          filters=filters, year_says="plan periods", empty="No contract has a cycle in the periods this plan plans.", movement=True)
        n = lambda k: sum(1 for r in rows.values() if k in r["marks"])
        cards = [{"label": "Contracts", "show": str(len({k[0] for k in rows})), "says": f"{len(rows)} cycle{'s' if len(rows) != 1 else ''} in the periods this plan plans"},
                 {"label": "Over the maximum", "show": str(n("over_maximum")), "says": "cycles where the plan takes more than the contract entitles"},
                 {"label": "Ending under the minimum", "show": str(n("under_minimum")), "says": "cycles the plan leaves with an obligation not taken"},
                 {"label": "Over a period's limit", "show": str(n("over_limit")), "says": "cycles with a period taking more than the contract allows in one"}]
        return page(figures.MACROS + PAGE, title="Supply contracts", active=active, width="none", finance=finance, version=version, p=p, g=g, cards=cards)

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
