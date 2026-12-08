"""Supply contracts (ambiguity #285, #286, #291): the register procurement keeps — a contract and a line for each plant it
delivers to — and each contract's position in a plan: what the balance draws of it, cycle by cycle, against what it
obliges and entitles, or for a crop against what its area was contracted to yield. Two tables, continuous supply and
seasonal intake, a contract's cycle a row, over one function (`calc.contracts.position`); the page stands beside the two
balances it reads:

- under Purchasing, on one of the planner's own purchasing plans: the position of its balance as typed, so a receipt
  typed on the Material balance moves it at once. A plant the plan was not made for is taken as scheduled.
- under Cost of goods, on the IBP plan: the position of the balance standing there (plan.material_stock).

The contracts are read from the register as it stands — what was loaded and every act placed since — so a contract
added or changed shows here at once; a balance reads it at the next run. Whoever prepares the fact `supply_contracts`
keeps them here: each save is one act, the contract and its lines placed whole.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import datetime as dt
import re

from chassis import receipts
from chassis.landing import LogLanding
from chassis.warehouse import Busy, q
from flask import redirect, request, url_for

from calc import contracts as C

from . import figures, purchasing_plan
from .figures import Filter, Measure
from .planning_roles import _latest

FACT = "supply_contracts"
NUMBERS = ("minimum_quantity", "maximum_quantity", "period_limit", "yield_per_hectare", "price", "lead_periods", "option_notice_periods", "option_last_period",
           "option_price", "shortfall_charge", "over_max_price")
TERMS = ("option_notice_periods", "option_last_period", "option_price", "option_condition", "shortfall_charge", "over_max_price", "carry_shortfall", "carry_unused")
CONTRACTS = LogLanding("plan", "reg_supply_contract", ["contract_code", "contract_name", "supplier", "input_code", "kind", "term_from", "term_through", *NUMBERS[:3],
                                                       "yield_per_hectare", "yield_assumption", "price", "price_index", "note", "status", "set_by", "set_on", "region",
                                                       "state", "lead_periods", "matched_to", "currency", "option_notice_periods", "option_last_period",
                                                       "option_price", "option_condition", "shortfall_charge", "over_max_price", "carry_shortfall", "carry_unused"])
LINES = LogLanding("plan", "reg_supply_contract_line", ["contract_code", "plant_code", "call_off_quantity", "area", "status", "set_by", "set_on"])
KINDS = {"continuous": "continuous supply", "seasonal": "seasonal intake", "market": "open market"}
STATES = {"agreed": "agreed — from the ERP, read only here", "anticipated": "anticipated — kept here until the ERP's contract arrives", "market": "open market — an indicative price"}

PAGE = """<h1>{{ title }}<small>{{ (version|plan) if finance else p.name }} · {{ 'the position of the balance standing in the Plan' if finance else 'the position of the balance of this plan as it is typed' }}</small></h1>
<div class="cards">{% for c in cards %}<div class="card stat"><span>{{ c.label }}</span><b>{{ c.show }}</b><div class="small muted">{{ c.says }}</div></div>{% endfor %}</div>
{% if waiting %}<p class="hint"><b>{{ waiting }} change{{ '' if waiting == 1 else 's' }} to the contracts wait{{ 's' if waiting == 1 else '' }} for the next run.</b> The positions below read the contracts as they now stand; a balance reads them after the run{{ '' if finance else ', and a purchasing plan when it is made' }}.</p>{% endif %}
<p class="hint">A source of supply is somewhere a quantity can come from, with a price and a lead time: a contract, a crop's contract, or the open market. Several may be open to one material at a plant; the planner chooses between them quantity by quantity on the Material balance. An <b>agreed</b> source is the ERP's and is changed by nobody here; an <b>anticipated</b> one is kept here until the ERP's contract arrives, and is then matched to it; the <b>open market</b> carries an indicative price.</p>
<h2>Continuous supply</h2>
{{ grid_choice(g) }}
{{ grid_table(g) }}
<p class="hint">A row is one contract in one fiscal year. Each plant calls off against it period by period, and a year the term covers part of carries that part of the minimum and maximum. Everything a plant the contract delivers to receives of the material draws it down — its scheduled call-off and any additional receipt. The cumulative starts from what was called off in the year before the plan opened, taken at the schedule. <b>Still to take</b> is what remains of the minimum, an obligation; <b>right not yet used</b> is what may still be taken up to the maximum. A period over its limit and a year over its maximum are marked; a year that ends under its minimum is marked at its last period, where the plan reaches it.</p>
<h2>Seasonal intake</h2>
{{ grid_choice(s) }}
{{ grid_table(s) }}
<p class="hint">A row is one crop in one season. The contract is for an area — the hectares contracted for delivery to each plant — and the business takes whatever it yields, in the intake window: there is no minimum to reach and no right left to use. The crop is what each field is now expected to deliver — kept field by field behind expected intake on the Material balance, from the area × the yield expected of a hectare at contract — spread evenly over its variety's window. <b>Bought on top</b> is what the plan buys beside the crop in the window, an additional receipt, and is no part of it. Outside the window nothing more can be had from the contract.</p>
<p class="hint">Nothing is prevented here and no price changes: {% if finance %}the balance is on <a href="{{ url_for('plan.material_stock') }}">Material stock</a>.{% else %}receipts are typed on the <a href="{{ url_for('plan.material_purchases') }}">Material balance</a>.{% endif %}</p>
<h2 id="file">Sources on file<span class="count">{{ contracts|length }} live · kept by {{ owner.type_name or 'nobody yet' }}{{ ' — yours to keep' if may else ', read only for you' }}</span></h2>
<p class="hint">A contract is what was agreed with one supplier for one material; a line is one plant it delivers to. A line of a continuous contract carries the plant's scheduled call-off a period; a line of a seasonal one the hectares contracted for delivery to the plant. A figure left empty on a line takes the plant off the contract. {% if may %}Each save is one act, by you; a contract withdrawn stays on file and is read by nothing.{% endif %}</p>
{% for c in contracts %}<form class="contract" method="post" action="{{ url_for('plan.contract_save') }}"><input type="hidden" name="back" value="{{ request.full_path|trim('?') }}#file"><input type="hidden" name="contract_code" value="{{ c.contract_code }}">
{% set dis = 'disabled' if (not may or c.state == 'agreed') else '' %}<table><thead><tr><th colspan="2">{{ c.contract_code }} · {{ names.get(c.input_code, {}).get('material_name') or c.input_code }} · {{ kinds.get(c.kind, c.kind) }} · {{ states.get(c.state, c.state) }}<span class="small muted"> · last set by {{ c.set_by }}</span></th></tr></thead><tbody>
<tr><td>Name</td><td><input name="contract_name" value="{{ c.contract_name }}" size="34" {{ dis }}></td></tr>
<tr><td>Supplier</td><td><input name="supplier" value="{{ c.supplier or '' }}" size="34" {{ dis }}></td></tr>
{% if c.kind != 'seasonal' %}<tr><td>Lead time</td><td><input name="lead_periods" value="{{ c.lead_periods or '' }}" size="4" {{ dis }}> periods from the order to the arrival</td></tr>{% endif %}
{% if c.kind == 'market' %}<tr><td>Price</td><td><input name="price" value="{{ num(c.price) }}" size="9" placeholder="in force" {{ dis }}> a {{ c.uom }}, indicative · in <input name="currency" value="{{ c.currency or '' }}" size="4" placeholder="AUD" {{ dis }}></td></tr>{% endif %}
{% if c.kind == 'continuous' %}<tr><td>Optional volume</td><td>between the minimum and the maximum: called with <input name="option_notice_periods" value="{{ num(c.option_notice_periods) }}" size="3" {{ dis }}> periods' notice, up to period <input name="option_last_period" value="{{ num(c.option_last_period) }}" size="3" placeholder="12" {{ dis }}> of the year, at <input name="option_price" value="{{ num(c.option_price) }}" size="8" placeholder="the contract's" {{ dis }}> · <input name="option_condition" value="{{ c.option_condition or '' }}" size="40" placeholder="a condition, in words — shown, not tested" {{ dis }}></td></tr>
<tr><td>Outside the band</td><td>under the minimum at the year's end: <input name="shortfall_charge" value="{{ num(c.shortfall_charge) }}" size="7" placeholder="no charge" {{ dis }}> a {{ c.uom }} · over the maximum at <input name="over_max_price" value="{{ num(c.over_max_price) }}" size="8" placeholder="open market" {{ dis }}> · <label><input type="checkbox" name="carry_shortfall" value="Y"{{ ' checked' if c.carry_shortfall in ('Y', True, 'True', 'true') }} {{ dis }}> a shortfall adds to next year's minimum</label> · <label><input type="checkbox" name="carry_unused" value="Y"{{ ' checked' if c.carry_unused in ('Y', True, 'True', 'true') }} {{ dis }}> an unused right adds to next year's maximum</label></td></tr>{% endif %}
{% if c.kind == 'continuous' %}<tr><td>Term</td><td><input name="term_from" value="{{ c.term_from or '' }}" size="8" placeholder="2026P01" {{ dis }}> through <input name="term_through" value="{{ c.term_through or '' }}" size="8" placeholder="2028P06" {{ dis }}></td></tr>
<tr><td>A year takes</td><td>at least <input name="minimum_quantity" value="{{ num(c.minimum_quantity) }}" size="11" {{ dis }}> at most <input name="maximum_quantity" value="{{ num(c.maximum_quantity) }}" size="11" {{ dis }}> · a period at most <input name="period_limit" value="{{ num(c.period_limit) }}" size="10" placeholder="no limit" {{ dis }}> {{ c.uom }}</td></tr>
<tr><td>Price</td><td><input name="price" value="{{ num(c.price) }}" size="9" placeholder="in force" {{ dis }}> a {{ c.uom }} · moving with <select name="price_index" {{ dis }}><option value="">nothing — fixed</option>{% for a in indices %}<option value="{{ a.assumption_code }}"{{ ' selected' if a.assumption_code == c.price_index }}>{{ a.assumption_name }}</option>{% endfor %}</select></td></tr>
{% else %}<tr><td>Grown in</td><td><input name="region" value="{{ c.region or '' }}" size="24" placeholder="the growing region" {{ dis }}></td></tr>
<tr><td>Yield at contract</td><td><input name="yield_per_hectare" value="{{ num(c.yield_per_hectare) }}" size="8" {{ dis }}> {{ c.uom }} a hectare · intake {{ c.season or 'no window declared' }} · the yield now expected is kept field by field, behind expected intake on the Material balance</td></tr>{% endif %}
{% for pl in c.places %}<tr><td>{{ plants.get(pl.plant_code, pl.plant_code) }}</td><td><input name="line_{{ pl.plant_code }}" value="{{ num(pl.figure) }}" size="11" placeholder="not delivered" {{ dis }}> {{ (c.uom ~ ' called off a period') if c.kind == 'continuous' else 'hectares contracted' }}</td></tr>{% endfor %}
<tr><td>Note</td><td><input name="note" value="{{ c.note or '' }}" size="70" {{ dis }}></td></tr>
{% if may and c.state != 'agreed' %}<tr><td></td><td><button class="act">Save</button> <button class="act" name="withdraw" value="1" onclick="return confirm('Withdraw {{ c.contract_code }}? It stays on file and is read by nothing.')">Withdraw</button>
{% if c.state == 'anticipated' %}{% set agreed = contracts|selectattr('input_code', 'equalto', c.input_code)|selectattr('state', 'equalto', 'agreed')|list %}{% if agreed %} · the ERP's contract has arrived: <select name="match">{% for a in agreed %}<option value="{{ a.contract_code }}">{{ a.contract_code }} · {{ a.contract_name }}</option>{% endfor %}</select> <button class="act" name="withdraw" value="match">Match to it</button>{% endif %}{% endif %}</td></tr>{% elif c.state == 'agreed' %}<tr><td></td><td class="small muted">From the ERP: read only here.</td></tr>{% endif %}
</tbody></table></form>{% endfor %}
{% if may %}<h2 id="new">A source you expect</h2><p class="hint">An anticipated source: kept here, read by the balances, and matched to the ERP's contract when it arrives.</p>
<form class="contract" method="post" action="{{ url_for('plan.contract_save') }}"><input type="hidden" name="back" value="{{ request.full_path|trim('?') }}#file"><input type="hidden" name="new" value="1">
<table><tbody>
<tr><td>Code</td><td><input name="contract_code" required size="12" placeholder="SUGAR-B"> <span class="small muted">its own, never reused</span></td></tr>
<tr><td>Name</td><td><input name="contract_name" required size="34"></td></tr>
<tr><td>Supplier</td><td><input name="supplier" size="34"></td></tr>
<tr><td>Material</td><td><select name="input_code">{% for m in materials %}<option value="{{ m.input_code }}">{{ m.material_name }} ({{ m.base_uom }}) — held at {{ m.plants|join(', ') }}</option>{% endfor %}</select></td></tr>
<tr><td>Kind</td><td><select name="kind">{% for k, v in kinds.items() if k != 'market' %}<option value="{{ k }}">{{ v }}</option>{% endfor %}</select></td></tr>
<tr><td>Continuous supply</td><td>from <input name="term_from" size="8" placeholder="2027P01"> through <input name="term_through" size="8" placeholder="2028P12"> · a year takes at least <input name="minimum_quantity" size="10"> at most <input name="maximum_quantity" size="10"> · a period at most <input name="period_limit" size="9" placeholder="no limit"> · price <input name="price" size="8" placeholder="in force"> moving with <select name="price_index"><option value="">nothing — fixed</option>{% for a in indices %}<option value="{{ a.assumption_code }}">{{ a.assumption_name }}</option>{% endfor %}</select></td></tr>
<tr><td>Seasonal intake</td><td>grown in <input name="region" size="18" placeholder="the growing region"> · yield at contract <input name="yield_per_hectare" size="8"> a hectare</td></tr>
{% for code, name in plants_made.items() %}<tr><td>{{ name }}</td><td><input name="line_{{ code }}" size="11" placeholder="not delivered"> called off a period, or hectares contracted</td></tr>{% endfor %}
<tr><td>Note</td><td><input name="note" size="70"></td></tr>
<tr><td>Lead time</td><td><input name="lead_periods" size="4" value="1"> periods from the order to the arrival</td></tr>
<tr><td></td><td><button class="act">Add the source</button></td></tr>
</tbody></table></form>{% endif %}
{% if last %}<h2>Receipt</h2><table><thead><tr><th>Check</th><th></th><th>Says</th></tr></thead><tbody>
{% for c in last.checks %}<tr><td>{{ c.check }}</td><td class="{{ 'ok' if c.ok else 'no' }}">{{ '✓' if c.ok else ('!' if c.flag else '✕') }}</td><td>{{ c.says }}</td></tr>{% endfor %}</tbody></table>{% endif %}
{{ grid_style() }}<style>form.contract{margin:.8rem 0}form.contract td:first-child{width:11rem;color:var(--muted,#666)}</style>"""

NONE = """<h1>Sources of supply<small>a materials plan's contract position</small></h1>
<p class="lede">You have no purchasing plan yet. Make one on <a href="{{ url_for('plan.purchasing_plans') }}">My plans</a>; it opens here.</p>"""


def _q0(x: float) -> str:
    return f"{x:,.0f}"


def _num(x):
    """A figure off a file or a form: None where empty, "bad" where it is not a number."""
    try:
        return float(str(x).replace(",", "")) if x not in (None, "") else None
    except ValueError:
        return "bad"


def on_file() -> tuple[list[dict], list[dict], set[str]]:
    """The register as it stands: the live contracts, their live lines, and every code ever used."""
    every = _latest(CONTRACTS, ("contract_code",))
    live = {r["contract_code"] for r in every if (r.get("status") or "live") == "live"}
    season = {r["material_code"]: r["campaign_window"] for r in q("select material_code, campaign_window from dims.dim_input_material")}
    lines = [{**r, "call_off_quantity": _num(r.get("call_off_quantity")), "area": _num(r.get("area"))} for r in _latest(LINES, ("contract_code", "plant_code"))
             if (r.get("status") or "live") == "live" and r["contract_code"] in live]
    contracts = []
    for r in sorted(every, key=lambda r: (r["kind"], r["contract_code"])):
        if r["contract_code"] in live:
            contracts.append({**r, **{k: _num(r.get(k)) for k in NUMBERS}, "season": season.get(r["input_code"]),
                              "state": r.get("state") or ("market" if r["kind"] == "market" else "agreed"),
                              "plants": ",".join(sorted(x["plant_code"] for x in lines if x["contract_code"] == r["contract_code"]))})
    return contracts, lines, {r["contract_code"] for r in every}


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    from . import reads

    def view(finance: bool):
        c = ctx_fn(); who = who_fn()
        active = "supply_contracts" if finance else "contracts"
        contracts, lines, _ = on_file()
        by_contract = {ct["contract_code"]: ct for ct in contracts}
        keys = [{"contract_code": x["contract_code"], "input_code": by_contract[x["contract_code"]]["input_code"], "plant_code": x["plant_code"],
                 "contract_quantity": x["call_off_quantity"], "contract_area": x["area"]} for x in lines]
        cal = q("select period, fiscal_year, fiscal_period from dims.dim_period order by period")
        names = {r["material_code"]: r for r in q("select material_code, material_name, base_uom from dims.dim_input_material")}
        plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
        held: dict = {}                                    # each key material, and the plants that hold it
        for r in q("select input_code, plant_code from dims.ref_key_material order by 1, 2"):
            held.setdefault(r["input_code"], []).append(r["plant_code"])
        p, absent = None, set()
        every_contract = contracts
        if finance:
            version = c.get("version") or reads.default_version()
            stock = q("select * from plan.material_stock where version_id = ?", version)
            vp = reads.version_periods(version)
        else:
            p = purchasing_plan.plan(c.get("purchasing"))
            if not p or p["owner"] != who:
                return page(NONE, title="Sources of supply", active=active)
            version = None
            stock = purchasing_plan.balance(p)
            vp = purchasing_plan.periods(p)
            absent = {x for ct in contracts for x in ct["plants"].split(",") if x} - set(p["plants"])
            contracts = [ct for ct in contracts if set(ct["plants"].split(",")) & set(p["plants"])]
        by_code = {ct["contract_code"]: ct for ct in contracts}
        every = sorted({x for ct in contracts for x in ct["plants"].split(",")})
        said = lambda ct: ", ".join(plants.get(x, x) + (" (not in this plan: taken as scheduled)" if x in absent else "") for x in ct["plants"].split(","))
        rows: dict = {"continuous": {}, "seasonal": {}}
        for r in C.position(stock, [ct for ct in contracts if ct["kind"] in ("continuous", "seasonal")], keys, cal, absent):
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
                          [Measure("drawn", "drawn in the period", total=False), Measure("on_order", "of it on order", total=False), Measure("planned", "of it planned", total=False), *by_plant, Measure("cumulative", "cumulative", year="last", note="says", total=False),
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
        seen: dict = {}
        for x in sorted(lines, key=lambda x: x["contract_code"]):
            seen.setdefault((by_contract[x["contract_code"]]["input_code"], x["plant_code"]), []).append(x["contract_code"])
        doubled = [f"{(names.get(i) or {}).get('material_name') or i} at {plants.get(pl, pl)} — {', '.join(cs)}" for (i, pl), cs in seen.items() if len(cs) > 1]
        may = bool(reads.prepares(who, FACT))
        shown = [{**ct, "uom": (names.get(ct["input_code"]) or {}).get("base_uom") or "",
                  "places": [{"plant_code": pl, "figure": next((x["call_off_quantity"] if ct["kind"] == "continuous" else x["area"] for x in lines
                                                                 if x["contract_code"] == ct["contract_code"] and x["plant_code"] == pl), None)}
                             for pl in sorted(set(held.get(ct["input_code"], [])) | {x for x in ct["plants"].split(",") if x})]} for ct in every_contract]
        return page(figures.MACROS + PAGE, title="Sources of supply", states=STATES, active=active, width="none", finance=finance, version=version, p=p, g=g, s=s, cards=cards,
                    contracts=shown, names=names, plants=plants, kinds=KINDS, may=may, dis="" if may else "disabled", owner=reads.fact_preparer(FACT) or {},
                    num=lambda x: "" if x is None else f"{x:g}", doubled=doubled, waiting=len(CONTRACTS.pending()) + len(LINES.pending()), last=session.last,
                    indices=q("select distinct assumption_code, assumption_name from dims.reg_assumption where kind = 'index' order by 2"),
                    materials=[{"input_code": i, **(names.get(i) or {}), "plants": [plants.get(x, x) for x in pls]} for i, pls in sorted(held.items())],
                    plants_made={pl: plants.get(pl, pl) for pl in sorted({x for pls in held.values() for x in pls})})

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

    @bp.post("/purchasing/contracts/save")
    def contract_save():
        """One act on one contract: added, changed with its lines, or withdrawn — placed whole, the latest standing."""
        f = request.form; who = who_fn(); back = f.get("back") or url_for("plan.purchasing_contracts")
        try:
            contracts, lines, used = on_file()
            held: dict = {}
            for r in q("select input_code, plant_code from dims.ref_key_material"):
                held.setdefault(r["input_code"], set()).add(r["plant_code"])
            periods = {r["period"] for r in q("select period from dims.dim_period")}
            may = bool(reads.prepares(who, FACT))
            owner = reads.fact_preparer(FACT) or {}
        except Busy as e:
            return busy("Supply contracts", e)
        code = (f.get("contract_code") or "").strip().upper()
        new = f.get("new") == "1"
        old = next((c for c in contracts if c["contract_code"] == code), None)
        checks = [{"check": "who keeps the contracts", "ok": may, "says": f"{who} prepares supply contracts" if may else f"kept by {owner.get('type_name') or 'nobody yet'} — set under Admin → Planning roles"},
                  {"check": "the contract", "ok": bool(re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{1,19}", code)) and (code not in used if new else old is not None),
                   "says": (f"{code} is new" if code not in used else f"{code} has been used — a code is never reused") if new else (f"{code} is on file" if old else f"{code or 'no code'} is not a live contract")}]
        if old and old.get("state") == "agreed":
            checks.append({"check": "a source kept here", "ok": False, "says": f"{code} is agreed — read from the ERP and changed by nobody in planning"})
        at = dt.datetime.now().isoformat(timespec="seconds")
        if f.get("withdraw") == "match" and not new:            # the ERP's contract has arrived: the anticipated source withdrawn, naming it
            to = (f.get("match") or "").strip()
            target = next((c for c in contracts if c["contract_code"] == to), None)
            checks.append({"check": "the agreed source it is matched to", "ok": bool(old) and old.get("state") == "anticipated" and bool(target) and target.get("state") == "agreed"
                           and target["input_code"] == old["input_code"], "says": f"{code} → {to}: every planned purchase naming {code} is read as naming {to}" if target else "an agreed source of the same material"})
            placed = receipts.judge(checks)
            if placed:
                CONTRACTS.place([{**{k: ("" if old.get(k) is None else old.get(k)) for k in CONTRACTS.columns}, "status": "withdrawn", "matched_to": to, "set_by": who, "set_on": at}], who)
            session.last = receipts.write("contract.match", who, code, checks, placed)
            session.say(f"{code} matched to {to} — the balances follow at the next run" if placed else "not matched: " + "; ".join(c["says"] for c in checks if not c["ok"]), placed)
            return redirect(back)
        if f.get("withdraw") == "1" and not new:
            placed = receipts.judge(checks)
            if placed:
                CONTRACTS.place([{**{k: ("" if old.get(k) is None else old.get(k)) for k in CONTRACTS.columns}, "status": "withdrawn", "set_by": who, "set_on": at}], who)
            session.last = receipts.write("contract.withdraw", who, code, checks, placed)
            session.say(f"{code} withdrawn — read by nothing; the balances follow at the next run" if placed else "not withdrawn: " + "; ".join(c["says"] for c in checks if not c["ok"]), placed)
            return redirect(back)
        inp = old["input_code"] if old else (f.get("input_code") or "")
        kind = old["kind"] if old else (f.get("kind") or "")
        row = {"contract_code": code, "contract_name": (f.get("contract_name") or "").strip(), "supplier": (f.get("supplier") or "").strip(), "input_code": inp, "kind": kind,
               "note": (f.get("note") or "").strip(), "status": "live", "set_by": who, "set_on": at,
               "state": (old or {}).get("state") or ("market" if kind == "market" else "anticipated"), "lead_periods": (f.get("lead_periods") or "").strip(), "matched_to": ""}
        fields = ("term_from", "term_through", "minimum_quantity", "maximum_quantity", "period_limit", "price", "price_index", "currency", *TERMS) if kind == "continuous" else \
                 ("price", "currency") if kind == "market" else ("yield_per_hectare", "region")
        row.update({k: (f.get(k) or "").strip() for k in fields})
        n = {k: _num(row.get(k)) for k in NUMBERS}
        figs = {pl: _num((f.get(f"line_{pl}") or "").strip()) for pl in sorted(held.get(inp, set()))}
        given = {pl: v for pl, v in figs.items() if v is not None}
        checks += [{"check": "what it is for", "ok": inp in held and kind in KINDS and bool(row["contract_name"]),
                    "says": f"{row['contract_name'] or 'no name'} — {KINDS.get(kind, 'no kind')} of {inp}" if inp in held else f"{inp or 'no material'} is not a key raw material a plant holds"},
                   {"check": "its figures", "ok": "bad" not in list(n.values()) + list(figs.values()) and all(v is None or v >= 0 for v in list(n.values()) + list(given.values()) if v != "bad"),
                    "says": "every figure is a number, none below zero"}]
        if kind == "continuous":
            lo, hi = n["minimum_quantity"], n["maximum_quantity"]
            checks += [{"check": "its band", "ok": isinstance(lo, float) and isinstance(hi, float) and lo <= hi, "says": f"a year takes {lo:,.0f} to {hi:,.0f}" if isinstance(lo, float) and isinstance(hi, float) else "a minimum and a maximum, the minimum no more than the maximum"},
                       {"check": "its term", "ok": all(not row[k] or row[k] in periods for k in ("term_from", "term_through")) and (not row["term_from"] or not row["term_through"] or row["term_from"] <= row["term_through"]),
                        "says": f"{row['term_from'] or 'open'} through {row['term_through'] or 'open'}"}]
        elif kind == "seasonal":
            y = n["yield_per_hectare"]
            checks.append({"check": "its yield", "ok": isinstance(y, float) and y > 0, "says": f"{y:g} a hectare at contract" if isinstance(y, float) else "a yield a hectare, above zero"})
        if kind == "market":                                  # the open market delivers to every plant holding the material
            given = {pl: "" for pl in sorted(held.get(inp, set()))}
        checks.append({"check": "where it delivers", "ok": bool(given) and "bad" not in given.values(),
                       "says": ", ".join(f"{pl} {v:,.0f}" if v not in ("", "bad") else pl for pl, v in given.items() if v != "bad") or "at least one plant that holds the material, with its call-off or its hectares"})
        placed = receipts.judge(checks)
        if placed:
            CONTRACTS.place([row], who)
            col = "area" if kind == "seasonal" else "call_off_quantity"
            mine = {x["plant_code"] for x in lines if x["contract_code"] == code}
            LINES.place([{"contract_code": code, "plant_code": pl, col: given.get(pl, ""), "status": "live" if pl in given else "withdrawn", "set_by": who, "set_on": at}
                         for pl in sorted(set(given) | mine)], who)
        session.last = receipts.write("contract.add" if new else "contract.set", who, code, checks, placed)
        session.say(f"{code} {'added' if new else 'saved'} — its position reads it here now; the balances at the next run" if placed
                    else "not saved: " + "; ".join(c["says"] for c in checks if not c["ok"] and not c.get("flag")), placed)
        return redirect(back)
