"""Sources of supply (ambiguity #329, #334) and, under Cost of goods, Supply contracts (ambiguity #285, #286, #291).

Sources of supply, under Materials: one line a source — supplier, material, plant, kind and state each a filter of its own —
and what is behind the source chosen opened beneath the list; actions first. Procurement adds a source it expects, matches an
anticipated source to the ERP's contract once it has arrived (proposed, always confirmed by a person; one or several
successors, what was planned on it divided among them), turns a proposal down, takes a planner's own source on or turns it
down, and keeps planning's attributes of every source; the ERP's are read only once the ERP holds the source (which
attributes are which is the world's, dims.ref_attribute_holder). A provisional record and its successors are held in one
register for every kind of master data (reg_provisional, read through calc/provisional.py).

Supply contracts, under Cost of goods: the register procurement keeps — a contract and a line for each plant it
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

from . import conform, figures, purchasing_plan, reviews
from . import reads as _day_of
from .figures import LIST_STYLE, Filter, Measure
from .planning_roles import _latest

FACT = "supply_contracts"
NUMBERS = ("minimum_quantity", "maximum_quantity", "period_limit", "yield_per_hectare", "price", "lead_periods", "option_notice_periods", "option_last_period",
           "option_price", "shortfall_charge", "over_max_price")
TERMS = ("option_notice_periods", "option_last_period", "option_price", "option_condition", "shortfall_charge", "over_max_price", "carry_shortfall", "carry_unused")
CONTRACTS = LogLanding("plan", "reg_supply_contract", ["contract_code", "contract_name", "supplier", "input_code", "kind", "term_from", "term_through", *NUMBERS[:3],
                                                       "yield_per_hectare", "yield_assumption", "price", "price_index", "note", "status", "set_by", "set_on", "region",
                                                       "state", "lead_periods", "matched_to", "currency", "option_notice_periods", "option_last_period",
                                                       "option_price", "option_condition", "shortfall_charge", "over_max_price", "carry_shortfall", "carry_unused", "arrives_on", "scope",
                                                       "request_ref"])   # the request a contract answers, as the ERP gives it (#400 (d))
PROVISIONAL = LogLanding("plan", "reg_provisional", ["kind", "provisional_id", "successor_id", "share", "state", "plan_id", "reason", "set_by", "set_on"])
LINES = LogLanding("plan", "reg_supply_contract_line", ["contract_code", "plant_code", "call_off_quantity", "area", "status", "set_by", "set_on"])
KINDS = {"continuous": "continuous supply", "seasonal": "seasonal intake", "market": "open market"}
STATES = {"agreed": "agreed", "anticipated": "anticipated", "market": "indicative", "sketch": "planner's sketch"}
STATE_SAYS = {"agreed": "read from the ERP", "anticipated": "expected by procurement, not yet in the ERP", "market": "open market price",
              "sketch": "in one planner's plan, not yet taken on"}
# how each attribute is shown, in the order it is shown (which are the ERP's is the world's: dims.ref_attribute_holder)
ATTRS = [("contract_name", "Name", "text"), ("supplier", "Supplier", "text"), ("price", "Price, a {u}", "num"), ("currency", "Currency", "text"),
         ("price_index", "Moving with", "index"), ("term_from", "From", "text"), ("term_through", "Through", "text"),
         ("minimum_quantity", "At least, a year", "num"), ("maximum_quantity", "At most, a year", "num"), ("period_limit", "At most, a period", "num"),
         ("region", "Grown in", "text"), ("yield_per_hectare", "Yield at contract, a hectare", "num"), ("lead_periods", "Lead time, periods", "num"),
         ("option_notice_periods", "Optional volume: notice, periods", "num"), ("option_last_period", "Optional volume: up to period", "num"),
         ("option_price", "Optional volume: price", "num"), ("option_condition", "Optional volume: condition", "text"),
         ("shortfall_charge", "Under the minimum: charge a {u}", "num"), ("over_max_price", "Over the maximum: price", "num"),
         ("carry_shortfall", "A shortfall adds to next year's minimum", "yn"), ("carry_unused", "An unused right adds to next year's maximum", "yn"),
         ("note", "Note", "text")]
FOR_KIND = {"continuous": {a for a, _, _ in ATTRS} - {"region", "yield_per_hectare"},
            "seasonal": {"contract_name", "supplier", "region", "yield_per_hectare", "note"},
            "market": {"contract_name", "price", "currency", "lead_periods", "note"}}

FINANCE_PAGE = """<h1>{{ title }}<small>{{ (version|plan) if finance else p.name }} · {{ 'the position of the balance standing in the Plan' if finance else 'the position of the balance of this plan as it is typed' }}</small></h1>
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
<p class="hint">Nothing is prevented here and no price changes: the balance is on <a href="{{ url_for('plan.material_stock') }}">Material stock</a>. Sources are added, kept and matched to the ERP's contracts on <a href="{{ url_for('plan.purchasing_contracts') }}">Sources of supply</a>.</p>
{{ grid_style() }}"""

SOURCES_PAGE = """<h1>Sources of supply<small>where each material at each plant can be bought from · positions read from {% if mine %}your plan <a href="{{ url_for('plan.purchasing_plans', purchasing=mine.id) }}" title="back to My plan, where a plan is opened from">{{ mine.name }}</a> · {{ mine_kind }}{% else %}{{ basis }}{% endif %}</small></h1>
<form class="pickers" method="get" action="{{ url_for('plan.purchasing_contracts') }}">
{% for key, label, opts in filters %}<label class="field small">{{ label }} <select name="{{ key }}" onchange="this.form.submit()"><option value="">All</option>{% for v, l in opts %}<option value="{{ v }}"{{ ' selected' if v == chosen[key] }}>{{ l }}</option>{% endfor %}</select></label>{% endfor %}
<noscript><button class="act">Show</button></noscript>
{% if may %}<a class="act" href="{{ here(source='new') }}#behind">Add a source I expect</a>{% endif %}</form>
{% if waiting %}<p class="hint"><b>{{ waiting }} change{{ '' if waiting == 1 else 's' }} to the sources wait{{ 's' if waiting == 1 else '' }} for the next run.</b> This page reads the sources as they now stand; a balance reads them after the run.</p>{% endif %}
<div class="scroll"><table class="bal"><thead><tr><th>Supplier</th><th>Source</th><th>{{ dim('material', 'material') }}</th><th>{{ dim('site', 'plant') }}</th><th>Kind</th><th></th><th>Asked of the ERP</th><th>Differs from what was asked</th><th class="n">Price</th><th>Lead time</th><th>Position</th></tr></thead><tbody>
{% for s in list %}<tr class="pick{{ ' chosen' if s.key == pick }}"><td style="white-space:nowrap"><a class="rowpick" href="{{ here(source=None if s.key == pick else s.key) }}#behind"><span class="caret">{{ '▾' if s.key == pick else '▸' }}</span>{{ s.supplier or '—' }}</a></td>
<td>{{ s.contract_name }}</td><td>{{ s.material }}</td><td>{{ s.plant_names }}</td><td class="small">{{ kinds.get(s.kind, s.kind) }}</td><td><span class="pill {{ 'firm' if s.state == 'agreed' else 'dash' }}">{{ states.get(s.state, s.state) }}</span></td>
<td class="small">{{ ties_said.get(s.tie, '') }}</td><td class="small">{{ s.tie_of.diff|join('; ') if s.tie in ('differently', 'asked', 'not_coming') and s.tie_of.diff else '' }}</td>
<td class="n">{{ num(s.price) if s.price is not none else 'in force' }}</td><td class="small">{{ 'at harvest' if s.kind == 'seasonal' else ((s.lead_periods|int) ~ ' period' ~ ('' if (s.lead_periods|int) == 1 else 's')) if s.lead_periods not in (none, '') else '–' }}</td><td class="small muted">{{ s.position }}</td></tr>
{% else %}<tr><td colspan="11" class="muted">No source matches the filters.</td></tr>{% endfor %}</tbody></table></div>
<p class="small muted legendline">{% for k, v in states.items() %}<span class="pill {{ 'firm' if k == 'agreed' else 'dash' }}">{{ v }}</span> {{ state_says[k] }}{{ ' · ' if not loop.last }}{% endfor %}</p>
<div class="behind" id="behind">
{% if pick == 'new' and may %}<h2>A source you expect</h2><p class="hint">Anticipated: kept here, read by every plan, and matched to the ERP's contract when it arrives.</p>
<form method="post" action="{{ url_for('plan.contract_save') }}"><input type="hidden" name="back" value="{{ here(source=None) }}"><input type="hidden" name="new" value="1">
<div class="attrs"><div><label>Code</label><input name="contract_code" required placeholder="its own, never reused"></div><div><label>Name</label><input name="contract_name" required></div>
<div><label>Supplier</label><input name="supplier"></div><div><label>{{ dim('material', 'material') }}</label><select name="input_code">{% for m in materials %}<option value="{{ m.input_code }}">{{ m.material_name }} ({{ m.base_uom }})</option>{% endfor %}</select></div>
<div><label>Kind</label><select name="kind"><option value="continuous">continuous supply</option><option value="seasonal">seasonal intake</option></select></div>
<div><label>From</label><input name="term_from" placeholder="2027P01"></div><div><label>Through</label><input name="term_through" placeholder="2027P12"></div>
<div><label>At least, a year</label><input name="minimum_quantity"></div><div><label>At most, a year</label><input name="maximum_quantity"></div><div><label>At most, a period</label><input name="period_limit" placeholder="no limit"></div>
<div><label>Price</label><input name="price" placeholder="in force"></div><div><label>Lead time, periods</label><input name="lead_periods" value="1"></div>
<div><label>Grown in (a crop)</label><input name="region"></div><div><label>Yield at contract, a hectare (a crop)</label><input name="yield_per_hectare"></div>
{% for code, name in plants_made.items() %}<div><label>{{ name }}: call-off a period, or hectares</label><input name="line_{{ code }}" placeholder="not delivered"></div>{% endfor %}
<div><label>Note</label><input name="note"></div></div><button class="act">Add the source</button></form>
{% elif sel %}<h2>Behind: {{ sel.supplier or 'Open market' }}{{ (' — ' ~ sel.contract_name) if sel.supplier }}<span class="count">{{ sel.material }} at {{ sel.plant_names }} · {{ kinds.get(sel.kind, sel.kind) }}</span></h2>
<p class="hint">{% if sel.state == 'agreed' %}Held by the ERP. What the ERP holds is read only here; what is kept in planning can be changed by whoever keeps the sources.{% elif sel.state == 'anticipated' %}Expected by procurement and not yet in the ERP. Everything here can be changed until it is matched to the ERP's contract.{% elif sel.state == 'market' %}No contract. The price is what procurement expects to pay on the market.{% else %}Sketched by {{ sel.by }} in {{ sel.plan_name }}. It counts in that plan only, and that plan cannot be pushed until it is taken on.{% endif %}</p>
{% if sel.state == 'sketch' and may %}<form class="notice" method="post" action="{{ url_for('plan.contract_sketch') }}"><input type="hidden" name="back" value="{{ here(source=None) }}"><input type="hidden" name="code" value="{{ sel.contract_code }}"><input type="hidden" name="plan" value="{{ sel.plan_id }}">
<button class="act" name="act" value="take">Take it on as an anticipated source</button><button class="act" name="act" value="turn">Turn it down</button><span class="small muted">Taking it on makes it yours, and open to every plan; turned down, it stays in that plan, which still cannot be pushed.</span></form>{% endif %}
{% if sel.state == 'anticipated' and may %}<form class="notice" method="post" action="{{ url_for('plan.contract_request') }}"><input type="hidden" name="back" value="{{ here() }}"><input type="hidden" name="code" value="{{ sel.contract_code }}">
<button class="act" name="act" value="send">{{ 'Ask the ERP again' if sel.req else 'Ask the ERP for this contract' }}</button>{% if sel.req and not sel.req.not_coming %} <button class="act" name="act" value="not_coming" title="the ERP refused or dropped it: the source may be asked for again">Not coming</button>{% elif sel.req %} <button class="act" name="act" value="take_back" title="the ERP holds it after all">Take back</button>{% endif %}{% if sel.req %}<input type="hidden" name="ref" value="{{ sel.req.request_ref }}">{% endif %}
<span class="small muted">{% if sel.req %}Asked for as {{ sel.req.request_ref }} on {{ (sel.req.entered_at|shown)[:10] }} by {{ sel.req.entered_by }}{{ ', marked not coming' if sel.req.not_coming }}. {% if sel.tie_diff %}Changed here since: {{ sel.tie_diff|join('; ') }}. {% endif %}Asking again replaces it.{% else %}Writes the request for the ERP — what the ERP will hold of this source, and what the plan everyone works in plans on it — and moves no figure.{% endif %}</span></form>
<form class="notice" method="post" action="{{ url_for('plan.contract_match') }}"><input type="hidden" name="back" value="{{ here(source=None) }}"><input type="hidden" name="code" value="{{ sel.contract_code }}">
{% if candidates %}{% for c in candidates %}<p><b>The ERP's contract {{ c.contract_code }} {{ ('answers ' ~ c.answers ~ ', asked for on this source:') if c.answers else 'may be this one:' }}</b> {{ c.supplier }}, {{ c.material }}, {{ c.term_from or 'open' }} to {{ c.term_through or 'open' }}, at most {{ num(c.maximum_quantity) if c.maximum_quantity is not none else '–' }} a year{{ (', ' ~ num(c.period_limit) ~ ' a period') if c.period_limit is not none }}, {{ num(c.price) if c.price is not none else 'the price in force' }} a {{ sel.uom }}{% if c.price is not none and sel.price is not none and (c.price - sel.price)|abs > 1e-9 %} (you expected {{ num(sel.price) }}){% endif %}.
<label class="small"> share <input name="share_{{ c.contract_code }}" value="{{ c.share }}" size="4">%</label> <button class="act" name="decline" value="{{ c.contract_code }}" formnovalidate>Not this one</button></p>{% endfor %}{% else %}<p class="small muted">No contract the ERP holds looks like this one yet.</p>{% endif %}
{% if others %}<p class="small">Another of the ERP's contracts for {{ sel.material }}: <select name="other"><option value="">none</option>{% for c in others %}<option value="{{ c.contract_code }}">{{ c.contract_code }} · {{ c.contract_name }}</option>{% endfor %}</select> share <input name="share_other" size="4">%</p>{% endif %}
{% if candidates or others %}<button class="act" name="match" value="1">Match: this is that contract</button><span class="small muted">Matching takes the ERP's figures at once; plans that planned on this source keep their quantities, divided among the contracts by the shares, which must come to 100%.</span>{% endif %}</form>{% endif %}
{% if sel.state != 'sketch' %}<form method="post" action="{{ url_for('plan.contract_save') }}"><input type="hidden" name="back" value="{{ here() }}"><input type="hidden" name="contract_code" value="{{ sel.contract_code }}">
<div class="attrs">{% for a in sel.attrs %}<div><label>{{ a.label }}<span class="from">{{ a.from }}</span></label>{% if a.ro %}<div class="ro">{{ a.show }}</div>{% elif a.how == 'yn' %}<select name="{{ a.key }}"><option value="">no</option><option value="Y"{{ ' selected' if a.value == 'Y' }}>yes</option></select>{% elif a.how == 'index' %}<select name="{{ a.key }}"><option value="">nothing — fixed</option>{% for x in indices %}<option value="{{ x.assumption_code }}"{{ ' selected' if x.assumption_code == a.value }}>{{ x.assumption_name }}</option>{% endfor %}</select>{% else %}<input name="{{ a.key }}" value="{{ a.value }}">{% endif %}</div>{% endfor %}
{% for pl in sel.places %}<div><label>{{ pl.name }}: {{ 'hectares contracted' if sel.kind == 'seasonal' else 'call-off a period' }}<span class="from">{{ sel.places_from }}</span></label>{% if sel.places_ro %}<div class="ro">{{ num(pl.figure) if pl.figure is not none else 'not delivered' }}</div>{% else %}<input name="line_{{ pl.plant_code }}" value="{{ num(pl.figure) if pl.figure is not none else '' }}" placeholder="not delivered">{% endif %}</div>{% endfor %}</div>
{% if may and sel.editable %}<button class="act">Save</button>{% endif %}
{% if may and sel.state == 'anticipated' %} <button class="act" name="withdraw" value="1" onclick="return confirm({{ sel.out_says|tojson }})">Take it out</button><span class="small muted"> {{ sel.out_says }}</span>{% endif %}</form>{% endif %}
{% if sel.season %}<h3>Season</h3><p class="small">{{ sel.material }} can be received {{ sel.season }}. Outside the season nothing can be planned against this source.</p>{% endif %}
{% if sel.cycle %}<h3>Position, {{ sel.cycle.label }}</h3><div class="scroll"><table class="bal"><thead><tr><th></th>{% for x in sel.cycle.periods %}<th class="n">{{ x.replace('P', ' P', 1) }}</th>{% endfor %}</tr></thead><tbody>
{% for m in sel.cycle.rows %}<tr><td>{{ m.label }}</td>{% for v in m.v %}<td class="n">{{ q0(v) if v else '–' }}</td>{% endfor %}</tr>{% endfor %}</tbody></table></div>
<p class="small muted">{{ sel.position }}. <a href="{{ url_for('plan.material_purchases') }}">Planned quantities are typed on the Material balance</a>.</p>{% endif %}
{% if sel.fields %}<h3>{{ label_fields|capitalize }} under this contract</h3><table class="bal"><thead><tr><th>{{ label_field|capitalize }}</th><th class="n">ha</th><th>Variety</th><th>Region</th><th>Delivering to</th><th class="n">Contract</th><th class="n">Now expected</th></tr></thead><tbody>
{% for f in sel.fields %}<tr><td>{{ f.element_name }}</td><td class="n">{{ num(f.area) }}</td><td>{{ f.variety or '–' }}</td><td>{{ f.region or '–' }}</td><td>{{ plants.get(f.plant_code, f.plant_code) }}</td><td class="n">{{ q0(f.contracted) }}</td><td class="n">{{ q0(f.expected) }}</td></tr>{% endfor %}</tbody></table>
<p class="small muted legendline">The estimate on each {{ label_field }} is kept behind the expected intake row of the Material balance.</p>{% endif %}
{% if sel.supplier and sel.state != 'sketch' %}<p class="small"><a href="{{ url_for('plan.supplier_performance') }}">How {{ sel.supplier }} has performed</a></p>{% endif %}
{% else %}<h2>What needs attention</h2><p class="hint">Nothing is selected. Click a source to see and change what is behind it.</p>
{% if todo %}<ul class="todo">{% for t in todo %}<li><b>{{ t.who }}:</b> {{ t.says }}</li>{% endfor %}</ul>{% else %}<p class="small muted">Nothing waits on you here.</p>{% endif %}{% endif %}
</div>
{% if last %}<h2>Receipt</h2><table><thead><tr><th>Check</th><th></th><th>Says</th></tr></thead><tbody>
{% for c in last.checks %}<tr><td>{{ c.check }}</td><td class="{{ 'ok' if c.ok else 'no' }}">{{ '✓' if c.ok else ('!' if c.flag else '✕') }}</td><td>{{ c.says }}</td></tr>{% endfor %}</tbody></table>{% endif %}
"""


def _q0(x: float) -> str:
    return f"{x:,.0f}"


def _num(x):
    """A figure off a file or a form: None where empty, "bad" where it is not a number."""
    try:
        return float(str(x).replace(",", "")) if x not in (None, "") else None
    except ValueError:
        return "bad"


def _arrived(r: dict) -> bool:
    """A row the ERP has sent by today (ambiguity #334 (j)): one with no date has always been held."""
    a = (r.get("arrives_on") or "").strip()
    try:
        return not a or dt.date.fromisoformat(a[:10]) <= _day_of.the_day()
    except ValueError:
        return True


def holders() -> dict[str, str]:
    """Which of a source's attributes the ERP holds and which planning keeps — the world's (dims.ref_attribute_holder)."""
    try:
        return {r["attribute"]: r["held_by"] for r in q("select attribute, held_by from dims.ref_attribute_holder where kind = 'source'")}
    except Exception:            # noqa: BLE001 — a warehouse from before the declaration: everything read as planning's
        return {}


def on_file() -> tuple[list[dict], list[dict], set[str]]:
    """The register as it stands, read as its model reads it: the live sources the ERP has sent by today, each ERP attribute
    from the latest act that is not planning's and each planning attribute from the latest act (#334 (b)); their live
    lines; and every code ever used."""
    every = _latest(CONTRACTS, ("contract_code",), _arrived)
    erp_acts = {r["contract_code"]: r for r in _latest(CONTRACTS, ("contract_code",), lambda r: _arrived(r) and (r.get("scope") or "") != "planning")}
    held_by = holders()
    every = [{**r, **{k: erp_acts[r["contract_code"]].get(k) for k, h in held_by.items() if h == "erp" and r["contract_code"] in erp_acts and k != "plants"}} for r in every]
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
    if any(c.get("request_ref") == "open" for c in contracts):          # a story's contract raised on a request made in the room (#400 (g))
        from . import supply_requests as SR
        reqs = SR.contract_requests()
        named = {c["request_ref"] for c in contracts if c.get("request_ref") not in (None, "", "open")}
        for c in contracts:
            if c.get("request_ref") == "open":
                c["request_ref"] = SR.resolve_ref(c, reqs, named)
    return contracts, lines, {r["contract_code"] for r in _latest(CONTRACTS, ("contract_code",))}


def provisional() -> list[dict]:
    """The register of provisional records as it stands: the latest act per kind × id × successor × plan (#334 (c))."""
    return _latest(PROVISIONAL, ("kind", "provisional_id", "successor_id", "plan_id"))


def sketches(codes: set[str], prov: list[dict]) -> list[dict]:
    """A planner's own source (#329 (h), #334 (i)): one in a materials plan whose code no register source holds, not turned
    down for that plan."""
    down = {(r["provisional_id"], r.get("plan_id") or "") for r in prov if r.get("state") == "turned down"}
    out = []
    for p in purchasing_plan.all_plans():
        for o in purchasing_plan.own_sources(p["id"]):
            if o["contract_code"] not in codes and (o["contract_code"], p["id"]) not in down:
                out.append({**o, "plan_id": p["id"], "plan_name": p["name"], "by": o.get("entered_by") or p["owner"]})
    return out


def planned_on(code: str) -> list[tuple[str, float]]:
    """Each materials plan whose typed purchases name a source, and how much is planned on it there (#334 (h))."""
    out = []
    for p in purchasing_plan.all_plans():
        n = sum(float(r.get("quantity") or 0) for r in purchasing_plan.typed(p["id"]) if r.get("source_code") == code)
        if n > 1e-9:
            out.append((p["name"], n))
    return out


def candidates(src: dict, contracts: list[dict], prov: list[dict], reqs: dict | None = None) -> list[dict]:
    """The ERP's contracts that may be an anticipated source (#329 (c), #334 (e)): agreed, same supplier and material, a plant
    in common, a term that overlaps, no successor already, not declined for this source. A contract carrying the reference of
    a request sent on the source is offered ahead of any other, whatever else it says (#400 (d))."""
    from . import supply_requests as SR
    norm = lambda x: " ".join(str(x or "").lower().split())
    taken = {r["successor_id"] for r in prov if r.get("state") == "succeeded"}
    declined = {r["successor_id"] for r in prov if r["provisional_id"] == src["contract_code"] and r.get("state") == "declined"}
    lo, hi = src.get("term_from") or "", src.get("term_through") or "9999"
    refs = {r["request_ref"] for r in (SR.contract_requests() if reqs is None else reqs).values() if r.get("source_code") == src["contract_code"]}
    first = [{**c, "answers": c["request_ref"]} for c in contracts if c["state"] == "agreed" and c.get("request_ref") in refs
             and c["contract_code"] not in taken and c["contract_code"] not in declined]
    out = first
    for c in contracts:
        if any(x["contract_code"] == c["contract_code"] for x in first):
            continue
        if (c["state"] == "agreed" and c["input_code"] == src["input_code"] and norm(c.get("supplier")) == norm(src.get("supplier")) and norm(src.get("supplier"))
                and set(c["plants"].split(",")) & set(src["plants"].split(",")) and (c.get("term_from") or "") <= hi and (c.get("term_through") or "9999") >= lo
                and c["contract_code"] not in taken and c["contract_code"] not in declined):
            out.append(c)
    return out


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    from . import reads

    def positions(stock, contracts, lines, cal, absent):
        by_contract = {ct["contract_code"]: ct for ct in contracts}
        keys = [{"contract_code": x["contract_code"], "input_code": by_contract[x["contract_code"]]["input_code"], "plant_code": x["plant_code"],
                 "contract_quantity": x["call_off_quantity"], "contract_area": x["area"]} for x in lines if x["contract_code"] in by_contract]
        return C.position(stock, [ct for ct in contracts if ct["kind"] in ("continuous", "seasonal")], keys, cal, absent)

    def finance_view():
        c = ctx_fn()
        contracts, lines, _ = on_file()
        cal = q("select period, fiscal_year, fiscal_period from dims.dim_period order by period")
        names = {r["material_code"]: r for r in q("select material_code, material_name, base_uom from dims.dim_input_material")}
        plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
        version = c.get("version") or reads.default_version()
        stock = q("select * from plan.material_stock where version_id = ?", version)
        vp = reads.version_periods(version)
        by_code = {ct["contract_code"]: ct for ct in contracts}
        every = sorted({x for ct in contracts for x in ct["plants"].split(",") if x})
        said = lambda ct: ", ".join(plants.get(x, x) for x in ct["plants"].split(","))
        rows: dict = {"continuous": {}, "seasonal": {}}
        for r in positions(stock, contracts, lines, cal, set()):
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
        return page(figures.MACROS + FINANCE_PAGE, title="Supply contracts", active="supply_contracts", width="none", finance=True, version=version, p=None, g=g, s=s,
                    cards=cards, waiting=len(CONTRACTS.pending()) + len(LINES.pending()))

    def sources_view():
        from . import supply_requests as SR
        c = ctx_fn(); who = who_fn(); a = request.args
        contracts, lines, used = on_file()
        prov = provisional()
        cal = q("select period, fiscal_year, fiscal_period from dims.dim_period order by period")
        names = {r["material_code"]: r for r in q("select material_code, material_name, base_uom from dims.dim_input_material")}
        plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
        held: dict = {}
        for r in q("select input_code, plant_code from dims.ref_key_material order by 1, 2"):
            held.setdefault(r["input_code"], []).append(r["plant_code"])
        # the positions: the person's own materials plan where they keep one, else the IBP plan standing (#334 (k))
        mine = purchasing_plan.plan(c.get("purchasing"))
        if not purchasing_plan.may_open(who, mine):
            mine = next(iter(purchasing_plan.plans(who)), None)
        absent: set = set()
        if mine:
            stock, vp, basis = purchasing_plan.balance(mine), purchasing_plan.periods(mine), f"your plan {mine['name']}"
            absent = {x for ct in contracts for x in ct["plants"].split(",") if x} - set(mine["plants"])
        else:
            version = c.get("version") or reads.default_version()
            stock, vp, basis = q("select * from plan.material_stock where version_id = ?", version), reads.version_periods(version), f"the IBP plan {version}"
        pos: dict[str, list[dict]] = {}
        for r in positions(stock, contracts, lines, cal, absent):
            pos.setdefault(r["contract_code"], []).append(r)
        fields: dict[str, list[dict]] = {}
        try:
            est = {r["element_code"]: float(r["quantity"] or 0) for r in q("select element_code, quantity from plan.supply_estimate where stands")}
            for e in q("select * from dims.contract_element order by contract_code, element_code"):
                fields.setdefault(e["contract_code"], []).append({**e, "contracted": float(e.get("contracted_quantity") or 0), "expected": est.get(e["element_code"], float(e.get("contracted_quantity") or 0))})
        except Exception:        # noqa: BLE001 — a warehouse before the fields
            pass
        labels = {}
        try:
            labels = {r["term"]: r["label"] for r in q("select term, label from dims.ref_label")}
        except Exception:        # noqa: BLE001
            pass

        def first_cycle(code: str) -> list[dict]:
            rs = pos.get(code) or []
            if not rs:
                return []
            cy = min(r["cycle"] for r in rs)
            return [r for r in rs if r["cycle"] == cy]

        def position_says(ct: dict) -> str:
            u = (names.get(ct["input_code"]) or {}).get("base_uom") or ""
            if ct["kind"] == "market":
                return "what can be found"
            if ct["kind"] == "seasonal":
                fs = fields.get(ct["contract_code"]) or []
                if fs:
                    return f"{len(fs)} {labels.get('element' if len(fs) == 1 else 'elements', 'element' if len(fs) == 1 else 'elements')}, {_q0(sum(f['expected'] for f in fs))} {u} now expected of {_q0(sum(f['contracted'] for f in fs))}"
                rs = first_cycle(ct["contract_code"])
                return f"{_q0(rs[-1]['estimate'])} {u} expected of {_q0(rs[-1]['at_contract'])}" if rs else "no season in the plan"
            rs = first_cycle(ct["contract_code"])
            if not rs:
                return "no cycle in the plan's periods"
            end = rs[-1]
            bits = [f"received {_q0(rs[0]['before'])}", f"on order {_q0(sum(r['on_order'] or 0 for r in rs))}", f"planned {_q0(sum(r['planned'] or 0 for r in rs))}",
                    f"{_q0(end['remaining_right'])} still to call"]
            if end["remaining_obligation"] > 1e-9:
                bits.append(f"{_q0(end['remaining_obligation'])} short of the minimum")
            return " · ".join(bits) + f" (FY{end['cycle']})"

        sk = sketches(used, prov)
        held_by = holders()
        ties = SR.source_ties(contracts, lines, prov, held_by)          # how each ties out to what was asked of the ERP (#400 (e))
        line = []
        for ct in contracts:
            line.append({**ct, "key": ct["contract_code"], "tie": (ties.get(ct["contract_code"]) or {}).get("tie") or "", "tie_of": ties.get(ct["contract_code"]), "material": (names.get(ct["input_code"]) or {}).get("material_name") or ct["input_code"],
                         "plant_names": ", ".join(plants.get(x, x) for x in ct["plants"].split(",") if x), "position": position_says(ct)})
        for o in sk:
            line.append({"key": f"{o['plan_id']}~{o['contract_code']}", "contract_code": o["contract_code"], "contract_name": o.get("contract_name") or o["contract_code"],
                         "supplier": o.get("supplier") or "", "input_code": o.get("input_code"), "plants": o.get("plants") or "", "kind": o.get("kind") or "continuous",
                         "state": "sketch", "price": _num(o.get("price")), "lead_periods": o.get("lead_periods"), "plan_id": o["plan_id"], "plan_name": o["plan_name"], "by": o["by"],
                         "material": (names.get(o.get("input_code")) or {}).get("material_name") or o.get("input_code"),
                         "plant_names": ", ".join(plants.get(x, x) for x in (o.get("plants") or "").split(",") if x), "position": f"in {o['plan_name']} only"})
        order = {"agreed": 0, "anticipated": 1, "sketch": 2, "market": 3}
        line.sort(key=lambda s: (s["material"] or "", order.get(s["state"], 9), s["supplier"] or "~", s["contract_name"] or ""))
        chosen = {k: a.get(k) or "" for k in ("material", "plant", "supplier", "kind", "state", "asked")}
        filters = [("material", "Material", sorted({(s["input_code"], s["material"]) for s in line}, key=lambda x: x[1] or "")),
                   ("plant", "Plant", sorted({(x, plants.get(x, x)) for s in line for x in s["plants"].split(",") if x}, key=lambda x: x[1])),
                   ("supplier", "Supplier", sorted({(s["supplier"], s["supplier"]) for s in line if s["supplier"]})),
                   ("kind", "Kind", [(k, v) for k, v in KINDS.items() if any(s["kind"] == k for s in line)]),
                   ("state", "State", [(k, v) for k, v in STATES.items() if any(s["state"] == k for s in line)]),
                   ("asked", "Asked of the ERP", [(k, v) for k, v in SR.SOURCE_TIE.items() if any(s.get("tie") == k for s in line)])]
        shown = [s for s in line if (not chosen["material"] or s["input_code"] == chosen["material"]) and (not chosen["plant"] or chosen["plant"] in s["plants"].split(","))
                 and (not chosen["supplier"] or s["supplier"] == chosen["supplier"]) and (not chosen["kind"] or s["kind"] == chosen["kind"])
                 and (not chosen["state"] or s["state"] == chosen["state"]) and (not chosen["asked"] or s.get("tie") == chosen["asked"])]
        pick = a.get("source") or ""
        may = bool(reads.prepares(who, FACT))
        num = lambda x: "" if x is None or x == "bad" else f"{x:,.2f}".rstrip("0").rstrip(".")
        sel = next((s for s in shown if s["key"] == pick), None)
        cands, others = [], []
        if sel:
            u = (names.get(sel["input_code"]) or {}).get("base_uom") or ""
            sel = {**sel, "uom": u, "season": sel.get("season") or (q("select campaign_window from dims.dim_input_material where material_code = ?", sel["input_code"]) or [{}])[0].get("campaign_window")}
            if sel["state"] != "sketch":
                ct = next(x for x in contracts if x["contract_code"] == sel["contract_code"])
                attrs = []
                for k, label, how in ATTRS:
                    if k not in FOR_KIND.get(ct["kind"], set()):
                        continue
                    h = held_by.get(k, "planning")
                    ro = not may or (ct["state"] == "agreed" and h == "erp")
                    v = ct.get(k)
                    show = num(v) if how == "num" else ("yes" if v in ("Y", True, "True", "true") else "no") if how == "yn" else (v or "–")
                    attrs.append({"key": k, "label": label.format(u=u or "unit"), "how": how, "value": num(v) if how == "num" else (v or ""), "show": show or "–", "ro": ro,
                                  "from": ("ERP" if h == "erp" else "planning") if ct["state"] == "agreed" else ("planning" if ct["state"] == "market" else "to be agreed")})
                sel["attrs"] = attrs
                sel["editable"] = any(not x["ro"] for x in attrs)
                sel["places_ro"] = not may or ct["kind"] == "market" or (ct["state"] == "agreed" and held_by.get("plants", "planning") == "erp")
                sel["places_from"] = ("ERP" if held_by.get("plants") == "erp" else "planning") if ct["state"] == "agreed" else "to be agreed"
                sel["places"] = [] if ct["kind"] == "market" else [
                    {"plant_code": pl, "name": plants.get(pl, pl), "figure": next((x["call_off_quantity"] if ct["kind"] == "continuous" else x["area"] for x in lines
                                                                                  if x["contract_code"] == ct["contract_code"] and x["plant_code"] == pl), None)}
                    for pl in sorted(set(held.get(ct["input_code"], [])) | {x for x in ct["plants"].split(",") if x})]
                rs = first_cycle(ct["contract_code"]) if ct["kind"] == "continuous" else []
                if rs:
                    per = [r["period"] for r in rs]
                    sel["cycle"] = {"label": f"FY{rs[0]['cycle']}", "periods": per, "rows": [
                        {"label": "drawn in the period", "v": [r["drawn"] for r in rs]}, {"label": "of it on order", "v": [r["on_order"] for r in rs]},
                        {"label": "of it planned", "v": [r["planned"] for r in rs]}, {"label": "cumulative", "v": [r["cumulative"] for r in rs]},
                        {"label": "still to take", "v": [r["remaining_obligation"] for r in rs]}, {"label": "right not yet used", "v": [r["remaining_right"] for r in rs]}]}
                sel["fields"] = fields.get(ct["contract_code"]) if ct["kind"] == "seasonal" else None
                sel["req"] = (ties.get(ct["contract_code"]) or {}).get("request") if ct["state"] == "anticipated" else None
                sel["tie_diff"] = (ties.get(ct["contract_code"]) or {}).get("diff") if sel["req"] else None
                if ct["state"] == "anticipated":
                    cands = candidates(ct, contracts, prov)
                    lim = [x.get("period_limit") or 0 for x in cands]
                    for x, l in zip(cands, lim):
                        x["share"] = num(100.0 * (l / sum(lim) if sum(lim) > 0 else 1.0 / len(cands)))
                        x["material"] = sel["material"]
                    taken = {r["successor_id"] for r in prov if r.get("state") == "succeeded"}
                    others = [x for x in contracts if x["state"] == "agreed" and x["input_code"] == ct["input_code"] and x["contract_code"] not in {c["contract_code"] for c in cands}
                              and x["contract_code"] not in taken]
                    on = planned_on(ct["contract_code"])
                    sel["out_says"] = (f"Taking {ct['contract_name']} out leaves what is planned on it unread: " + "; ".join(f"{n} {_q0(v)} {u}" for n, v in on) + ".") if on \
                        else f"Nothing is planned on {ct['contract_name']} in any plan."
        todo = []
        if not sel and pick != "new":
            for s in line:
                if s["state"] == "sketch":
                    todo.append({"who": f"{s['supplier'] or s['contract_name']}, {s['material']}", "says": f"sketched by {s['by']} in {s['plan_name']} and waiting to be taken on. That plan cannot be pushed until it is."})
            for ct in contracts:
                if ct["state"] == "anticipated" and candidates(ct, contracts, prov):
                    todo.append({"who": f"{ct.get('supplier') or ct['contract_name']}, {(names.get(ct['input_code']) or {}).get('material_name')}", "says": "a contract has arrived in the ERP that may be this anticipated source."})
            for ct in contracts:
                rs = first_cycle(ct["contract_code"]) if ct["kind"] == "continuous" and ct["state"] == "agreed" else []
                if rs and rs[-1]["remaining_obligation"] > 1e-9:
                    todo.append({"who": f"{ct.get('supplier') or ct['contract_name']}, {(names.get(ct['input_code']) or {}).get('material_name')}", "says": f"received, on order and planned come to {_q0(rs[-1]['remaining_obligation'])} less than the contract minimum in FY{rs[-1]['cycle']}."})

        def here(**kw) -> str:
            args = {**{k: v for k, v in chosen.items() if v}, "source": pick or None}
            args.update(kw)
            return url_for("plan.purchasing_contracts", **{k: v for k, v in args.items() if v})
        return page(SOURCES_PAGE + LIST_STYLE, title="Sources of supply", active="contracts", width="none", list=shown, pick=pick, sel=sel, filters=filters, chosen=chosen,
                    basis=basis, mine=mine, mine_kind={"My plan": "My plan", "Scenario": "a scenario of yours", "Branch": "a branch"}[purchasing_plan.kind_of(mine)] if mine else "",
                    kinds=KINDS, states=STATES, state_says=STATE_SAYS, may=may, num=num, q0=lambda x: _q0(x) if x else "", here=here, plants=plants,
                    candidates=cands, others=others, todo=todo, ties_said=SR.SOURCE_TIE, waiting=len(CONTRACTS.pending()) + len(LINES.pending()) + len(PROVISIONAL.pending()), last=session.last,
                    label_field=labels.get("element", "element"), label_fields=labels.get("elements", "elements"),
                    indices=q("select distinct assumption_code, assumption_name from dims.reg_assumption where kind = 'index' order by 2"),
                    materials=[{"input_code": i, **(names.get(i) or {})} for i in sorted(held)],
                    plants_made={pl: plants.get(pl, pl) for pl in sorted({x for pls in held.values() for x in pls})})

    @bp.get("/purchasing/contracts")
    def purchasing_contracts():
        try:
            return sources_view()
        except Busy as e:
            return busy("Sources of supply", e)

    @bp.get("/costs/supply_contracts")
    def supply_contracts():
        try:
            return finance_view()
        except Busy as e:
            return busy("Supply contracts", e)

    def keeper(who: str) -> tuple[bool, dict, dict]:
        may = bool(reads.prepares(who, FACT))
        owner = reads.fact_preparer(FACT) or {}
        return may, owner, {"check": "who keeps the sources", "ok": may, "says": f"{who} keeps the sources of supply" if may else f"kept by {owner.get('type_name') or 'nobody yet'} — set under Admin → Planning roles"}

    @bp.post("/purchasing/contracts/save")
    def contract_save():
        """One act on one source: added, changed with its lines, or taken out — placed whole, the latest standing. On a source
        the ERP holds, only planning's attributes are placed, marked as planning's (#334 (b))."""
        f = request.form; who = who_fn(); back = f.get("back") or url_for("plan.purchasing_contracts")
        try:
            contracts, lines, used = on_file()
            held: dict = {}
            for r in q("select input_code, plant_code from dims.ref_key_material"):
                held.setdefault(r["input_code"], set()).add(r["plant_code"])
            periods = {r["period"] for r in q("select period from dims.dim_period")}
            may, owner, chk = keeper(who)
            held_by = holders()
        except Busy as e:
            return busy("Sources of supply", e)
        code = (f.get("contract_code") or "").strip().upper()
        new = f.get("new") == "1"
        old = next((c for c in contracts if c["contract_code"] == code), None)
        main = reads.default_version()                  # a standing register typed in the main plan: its save is a push (#377 (d))
        owns = reads.may_enter(who, FACT)
        checks = [chk, *([reviews.check_open(main, FACT), conform.check_entry(FACT)] if owns else []), {"check": "the source", "ok": bool(re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{1,19}", code)) and (code not in used if new else old is not None),
                        "says": (f"{code} is new" if code not in used else f"{code} has been used — a code is never reused") if new else (f"{code} is on file" if old else f"{code or 'no code'} is not a live source")}]
        at = dt.datetime.now().isoformat(timespec="seconds")
        carry = lambda o: {k: ("" if o.get(k) is None else o.get(k)) for k in CONTRACTS.columns}
        if f.get("withdraw") == "1" and not new:
            checks.append({"check": "a source kept here", "ok": bool(old) and old.get("state") == "anticipated", "says": "an anticipated source can be taken out; the ERP's and the open market cannot"})
            on = planned_on(code) if old else []
            placed = receipts.judge(checks)
            if placed:
                CONTRACTS.place([{**carry(old), "status": "withdrawn", "scope": "", "arrives_on": "", "set_by": who, "set_on": at}], who)
                PROVISIONAL.place([{"kind": "source", "provisional_id": code, "successor_id": "", "state": "taken out", "plan_id": "",
                                    "reason": "; ".join(f"{n} {v:,.0f}" for n, v in on) or "nothing planned on it", "set_by": who, "set_on": at}], who)
            session.last = receipts.write("contract.withdraw", who, code, checks, placed)
            session.say(f"{code} taken out — " + (("no longer read in " + ", ".join(n for n, _ in on)) if on else "nothing was planned on it") if placed
                        else "not taken out: " + "; ".join(c["says"] for c in checks if not c["ok"]), placed)
            return redirect(back)
        if old and old.get("state") == "agreed":         # the ERP's source: planning's attributes only
            mine = [k for k, h in held_by.items() if h == "planning" and k in FOR_KIND.get(old["kind"], set())]
            row = {**carry(old), **{k: (f.get(k) or "").strip() for k in mine if k in f}, "status": "live", "scope": "planning", "arrives_on": "", "set_by": who, "set_on": at}
            n = {k: _num(row.get(k)) for k in NUMBERS if k in mine}
            checks.append({"check": "its figures", "ok": all(v != "bad" and (v is None or v >= 0) for v in n.values()), "says": "every figure is a number, none below zero; what the ERP holds is not changed here"})
            placed = receipts.judge(checks)
            if placed:
                CONTRACTS.place([row], who)
                if owns:
                    reviews.saved(who, main, FACT, reason=f"{code}: planning's figures")
            session.last = receipts.write("contract.set", who, code, checks, placed)
            session.say(f"{code}: planning's figures saved — the balances follow at the next run" if placed else "not saved: " + "; ".join(c["says"] for c in checks if not c["ok"]), placed)
            return redirect(back)
        inp = old["input_code"] if old else (f.get("input_code") or "")
        kind = old["kind"] if old else (f.get("kind") or "")
        row = {"contract_code": code, "contract_name": (f.get("contract_name") or (old or {}).get("contract_name") or "").strip(), "supplier": (f.get("supplier") or "").strip(),
               "input_code": inp, "kind": kind, "note": (f.get("note") or "").strip(), "status": "live", "set_by": who, "set_on": at, "scope": "", "arrives_on": "",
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
            lo = 0.0 if lo is None else lo
            checks += [{"check": "its band", "ok": isinstance(lo, float) and isinstance(hi, float) and lo <= hi, "says": f"a year takes {lo:,.0f} to {hi:,.0f}" if isinstance(lo, float) and isinstance(hi, float) else "a maximum, and a minimum no more than it"},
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
            if new:
                PROVISIONAL.place([{"kind": "source", "provisional_id": code, "successor_id": "", "state": "made", "plan_id": "", "reason": row["note"], "set_by": who, "set_on": at}], who)
            if owns:
                reviews.saved(who, main, FACT, reason=f"{code} {'added' if new else 'saved'}")
        session.last = receipts.write("contract.add" if new else "contract.set", who, code, checks, placed)
        session.say(f"{code} {'added' if new else 'saved'} — every plan reads it after the next run" if placed
                    else "not saved: " + "; ".join(c["says"] for c in checks if not c["ok"] and not c.get("flag")), placed)
        return redirect(back)

    @bp.post("/purchasing/contracts/match")
    def contract_match():
        """An anticipated source matched to the ERP's contract or contracts (#329 (c)–(e), #334 (d)–(f)), or a proposal turned
        down. The match is one act: the succession rows, planning's attributes carried onto each successor where it has none,
        and the anticipated source withdrawn."""
        f = request.form; who = who_fn(); back = f.get("back") or url_for("plan.purchasing_contracts")
        try:
            contracts, lines, _ = on_file()
            prov = provisional()
            may, owner, chk = keeper(who)
            held_by = holders()
        except Busy as e:
            return busy("Sources of supply", e)
        code = (f.get("code") or "").strip()
        src = next((c for c in contracts if c["contract_code"] == code), None)
        checks = [chk, {"check": "an anticipated source", "ok": bool(src) and src.get("state") == "anticipated", "says": f"{code} is anticipated" if src and src.get("state") == "anticipated" else f"{code or 'no source'} is not an anticipated source"}]
        at = dt.datetime.now().isoformat(timespec="seconds")
        if f.get("decline"):
            other = f["decline"]
            placed = receipts.judge(checks)
            if placed:
                PROVISIONAL.place([{"kind": "source", "provisional_id": code, "successor_id": other, "state": "declined", "plan_id": "", "reason": "not this one", "set_by": who, "set_on": at}], who)
            session.last = receipts.write("contract.decline", who, code, checks, placed)
            session.say(f"{other} is not {code} — it will not be offered again" if placed else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), placed)
            return redirect(back)
        shares: dict[str, float | str] = {}
        for k, v in f.items():
            if k.startswith("share_") and k != "share_other" and (v or "").strip():
                shares[k[6:]] = _num(v)
        if f.get("other"):
            shares[f["other"]] = _num(f.get("share_other")) if (f.get("share_other") or "").strip() else "bad"
        by = {c["contract_code"]: c for c in contracts}
        good = [s for s in shares if s in by and by[s]["state"] == "agreed" and src and by[s]["input_code"] == src["input_code"]]
        total = sum(v for v in shares.values() if isinstance(v, float))
        checks += [{"check": "the ERP's contracts it is", "ok": bool(shares) and len(good) == len(shares),
                    "says": ", ".join(f"{s} {by[s]['contract_name']}" for s in good) or "at least one of the ERP's contracts for the same material"},
                   {"check": "what was planned on it, divided", "ok": all(isinstance(v, float) and v > 0 for v in shares.values()) and abs(total - 100.0) < 0.01,
                    "says": f"shares come to {total:g}%" + ("" if abs(total - 100.0) < 0.01 else " — every quantity must have a contract to go to: 100%")}]
        placed = receipts.judge(checks)
        if placed:
            plan_attrs = [k for k, h in held_by.items() if h == "planning"]
            carry = lambda o: {k: ("" if o.get(k) is None else o.get(k)) for k in CONTRACTS.columns}
            PROVISIONAL.place([{"kind": "source", "provisional_id": code, "successor_id": s, "share": round(float(shares[s]) / 100.0, 6), "state": "succeeded", "plan_id": "",
                                "reason": f"the ERP's contract {s}", "set_by": who, "set_on": at} for s in good], who)
            rows = [{**carry(by[s]), **{k: src.get(k) for k in plan_attrs if by[s].get(k) in (None, "") and src.get(k) not in (None, "")}, "status": "live", "scope": "planning",
                     "arrives_on": "", "set_by": who, "set_on": at} for s in good]
            rows.append({**carry(src), "status": "withdrawn", "scope": "", "arrives_on": "", "set_by": who, "set_on": at})
            CONTRACTS.place(rows, who)
        session.last = receipts.write("contract.match", who, code, checks, placed)
        session.say(f"{code} matched to {', '.join(good)} — the ERP's figures stand; the balances follow at the next run" if placed
                    else "not matched: " + "; ".join(c["says"] for c in checks if not c["ok"]), placed)
        return redirect(back)

    @bp.post("/purchasing/contracts/request")
    def contract_request():
        """An anticipated source sent to the ERP as a request for its contract (#400 (b)); or its request marked not coming, or
        that taken back. Moves no figure."""
        from . import supply_requests as SR
        f = request.form; who = who_fn(); back = f.get("back") or url_for("plan.purchasing_contracts")
        act, code, ref = f.get("act") or "send", (f.get("code") or "").strip(), (f.get("ref") or "").strip()
        try:
            if act == "not_coming":
                checks, placed = SR.not_coming(who, ref); out = None
            elif act == "take_back":
                checks, placed = SR.take_back(who, ref); out = None
            else:
                checks, placed, out = SR.send_contract(who, code)
        except Busy as e:
            return busy("Sources of supply", e)
        session.last = receipts.write(f"contract.request.{act}", who, code or ref, checks, placed)
        said = {"send": f"{code}: asked of the ERP as {(out or {}).get('reference')} — the file is written; nothing in any plan moves",
                "not_coming": f"{ref} marked not coming — the source may be asked for again", "take_back": f"{ref} is asked for again"}
        session.say(said.get(act, act) if placed else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), placed)
        return redirect(back)

    @bp.post("/purchasing/contracts/sketch")
    def contract_sketch():
        """A planner's own source taken on as an anticipated source, open to every plan, or turned down (#329 (h), #334 (i))."""
        f = request.form; who = who_fn(); back = f.get("back") or url_for("plan.purchasing_contracts")
        try:
            contracts, lines, used = on_file()
            prov = provisional()
            may, owner, chk = keeper(who)
        except Busy as e:
            return busy("Sources of supply", e)
        code, pid = (f.get("code") or "").strip(), (f.get("plan") or "").strip()
        o = next((x for x in sketches(used, prov) if x["contract_code"] == code and x["plan_id"] == pid), None)
        checks = [chk, {"check": "a planner's sketch", "ok": bool(o), "says": f"{code} in {o['plan_name']}" if o else f"{code or 'no source'} is not a sketch waiting in that plan"}]
        at = dt.datetime.now().isoformat(timespec="seconds")
        take = f.get("act") == "take"
        placed = receipts.judge(checks)
        if placed and take:
            pls = [x for x in (o.get("plants") or "").split(",") if x]
            CONTRACTS.place([{"contract_code": code, "contract_name": o.get("contract_name") or code, "supplier": o.get("supplier") or "", "input_code": o.get("input_code") or "",
                              "kind": o.get("kind") or "continuous", "price": o.get("price") or "", "lead_periods": o.get("lead_periods") or "", "state": "anticipated", "status": "live",
                              "note": f"taken on from {o['plan_name']}", "set_by": who, "set_on": at}], who)
            LINES.place([{"contract_code": code, "plant_code": pl, "call_off_quantity": 0, "status": "live", "set_by": who, "set_on": at} for pl in pls], who)
        if placed:
            PROVISIONAL.place([{"kind": "source", "provisional_id": code, "successor_id": "", "state": "taken on" if take else "turned down", "plan_id": pid,
                                "reason": f"{o['by']}'s source in {o['plan_name']}", "set_by": who, "set_on": at}], who)
        session.last = receipts.write("contract.take_on" if take else "contract.turn_down", who, code, checks, placed)
        session.say((f"{code} taken on — anticipated, open to every plan" if take else f"{code} turned down — it stays in {o['plan_name']}, which still cannot be pushed") if placed
                    else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), placed)
        return redirect(back)
