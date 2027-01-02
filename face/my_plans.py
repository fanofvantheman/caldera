"""My plan (DEC-20261121-01 points 1–3, 6–12; ambiguity #431): the material planner's purchasing plans — My plan, its scenarios and the branches an agent made, one table — what are my plans, construct a
new one, push one into an IBP plan — on one screen. What a plan depends on (its copies, received and changed since —
ambiguity #309, `purchasing_plan.changed_since`) and the sending of it are here; the plan itself,
its material balance, opens from it (face/purchases.py). No IBP plan is chosen above the page: one appears only as where a
copy was taken from and where a snapshot is sent.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

from chassis import receipts
from chassis.warehouse import Busy, q
from flask import redirect, request, url_for

from . import agent, levers, one_table, overrides, plan_acts, purchasing_plan as W, questions, reviews
from . import supply_requests as SR
from .purchases import VERB, per, when
from .words import said


def _has_agents() -> bool:
    try:
        q("select 1 from dims.agent limit 1")
        return True
    except Exception:                      # noqa: BLE001 — a warehouse before the register of agents
        return False


REMOVE = """{% macro remove_button(r, back, may) %}{% if may and r and r.kind != 'My plan' %} <form class="inline" method="post" action="{{ url_for('plan.purchasing_remove') }}" onsubmit='return confirm({{ r.remove_says|tojson }})'><input type="hidden" name="plan" value="{{ r.p.id }}"><input type="hidden" name="back" value="{{ back }}"><button class="act" title="{{ r.remove_says }}">Remove</button></form>{% endif %}{% endmacro %}"""

QUESTION_PAGE = REMOVE + """<h1>{% if r %}{{ r.words or (r.gaps|map(attribute='material_name')|join(', ')) or 'A question asked' }}<small>asked of {{ r.agent_name }} · on {{ r.plan_name }}</small>{% else %}A question asked<small>not one of yours</small>{% endif %}</h1>
{% if r %}<p class="lede">Asked {{ when(r.asked_at) }}. <b>{{ r.stands_said }}</b>{% if r.settled_at %} — {{ when(r.settled_at) }}{% endif %}. {{ r.n_made }} branch{{ 'es' if r.n_made != 1 }} of {% if r.own_there %}<a href="{{ url_for('plan.purchasing_plans', purchasing=r.plan) }}">{{ r.plan_name }}</a>{% else %}{{ r.plan_name }}, since removed{% endif %}{% if r.n_left != r.n_made %} — {{ r.n_left }} left{% endif %}, {{ r.n_adopted }} step{{ 's' if r.n_adopted != 1 }} adopted and standing.</p>
{% if r.running %}<script>setTimeout(function () { location.reload(); }, 3000);</script>{% endif %}
{% if r.running %}<p class="lede small"><b>Being answered</b> — this page draws itself again every few seconds. <form class="inline" method="post" action="{{ url_for('plan.purchasing_agent_stop') }}"><input type="hidden" name="q" value="{{ r.id }}"><button class="act" title="ends the run after what is in flight; what it made stands">Stop</button></form></p>{% elif r.ended and r.ended != 'finished' and r.ended_said %}<p class="lede small"><b>The run did not finish:</b> {{ r.ended_said }}{% if r.ended_at %} — {{ when(r.ended_at) }}{% endif %}. What it made stands, and is read below.</p>{% endif %}
{% if r.gaps %}<h2 id="gaps">The gaps asked from<span class="count">{{ r.gaps|length }} gap{{ 's' if r.gaps|length != 1 }} · as asked, and what is left in your plan as it stands and in each option · every figure the build's</span></h2>
{% if ga_all %}<form class="toolbar" method="get" action="{{ url_for('plan.purchasing_question') }}#gaps">{{ context_fields() }}<input type="hidden" name="q" value="{{ r.id }}">{% for f in ga_filters %}<label>{{ f.label }}<select name="f_{{ f.key }}" onchange="this.form.submit()"><option value="">all</option>{% for v in f.options %}<option value="{{ v }}" {{ 'selected' if f.on == v }}>{{ v }}</option>{% endfor %}</select></label>{% endfor %}<span class="small muted">{{ ga_rows|length }} of {{ ga_all }}</span></form>
<div class="scroll"><table class="gaps-asked"><thead><tr><th>Option</th><th>Material</th><th>Plant</th><th>Kind</th><th class="n">Size as asked</th><th class="n">Size left</th><th>Unit</th><th class="n">Amount as asked</th><th class="n">Amount left</th><th>Valued in</th><th>Reads</th></tr></thead><tbody>
{% for g in ga_rows %}<tr><td>{{ g.ga_option }}</td><td>{{ g.ga_material }}</td><td>{{ g.ga_plant }}</td><td class="small">{{ g.ga_kind }}</td><td class="n">{{ '{:,.0f}'.format(g.size_asked) }}</td><td class="n">{{ '{:,.0f}'.format(g.size_left) }}</td><td class="small">{{ g.unit }}</td><td class="n">{{ '{:+,.0f}'.format(g.amount_asked) if g.amount_asked is not none else '' }}</td><td class="n">{{ '{:+,.0f}'.format(g.amount_left) if g.amount_left is not none else '' }}</td><td class="small">{{ g.valued_in }}</td><td>{% if g.reads in ('closed', 'eased') %}<b>{{ g.reads }}</b>{% else %}{{ g.reads }}{% endif %}</td></tr>
{% else %}<tr><td colspan="11" class="muted">No gap matches.</td></tr>{% endfor %}</tbody></table></div>{% else %}<p class="small muted">{% if r.running %}Read once the run ends.{% else %}Not read: the plan asked on is no longer there.{% endif %}</p>{% endif %}
<p class="hint"><b>As asked</b> is each gap as the build read it when you asked — the point every option is measured from. <b>Left</b> is the same gap in your plan as it stands and in each option, read from its own balance; <b>Reads</b> says what the plan does to it by its size in the material's unit: closed, eased, unchanged or larger. A gap an option opens elsewhere shows in its health, below.</p>{% endif %}
{% if sl_all %}<h2 id="lost">Sales lost, by the business's priority<span class="count">the sales the shortages asked from lose, in your plan as it stands and in each option · by the priority of their channel and category · every figure the build's</span></h2>
<form class="toolbar" method="get" action="{{ url_for('plan.purchasing_question') }}#lost">{{ context_fields() }}<input type="hidden" name="q" value="{{ r.id }}">{% for f in sl_filters %}<label>{{ f.label }}<select name="f_{{ f.key }}" onchange="this.form.submit()"><option value="">all</option>{% for v in f.options %}<option value="{{ v }}" {{ 'selected' if f.on == v }}>{{ v }}</option>{% endfor %}</select></label>{% endfor %}<span class="small muted">{{ sl_rows|length }} of {{ sl_all }}</span></form>
<div class="scroll"><table class="lost-priority"><thead><tr><th>Option</th><th>Priority</th><th class="n">Cases lost</th><th class="n">Net revenue lost</th><th class="n">Profit lost</th></tr></thead><tbody>
{% for x in sl_rows %}<tr><td>{{ x.sl_option }}</td><td class="small">{{ x.sl_priority }}</td><td class="n">{{ '{:,.0f}'.format(x.cases) if x.priority == 'share' else '' }}</td><td class="n">{{ '{:,.0f}'.format(x.net_sales) if x.priority == 'share' else '' }}</td><td class="n">{{ '{:,.0f}'.format(x.profit) if x.priority != 'share' else '' }}</td></tr>
{% else %}<tr><td colspan="5" class="muted">No row matches.</td></tr>{% endfor %}</tbody></table></div>
<p class="hint">Each sale a shortage loses is read by the business's priority for its channel and category, as set under <a href="{{ url_for('plan.strategy') }}#priority">Strategy</a>: where share is the priority, in cases and net revenue; where margin is, in the profit the business steers by; where none is said, in profit. The readings stand side by side and are never added; profit is {{ steered_name or 'the profit steered by' }}.</p>{% endif %}
{% if rx or rec %}<h2 id="recommendation">Recommendation<span class="count">what the agent recommends and why, in its own words · every figure the build's</span></h2>
<p class="lede"><b>{{ rx.response if rx else rec.name }}</b>{% if rec and rec.why %} — {{ rec.why }}{% endif %}</p>
{% if rec_rows %}<div class="scroll"><table class="rec"><thead><tr><th>Part</th><th>Reading</th><th>Of</th><th class="n">The build's figure</th></tr></thead><tbody>
{% for x in rec_rows %}<tr><td>{{ x.part }}</td><td class="small">{{ x.reading }}</td><td class="small">{{ x.of }}</td><td class="{{ 'n' if x.n else 'small said' }}">{{ x.figure }}</td></tr>{% endfor %}
</tbody></table></div>{% endif %}
{% if rec and (rec.gives_up or rec.guide or rec.strategy) %}<p class="small">{% if rec.gives_up %}<b>What it gives up</b>, in the agent's words: {{ rec.gives_up }}{% endif %}{% if rec.guide %} <span class="muted">It {{ 'follows the guide' if rec.guide == 'follows the guide' else 'departs from the guide' }}: {{ rec.guide_why }}</span>{% endif %}{% if rec.strategy %} <span class="muted">It {{ 'follows the strategy' if rec.strategy == 'follows the strategy' else 'departs from the strategy' }}: {{ rec.strategy_why }}</span>{% endif %}</p>{% endif %}
{% if rx and rx.branch %}<p class="acts">{% if r.stands == 'open' and rx.not_adopted %}<form class="inline" method="post" action="{{ url_for('plan.purchasing_adopt_all') }}" onsubmit='return confirm({{ ("Adopt every step of " ~ rx.response ~ " not yet adopted, in order? Each is adopted as a single step is, and it stops at the first refused.")|tojson }})'><input type="hidden" name="branch" value="{{ rx.branch.id }}"><button class="act" title="each step not yet adopted, in order, each a step of its own in your plan's History, marked as adopted together">Adopt all its steps</button></form> {% endif %}<a class="button act" href="{{ url_for('plan.purchasing_question', q=r.id, f_response=rx.response) }}#steps">Its steps</a> <a class="button act" href="{{ url_for('plan.material_purchases', purchasing=rx.branch.id) }}">Open its balance</a></p>
<p class="hint">Each figure is the one the comparison below gives for this option, in four parts: what it achieves, what it changes, what it leaves for someone to do, and who else must agree. <b>Once what it leaves is bought</b> and <b>as it stands</b> are read as the comparison below reads them; what must still be bought, and whose that is, is under <i>What it leaves</i>. <b>Adopting</b> makes its steps again in {{ r.plan_name }} as your own, each asked of your role. It is not a push to the main plan, it is not the agreement of another owner, and it sends nothing to the ERP.</p>{% endif %}
{% elif r.answered_by and r.answered_by != 'script' and not r.running %}<h2 id="recommendation">Recommendation</h2><p class="lede small">The agent recommended no option.</p>{% endif %}
{% if unseen %}<h2 id="unseen">What the agent could not see<span class="count">what the recommendation rests on and no reading showed · {{ unseen|length }} limit{{ 's' if unseen|length != 1 }} · in its own words</span></h2>
<div class="scroll"><table class="unseen"><thead><tr><th>Limit</th><th>What it saw</th><th>The low end</th><th>The high end</th><th>Whose fact it is</th></tr></thead><tbody>
{% for x in unseen %}<tr><td class="says small">{{ x.limit }}</td><td class="says small">{{ x.saw }}</td><td class="small">{{ x.low_end }}</td><td class="small">{{ x.high_end }}</td><td class="small">{{ x.whose }}</td></tr>{% endfor %}
</tbody></table></div>{% endif %}
{% if prof and prof.cols %}<form class="toolbar" method="get" action="{{ url_for('plan.purchasing_question') }}#levers">{{ context_fields() }}<input type="hidden" name="q" value="{{ r.id }}">{% for f in filters if f.on %}<input type="hidden" name="f_{{ f.key }}" value="{{ f.on }}">{% endfor %}<label>Material<select name="f_material" onchange="this.form.submit()"><option value="" {{ 'selected' if not lmat }}>every material</option>{% for m in prof.materials %}<option value="{{ m }}" {{ 'selected' if m == lmat }}>{{ names.get(m, m) }}</option>{% endfor %}</select></label><label>Plant<select name="f_plant" onchange="this.form.submit()"><option value="" {{ 'selected' if not lpl }}>every plant</option>{% for x in prof.plants %}<option value="{{ x }}" {{ 'selected' if x == lpl }}>{{ plants.get(x, x) }}</option>{% endfor %}</select></label><label>Measure<select name="f_measure" onchange="this.form.submit()"><option value="">all</option>{% for m in measures %}<option value="{{ m }}" {{ 'selected' if m == measure }}>{{ m }}</option>{% endfor %}</select></label><label>Demand<select name="f_demand" onchange="this.form.submit()">{% for k, l in demands %}<option value="{{ k }}" {{ 'selected' if k == demand }}>{{ l }}{% if k != 'planned' and at %} ({{ '%g'|format(at * 100) }}%){% endif %}</option>{% endfor %}</select></label></form>{% endif %}
{% if lev.rows %}<h2 id="levers">Options measured from {{ dict(lev.measured_from).get(lev.measured, 'before you asked') }}<span class="count">how the options compare · every figure the build's</span></h2>
{% if lev.measured_from|length > 1 %}<form class="toolbar" method="get" action="{{ url_for('plan.purchasing_question') }}#levers">{{ context_fields() }}<input type="hidden" name="q" value="{{ r.id }}">{% for k in ('material', 'plant', 'measure', 'demand') %}{% if request.args.get('f_' ~ k) %}<input type="hidden" name="f_{{ k }}" value="{{ request.args.get('f_' ~ k) }}">{% endif %}{% endfor %}<label>Measured from<select name="f_from" onchange="this.form.submit()">{% for k, l in lev.measured_from %}<option value="{{ k }}" {{ 'selected' if k == lev.measured }}>{{ l }}</option>{% endfor %}</select></label></form>{% endif %}
<div class="scroll"><table class="levers" id="levers-t"><thead><tr><th>Option</th><th>Recommended</th>{% if lev.facts %}<th title="the row measured from as it stands; an option by the worst of what it makes new or worse">Health <button type="button" class="act plus" aria-expanded="false" title="a column a fact" onclick="var t = document.getElementById('levers-t'), on = this.getAttribute('aria-expanded') !== 'true'; this.setAttribute('aria-expanded', String(on)); this.textContent = on ? '−' : '+'; t.querySelectorAll('.hf').forEach(function (c) { c.hidden = !on; })">+</button></th><th>Reached on</th>{% for f in lev.facts %}<th class="hf" hidden>{{ f }}</th>{% endfor %}{% endif %}<th>Levers it pulls</th><th>First short{% if about_name %} — {{ about_name }}{% endif %}</th><th>Must be pulled by</th><th class="n">As it stands — {{ money_name or 'money' }}, {{ names.get(lmat, lmat) if lmat else 'every material' }} at {{ plants.get(lpl, lpl) if lpl else 'every plant' }}</th><th class="n">Once what it leaves is bought</th><th class="n">To be bought <button type="button" class="act plus" aria-expanded="false" title="planned in the option, and not planned" onclick="var t = document.getElementById('levers-t'), on = this.getAttribute('aria-expanded') !== 'true'; this.setAttribute('aria-expanded', String(on)); this.textContent = on ? '−' : '+'; t.querySelectorAll('.tb').forEach(function (c) { c.hidden = !on; })">+</button></th><th class="n tb" hidden>Planned in the option</th><th class="n tb" hidden>Not planned</th><th class="n">Materials with no price</th><th class="n">Left to another role</th><th class="n">Other owners who must agree</th><th class="n">Rows changed</th><th class="n">Steps</th><th>Since you asked</th><th></th></tr></thead><tbody>
{% for x in lev.rows %}<tr><td>{{ x.response }}</td><td class="small">{{ 'recommended' if x.recommended else '' }}</td>{% if lev.facts %}<td class="small">{% if x.quick.state in ('would be refused', 'over a limit') %}<b>{{ x.quick.state }}</b>{% else %}{{ x.quick.state }}{% endif %}{% if x.base %} <span class="muted">as it stands</span>{% endif %}</td><td class="small">{{ x.quick.fact }}</td>{% for f in lev.facts %}<td class="small hf" hidden>{% for h in x.health if h.fact == f %}{{ h.state }}{% endfor %}</td>{% endfor %}{% endif %}<td class="small">{{ x.levers or '' }}</td><td class="small">{{ per(x.first_short) if x.first_short else 'none' }}</td>
<td class="small">{% if x.pulled %}{{ per(x.pulled) }}{% if x.too_late %} <b class="shortmark" title="at or before the plan's close, {{ per(lev.close) }}">too late</b>{% endif %}{% elif not x.accept %}no period{% endif %}</td>
<td class="n">{% if x.against is none %}{{ '' if lev.money else 'when the run ends' }}{% else %}{{ '{:+,.0f}'.format(x.against) }}{% endif %}</td><td class="n">{% if x.bought is not none %}{{ '{:+,.0f}'.format(x.bought) }}{% endif %}</td><td class="n">{% if x.to_buy is not none %}{{ '{:,.0f}'.format(x.to_buy) }}{% endif %}</td><td class="n tb" hidden>{% if x.to_buy_planned is not none %}{{ '{:,.0f}'.format(x.to_buy_planned) }}{% endif %}</td><td class="n tb" hidden>{% if x.to_buy_unplanned is not none %}{{ '{:,.0f}'.format(x.to_buy_unplanned) }}{% endif %}</td><td class="n">{{ x.no_price if x.no_price else '' }}</td><td class="n">{{ x.n_left }}</td><td class="n">{{ x.n_owners }}</td><td class="n">{{ x.n_rows }}</td><td class="n">{{ x.n_steps }}</td>
<td class="small">{% if x.branch %}{{ 'in step' if x.in_step else 'out of step' }}{% endif %}</td>
<td class="acts">{% if x.branch and r.stands == 'open' and x.not_adopted %}<form class="inline" method="post" action="{{ url_for('plan.purchasing_adopt_all') }}" onsubmit='return confirm({{ ("Adopt every step of " ~ x.response ~ " not yet adopted, in order? Each is adopted as a single step is, and it stops at the first refused.")|tojson }})'><input type="hidden" name="branch" value="{{ x.branch.id }}"><button class="act" title="each step not yet adopted, in order, each a step of its own in your plan's History, marked as adopted together">Adopt all its steps</button></form>{% endif %}</td></tr>{% endfor %}
</tbody></table></div>
{% if lev.standing %}<p class="small"><b>Standing already</b> at the point measured from, and held against no option: {% for x in lev.standing %}{{ x.fact }} {{ x.state }} — {{ x.n }} {{ 'issue' if x.n == 1 else 'issues' }}, the worst {{ x.worst }} — {{ x.whose }}{{ '; ' if not loop.last else '.' }}{% endfor %}</p>{% endif %}
<p class="hint"><b>Health</b> reads the row measured from as it stands; an option by the worst of what it makes new or worse against that row — a balance, a store, a lane or a row a push would refuse that is not standing there, or stands deeper — and <i>nothing new or worse</i> where there is none. What stands already is said once, above, with whose it is. <b>Before you asked</b> first — your plan as it stood when you asked, whatever you have done in it since — then <b>My plan as it stands</b>, then the options, least disturbing first: fewest other owners who must agree, then fewest rows changed against your plan before you asked. Every figure is measured from the point chosen in <b>Measured from</b>: before you asked, your reference point, or your last push. An option's figures do not move as you adopt its steps. <b>As it stands</b> is the option's gaps less that point's, in the measure chosen (the profit steered by unless another is chosen) — what a shortage, a write-off and stock above cover cost, with the freight on transfers — over every material and every plant unless one is chosen. Across materials a case lost is counted once: for a product, a customer, a plant and a period, the most cases any one material's shortage costs it; this is not the plan worked again. <b>As it stands</b> carries what the option planned, another role's purchases among them. <b>Once what it leaves is bought</b> reads the same with every material and plant it leaves <i>not planned</i> under <i>What an option leaves to another role</i> no shorter than at the point it is measured from; <b>To be bought</b> is the money of both — the purchases it planned on another role's fact, at their sources' prices, and what it leaves not planned, at the plan's prices — the plus opening each, beside how many materials hold no price. A case already carries its material in its profit, so what is bought is not taken off it. <b>Must be pulled by</b> is the first period the option differs from the plan: a bill's first period, a transfer's period, a purchase's period less its source's lead time; at or before the plan's close, {{ per(lev.close) if lev.close else 'its close' }}, it reads too late. Tonnes are never added across materials: their units differ.{% if demand != 'planned' %} Tonnes are read with demand {{ '%g'|format(at * 100) }}% {{ 'above' if demand == 'above' else 'below' }} plan in every period, nothing else moved; money is read as planned.{% endif %}</p>
{% if lev.left %}<h3 id="left">What an option leaves to another role <span class="small muted" style="font-weight:400">— what it planned on a fact another role pushes, and what it leaves not planned, with whose each is</span></h3>
<form class="toolbar" method="get" action="{{ url_for('plan.purchasing_question') }}#left">{{ context_fields() }}<input type="hidden" name="q" value="{{ r.id }}">{% for k in ('material', 'plant', 'measure', 'demand', 'from') %}{% if request.args.get('f_' ~ k) %}<input type="hidden" name="f_{{ k }}" value="{{ request.args.get('f_' ~ k) }}">{% endif %}{% endfor %}{% for f in l_filters %}<label>{{ f.label }}<select name="f_{{ f.key }}" onchange="this.form.submit()"><option value="">all</option>{% for v in f.options %}<option value="{{ v }}" {{ 'selected' if f.on == v }}>{{ v }}</option>{% endfor %}</select></label>{% endfor %}<span class="small muted">{{ l_rows|length }} of {{ lev.left|length }}</span></form>
<div class="scroll"><table class="left"><thead><tr><th>Option</th><th>Fact</th><th>How it stands</th><th>Material</th><th>Plant</th><th class="n">Quantity</th><th class="n">Money</th><th>From</th><th class="n">Measured from, short at the worst</th><th class="n">Sources held there</th><th>Whose</th><th>Held by</th></tr></thead><tbody>
{% for x in l_rows %}<tr><td>{{ x.response }}</td><td class="small">{{ x.l_fact }}</td><td class="small">{{ x.l_how }}{% if x.kind == 'refused' and x.step %}: {{ x.step }}{% endif %}</td><td class="small">{{ names.get(x.material, x.material) }}</td><td class="small">{{ plants.get(x.plant, x.plant) }}</td>
<td class="n">{{ '{:,.0f}'.format(x.qty) if x.qty is not none else '' }}</td><td class="n">{% if x.value is not none %}{{ '{:,.0f}'.format(x.value) }}{% elif x.kind == 'short' %}no price held{% endif %}</td><td class="small">{{ per(x['from']) if x['from'] else '' }}</td><td class="n">{{ '{:,.0f}'.format(x.was) if x.was is not none else '' }}</td>
<td class="n">{{ x.sources if x.sources is not none else '' }}</td><td class="small">{{ x.role or '' }}</td><td class="small">{{ x.people or '' }}</td></tr>{% else %}<tr><td colspan="12" class="muted">No row matches.</td></tr>{% endfor %}
</tbody></table></div>
<p class="hint"><b>Planned in the option</b>: what the option enters on a fact the role of your plan does not push there — a purchase, a transfer, a bill — which the role named must push; its money is a planned purchase at its source's price. <b>Not planned</b>: wherever the option's balance is short and the point it is measured from is not, or is shorter, at the plan's price, with whose it is to buy. An option may enter any fact; only the push is held to the fact's owner.</p>{% endif %}
{% if lev.disturbs %}<h3>What an option disturbs <span class="small muted" style="font-weight:400">— its steps by kind, what they touch, and who else must agree</span></h3>
<div class="scroll"><table class="disturbs"><thead><tr><th>Option</th><th class="n">Bills held in use</th><th class="n">Transfers</th><th class="n">Purchases planned</th><th class="n">Sources kept</th><th class="n">Products</th><th class="n">Plants</th><th class="n">Periods</th><th>First period</th><th>Last period</th><th class="n">Suppliers</th><th>Other owners who must agree</th></tr></thead><tbody>
{% for x in lev.disturbs %}<tr><td>{{ x.response }}</td><td class="n">{{ x['bills held in use'] }}</td><td class="n">{{ x['transfers'] }}</td><td class="n">{{ x['purchases planned'] }}</td><td class="n">{{ x['sources kept'] }}</td><td class="n">{{ x.products }}</td><td class="n">{{ x.plants }}</td><td class="n">{{ x.periods }}</td><td class="small">{{ per(x.first_period) if x.first_period else '' }}</td><td class="small">{{ per(x.last_period) if x.last_period else '' }}</td><td class="n">{{ x.suppliers }}</td><td class="says small">{{ x.owners|join('; ') or 'none' }}</td></tr>{% endfor %}
</tbody></table></div>
<p class="hint">Steps by kind from the option's History; products, plants, periods and suppliers from its rows that differ from your plan before you asked — the periods it changes, a bill held counting every plan period from its first to its last; the other owners are the roles owning a fact it changes, where it changes it, and whoever must buy what it leaves short — less the roles you hold.</p>{% endif %}
{% if lev.storage %}<h3 id="storage">Storage an option takes <span class="small muted" style="font-weight:400">— the positions its own balance takes at each plant it carries, at the peak, against the room there</span></h3>
<form class="toolbar" method="get" action="{{ url_for('plan.purchasing_question') }}#storage">{{ context_fields() }}<input type="hidden" name="q" value="{{ r.id }}">{% for k in ('material', 'plant', 'measure', 'demand', 'from') %}{% if request.args.get('f_' ~ k) %}<input type="hidden" name="f_{{ k }}" value="{{ request.args.get('f_' ~ k) }}">{% endif %}{% endfor %}{% for f in st_filters %}<label>{{ f.label }}<select name="f_{{ f.key }}" onchange="this.form.submit()"><option value="">all</option>{% for v in f.options %}<option value="{{ v }}" {{ 'selected' if f.on == v }}>{{ v }}</option>{% endfor %}</select></label>{% endfor %}<span class="small muted">{{ st_rows|length }} of {{ lev.storage|length }}</span></form>
<div class="scroll"><table class="storage"><thead><tr><th>Option</th><th>Plant</th><th>Class</th><th class="n">Positions at the peak</th><th>Period of the peak</th><th class="n">Own tier</th><th class="n">Over it by</th><th>First period over</th><th class="n">Beyond the overflow tier by</th><th class="n">Of the peak, what the plan is short of</th><th class="n">Overflow cost over the plan</th><th class="n">Beyond the point measured from</th></tr></thead><tbody>
{% for x in st_rows %}<tr><td>{{ x.response }}</td><td class="small">{{ x.s_plant }}</td><td class="small">{{ x['class'] }}</td><td class="n">{{ '{:,.0f}'.format(x.peak) }}</td><td class="small">{{ per(x.peak_period) }}</td><td class="n">{{ '{:,.0f}'.format(x.own) if x.own is not none else 'none declared' }}</td><td class="n">{{ '{:,.0f}'.format(x.over_own) if x.over_own else '' }}</td><td class="small">{{ per(x.first_over) if x.first_over else '' }}</td><td class="n">{{ '{:,.0f}'.format(x.beyond) if x.beyond else '' }}</td><td class="n">{{ '{:,.0f}'.format(x.short) if x.short and x.short > 0.5 else '' }}</td><td class="n">{{ '{:,.0f}'.format(x.cost) if x.cost else '' }}</td><td class="n">{{ '{:+,.0f}'.format(x.cost_over) if x.cost_over else '' }}</td></tr>{% else %}<tr><td colspan="12" class="muted">No row matches.</td></tr>{% endfor %}
</tbody></table></div>
<p class="hint">The key materials each option carries, from its own balance at the period's peak — the opening, what arrives from transit and by transfer, and the period's purchases — through the positions a unit takes, with every shortage made good as it falls: stock below nothing is no stock, and what a balance falls short in a period is counted as received in that period, so each row holds what it is short of in the store that will hold it. <b>Of the peak, what the plan is short of</b> is that part, at the peak; finished goods and every material it does not carry as they stand in the main plan. Read against the plant's own positions and its overflow tier at the tier's rate, as the Storage page reads the main plan.</p>{% endif %}{% endif %}
{% if health_rows %}<style>table.health td.says{min-width:20rem}table.health th{white-space:normal;vertical-align:bottom}</style><h3 id="health">Health by fact <span class="small muted" style="font-weight:400">— each fact an option carries read by its own test, issue by issue against the point measured from; an option's health is the worst of what it makes new or worse, never a sum</span></h3>
<form class="toolbar" method="get" action="{{ url_for('plan.purchasing_question') }}#health">{{ context_fields() }}<input type="hidden" name="q" value="{{ r.id }}">{% for k in ('material', 'plant', 'measure', 'demand', 'from') %}{% if request.args.get('f_' ~ k) %}<input type="hidden" name="f_{{ k }}" value="{{ request.args.get('f_' ~ k) }}">{% endif %}{% endfor %}{% for f in h_filters %}<label>{{ f.label }}<select name="f_{{ f.key }}" onchange="this.form.submit()"><option value="">all</option>{% for v in f.options %}<option value="{{ v }}" {{ 'selected' if f.on == v }}>{{ v }}</option>{% endfor %}</select></label>{% endfor %}<span class="small muted">{{ health_rows|length }} of {{ n_health }}</span></form>
<div class="scroll"><table class="health"><thead><tr><th>Option</th><th>Fact</th><th>State</th><th>Against</th><th class="n">New or worse</th><th class="n">Standing already</th><th class="n">How many</th><th class="n">Of</th><th class="says">The worst of them</th><th class="says">Whose</th><th class="says">Another role's</th></tr></thead><tbody>
{% for x in health_rows %}<tr><td>{{ x.h_option }}</td><td class="small">{{ x.h_fact }}</td><td class="small">{% if x.h_state in ('would be refused', 'over a limit') %}<b>{{ x.h_state }}</b>{% else %}{{ x.h_state }}{% endif %}</td><td class="small">{{ x.h_against }}</td><td class="n">{{ x.n_new if x.n_new else '' }}</td><td class="n">{{ x.n_standing if x.n_standing else '' }}</td><td class="n">{{ x.n if x.n else '' }}</td><td class="n">{{ x.of if x.of else '' }}</td><td class="says small">{{ x.h_worst }}</td><td class="says small">{{ x.h_whose }}</td><td class="says small">{{ x.others }}</td></tr>{% else %}<tr><td colspan="11" class="muted">No row matches.</td></tr>{% endfor %}
</tbody></table></div>
<p class="hint">Each fact by the test the build already holds for it: the Material balance by its gaps, the highest level any one reaches; planned purchases, transfers, bills in use, the allocation and the planned requirement by the checks a push makes, read without a push — a row a push would refuse or leave out <i>would be refused</i>, a transfer over what its lane can carry with what the main plan already moves on it <i>over a limit</i>; storage, a limit and not a fact, over the own tier. A row that is another role's to push is not unhealthy: it is named beside. The states, the worst first: would be refused, over a limit, carries a gap, holds, nothing of it here. <b>Against</b> compares each issue — a balance, a store at a plant, a lane in a period, a row — with the row measured from: <i>new</i> where it does not stand there, <i>worse</i> where it stands deeper, by a higher level or by more than rounding, <i>as before</i>, or <i>better</i>. <b>New or worse</b> counts what the option answers for; <b>standing already</b> what it inherits, which sets no option's Health. <b>The worst of them</b> and <b>whose</b> read, for an option, the worst of what is new or worse where there is any. Storage has no owner held.</p>{% endif %}
{% if lever_rows %}<h2 id="kinds">The levers<span class="count">what else could be done · which options pull each act · why the agent left the others, in its words</span></h2>
<form class="toolbar" method="get" action="{{ url_for('plan.purchasing_question') }}#kinds">{{ context_fields() }}<input type="hidden" name="q" value="{{ r.id }}"><label>Kind<select name="f_kind" onchange="this.form.submit()"><option value="">all</option>{% for k in lever_rows|map(attribute='kind')|reject('equalto', '')|unique %}<option value="{{ k }}" {{ 'selected' if request.args.get('f_kind') == k }}>{{ k }}</option>{% endfor %}</select></label></form>
<div class="scroll"><table class="kinds"><thead><tr><th>Kind</th><th>Act</th><th>Pulled by</th><th>The agent said</th><th>Why, in its words</th><th>Whose, in its words</th><th>What the build has for it here</th></tr></thead><tbody>
{% for x in lever_rows if not request.args.get('f_kind') or x.kind == request.args.get('f_kind') %}<tr><td class="small">{{ x.kind }}</td><td>{{ x.act }}{% if x.own %} <span class="muted small">(named by the agent)</span>{% endif %}</td><td class="small">{{ x.pulled_by|join('; ') }}</td><td class="small">{{ x.said }}</td><td class="says small">{{ x.why }}</td><td class="small">{{ x.whose }}</td><td class="says small">{{ x.here }}</td></tr>{% endfor %}
</tbody></table></div>
<p class="hint">A row an act this business holds, its kind beside it. <b>Pulled by</b> is read from each option's steps — a bill held in use, a transfer, a purchase planned on a contract or on the open market, shares entered — not from what the agent said. An act no option pulls carries the agent's line on it, or on its kind — ruled out, another role's, or could not be read — or reads <i>not said</i>; an act an option pulls is never read as ruled out. A kind with no act reads that no act is held for it here: a limit of the build, not a lever the agent turned down.</p>{% endif %}
{% if prof and prof.cols %}<h2 id="profile">Profile<span class="count">each option beside your plan before you asked · every figure the plan's own</span></h2>
<div class="scroll"><table class="profile"><thead><tr><th>Measure</th><th>Material</th><th>Plant</th><th>Period</th>{% for c in prof.cols %}<th class="n" title="{{ 'your plan as it stands' if c.kind == 'asked on' else 'an option, a branch of it' }}">{{ c.name }}{% if c.kind == 'asked on' %} (as it stands){% endif %}</th>{% endfor %}</tr></thead><tbody>
{% for x in prof_rows %}<tr><td>{{ x.measure }}</td><td class="small">{{ names.get(x.material, x.material) }}</td><td class="small">{{ plants.get(x.plant, x.plant) }}</td><td class="small">{{ per(x.period) }}</td>{% for v in x.v %}<td class="n">{{ '' if v is none else '{:,.0f}'.format(v) }}</td>{% endfor %}</tr>{% endfor %}
</tbody></table></div>
<p class="hint">Read for one material at one plant, opening on the pair the options touched most; the last rows are what is spent on every material at every plant. An option that moves the need to another material shows as that material's shortfall — choose it in Material. Tonnes short is the closing below nothing; spent on material is the planned purchases at each source's price. Each figure is the plan's own balance, as the Material balance shows it. Then, once the run has ended, the gaps at the material and plant in each measure they are read in, and the freight on the transfers of the material into and out of the plant, at the lane's rate in force — linear, with no step for another load.</p>{% endif %}
<h2 id="steps">Steps<span class="count">each option's steps, done or refused</span></h2>
<form class="toolbar" method="get" action="{{ url_for('plan.purchasing_question') }}">{{ context_fields() }}<input type="hidden" name="q" value="{{ r.id }}">{% for f in filters %}<label>{{ f.label }}<select name="f_{{ f.key }}" onchange="this.form.submit()"><option value="">all</option>{% for v in f.options %}<option value="{{ v }}" {{ 'selected' if f.on == v }}>{{ v }}</option>{% endfor %}</select></label>{% endfor %}<span class="small muted">{{ shown }} of {{ of_all }}</span></form>
{% if last %}<table class="receipt"><thead><tr><th>Check</th><th></th><th>Says</th></tr></thead><tbody>{% for c in last.checks %}<tr><td>{{ c.check }}</td><td>{{ '✓' if c.ok else '✕' }}</td><td class="says">{{ c.says }}</td></tr>{% endfor %}</tbody></table>{% endif %}
<table class="review"><thead><tr><th>Option</th><th>Its line — the agent's words</th><th>Branch</th><th>Since you asked</th><th>Step</th><th>To push</th><th>Done</th><th>Why</th><th>How it stands</th><th>When</th><th></th></tr></thead><tbody>
{% for x in rows %}<tr><td>{{ x.response }}</td><td class="small says">{{ x.line or '' }}</td><td class="small">{% if x.branch %}<a href="{{ url_for('plan.material_purchases', purchasing=x.branch.id) }}">{{ x.branch_name }}</a>{% else %}<span class="muted">none</span>{% endif %}</td>
<td class="small">{% if x.branch %}{{ x.step_says }}{% if not x.in_step and x.out_by %}<div class="muted">since: {{ x.out_by }}</div>{% endif %}{% endif %}</td>
<td class="says">{{ x.said }}</td><td class="small">{{ x.to_push or '' }}</td><td class="small">{{ 'done' if x.done else 'refused' }}</td><td class="small says">{{ x.why }}</td><td class="small">{{ x.how }}</td>
<td class="small">{% if x.out_at %}taken out {{ when(x.out_at) }}{% elif x.adopted_at %}{{ when(x.adopted_at) }}{% endif %}</td>
<td class="acts">{% if x.how == 'removed' %}<span class="small">removed {{ when(x.removed_at) }}</span>{% endif %}{% if x.step and r.stands == 'open' and x.how != 'adopted' %}<form class="inline" method="post" action="{{ url_for('plan.purchasing_adopt') }}"><input type="hidden" name="branch" value="{{ x.branch.id }}"><input type="hidden" name="step" value="{{ x.step.id }}"><button class="act" title="made again in your plan, as your act, marked as the agent's">Adopt</button></form>{% endif %}{% if x.branch and x.first %} <form class="inline" method="post" action="{{ url_for('plan.purchasing_fork') }}"><input type="hidden" name="plan" value="{{ x.branch.id }}"><input name="name" required size="14" placeholder="a name" aria-label="name of the scenario"><button class="act" title="a scenario of your own: every row of the branch and the same copies — swap it in to take the whole option">Fork</button></form>{{ remove_button(x.row, r.id, True) }}{% endif %}</td></tr>
{% else %}<tr><td colspan="11" class="muted">No step matches.</td></tr>{% endfor %}</tbody></table>
<p class="hint">Each branch is a whole copy of your plan as it stood when you asked, worked by the agent; a row is one of its steps. <b>Adopt</b> makes the step again in your plan, as your own act — asked of your role, refused with its reason where your plan does not allow it — and its step in your plan's History says it was the agent's. The branch is not changed. <b>To push</b> says whose each step is: this plan's role, or another role's to push, with whose — <b>Adopt all its steps</b> leaves such a step in the option, names it, and goes on, unless you prepare that fact yourself. After a step is adopted the other branches are <b>out of step</b>: they show your plan as it was, and you may still adopt from them. The question is open until your plan is pushed or asked on again. <b>Fork</b> makes a scenario of your own that is a whole copy of a branch; swapped in, it takes the whole option.</p>
<details class="how" id="how"><summary><h2>How it was answered<span class="count">the model, its ceiling and what it cost · what the agent read · what it was told</span></h2></summary>
<p class="small">{% if r.answered_by and r.answered_by != 'script' %}Answered by the model <b>{{ r.answered_by }}</b>{% if tested %}, one the build is tested with under the wording it was answered in{% else %}, not on the build's list of models tested with it under the wording it was answered in{% endif %}{% set others = (r.served_by or [])|reject('equalto', r.answered_by)|list %}{% if others %} — another model served some of its calls: <b>{{ others|join(', ') }}</b>{% endif %}.{% if r.ceiling %} The ceiling as it stood: {{ r.ceiling.responses }} options, {{ r.ceiling.acts }} acts in an option, {{ '%g'|format(r.ceiling.minutes) }} minutes, {{ '%.2f'|format(r.ceiling.cost) }} {{ r.ceiling.currency }}.{% endif %} {{ (r.calls or [])|length }} call{{ 's' if (r.calls or [])|length != 1 }} to the model, {{ '{:,}'.format(r.tokens_in or 0) }} tokens in{% if r.tokens_cache_read or r.tokens_cache_written %} and {{ '{:,}'.format(r.tokens_cache_read or 0) }} read again from the provider's cache, {{ '{:,}'.format(r.tokens_cache_written or 0) }} written to it,{% endif %} {{ '{:,}'.format(r.tokens_out or 0) }} out, {{ '%.2f'|format(r.cost or 0) }} {{ (r.ceiling or {}).currency }} — the build's count at the prices supplied, not the provider's bill.{% else %}Answered by the demonstration's script.{% endif %} {% if r.running %}<b>Being answered.</b>{% elif r.ended_said %}<b>Ended:</b> {{ r.ended_said }}{% if r.ended_at %} — {{ when(r.ended_at) }}{% endif %}.{% endif %}</p>
{% if readings %}<h3 id="read">What the agent read <span class="small muted" style="font-weight:400">— {{ readings|length }} reading{{ 's' if readings|length != 1 }}, in order · what left the machine</span></h3>
<table class="read"><thead><tr><th class="n">#</th><th>When</th><th>Reading</th><th>Of</th><th>Material</th><th>Plant</th><th>Returned</th><th>Why refused</th><th></th></tr></thead><tbody>
{% for x in readings %}<tr><td class="n">{{ x.n }}</td><td class="small">{{ when(x.at) }}</td><td>{{ x.reading }}</td><td class="small">{% if x.asked.response is defined and x.asked.response is not none %}option {{ x.asked.response }}{% else %}your plan before you asked{% endif %}</td><td class="small">{{ x.asked.material or '' }}</td><td class="small">{{ x.asked.plant or '' }}</td><td class="small">{{ 'returned' if x.ok else 'refused' }}</td><td class="small says">{{ '' if x.ok else x.returned }}</td>
<td class="acts">{% if x.ok %}<button type="button" class="act" aria-expanded="false" onclick="var t = document.getElementById('rd-{{ x.n }}'); t.hidden = !t.hidden; this.setAttribute('aria-expanded', String(!t.hidden))">What it returned</button>{% endif %}</td></tr>
{% if x.ok %}<tr class="sub" id="rd-{{ x.n }}" hidden><td colspan="9"><pre class="small" style="white-space:pre-wrap;max-height:28rem;overflow:auto">{{ x.returned|tojson(indent=1) }}</pre></td></tr>{% endif %}{% endfor %}
</tbody></table>
<p class="hint">Every reading the agent made, in order: which, asked with what, when, and what it returned, whole — what was sent to the model. A reading is let through by the same test that lists the page showing the same thing to the agent's role, and reaches your plan as it stood when you asked and the options of this question only.</p>{% endif %}
{% if r.instructions %}<h3 id="told">What the agent was told <span class="small muted" style="font-weight:400">— {% if r.wording %}how to answer in the wording {{ r.wording }}{% else %}before wordings were named{% endif %} · {% if r.guide %}the guide as it stood{% if r.guide.version %} since {{ r.guide.version }}{% endif %}{% else %}the guide not read{% endif %} · {% if r.strategy %}the strategy as it stood{% if r.strategy.version %} since {{ r.strategy.version }}{% endif %}{% else %}the strategy not read{% endif %} · <a href="{{ url_for('plan.agent_told_read', wording=r.wording) if r.wording else url_for('plan.agent_told_read') }}">what an agent is told</a></span></h3>
{% if r.guide %}<table class="guide-read"><thead><tr><th class="n">Order</th><th>The guide for an option, as the agent read it</th></tr></thead><tbody>{% for s in r.guide.statements %}<tr><td class="n">{{ loop.index }}</td><td class="says">{{ s }}</td></tr>{% else %}<tr><td colspan="2" class="muted">no statement stood</td></tr>{% endfor %}</tbody></table>{% endif %}
{% if r.strategy %}<table class="guide-read"><thead><tr><th class="n">Order</th><th>The strategy, as the agent read it</th></tr></thead><tbody>{% for s in r.strategy.statements %}<tr><td class="n">{{ loop.index }}</td><td class="says">{{ s }}</td></tr>{% else %}<tr><td colspan="2" class="muted">no statement stood</td></tr>{% endfor %}</tbody></table>
{% if r.strategy.cells %}<table class="guide-read"><thead><tr><th>Channel</th><th>Sub-channel</th><th>Category</th><th>Priority, as the agent read it</th></tr></thead><tbody>{% for c in r.strategy.cells %}<tr><td>{{ c.channel }}</td><td>{{ c.sub_channel or 'every' }}</td><td>{{ c.category }}</td><td>{{ c.priority }}</td></tr>{% endfor %}</tbody></table>{% endif %}{% endif %}
<p><button type="button" class="act" aria-expanded="false" onclick="var t = document.getElementById('told-text'); t.hidden = !t.hidden; this.setAttribute('aria-expanded', String(!t.hidden))">Show the instructions</button></p>
<pre id="told-text" class="small" hidden style="white-space:pre-wrap;max-height:28rem;overflow:auto">{{ r.instructions }}</pre>
<p class="hint">The instructions sent to the model with this question, word for word, ahead of your own words: how the work goes, the kinds of lever a planner has, and what a good answer has. They name no material, plant, source or bill; those it meets by reading.</p>{% endif %}
</details>
<script>(function () { var t = location.hash.length > 1 && document.getElementById(location.hash.slice(1)); var d = t && t.closest('details'); if (d) d.open = true; })();</script>
<style>a.button{display:inline-block;font-size:.74rem;font-weight:500;padding:.18rem .65rem;border:1px solid var(--rule);border-radius:999px;background:var(--panel);color:var(--ink);text-transform:uppercase;letter-spacing:.07em;text-decoration:none}
a.button:hover{background:var(--soft);border-color:var(--faint)} p.acts{display:flex;gap:.5rem;align-items:center;flex-wrap:wrap} details.how{margin-top:2.6rem} details.how>summary h2{display:inline;margin:0} details.how[open]>summary{margin-bottom:.8rem} table.rec{width:auto;min-width:min(100%,54rem)} table.rec td:first-child{white-space:nowrap} table.rec td{vertical-align:top} table.rec td.said{text-align:right} table.levers td:first-child,table.left td:first-child,table.disturbs td:first-child{min-width:13rem} table.review td.says,table.read td.says,table.disturbs td.says,table.kinds td.says,table.unseen td.says{min-width:20rem} table.review th,table.read th,table.profile th,table.levers th,table.left th,table.disturbs th,table.kinds th,table.unseen th{white-space:normal;vertical-align:bottom} table.review td,table.read td{vertical-align:top}</style>
{% else %}<p class="lede">No question of yours by that name. <a href="{{ url_for('plan.purchasing_plans') }}#questions">My plan</a> lists the questions you asked.</p>{% endif %}"""

PLAN_FACTS = ("planned_requirement", "purchases_under_contract", "purchases_open_market", "purchase_prices", "material_transfers", "bills_in_use")     # the facts a purchasing plan holds (ambiguity #297)


PAGE = SR.TABLE + REMOVE + """{% macro remove_all_button() %}{% if remove_all_says %}<form class="inline" method="post" action="{{ url_for('plan.purchasing_remove_all') }}" onsubmit='return confirm({{ remove_all_says|tojson }})' style="margin-right:.6rem"><button class="act" title="{{ remove_all_says }}">Remove all scenarios and branches</button></form>{% endif %}{% endmacro %}<h1>My plan<small>your materials plan, its scenarios and the branches an agent made · what each depends on · what you have pushed to the main plan</small></h1>
{{ cut_card }}
<div class="cards">
<div class="card stat"><span>Scenarios</span><b>{{ n_scenarios }}</b><div class="small muted">yours, beside My plan</div></div>
<div class="card stat"><span>Branches</span><b>{{ n_branches }}</b><div class="small muted">of questions still open</div></div>
<div class="card stat"><span>Changed since pushed</span><b>{{ n_changed }}</b><div class="small muted">receipts in My plan</div></div>
<div class="card stat"><span>Standing</span><b>{{ n_standing }}</b><div class="small muted">IBP plan{{ '' if n_standing == 1 else 's' }} holding a copy of your plan</div></div>
</div>
{% for t in tops if t.how and t.how != 'swapped in' %}<p class="lede small">My plan for {{ t.role_said }} is read as <b>{{ t.p.name }}</b> — {{ t.how }}. <b>Swap in</b> on a scenario of that role makes that one My plan.</p>{% endfor %}

<h2>Plan, branches and scenarios<span class="count">yours</span>{% if may %}<span class="right">{{ remove_all_button() }}<a class="button primary" href="#new">New scenario</a></span>{% endif %}</h2>
{% if rows %}<form class="toolbar" method="get" action="{{ url_for('plan.purchasing_plans') }}">{{ context_fields() }}{% for f in q_filters if f.on %}<input type="hidden" name="f_{{ f.key }}" value="{{ f.on }}">{% endfor %}{% for f in kind_filters %}<label>{{ f.label }}<select name="f_{{ f.key }}" onchange="this.form.submit()"><option value="">all</option>{% for v in f.options %}<option value="{{ v }}" {{ 'selected' if f.on == v }}>{{ v }}</option>{% endfor %}</select></label>{% endfor %}{% if questions %}<label>Question<select name="q_of" onchange="this.form.submit()"><option value="">all plans</option>{% for x in questions %}<option value="{{ x.id }}" {{ 'selected' if q_of == x.id }}>{{ x.words }} · {{ when(x.asked_at) }}</option>{% endfor %}</select></label>{% endif %}<span class="small muted">{{ plan_rows|length }} of {{ rows|length }}</span></form>
{% set ncols = 17 if questions else 16 %}
<table class="plans"><thead><tr><th>Kind</th><th>Role</th><th>Plan</th><th>Of</th>{% if questions %}<th>Question</th>{% endif %}<th>Made by</th><th>Refused</th><th>Actuals to</th><th>Consumption copied from</th><th>Dependencies</th><th class="n">Typed</th><th class="n">Changed since pushed</th><th>My plan</th><th>Last pushed into</th><th>Last pushed</th><th>Health</th><th></th></tr></thead><tbody>
{% for r in plan_rows %}<tr class="{{ 'chosen' if chosen and r.p.id == chosen.id }} {{ 'branch' if r.kind == 'Branch' }}"><td class="small">{% if r.kind == 'My plan' %}<b>My plan</b>{% else %}{{ r.kind }}{% endif %}</td>
<td class="small">{{ r.role_said }}{% if r.role_how %}<div class="muted">{{ r.role_how }}</div>{% endif %}</td>
<td><b><a href="{{ url_for('plan.material_purchases', purchasing=r.p.id) if r.kind == 'Branch' else url_for('plan.purchasing_plans', purchasing=r.p.id) }}">{{ r.p.name }}</a></b><div class="small muted">made {{ when(r.p.made_at) }}</div></td>
<td class="small">{{ r.of }}</td>
{% if questions %}<td class="small says">{% if r.p.run in words_of %}{% if r.kind == 'Branch' %}<a href="{{ url_for('plan.purchasing_question', q=r.p.run) }}">{{ words_of[r.p.run] }}</a>{% else %}<a href="#questions">{{ words_of[r.p.run] }}</a>{% endif %}{% endif %}</td>{% endif %}<td class="small">{% if r.p.made_by %}{{ r.p.made_by }} (an agent){% else %}{{ r.made_by_said }}{% endif %}</td><td class="small says">{{ r.p.refused or '' }}</td>
<td>{{ per(r.p.actuals_to) }}<div class="small muted">through {{ per(r.p.through) }}</div>{% if r.rolled %}<div class="small"><a class="moved" href="{{ url_for('plan.purchasing_plans', purchasing=r.p.id) }}#across">behind: the main plan is at {{ per(r.rolled.from_period) }}</a></div>{% endif %}</td>
<td>{% if r.sources|length == 1 %}{{ r.sources[0]|planfull }}<div class="small muted">copy of {{ when(r.taken[0]) }}</div>{% else %}{{ r.p.plants|length }} plants, {{ r.sources|length }} source{{ '' if r.sources|length == 1 else 's' }}<div class="small muted">{% for pl, c in r.reads.consumption.items() %}{{ plants.get(pl, pl) }}: {% if c %}{{ c.source|planfull }}, copy of {{ when(c.taken_at) }}{% else %}<b>not yet received</b>{% endif %}{{ ' · ' if not loop.last }}{% endfor %}</div>{% endif %}</td>
<td>{{ r.received }} of {{ r.inputs }} received{% for pl in r.missing %}<div class="small"><b>○ {{ plants.get(pl, pl) }}</b></div>{% endfor %}{% if r.n_moved %}<div class="small"><span class="moved">↓ {{ r.n_moved }} changed since</span> <a class="drill" title="open the material balance" aria-label="open the material balance" href="{{ url_for('plan.material_purchases', purchasing=r.p.id) }}">↗</a></div>{% endif %}</td>
<td class="n">{{ r.typed }}</td><td class="n">{% if r.kind == 'Branch' %}{% elif r.changed %}<b>{{ r.changed }}</b>{% else %}0{% endif %}</td>
<td class="small">{% if r.kind == 'My plan' %}{{ ('since ' ~ when(r.since) ~ (' · ' ~ r.since_by if r.since_by else '')) if r.since else 'as read' }}{% if r.mark %}<div><b>swapped in by {{ r.mark.by }}</b> · {{ when(r.mark.at) }}</div>{% endif %}{% elif r.until %}until {{ when(r.until) }}{% endif %}</td>
<td class="small">{% if r.sent %}{{ r.sent.version|planfull }}{% elif r.kind != 'Branch' %}<span class="muted">never pushed</span>{% endif %}</td>
<td class="small">{% if r.sent %}{{ when(r.sent.at) }}{% if r.kind == 'My plan' and r.standing_here and r.closed %} · closed with it{% endif %}{% endif %}</td>
<td class="small">{% if r.health %}{% if r.health.state %}<span title="{{ ('reached on ' ~ r.health.fact) if r.health.fact else '' }}">{{ r.health.state }}</span>{% else %}<a href="{{ url_for('plan.purchasing_question', q=r.p.run) }}#health">on its review</a>{% endif %}{% endif %}</td>
<td class="acts"><a class="button act" href="{{ url_for('plan.material_purchases', purchasing=r.p.id) }}">Open</a>{% if may %}{% if r.kind == 'My plan' %} <a class="button act" href="{{ url_for('plan.purchasing_plans', purchasing=r.p.id) }}#send">Push</a>{% endif %}{% if r.kind != 'Branch' %} <button type="button" class="act" aria-expanded="false" onclick="var t = document.getElementById('fork-{{ r.p.id }}'); t.hidden = !t.hidden; this.setAttribute('aria-expanded', String(!t.hidden)); if (!t.hidden) t.querySelector('input[name=name]').focus()">Fork</button>{% endif %}{% if r.kind == 'Scenario' %}{% set tm = tops|selectattr('role', 'equalto', r.role)|first %} <form class="inline" method="post" action="{{ url_for('plan.purchasing_swap') }}"><input type="hidden" name="plan" value="{{ r.p.id }}"><button class="act" title="{{ r.p.name }} becomes My plan for {{ r.role_said }}; {{ tm.p.name if tm else 'its My plan' }} becomes a scenario of yours">Swap in</button></form>{% endif %}{% if r.mark %} <button type="button" class="act" aria-expanded="false" onclick="var t = document.getElementById('held-{{ r.p.id }}'); t.hidden = !t.hidden; this.setAttribute('aria-expanded', String(!t.hidden)); if (!t.hidden) t.querySelector('input[name=name]').focus()">New scenario from the plan as it stood</button>{% endif %}{% endif %}{% if r.kind == 'Branch' %} <a class="button act" href="{{ url_for('plan.purchasing_question', q=r.p.run) }}">Review</a>{% endif %}{{ remove_button(r, '', may) }}</td></tr>
{% if may and r.mark %}<tr class="sub" id="held-{{ r.p.id }}" hidden><td colspan="{{ ncols }}"><form class="row" method="post" action="{{ url_for('plan.purchasing_fork') }}"><input type="hidden" name="plan" value="{{ r.mark.held.plan }}"><input type="hidden" name="held" value="{{ r.mark.held.state }}"><label>{{ r.mark.held.name }} as it stood before {{ r.mark.by }} swapped it out, as a scenario named <input name="name" required size="32"></label> <button class="act">Fork</button><span class="hint">its rows as they stood then and the same copies of what it reads; none of its pushes and none of its steps</span></form></td></tr>{% endif %}
{% if may and r.kind != 'Branch' %}<tr class="sub" id="fork-{{ r.p.id }}" hidden><td colspan="{{ ncols }}"><form class="row" method="post" action="{{ url_for('plan.purchasing_fork') }}"><input type="hidden" name="plan" value="{{ r.p.id }}"><label>Fork {{ r.p.name }} as a scenario named <input name="name" required size="32"></label> <button class="act">Fork</button><span class="hint">every row it holds and the same copies of what it reads; none of its pushes and none of its steps</span></form></td></tr>{% endif %}{% endfor %}
</tbody></table>{% else %}<p class="lede">You keep no material plan yet. Make one below — it is your My plan — and it opens on its material balance.</p>{% endif %}
<p class="hint"><b>My plan</b> is the one plan of a role that is pushed to the main plan — one for each role you hold, the same for everyone who holds it; whoever holds the role opens it, types in it and pushes from it, and each step says who made it. A <b>scenario</b> is a course of your own beside it: worked as My plan is, it may read other copies and another close, and it is never pushed — <b>Swap in</b> makes it My plan, and the plan it replaces becomes a scenario, so the two can still be compared. <b>Fork</b> makes a scenario that is a whole copy of the plan, its rows and the same copies, free from then on. A <b>branch</b> is the plan that holds an option an agent offered on a question you asked on a plan, listed under that plan while the question is open; you adopt from it by the step on its review. <b>Remove</b> takes a scenario or a branch away whole — its entries, its copies, its History, and a scenario's branches with it — and nothing brings it back; what you adopted from a branch stays in your plan, and your questions and pushes stay on record. My plan is not removed: swap another in first. Dependencies is how many of what the plan depends on it holds a copy of, and how many of those have changed at their source since the copy was taken. Typed is the receipts typed in the plan; changed since pushed is how many are new or different since your last push. Pushing puts a copy of My plan into the main plan, and the plan stays here to go on working.</p>

{% if gap_all is not none %}<h2 id="gaps">Your gaps<span class="count">of My plan · those a response to which enters a fact you prepare, at the gap's plant · largest first</span></h2>
{% if gap_all %}<form class="toolbar" method="get" action="{{ url_for('plan.purchasing_plans') }}#gaps">{{ context_fields() }}{% for f in gap_filters %}<label>{{ f.label }}<select name="f_{{ f.key }}" onchange="this.form.submit()"><option value="">all</option>{% for v in f.options %}<option value="{{ v }}" {{ 'selected' if f.on == v }}>{{ v }}</option>{% endfor %}</select></label>{% endfor %}<span class="small muted">{{ gap_rows|length }} of {{ gap_all|length }}</span></form>
{% if agent %}<form method="post" action="{{ url_for('plan.purchasing_agent') }}">{% endif %}
<table class="gaps"><thead><tr>{% if agent %}<th>Ask</th>{% endif %}{% if gap_roles %}<th>Role</th>{% endif %}<th>Material</th><th>Plant</th><th>Kind</th><th>From</th><th>To</th><th class="n">Size</th><th>Unit</th><th class="n">Amount</th><th>Valued in</th><th>Whose decision</th></tr></thead><tbody>
{% for g in gap_rows %}<tr>{% if agent %}<td><input type="checkbox" name="gap" value="{{ g.tick }}" aria-label="ask from this gap" {{ 'checked' if g.tick in ticked }}></td>{% endif %}{% if gap_roles %}<td class="small">{{ g.gap_role }}</td>{% endif %}<td><a href="{{ url_for('plan.material_purchases', purchasing=g.plan, material=g.material, plant=g.plant) }}">{{ g.gap_material }}</a></td><td>{{ g.gap_plant }}</td><td>{{ g.gap_kind }}</td><td class="small">{{ per(g.first) }}</td><td class="small">{{ per(g.last) }}</td><td class="n">{{ '{:,.0f}'.format(g.size) if g.size >= 10 else '{:,.1f}'.format(g.size) }}</td><td class="small">{{ g.unit }}</td><td class="n">{{ '{:+,.0f}'.format(g.amount) if g.amount is not none else '' }}</td><td class="small">{{ g.valued_in }}</td><td class="small">{{ g.whose }}</td></tr>{% else %}<tr><td colspan="{{ (11 if gap_roles else 10) + (1 if agent else 0) }}" class="muted">No gap matches.</td></tr>{% endfor %}
</tbody></table>
{% if agent %}<div class="toolbar"><label>Your words <input name="question" style="width:32rem;max-width:100%" value="{{ agent.question }}" placeholder="what the gaps cannot say — a limit, a preference, something to leave alone"></label><button class="act">Ask {{ agent.name }}</button> <a class="small" href="{{ url_for('plan.agent_told_read') }}">What an agent is told</a></div>
<p class="hint">Tick the gaps to close — several may be one question, all of one plan — and ask. {% if agent.model %}{{ agent.name }} answers with the model <b>{{ agent.model }}</b>{% if agent.tested %}, one the build is tested with{% else %} — not on the build's list of models tested with it, so its answers are your business's own risk{% endif %}: at most {{ agent.ceiling.responses }} options of {{ agent.ceiling.acts }} acts each, {{ '%g'|format(agent.ceiling.minutes) }} minutes and {{ '%.2f'|format(agent.ceiling.cost) }} {{ agent.ceiling.currency }} of model use as counted. Each option is held in a branch of the plan asked on; it reads what its role's pages would show, pushes nothing and leaves that plan as it is — you adopt from a branch by the step. What its role does not reach it is refused, with the reason. The question goes on behind the page; its review shows the branches as they are made.{% else %}{{ agent.name }} works the options {{ agent.responses|length }} ways from the demonstration's script, each a branch of the plan asked on, and stops; it pushes nothing and leaves that plan as it is — you adopt from a branch by the step. What its role does not reach it is refused, and the receipt says so.{% endif %}</p></form>{% endif %}
<p class="hint">A gap of My plan is yours where a response registered for its kind enters a fact you prepare, through any role you hold, at the gap's plant — the same test the planning graph's <i>Your gaps</i> asks. <b>Size</b> is in the material's own unit: a shortage and a write-off summed over the horizon, stock above cover at its largest. <b>Amount</b> is the gap's own figure over the horizon in the measure its outcome is valued in; amounts in different measures are compared by size and never added. <b>Whose decision</b> is judged on the same horizon. The material opens My plan's material balance at the material and plant.</p>
{% else %}<p class="muted">My plan has no gap of yours: none whose responses enter a fact you prepare at its plant.</p>{% endif %}{% endif %}

{% if questions %}<h2 id="questions">Questions asked<span class="count">of an agent, on your plans · read by you alone</span></h2>
<form class="toolbar" method="get" action="{{ url_for('plan.purchasing_plans') }}#questions">{{ context_fields() }}{% if q_of %}<input type="hidden" name="q_of" value="{{ q_of }}">{% endif %}{% for f in q_filters %}<label>{{ f.label }}<select name="f_{{ f.key }}" onchange="this.form.submit()"><option value="">all</option>{% for v in f.options %}<option value="{{ v }}" {{ 'selected' if f.on == v }}>{{ v }}</option>{% endfor %}</select></label>{% endfor %}<span class="small muted">{{ q_rows|length }} of {{ questions|length }}</span></form>
<table class="questions"><thead><tr><th>Asked</th><th>Question</th><th class="n">Gaps</th><th>Plan asked on</th><th>Agent</th><th>Answered by</th><th>Wording</th><th class="n">Options made</th><th class="n">Branches left</th><th class="n">Refused</th><th class="n">Steps adopted</th><th>How it stands</th><th>Option sent</th><th>Into</th><th>Sent</th><th></th></tr></thead><tbody>
{% for r in q_rows %}<tr><td class="small">{{ when(r.asked_at) }}</td><td class="says">{{ r.words or 'no words added' }}</td><td class="{{ 'n' if r.gaps else 'small muted' }}">{{ r.gaps|length if r.gaps else 'before a question named a gap' }}</td><td>{% if r.own_there %}<a href="{{ url_for('plan.purchasing_plans', purchasing=r.plan) }}">{{ r.plan_name }}</a>{% else %}{{ r.plan_name }}{% endif %}</td><td class="small">{{ r.agent_name }}</td><td class="small">{{ 'the script' if r.answered_by == 'script' else (r.answered_by or 'the script') }}</td><td class="small">{{ r.wording_said }}</td><td class="n">{{ r.n_made }}</td><td class="n">{{ r.n_left if r.branched else '' }}</td><td class="n">{{ r.n_refused }}</td><td class="n">{{ r.n_adopted if r.branched else '' }}</td>
<td>{% if r.stands == 'open' %}<b>{{ r.stands_said }}</b>{% else %}{{ r.stands_said }}{% endif %}</td><td>{{ r.last.response if r.last else '' }}</td><td class="small">{{ r.last.version|planfull if r.last else '' }}</td><td class="small">{{ when(r.last.at) if r.last else '' }}</td>
<td class="acts">{% if r.running %}<form class="inline" method="post" action="{{ url_for('plan.purchasing_agent_stop') }}"><input type="hidden" name="q" value="{{ r.id }}"><button class="act" title="ends the run after what is in flight; what it made stands">Stop</button></form> {% endif %}{% if r.branched %}<a class="button act" href="{{ url_for('plan.purchasing_question', q=r.id) }}">Review</a>{% else %}<button type="button" class="act" aria-expanded="false" onclick="var t = document.getElementById('q-{{ r.id }}'); t.hidden = !t.hidden; this.setAttribute('aria-expanded', String(!t.hidden))">Options</button>{% endif %}</td></tr>
<tr class="sub" id="q-{{ r.id }}" hidden><td colspan="16"><table><thead><tr><th>Option</th><th>Plan</th><th>Step</th><th>Done</th><th>What came back</th><th class="n">Entries since by others</th></tr></thead><tbody>
{% for x in r.rows %}<tr><td>{% if x.first %}<b>{{ x.response }}</b>{% endif %}</td><td>{% if x.first and x.p %}<a href="{{ url_for('plan.purchasing_plans', purchasing=x.p.id) }}">{{ x.p.name }}</a>{% endif %}</td><td class="small">{{ x.step or 'started' }}</td><td class="small">{{ 'yes' if x.ok else 'no' }}</td><td class="small says">{{ x.says }}</td><td class="n">{{ x.worked if x.worked }}</td></tr>{% endfor %}
</tbody></table>{% if r.earlier %}<table style="margin-top:.8rem"><thead><tr><th>Sent earlier</th><th>Plan</th><th>Into</th><th>Sent</th><th>Note</th></tr></thead><tbody>
{% for s in r.earlier %}<tr><td>{{ s.response or 'your own plan' }}</td><td><a href="{{ url_for('plan.purchasing_plans', purchasing=s.plan) }}">{{ s.plan_name }}</a></td><td class="small">{{ s.version|planfull }}</td><td class="small">{{ when(s.at) }}</td><td class="small says">{{ s.note }}</td></tr>{% endfor %}
</tbody></table>{% endif %}</td></tr>{% else %}<tr><td colspan="16" class="muted">No question matches.</td></tr>{% endfor %}
</tbody></table>
<p class="hint">A question is the gaps of your plan you asked from, with any words you added, kept as you asked it; one asked before a question named a gap is read as it was. It is answered behind the page: <b>being answered</b> until its run ends, and <b>Stop</b> ends it after what is in flight, leaving what it made; what answered it is read from the plans the agent made and from what you pushed. It is <b>open</b> until one of its options, or the plan you asked on, is pushed; asking again on the same plan closes it with <b>nothing taken</b>. A question answered in branches opens to its review, where a step is adopted into your plan; it is settled when your plan is pushed, with the steps adopted then standing as what was taken. Where more than one has been pushed the line says the latest, and the earlier are listed inside it. <b>Entries since by others</b> counts what was entered in an option after the agent stopped, by anyone but the agent: its lines say what the agent did, not what the plan now holds. The options you did not send stay yours, and nobody else reads them.</p>{% endif %}

{% if chosen %}<h2 id="chosen">{{ chosen.name }}<span class="count">{{ 'My plan' if chosen_kind == 'My plan' else 'a scenario of yours' }} · the plan chosen above · <a href="{{ url_for('plan.material_purchases', purchasing=chosen.id) }}">open its material balance</a></span></h2>
<div class="card hc" id="history" style="margin-bottom:1.2rem"><h3>History <span class="small muted" style="font-weight:400">— every step taken in this plan, in order{% if hist.began %} · kept from {{ when(hist.began) }}{% endif %}{% if hist.record %} · {{ hist.record|length }} earlier step{{ 's' if hist.record|length != 1 }} kept as record, from before its rows could be worked back{% endif %}</span></h3>
{{ hist_style|safe }}<script type="application/json" id="hc-data">{{ chain.H|tojson }}</script><div id="hc-look"></div><div id="hc-rail"></div>
<form id="hc-act" method="post" action="{{ url_for('plan.purchasing_history') }}" hidden><input type="hidden" name="plan" value="{{ chosen.id }}"><input type="hidden" name="act"><input type="hidden" name="id"><input type="hidden" name="at"><input type="hidden" name="name"><input type="hidden" name="hfrom" value="{{ chain.choice }}"></form>
<script src="{{ url_for('plan.history_js') }}"></script>
<script>(function () { var H = JSON.parse(document.getElementById('hc-data').textContent), S = {naming: null, fold: true}, may = {{ 'true' if may and chosen_kind != 'Branch' else 'false' }};
  var against = {{ chain.choice|tojson }}; against = against === 'main' ? 'main' : (against.indexOf('tag:') === 0 || against.indexOf('line:') === 0) ? against : 'ref';
  function send(o) { var f = document.getElementById('hc-act'); ['act', 'id', 'at', 'name'].forEach(function (k) { f.elements[k].value = o[k] || ''; }); f.submit(); }
  function draw() { var d = HistoryChain.draw(H, {naming: S.naming, fold: S.fold, against: against, base: H.base && H.base.say, baseLower: 'where its History begins', who: true, mayName: may});
    document.getElementById('hc-look').innerHTML = may ? d.look : ''; document.getElementById('hc-rail').innerHTML = d.rail;
    var b = document.querySelector('#hc-rail [data-refname]'); if (b) b.focus(); }
  document.getElementById('history').addEventListener('click', function (e) { var a = e.target.closest('[data-go],[data-against],[data-mark],[data-name],[data-fold]'); if (!a) return; e.preventDefault();
    if (a.dataset.go !== undefined) { if (may) send({act: 'go', id: a.dataset.go}); return; }
    if (a.dataset.fold !== undefined) { S.fold = a.dataset.fold === '1'; draw(); return; }
    if (a.dataset.name !== undefined) { S.naming = a.dataset.name; draw(); return; }
    if (a.dataset.mark !== undefined) { send({act: 'mark', id: a.dataset.mark, at: a.dataset.at}); return; }
    if (a.dataset.against !== undefined) { var u = new URL(location.href); u.searchParams.set('hfrom', a.dataset.against); u.hash = 'history'; location.href = u.toString(); } });
  document.getElementById('history').addEventListener('keydown', function (e) { if (!e.target.matches('[data-refname]')) return;
    if (e.key === 'Enter') { e.preventDefault(); send({act: 'mark', name: e.target.value, at: S.naming}); } if (e.key === 'Escape') { S.naming = null; draw(); } });
  draw(); })();</script>
{% if chain.choices %}<form class="toolbar" method="get" action="{{ url_for('plan.purchasing_plans') }}#history" style="margin-top:.8rem"><input type="hidden" name="purchasing" value="{{ chosen.id }}"><label>Changed since<select name="hfrom" onchange="this.form.submit()">{% for k, l in chain.choices %}<option value="{{ k }}" {{ 'selected' if k == chain.choice }}>{{ l }}</option>{% endfor %}</select></label><span class="small muted">{{ chain.rows|length }} row{{ 's' if chain.rows|length != 1 }} changed</span></form>
{% if chain.rows %}<table class="hist-from"><thead><tr><th>Fact</th><th>Row</th><th>How</th><th style="min-width:20rem">What changed</th></tr></thead><tbody>{% for x in chain.rows %}<tr><td class="small">{{ x.fact }}</td><td class="small">{{ x.row }}</td><td class="small">{{ x.how }}</td><td class="says small">{{ x.fields }}</td></tr>{% endfor %}</tbody></table>{% endif %}{% endif %}
{% if hist_rows %}<table class="hist" style="margin-top:.8rem"><thead><tr><th>When</th><th>Who</th><th>What it did</th><th>Adopted from</th><th>Question</th><th class="n">Rows changed</th><th></th></tr></thead><tbody>
{% for h in hist_rows %}<tr><td class="small">{{ when(h.at) }}</td><td class="small">{{ h.who }}</td><td class="says">{{ h.said }}</td><td class="small">{% if h.adopted %}{{ h.adopted.branch_name }}{% if h.agent_name %} — {{ h.agent_name }} (an agent){% endif %}{% if h.adopted.together %} · adopted together{% endif %}{% endif %}</td><td class="small says">{% if h.adopted %}<a href="{{ url_for('plan.purchasing_question', q=h.adopted.question) }}">{{ words_of.get(h.adopted.question, h.adopted.question) }}</a>{% endif %}</td><td class="n">{{ h.n_rows }}</td>
<td class="acts">{% if may and h.may_out %}<form class="inline" method="post" action="{{ url_for('plan.purchasing_take_out') }}"><input type="hidden" name="plan" value="{{ chosen.id }}"><input type="hidden" name="step" value="{{ h.id }}"><button class="act" title="each row it changed goes back to what it held, where nothing has changed it since">Take out</button></form>{% elif h.not_out %}<span class="small muted">{{ h.not_out }}</span>{% endif %}</td></tr>{% endfor %}
</tbody></table>{% endif %}
<p class="hint"><b>Undo</b> steps back along History and reads the plan as it stood there; <b>Redo</b> goes forward again, and nothing is lost: something new done from an earlier step leaves the later ones as a line off it. <b>Set a reference point</b> names a step you do not mean to reconsider: your changes are compared with it from then, and the steps before it fold. Your push sets one, and what came before it is record — read and compared with, not gone back to or taken out; a cut leaves History open. <b>Changed since</b> lists the rows changed from the point chosen. <b>Take out</b> puts back what one step changed, wherever it sits: a row changed again since is left as it stands, and you are told which. Taking out is itself a step.</p></div>
{% if cur.rolled %}<div class="card" id="across" style="margin-bottom:1.2rem"><h3>Behind the main plan <span class="small muted" style="font-weight:400">— this plan stands on {{ stood|planfull }}, actuals to {{ per(chosen.actuals_to) }}; the main plan is on {{ cur.rolled.version_id|planfull }}, actuals to {{ per(cur.rolled.from_period) }}</span></h3>
<p>Nothing here moved when the main plan rolled, and nothing will until you pull. Pulling moves the plan whole onto {{ cur.rolled.version_id|planfull }}: its close, its last period, each plant's consumption, the structures and the actuals, and what other roles have pushed there. What you entered in the periods still planned stays as it is.</p>
{% if across_all %}<p><b>{{ across_all }} of your entries would be left behind.</b> The plan as it stands now stays in its History, the step before the pull.</p>
<form class="toolbar" method="get" action="{{ url_for('plan.purchasing_plans') }}#across">{{ context_fields() }}<input type="hidden" name="purchasing" value="{{ chosen.id }}">{% for f in across_filters %}<label>{{ f.label }}<select name="f_{{ f.key }}" onchange="this.form.submit()"><option value="">all</option>{% for v in f.options %}<option value="{{ v }}" {{ 'selected' if f.on == v }}>{{ v }}</option>{% endfor %}</select></label>{% endfor %}<span class="small muted">{{ across_rows|length }} of {{ across_all }}</span></form>
<table><thead><tr><th>Fact</th><th>Place</th><th>Period</th><th>Material</th><th class="n">Quantity</th><th>Why</th></tr></thead><tbody>{% for x in across_rows %}<tr><td>{{ x.lb_fact }}</td><td>{{ x.lb_place }}</td><td>{{ per(x.period) }}</td><td>{{ x.lb_material }}</td><td class="n">{{ '{:,.0f}'.format(x.quantity) if x.quantity is not none }}</td><td class="small">{{ x.why }}</td></tr>{% endfor %}</tbody></table>{% else %}<p>None of your entries would be left behind.</p>{% endif %}
{% if may %}<form class="row" style="margin-top:.9rem" method="post" action="{{ url_for('plan.purchasing_across') }}"><input type="hidden" name="plan" value="{{ chosen.id }}"><input type="hidden" name="seen" value="{{ across_all }}"><button class="primary">Pull {{ cur.rolled.version_id|planfull }} into this plan</button><span class="hint">{% if chosen_kind == 'My plan' %}a push needs no pull first: it goes into the periods the main plan plans{% else %}this scenario may also be left where it stands{% endif %}</span></form>{% endif %}</div>
{% endif %}<div class="card" id="dependencies"><h3>Dependencies <span class="small muted" style="font-weight:400">— {{ cur.received }} of {{ cur.inputs }} received{% if cur.n_moved %} · {{ cur.n_moved }} changed since{% endif %} · copies, not connections</span></h3>
<table class="dep"><thead><tr><th>Dependency</th><th>Taken from</th><th>How</th><th>Received</th><th>Copy taken</th><th>Changed since</th><th></th></tr></thead><tbody>
{% macro moved_mark(c, why, pl=None) %}{% if not c %}<span class="muted">—</span>{% elif why %}<span class="moved">↓ changed</span> <a class="drill" title="open the material balance" aria-label="open the material balance" href="{{ url_for('plan.material_purchases', purchasing=chosen.id, plant=pl) }}">↗</a><div class="small muted">{{ why }}</div>{% else %}<span class="latest">the latest</span>{% endif %}{% endmacro %}
{% macro again(what, pl='') %}{% if may and not cur.rolled %}<form method="post" action="{{ url_for('plan.purchasing_refresh_one') }}" style="display:inline"><input type="hidden" name="plan" value="{{ chosen.id }}"><input type="hidden" name="what" value="{{ what }}"><input type="hidden" name="plant" value="{{ pl }}"><button class="act">Pull</button></form>{% endif %}{% endmacro %}
{% macro got_mark(c) %}{% if c %}<span class="ok">● received</span>{% else %}<b>○ not received</b>{% endif %}{% endmacro %}
{% for pl, c in cur.reads.consumption.items() %}<tr><td>{% if c %}Consumption{% else %}<b>Consumption</b>{% endif %}<div class="small muted">{{ plants.get(pl, pl) }}</div></td><td>{% if c %}{{ c.source|planfull }}<div class="small muted">IBP plan{% if c.shared_by %} · shared by {{ c.shared_by }}{% endif %}</div>{% else %}—{% endif %}</td><td>{{ c.how if c else '' }}</td><td>{{ got_mark(c) }}</td><td>{% if c %}{{ when(c.taken_at) }}{% else %}<b>none yet</b>{% endif %}</td><td>{{ moved_mark(c, cur.moved.consumption.get(pl), pl) }}{% if cur.moved.consumption.get(pl) and pull_doubt.get(pl) %}<div class="small">pulling it means looking again at {{ pull_doubt[pl] }} — typed before the copy now offered</div>{% endif %}</td><td class="acts">{% if c and c.how != 'by request' %}{{ again('consumption', pl) }} {% endif %}{% if may %}<button type="button" class="act" aria-expanded="false" onclick="depOpen(this, '{{ pl }}', 'sel')">Select new</button> <button type="button" class="act" aria-expanded="false" onclick="depOpen(this, '{{ pl }}', 'req')">Request</button>{% endif %}</td></tr>
{% if may and not cur.rolled %}{% set now = (c or {}).get("source") %}{% set others = same_close|rejectattr("version_id", "equalto", now)|list %}
<tr class="sub" id="dep-sel-{{ pl }}" hidden><td colspan="7"><form class="row" method="post" action="{{ url_for('plan.purchasing_take') }}"><input type="hidden" name="plan" value="{{ chosen.id }}"><input type="hidden" name="plant" value="{{ pl }}"><b>Select new</b> — take consumption at {{ plants.get(pl, pl) }} from
{% if others %}<select name="source">{% for v in same_close %}<option value="{{ v.version_id }}">{{ v.version_id|planfull }} · Plan{{ ' · closed' if v.status != 'open' }}{{ ' — where it comes from now' if v.version_id == now }}</option>{% endfor %}</select> <button class="act">Take</button>{% elif same_close %}<span class="muted">another IBP plan: there is none. {{ now|planfull }} is the only one with actuals to {{ per(chosen.actuals_to) }}, and this copy already comes from it.</span>{% else %}<span class="muted">an IBP plan: none has actuals to {{ per(chosen.actuals_to) }}.</span>{% endif %}</form></td></tr>
<tr class="sub" id="dep-req-{{ pl }}" hidden><td colspan="7"><form class="row" method="post" action="{{ url_for('plan.purchasing_ask') }}"><input type="hidden" name="plan" value="{{ chosen.id }}"><input type="hidden" name="plant" value="{{ pl }}"><b>Request</b> — ask for consumption at {{ plants.get(pl, pl) }} <input name="message" size="48" placeholder="what you need, and why — optional"> <button class="act">Send request</button><span class="hint">goes to whoever keeps that figure; they share one copy or decline</span></form></td></tr>{% endif %}{% endfor %}
<tr><td>Materials, plants, calendar</td><td>The structures as loaded<div class="small muted">the key materials, their plants and how each is bought</div></td><td>master data</td><td>{{ got_mark(cur.reads.structures) }}</td><td>{{ when((cur.reads.structures.parts or {}).get('structures') or cur.reads.structures.taken_at) if cur.reads.structures else '' }}</td><td>{{ moved_mark(cur.reads.structures, cur.moved.structures) }}</td><td class="acts">{% if cur.reads.structures %}{{ again('structures') }}{% endif %}</td></tr>
<tr><td>Opening stock</td><td>Actuals<div class="small muted">volume and value on hand</div></td><td>the record</td><td>{{ got_mark(cur.reads.structures) }}</td><td>close of {{ per(chosen.actuals_to) }}</td><td>{{ moved_mark(cur.reads.structures, cur.moved.opening) }}</td><td class="acts">{% if cur.reads.structures %}{{ again('opening') }}{% endif %}</td></tr>
<tr><td>Contracted receipts<div class="small muted">{% if orders_kept %}{{ pn(orders_kept, ', ') }}{% else %}taken from the main plan, with consumption{% endif %}</div></td><td>{% if orders_kept %}The ERP<div class="small muted">orders placed and not yet received — pulled when you choose{% if orders_other %}; {{ pn(orders_other, ', ') }} from the main plan, with consumption{% endif %}</div>{% else %}The main plan<div class="small muted">as pushed by whoever plans with them at each plant</div>{% endif %}</td><td>{{ 'the record' if orders_kept else 'with consumption' }}</td><td>{{ got_mark(cur.reads.structures) }}</td><td>{{ when((cur.reads.structures.parts or {}).get('contracted') or cur.reads.structures.taken_at) if cur.reads.structures and orders_kept else '' }}</td><td>{% if orders_kept %}{{ moved_mark(cur.reads.structures, cur.moved.contracted) }}{% else %}<span class="muted">—</span>{% endif %}</td><td class="acts">{% if cur.reads.structures and orders_kept %}{{ again('contracted') }}{% endif %}</td></tr>
{% for x in cur.pushed %}<tr><td>{{ x.said[:1]|upper }}{{ x.said[1:] }}<div class="small muted">{{ plants.get(x.place, x.place) if x.place else 'every plant' }}</div></td><td>{{ x.version|planfull }}<div class="small muted">pushed by {{ x.by }}, {{ when(x.at) }}</div></td><td>another role's: {{ x.whose }}</td><td><span class="ok">● received</span></td><td>{% if x.taken_at %}{{ when(x.taken_at) }}{% else %}as the plan was made{% endif %}</td><td>{% if x.changed %}<span class="moved">↓ changed</span><div class="small muted">pushed again since</div>{% else %}<span class="latest">the latest</span>{% endif %}{% if x.differs %}<div class="small">pulling it replaces {{ x.differs }} row{{ 's' if x.differs != 1 }} of yours here that differ{{ 's' if x.differs == 1 }} from what was pushed</div>{% endif %}</td><td class="acts">{% if may and not cur.rolled %}<form method="post" action="{{ url_for('plan.purchasing_refresh_one') }}" style="display:inline"><input type="hidden" name="plan" value="{{ chosen.id }}"><input type="hidden" name="what" value="pushed"><input type="hidden" name="fact" value="{{ x.fact }}"><input type="hidden" name="plant" value="{{ x.place }}"><button class="act">Pull</button></form>{% endif %}</td></tr>{% endfor %}
</tbody></table>
<script>function depOpen(b, pl, k) { ['sel', 'req'].forEach(function (x) { var r = document.getElementById('dep-' + x + '-' + pl); if (!r) return; r.hidden = x !== k || !r.hidden; });
  var r = document.getElementById('dep-' + k + '-' + pl); b.parentNode.querySelectorAll('button[aria-expanded]').forEach(function (o) { o.setAttribute('aria-expanded', String(o === b && !r.hidden)); });
  if (!r.hidden) { var f = r.querySelector('select, input:not([type=hidden])'); if (f) f.focus({preventScroll: true}); } }</script>{% if may and not cur.rolled %}<form class="row" style="margin-top:.9rem" method="post" action="{{ url_for('plan.purchasing_refresh') }}"><input type="hidden" name="plan" value="{{ chosen.id }}"><button class="primary">Pull from the sources</button><span class="hint">takes a new copy of every dependency at once, and of another role's figures those pushed again since you took them; <b>Pull</b> on a row takes that one alone, <b>Select new</b> and <b>Request</b> open on the line itself</span></form>{% endif %}
<p class="hint">● received · ○ not received.{% if cur.missing %} {{ pn(cur.missing, ', ') }} waits on its consumption; the rest can be worked now.{% endif %} <b>Changed since</b> says the source has changed since this plan took its copy; the plan goes on using its copy until you pull, and a copy shared by request is changed only by asking again. <b>Another role's</b> figures are those this plan's push does not send, as their owner last pushed them into the main plan: what you entered of them stands in your plan until you pull, and pulling replaces it with theirs.</p>
<p class="hint"><b>Endorsed</b> — taken from an IBP plan itself, not one of its scenarios: what stands in it has been submitted and accepted, and that is the endorsement, so no one is asked. <b>By request</b> — a copy its owner chose to share when you asked. <b>The record</b> — closed periods, read at the close the plan stands at.</p>
<p class="hint">One material plan can buy for several plants, and each plant’s consumption has its own source. This plan holds a copy of each of its dependencies; a source changing changes nothing here until you pull.</p>
{% if mine_asked %}<h3 style="margin-top:1.2rem">Asked for</h3><table><thead><tr><th>Consumption</th><th>Asked</th><th>Answer</th><th></th></tr></thead><tbody>
{% for r in mine_asked %}<tr><td>{{ plants.get(r.plant, r.plant) }}<div class="small muted">of {{ r.stage_name }}</div></td><td class="small">{{ when(r.asked_at) }}{% if r.message %} — “{{ r.message }}”{% endif %}</td>
<td class="small">{% if not r.answer %}<span class="muted">waiting</span>{% elif r.answer.shared %}one copy shared by {{ r.answer.by }}, {{ when(r.answer.at) }}, from {{ r.answer.shared|planfull }}{% if r.answer.says %} — “{{ r.answer.says }}”{% endif %}{% else %}declined by {{ r.answer.by }}, {{ when(r.answer.at) }}{% if r.answer.says %} — “{{ r.answer.says }}”{% endif %}{% endif %}</td>
<td class="acts">{% if r.answer and r.answer.shared %}{% if r.taken %}<span class="small">read now</span>{% elif may %}<form class="inline" method="post" action="{{ url_for('plan.purchasing_take_shared') }}"><input type="hidden" name="plan" value="{{ chosen.id }}"><input type="hidden" name="request" value="{{ r.id }}"><button class="act">Take</button></form>{% endif %}{% endif %}</td></tr>{% endfor %}
</tbody></table>{% endif %}
</div>

{% if tie_rows is not none %}<div class="card" id="orders" style="margin-top:1.4rem"><h3>Orders and requests to the ERP <span class="small muted" style="font-weight:400">— each order tied back to the plan; requests go from {{ working|planfull if working else 'the plan everyone works in' }}, as pushed there, never from this plan</span></h3>
{{ tie_table(tie_shown, tie_rows, tie_f, True, 'orders', tie_keep) }}
<p class="hint">Planned, not yet sent: what is pushed on the open market in {{ working|planfull if working else 'the main plan' }}, less what is sent and has no order yet — push a change first, then send it. Sending writes the request for the ERP and moves no figure. Nothing is netted for you: where an order takes the place of a planned amount, lower the amount here and push; until then the balance counts both. What an order answers comes with its reference; say it yourself where it has none or is wrong, and it goes into the main plan with the orders. A refresh of the orders never changes what you said. Contract orders need nothing from you: they show one line for each contract, plant and period.</p></div>{% endif %}

<div class="card" id="send" style="margin-top:1.4rem"><h3>Push to the main plan</h3>
{% if chosen_kind != 'My plan' %}<p class="lede">{{ chosen.name }} is a scenario of yours, and a scenario is not pushed: only My plan is.{% if my %} Swap it in to push it — {{ my.name }} becomes a scenario of yours, and nothing in either plan or in the main plan moves.{% endif %}</p>
{% if may %}<form class="row" method="post" action="{{ url_for('plan.purchasing_swap') }}"><input type="hidden" name="plan" value="{{ chosen.id }}"><button class="primary">Swap in</button></form>{% endif %}
{% else %}{% if not_pushed %}<p class="warn"><b>Not pushed</b> — {{ not_pushed }}</p>{% endif %}
<form class="row" method="get" action="{{ url_for('plan.purchasing_plans') }}#send"><input type="hidden" name="purchasing" value="{{ chosen.id }}"><label>into the plan or its scenario <select name="into" onchange="this.form.submit()">{% for g in groups %}<optgroup label="{{ g.plan|planfull }}">{% for v in g.versions %}<option value="{{ v.version_id }}" {{ 'selected' if v.version_id == into }} {{ 'disabled' if v.status != 'open' }}{{ v.label if not v.n else 'scenario ' ~ v.n ~ ' · ' ~ v.label }}{{ ' · locked' if v.status != 'open' else (' · supply review closed' if review_of.get(v.version_id) == 'closed' else '') }}</option>{% endfor %}</optgroup>{% endfor %}</select></label></form>
{% if preview %}<table><thead><tr><th>{{ dim('material', 'material') }}</th><th>{{ dim('site', 'plant') }}</th><th>{{ dim('period', 'period') }}</th><th class="n">Quantity</th><th class="n">Price</th><th>Note</th></tr></thead><tbody>
{% for t in preview[:6] %}<tr><td>{% if t.since != 'as last sent' %}<b>{{ names.get(t.input_code, t.input_code) }}</b>{% else %}{{ names.get(t.input_code, t.input_code) }}{% endif %}</td><td>{{ plants.get(t.plant_code, t.plant_code) }}</td><td>{{ per(t.period) }}</td><td class="n">{{ '{:,.0f}'.format(t.quantity) if t.quantity is not none }}</td><td class="n">{{ '{:,.2f}'.format(t.price) if t.price is not none }}</td><td class="small">{{ t.reason ~ " · " if t.reason }}{% if t.since != 'as last sent' %}<b>{{ t.since }}</b>{% else %}{{ t.since }}{% endif %}</td></tr>{% endfor %}
{% if preview|length > 6 %}<tr><td colspan="6" class="small muted">and {{ preview|length - 6 }} more</td></tr>{% endif %}
</tbody></table>{% else %}<p class="hint">Nothing typed in this plan: pushing it clears what stands for purchasing in the main plan.</p>{% endif %}
<p class="hint">The plan as it stands now: {{ preview|length }} receipt{{ '' if preview|length == 1 else 's' }}, {{ n_new }} of them new or different from {% if there and there.carried %}the copy standing there — “{{ there.source }}”, carried across from {{ there.carried.from|planfull }} — which this one replaces{% elif there %}the copy of {{ when(there.at) }} standing there — “{{ there.source }}” — which this one replaces{% else %}anything standing there: nothing stands there yet{% endif %}. Made against {% for pl, c in cur.reads.consumption.items() if c %}consumption of {{ when(c.taken_at) }} at {{ plants.get(pl, pl) }}{{ ', ' if not loop.last }}{% endfor %} and actuals to {{ per(chosen.actuals_to) }}.{% if left_out %} Periods {{ into|plan }} does not plan are left out: {{ left_out|join(', ') }}.{% endif %}</p>
{% if since %}<p class="warn small"><b>Typed in the IBP plan since:</b> {{ since|length }} change{{ '' if since|length == 1 else 's' }} typed in {{ into|planfull }} since the copy standing there was placed — pushing replaces {{ 'it' if since|length == 1 else 'them' }}. Take {{ 'it' if since|length == 1 else 'them' }} into this plan first by making a plan from what stands there.</p>{% endif %}
{% if gone %}<p class="warn small"><b>Fewer plants:</b> the copy standing there has receipts at {{ pn(gone, ', ') }}, and this one none — pushing leaves nothing standing for {{ 'it' if gone|length == 1 else 'them' }}.</p>{% endif %}
{% if may %}<form class="row" method="post" action="{{ url_for('plan.purchasing_send') }}"><input type="hidden" name="plan" value="{{ chosen.id }}"><input type="hidden" name="into" value="{{ into or '' }}"><input type="hidden" name="picking" value="1">
<div style="flex-basis:100%"><span class="small muted">What you push — each fact you prepare, at each place you prepare it, goes whole and replaces whole what stood for it there; nothing else moves:</span>
{% for f, pl in mine_pieces %}<label class="small"><input type="checkbox" id="pc-{{ loop.index }}" name="piece" value="{{ f }}|{{ pl }}" checked> {{ piece_said[f] }}{{ ' at ' ~ plants.get(pl, pl) if pl else '' }}</label>{{ (again_of.get((f, pl)) or {}).get('mark') or '' }}<label class="small" for="pc-{{ loop.index }}" style="margin-right:1rem">{% set w = there_pieces.get((f, pl)) %}<span class="muted">{% if w %} · stands from {{ when(w.at) }} by {{ w.by }}{% else %} · nothing pushed yet{% endif %}</span></label>{% else %}<span class="small">none — nothing of a purchasing plan is yours to push</span>{% endfor %}
{% if not_mine %}<div class="small muted">Not yours, so not carried by your push: {{ not_mine|join('; ') }}.</div>{% endif %}</div>
<label class="small" style="flex:1">note <input name="note" style="width:100%" value="{{ note_start }}" placeholder="what changed and why — optional, read with the copy"></label><button class="primary" {{ 'disabled' if not into_open or into_shut }}>Push</button>{% if not into_open %}<span class="hint">{{ into|planfull if into else 'no IBP plan' }} is locked: what stands in it is no longer replaced</span>{% elif into_shut %}<span class="hint">{{ into_shut }}</span>{% endif %}</form>{% endif %}{% endif %}
{% if may %}<form class="row" method="post" enctype="multipart/form-data" action="{{ url_for('plan.purchasing_sheet') }}"><input type="hidden" name="into" value="{{ into or '' }}"><label class="small">or push receipts from a spreadsheet, saved as CSV — {{ sheet_columns|join(', ') }} <input type="file" name="sheet" accept=".csv"></label><label class="small">note <input name="note" placeholder="optional"></label><button class="act" {{ 'disabled' if not into_open or into_shut }}>Push the spreadsheet</button></form>{% endif %}
</div>{% endif %}

{% if asked_of_me %}<h2 id="asked">Asked of you<span class="count">a copy asked for by a planner · share one, or decline</span></h2>
<table><thead><tr><th>From</th><th>For</th><th>Asked</th><th>Answer</th></tr></thead><tbody>
{% for r in asked_of_me %}<tr><td>{{ r.by }}<div class="small muted">“{{ r.plan_name }}”</div></td><td>Consumption, {{ plants.get(r.plant, r.plant) }}<div class="small muted">actuals to {{ per(r.actuals_to) }}</div></td><td class="small">{{ when(r.asked_at) }}{% if r.message %} — “{{ r.message }}”{% endif %}</td>
<td>{% if r.answer %}<span class="small">{{ 'shared from ' ~ (r.answer.shared|planfull) if r.answer.shared else 'declined' }}, {{ when(r.answer.at) }}</span>{% else %}<form class="row" method="post" action="{{ url_for('plan.purchasing_answer') }}"><input type="hidden" name="request" value="{{ r.id }}">
<select name="source">{% for v in answerable(r) %}<option value="{{ v.version_id }}">{{ pv[v.version_id].plan|planfull }}{{ '' if not pv[v.version_id].n else ', scenario ' ~ pv[v.version_id].n }} · {{ pv[v.version_id].label }}</option>{% endfor %}</select>
<input name="says" size="18" placeholder="a word with it — optional"><button class="act" name="do" value="share">Share one copy</button><button class="act" name="do" value="decline">Decline</button></form>{% endif %}</td></tr>{% endfor %}
</tbody></table><p class="hint">What you share is one copy, taken when you share it; it does not follow the source. The planner decides whether to take it.</p>{% endif %}

<h2 id="standing">What stands in each IBP plan<span class="count">one purchasing copy each · read-only, yours included</span></h2>
<table><thead><tr><th>IBP plan</th><th>Scenario</th><th>Standing there</th><th>Pushed</th><th class="n">Receipts</th><th>Supply review</th><th></th></tr></thead><tbody>
{% for v in targets %}{% set s = standing.get(v.version_id) %}<tr><td class="{{ 'muted' if v.status != 'open' }}">{{ pv[v.version_id].plan|planfull }}{% if v.status != 'open' %}<div class="small">locked</div>{% endif %}</td><td class="small">{{ pv[v.version_id].label if not pv[v.version_id].n else pv[v.version_id].n ~ ' · ' ~ pv[v.version_id].label }}</td>
<td class="{{ 'muted' if v.status != 'open' }}">{% if s and s.carried %}<span class="muted">carried across from {{ s.carried.from|planfull }}</span><div class="small muted">“{{ s.source }}”, pushed {{ when(s.carried.at) }} by {{ s.carried.by }}{% if s.carried.left_behind %} · {{ s.carried.left_behind|length }} left behind{% endif %} · replaced by the first push to this plan{% if v.status != 'open' %} · closed with it — no longer replaced{% endif %}</div>{% elif s %}{{ s.source }}<div class="small muted">by {{ s.by }}{% if s.replaced %} · replaced “{{ s.replaced.source }}”{% if s.replaced.carried_from %}, carried across from {{ s.replaced.carried_from|plan }}{% else %}, pushed {{ when(s.replaced.at) }}{% endif %}{% endif %}{% if v.status != 'open' %} · closed with it — no longer replaced{% endif %}</div>{% else %}<span class="muted">nothing pushed</span>{% endif %}</td>
<td class="small">{{ (when(s.at) ~ (' — carried' if s.carried else '')) if s else '' }}</td><td class="n">{{ s.receipts|length if s else '' }}</td>
<td class="small">{{ review_of.get(v.version_id, 'open') }}</td>
<td class="acts">{% if s %}<a class="button act" href="{{ url_for('plan.purchasing_plans', purchasing=chosen.id if chosen else None, view=v.version_id) }}#standing">View</a>{% endif %}</td></tr>{% endfor %}
</tbody></table>
{% if viewing %}<h3>Standing in {{ view|planfull }} <span class="small muted" style="font-weight:400">— “{{ viewing.source }}”, {% if viewing.carried %}carried across from {{ viewing.carried.from|planfull }}, pushed {{ when(viewing.carried.at) }} by {{ viewing.carried.by }}{% else %}pushed {{ when(viewing.at) }} by {{ viewing.by }}{% endif %} · read-only</span></h3>{% if viewing.note %}<p class="lede small">Note with it: “{{ viewing.note }}”</p>{% endif %}
<table><thead><tr><th>{{ dim('material', 'material') }}</th><th>{{ dim('site', 'plant') }}</th><th>{{ dim('period', 'period') }}</th><th class="n">Quantity</th><th class="n">Price</th><th>Note</th></tr></thead><tbody>
{% for t in viewing.receipts %}<tr><td>{{ names.get(t.input_code, t.input_code) }}</td><td>{{ plants.get(t.plant_code, t.plant_code) }}</td><td>{{ per(t.period) }}</td><td class="n">{{ '{:,.0f}'.format(t.quantity) if t.quantity is not none }}</td><td class="n">{{ '{:,.2f}'.format(t.price) if t.price is not none }}</td><td class="small">{{ t.reason }}</td></tr>{% else %}<tr><td colspan="6" class="muted">no receipts — the copy stands empty</td></tr>{% endfor %}
</tbody></table>{% if viewing.carried and viewing.carried.left_behind %}<p class="hint">Left behind when it was carried across: {% for t in viewing.carried.left_behind %}{{ names.get(t.input_code, t.input_code) }}, {{ plants.get(t.plant_code, t.plant_code) }}, {{ per(t.period) }} — {{ t.why }}{{ '; ' if not loop.last else '.' }}{% endfor %}</p>{% endif %}{% endif %}
<p class="hint">Pushing puts what you prepare of the plan into that IBP plan, fact by fact — what you own of each fact goes whole, at each place you own it, and replaces whole what stood there for it; another's figures in your plan are theirs to push. Earlier pushes are not kept. A new IBP plan begins with the copy that stood in the plan it was started from, carried across, less what was planned for periods that have since closed; your first push to it replaces that. Your plan here stays yours to go on working. What you push is what everyone after you reads — the costing, the freight, and Finance — from the next run. Once the supply review is closed in that plan, nothing more is taken from you until it is reopened.</p>

{% if may %}<h2 id="new">{{ 'New scenario' if rows else 'Your first plan' }}</h2>
<div class="card"><form class="entry" method="post" action="{{ url_for('plan.purchasing_new') }}">
<label>Name <input name="name" required value="{{ new_name }}"></label>
{% if roles_held|length > 1 %}<label>Of the role <select name="role" required><option value="">choose</option>{% for x in roles_held %}<option value="{{ x.role }}">{{ x.name }}</option>{% endfor %}</select><span class="hint">what goes up from the plan is what this role owns; the rest you type is an assumption</span></label>{% endif %}
<label>Start from <select name="start_from">{% for r in rows if r.kind != 'Branch' and tops %}<option value="{{ r.p.id }}" {{ 'selected' if r.p.id == start }}>{{ r.p.name }} — its purchases, transfers and bills in the plants and periods chosen</option>{% endfor %}<option value="ibp">What stands in the IBP plan chosen below — purchasing’s receipts there, whoever pushed or typed them</option><option value="" {{ 'selected' if not start }}>Nothing typed</option></select></label>
<label>Consumption from <select name="source"><optgroup label="Endorsed — from an IBP plan">{% for v in all_sources %}<option value="{{ v.version_id }}" {{ 'selected' if v.version_id == default_source }}>{{ pv[v.version_id].plan|planfull }} · Plan — as it stands now · actuals to {{ per(v.from_period) }}</option>{% endfor %}</optgroup></select><span class="hint">a copy is taken now; it does not follow the source</span></label>
<label>Covers <select name="covers"><option value="ALL">{{ pn(key_plants, ' and ') }} — one plan for {{ 'both plants' if key_plants|length == 2 else 'every plant' }}</option>{% for pl in key_plants %}<option value="{{ pl }}">{{ plants.get(pl, pl) }}</option>{% endfor %}</select><span class="hint">each plant’s consumption can be taken from its own source once the plan is made</span></label>
<label>Actuals to <input value="as the consumption chosen" disabled><span class="hint">opening stock and contracted receipts are read at this close</span></label>
<label>Plans through <input value="as far as the consumption chosen runs" disabled></label>
<div class="actions"><button class="primary">{{ 'Make the scenario' if rows else 'Make the plan' }}</button><span class="hint">opens on its material balance{% if rows %} · made from nothing: it reads fresh copies, and may read another close — to copy a plan whole, use Fork on its row{% endif %}</span></div>
</form></div>{% endif %}
<style>tr.chosen td{background:var(--soft)} tr.chosen td:first-child{box-shadow:inset 3px 0 0 var(--ink)}
.card h3{margin-top:0} h2 .right{float:right}
a.button{display:inline-block;font-size:.74rem;font-weight:500;padding:.18rem .65rem;border:1px solid var(--rule);border-radius:999px;background:var(--panel);color:var(--ink);text-transform:uppercase;letter-spacing:.07em;text-decoration:none}
a.button:hover{background:var(--soft);border-color:var(--faint)} a.button.primary{background:var(--accent);color:var(--on-accent);border-color:var(--accent);text-transform:none;letter-spacing:0;font-size:.86rem;padding:.42rem 1rem}
table.dep{width:100%} table.dep tr.sub td{border-left:3px solid var(--ink);padding:.7rem 1rem;background:rgba(0,0,0,.03)} table.dep tr.sub form{margin:0;align-items:center} table.dep td.acts button.act[aria-expanded=true]{background:var(--ink) !important;color:#fff !important;border-color:var(--ink)} table.dep td{vertical-align:top} table.dep .ok{white-space:nowrap} table.dep td:nth-child(4),table.dep td:nth-child(5){white-space:nowrap}
a.drill{display:inline-block;text-decoration:none;color:inherit;border:1px solid var(--ink);border-radius:4px;padding:0 .3rem;font-size:.8rem;font-weight:700;line-height:1.35} a.drill:hover{background:var(--ink);color:#fff} .moved{display:inline-block;border:1px solid var(--ink);border-radius:999px;padding:0 .55rem;font-size:.8rem;font-weight:700;white-space:nowrap} .latest{color:var(--muted);font-size:.85rem}
table.plans tr.branch td:nth-child(2){padding-left:1.4rem} table.plans tr.sub td{border-left:3px solid var(--ink);background:rgba(0,0,0,.03)} table.plans tr.sub form{margin:0;align-items:center} table.plans td:nth-child(2){min-width:13rem} table.plans td:nth-last-child(2){min-width:10rem} table.plans td.says{min-width:12rem} table.questions td.says{min-width:20rem} table.plans td.acts{white-space:normal} table.plans .button.act{margin-bottom:.2rem} table.plans th,table.questions th{white-space:normal;vertical-align:bottom} table.questions td{vertical-align:top}</style>
{% if questions %}<style>html main,html.side-closed main{max-width:none}main>p.hint{max-width:62rem}</style>{% endif %}"""


def _your_gaps(who: str, tops: list[dict]) -> list[dict] | None:
    """The gaps of each My plan the person holds that are theirs (#454 (a), (c)): worked as the page is drawn, from the plan's
    own balance by the one calculation, nothing held. None where the person prepares no fact a response enters."""
    from . import gaps as GA
    out, prepares = [], False
    for t in tops:
        gz = levers.worked(t["p"]).get("gaps")
        if not gz:
            continue
        prepares = GA.yours(who, gz["gaps"]) or prepares
        mname = {m["measure"]: m["name"] for m in gz["measures"]}
        judged = gz["judged"]
        for g in gz["gaps"]:
            if not g.get("mine") or g.get("gone"):
                continue
            meas = (judged.get(g["fact"]) or {}).get("measure")
            behind = g.get("behind")
            on = f" on {judged[behind]['name'].lower()}" if behind and behind != g["fact"] and behind in judged else ""
            out.append({"plan": t["p"]["id"], "tick": f"{t['p']['id']}::{g['material']}|{g['plant']}|{g['kind']}", "gap_role": t["role_said"], "material": g["material"], "plant": g["plant"],
                        "gap_material": g["label"], "gap_plant": g["plant_name"], "gap_kind": g["says"], "kind": g["kind"],
                        "first": g["first"], "last": g.get("last") or g["first"], "size": float(g.get("size_total") or 0.0), "unit": g.get("unit") or "",
                        "amount": (g["total"] or {}).get(meas) if meas else None, "valued_in": mname.get(meas, meas or ""),
                        "level": g["level"], "whose": (g.get("level_name") or "") + on})
    if not prepares and not out:
        return None
    out.sort(key=lambda r: (-abs(r["amount"] or 0.0), -r["level"]))
    return out


def _remove_says(p: dict, kind: str) -> str:
    """What Remove says before it is done (#432 (f)): the plan's name, how many entries and steps it holds, how many branches
    go with it, and that nothing brings it back."""
    e, n = W.entries(p["id"]), len(W.history(p["id"])["steps"])
    b = len(W.branches_of(p["id"])) if kind == W.SCENARIO else 0
    return (f"Remove {p['name']}? It holds {e} entr{'ies' if e != 1 else 'y'} and {n} step{'s' if n != 1 else ''}"
            + (f", and its {b} branch{'es go' if b != 1 else ' goes'} with it" if b else "") + ". Nothing brings it back.")


def _cut_card(who: str, my: dict | None):
    """The cut on the IBP plan My plan reads, as every holder sees it (#442 (b)): the one announced or due, the last taken and
    what it did with this person's plan. Its acts are on Reviews."""
    from flask import render_template_string
    from markupsafe import Markup
    from . import cuts
    if not my:
        return ""
    cut = cuts.banner((W.rolled_to(my) or {}).get("version_id") or levers.source(my))      # a cut on the later plan takes one still on the earlier (#473 (g))
    if not cut:
        return ""
    held = {who} | {r["role"] for r in W.mat_roles(who)}           # a line a role whose My plan it took (#445 (h))
    mine = [x for x in (cut.get("last") or {}).get("lines") or [] if x["holder"] in held]
    return Markup(render_template_string(cuts.CARD, cut=cut, may_cut=False, cut_back="", cwhen=cuts.when, mine_lines=mine))


def _rec_rows(lev: dict, at_name: str, about_name: str, money_name: str, names: dict, plants: dict) -> tuple[dict | None, list[dict]]:
    """The recommended response read in four parts (ambiguity #443 (b)): what it achieves, what it changes, what it leaves,
    who must agree — a row a figure the comparison already gives for it, found by its branch and never by its name."""
    rx = next((x for x in lev.get("rows") or [] if x.get("recommended")), None)
    if not rx or rx.get("accept"):
        return rx, []
    out: list[dict] = []

    def add(part: str, reading: str, of: str, figure: str, n: bool = False) -> None:
        out.append({"part": part, "reading": reading, "of": of, "figure": figure, "n": n})

    if rx.get("bought") is not None:                   # once what it leaves is bought, with as it stands beside (#446 (c))
        add("What it achieves", f"Once what it leaves is bought — {money_name or 'money'}", at_name, f"{rx['bought']:+,.0f}", True)
    if rx.get("against") is not None:
        add("What it achieves", f"As it stands — {money_name or 'money'}", at_name, f"{rx['against']:+,.0f}", True)
    add("What it achieves", "First short", about_name, per(rx["first_short"]) if rx.get("first_short") else "none")
    add("What it changes", "Must be pulled by", "", per(rx["pulled"]) + (" — too late" if rx.get("too_late") else "") if rx.get("pulled") else "no period")
    add("What it changes", "Rows changed against your plan before you asked", "", f"{rx['n_rows']:,}", True)
    d = next((x for x in lev.get("disturbs") or [] if x["key"] == rx["key"]), None)
    if d:
        add("What it changes", "Products", "", f"{d['products']:,}", True)
    mine = [x for x in lev.get("left") or [] if x["key"] == rx["key"]]
    if any(x["kind"] in ("short", "planned") for x in mine):
        add("What it leaves", "To be bought — planned in the option and not planned", "", f"{rx.get('to_buy') or 0:,.0f}", True)
        if rx.get("no_price"):
            add("What it leaves", "Materials with no price held", "", f"{rx['no_price']:,}", True)
    for x in mine:
        if x["kind"] == "planned":
            where = f"{names.get(x['material'], x['material'])} at {plants.get(x['plant'], x['plant'])}"
            add("What it leaves", f"Planned in the option — {x['fact']}" + (", at its sources' prices" if x.get("value") is not None else ""), where,
                f"{x['value']:,.0f}" if x.get("value") is not None else (f"{x['qty']:,.0f}" if x.get("qty") is not None else "planned"), x.get("value") is not None or x.get("qty") is not None)
            add("What it leaves", "Another role's to push", where, (x.get("role") or "no role holds it") + (f" ({x['people']})" if x.get("people") else ""))
        elif x["kind"] == "short":
            where = f"{names.get(x['material'], x['material'])} at {plants.get(x['plant'], x['plant'])}"
            add("What it leaves", "To be bought — tonnes short at the worst", where, f"{x['worst']:,.0f}", True)
            add("What it leaves", "To be bought — at the plan's price", where, f"{x['value']:,.0f}" if x.get("value") is not None else "no price held", x.get("value") is not None)
            add("What it leaves", "Whose to buy", where, x.get("role") or "no role holds it")
        else:
            add("What it leaves", "Refused to the agent as another role's", plants.get(x["plant"], x["plant"]), x.get("step") or "a step")
    if not mine:
        add("What it leaves", "To be bought", "", "nothing")
    for o in (d or {}).get("owners") or ["none"]:
        add("Who must agree", "Other owner", "", o)
    return rx, out


def _lever_rows(r: dict, lev: dict, about: dict) -> list[dict]:
    """The levers of a question (ambiguity #439 (h), #446 (e), (f)): a row an act the register holds, its kind a column — a kind
    with no act one row, reading that no act is held for it here — and any lever the agent named of its own, so marked. Which
    options pull an act is the build's, read from each option's steps by their kind; the agent's line on an act, or on its
    kind where it said none on the act (never *ruled out* on an act an option pulls). Neither used nor spoken of: not said."""
    try:
        fams = q("select family, family_name from dims.ref_lever_family order by ord")
        acts = q("select response, response_name, family, answers from dims.ref_response order by ord")
    except Exception:                                  # noqa: BLE001 — a warehouse before the register
        return []
    said = {k.lower(): v for k, v in (r.get("lever_lines") or {}).items()}
    pulls: dict = {}
    for x in lev.get("rows") or []:
        if not x.get("accept"):
            for a in x.get("acts") or []:
                pulls.setdefault(a, []).append(x["response"])
    known = {f["family_name"].lower() for f in fams} | {a["response_name"].lower() for a in acts} | {a["response"].lower() for a in acts}
    named = list(dict.fromkeys(n for x in lev.get("rows") or [] if not x.get("accept")
                               for n in [y.strip() for y in str(x.get("levers") or "").split(";") if y.strip()] if n.lower() not in known))
    named += [k for k in (r.get("lever_lines") or {}) if k.lower() not in known and k not in named]
    out = []
    for f in fams:
        kline = said.get(f["family_name"].lower()) or {}
        if f["family"] == "accept":
            out.append({"kind": f["family_name"], "act": "", "own": False, "pulled_by": [], "said": "", "why": "", "whose": "", "here": "the plan asked on, as it stands"})
            continue
        mine = [a for a in acts if a["family"] == f["family"]]
        if not mine:                                   # the build's own limit, said in its words (#446 (f))
            out.append({"kind": f["family_name"], "act": "", "own": False, "pulled_by": [], "said": kline.get("said") or "", "why": kline.get("why") or "",
                        "whose": kline.get("whose") or "", "here": "no act is held for it here"})
            continue
        for a in mine:
            by = pulls.get(a["response"], [])
            line = said.get(a["response_name"].lower()) or said.get(a["response"].lower()) or ({} if by and kline.get("said") == "ruled out" else kline)
            out.append({"kind": f["family_name"], "act": a["response_name"], "own": False, "pulled_by": by,
                        "said": line.get("said") or ("" if by else "not said"), "why": line.get("why") or "", "whose": line.get("whose") or "",
                        "here": "for a shortage" if "short" in str(a["answers"] or "").split(",") else "for stock above what is used, not a shortage"})
    for n in named:
        line = said.get(n.lower()) or {}
        out.append({"kind": "", "act": n, "own": True, "pulled_by": [x["response"] for x in lev.get("rows") or [] if not x.get("accept") and n in str(x.get("levers") or "")],
                    "said": line.get("said") or "", "why": line.get("why") or "", "whose": line.get("whose") or "", "here": "not one of the build's"})
    return out


def _remove_all_says(who: str, side: dict) -> str:
    """What Remove all says before it is done (#432 (f)): the counts, what stays, and that nothing brings them back."""
    every = W.plans(who, branches=True)
    mps = W.my_plans_of(who)
    sc = sum(1 for p in every if not p.get("branch_of") and p["owner"] == who and not W.is_my_plan(p))
    br = sum(1 for p in every if p.get("branch_of"))
    if not (sc or br) or not mps:
        return ""
    from . import questions
    n = sum(questions.left_with_nothing(who, m["id"]) for m in mps) if br else 0     # #441 (d)
    return (f"Remove all {sc} scenario{'s' if sc != 1 else ''} and {br} branch{'es' if br != 1 else ''} of yours? "
            f"My plan{'s' if len(mps) > 1 else ''}, {' and '.join(m['name'] for m in mps)}, stay{'' if len(mps) > 1 else 's'} as {'they stand' if len(mps) > 1 else 'it stands'}, with {'their' if len(mps) > 1 else 'its'} History. Nothing brings them back."
            + (f" {n} open question{'s' if n != 1 else ''} on it will be left with nothing taken." if n else ""))


def _pull_doubt(pid: str, plant: str) -> str:
    """Which of a plan's own entries at a plant a pull of its consumption puts in doubt (ambiguity #378 (g), (i)): those of the
    facts decided in light of the material requirement, or of anything worked from it — read from the relations, never named."""
    from . import purchasing_plan as W
    rel = q("select fact, way, other_fact, marks from dims.ref_fact_relation where relation = 'uses'")
    moved, grew = {"raw_material_requirements"}, True
    while grew:
        more = {r["fact"] for r in rel if r["way"] == "worked_from" and r["other_fact"] in moved} - moved
        moved |= more; grew = bool(more)
    doubted = {r["fact"] for r in rel if r["way"] == "decided_in_light_of" and r["marks"] and r["other_fact"] in moved}      # never a fact a change upstream does not mark (#467)
    reg = W.register_sources()
    n: dict[str, int] = {}
    for r in W.typed(pid):
        if r["plant_code"] == plant:
            n[W._receipt_fact(r, reg)] = n.get(W._receipt_fact(r, reg), 0) + 1
    n["material_transfers"] = sum(1 for t in W.transfers(pid) if plant in (t["from_plant"], t["to_plant"]))
    n["supply_allocation"] = sum(1 for a in W.allocation(pid) if a["plant_code"] == plant)
    said = {**W.PIECE_SAID, "supply_allocation": "allocation lines"}
    out = [f"{said.get(f, f)} ({k})" for f, k in n.items() if f in doubted and k]
    p = W.plan(pid)
    if W.REQ_FACT in doubted and p and any(r["plant_code"] == plant for r in W.planned(pid)):     # the planned amount was filled from the copy held (#387)
        k = len(W.adjusted(pid, plant))
        out.insert(0, said[W.REQ_FACT] + (f" ({k} adjusted)" if k else ""))
    return ", ".join(out)


def _tie(chosen: dict, who: str, into: str | None, kept_o: list[str]) -> dict:
    """The list of orders and requests on My plans (ambiguity #391): the orders the plan pulled at the plants its owner keeps them
    at, every request sent at those plants and the ones they send at, and what can be sent from the main plan's working scenario."""
    from . import reads
    send_pl = {pl for pl in chosen["plants"] if reads.may_enter(who, SR.FACT, pl)}
    view = set(kept_o) | send_pl
    if not view:
        return {"tie_rows": None}
    reqs, pushed = SR.requests_all(), W.pushed_links()
    said = W.links_said(chosen, pushed)
    orders = [{**o, "plant_code": pl} for pl in kept_o for o in W.orders_held(chosen, pl)]
    try:
        bal = {(r["input_code"], r["plant_code"], r["period"]): r for r in W.balance(chosen)}
    except Busy:
        raise
    except Exception:                                    # noqa: BLE001 — a plan not yet worked: no planned amount to show
        bal = {}

    def planned_now(cell):
        r = bal.get((cell[0], cell[1], cell[3]))
        line = next((x for x in (r or {}).get("sources") or [] if (x.get("contract_code") or "") == cell[2]), None)
        if not line:
            return None
        return {"quantity": float(line.get("quantity") or 0.0), "said": "typed" if line.get("typed") else "call-off" if line.get("default") else ""}
    main = {}
    for pl in kept_o:
        try:
            main |= {(r["order_no"], r["line_no"]): r for r in q("select * from plan.scheduled_receipt where version_id = ? and plant_code = ?", into, pl)} if into else {}
        except Busy:
            raise
        except Exception:                                # noqa: BLE001 — a warehouse before the orders stood by plan
            pass
    working = SR.working_scenario()
    to_send = [{**x, "version": working} for x in SR.sendable(working, reqs, pushed, send_pl)] if working else []
    rows = SR.tie_out(orders, said, reqs, view, planned_now, to_send, main)
    for r in rows:
        r["may_send"] = r["plant_code"] in send_pl
        r["may_link"] = r["plant_code"] in kept_o
        r["choices"] = [x for x in reqs.values() if x["input_code"] == r["input_code"] and x["plant_code"] == r["plant_code"] and not x["not_coming"]]
        if r["kind"] in ("order", "request", "to_send"):
            r["lower"] = url_for("plan.material_purchases", purchasing=chosen["id"], material=r["input_code"], plant=r["plant_code"], row="sources") + "#behind"
        if r["kind"] == "order":
            k = (r["order_no"], r["line_no"])
            own = W.own_links(chosen["id"]).get(k)
            r["link_pushed"] = bool(own) and all(str((pushed.get(k) or {}).get(c) or "") == str(own.get(c) or "") for c in ("link", "link_reason"))
    shown, f = SR.filtered(rows, request.args)
    return {"tie_rows": rows, "tie_shown": shown, "tie_f": f, "working": working, "back": url_for("plan.purchasing_plans", purchasing=chosen["id"], into=into),
            "tie_keep": {"purchasing": chosen["id"], **({"into": into} if into else {})}}


def _chain_view(chosen: dict, hist: dict, choice: str | None) -> dict:
    """My plans' History (#444 (a), (j)): the plan's one chain as the shared script draws it, and the rows changed by fact from a
    chosen point — the reference point in force by default, the last push, or any step, line or earlier reference point. A plan
    whose chain is not made yet is read from its old History, and nothing is written (#444 (m))."""
    from . import history as H
    base = {"kind": "main", "id": hist.get("root"), "at": "", "say": W.ROOT_SAY}
    if not hist.get("chain"):
        steps = [{"id": x["id"], "say": W.said(x), "at": x["at"], "who": x.get("who") or "", "here": i == 0, "ahead": False, "record": False, "tags": []}
                 for i, x in enumerate(reversed(hist["steps"]))]
        steps.append({"id": "@root", "say": W.ROOT_SAY, "at": hist.get("began") or chosen.get("made_at") or "", "who": "", "here": not steps, "ahead": False, "record": False, "first": True, "tags": []})
        return {"H": {"steps": steps, "refs": [], "lines": [], "ref": dict(base), "base": base, "closed": None}, "rows": [], "from_said": "", "choices": [], "choice": ""}
    c = W.chain(chosen["id"], chosen)
    head = hist["head"]
    h = H.hist(c, head, base)
    pts = [("ref", f"the reference point in force — {h['ref']['name']}" if h["ref"].get("kind") == "ref" else "the reference point in force — none set, so where its History begins")]
    if h.get("closed"):
        pts.append(("push", "your last push"))
    pts += [(f"tag:{t['tag']}", f"reference point — {t['name']}") for t in h["refs"]]
    pts += [(f"line:{x['id']}", f"line — {x['say']}") for x in h["lines"]]
    pts += [(f"step:{x['id']}", f"step — {x['say']} ({when(x['at'])})") for x in h["steps"] if not x["here"]]
    choice = choice if choice in dict(pts) or (choice or "") == "main" else "ref"
    if choice == "ref":
        at = h["ref"]["id"] if h["ref"].get("kind") == "ref" else hist.get("root")
    elif choice == "push":
        at = h["closed"]
    elif choice == "main":
        at = hist.get("root")
    else:
        at = choice.split(":", 1)[1]
        if choice.startswith("tag:"):
            at = next((t["id"] for t in h["refs"] if t["tag"] == at), None)
    rows = []
    for ch in (W.changes_of(at, head) if at and at != head else []):
        if ch["file"] not in W.KEYS:
            continue
        b, a = ch["before"] or {}, ch["after"] or {}
        fields = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k) and k not in ("entered_by", "entered_at")]
        rows.append({"fact": W.KEPT_SAID.get(ch["file"], ch["file"]), "row": " · ".join(x for x in ch["key"] if x),
                     "how": "added" if not ch["before"] else "taken away" if not ch["after"] else "changed",
                     "fields": "; ".join(f"{k}: {b.get(k, '') or '—'} → {a.get(k, '') or '—'}" for k in fields) if ch["before"] and ch["after"] else ""})
    return {"H": h, "rows": rows, "from_said": dict(pts).get(choice, "where its History begins"), "choices": pts, "choice": choice}


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    from . import reads

    def _back() -> str:
        b = request.form.get("back") or ""
        return (b if b.startswith("/") else url_for("plan.purchasing_plans")) + "#orders"

    @bp.post("/purchasing/request/send")
    def supply_request_send():
        """A request to buy sent to the ERP from the main plan's working scenario, on one cell (ambiguity #391)."""
        who = who_fn()
        cell = tuple((request.form.get("cell") or "").split("|"))
        if len(cell) != 4:
            session.say("refused: no planned purchase named", False)
            return redirect(_back())
        checks, placed, row = SR.send(who, SR.working_scenario() or "", cell, request.form.get("reason") or "")
        session.last = receipts.write("supply.request.send", who, row["reference"] if row else "|".join(cell), checks, placed)
        session.say(f"{row['reference']} written for the ERP: {row['quantity']} {row['unit']} of {row['material_name']} at {row['plant_name']} — no figure moved" if placed
                    else "refused: " + "; ".join(x["says"] for x in checks if not x["ok"]), placed)
        return redirect(_back())

    @bp.post("/purchasing/request/not_coming")
    def supply_request_not_coming():
        who = who_fn(); ref = request.form.get("ref") or ""
        checks, placed = SR.not_coming(who, ref)
        session.last = receipts.write("supply.request.not_coming", who, ref, checks, placed)
        session.say(f"{ref} marked not coming — what was sent on it may be asked for again" if placed else "refused: " + "; ".join(x["says"] for x in checks if not x["ok"]), placed)
        return redirect(_back())

    @bp.post("/purchasing/request/take_back")
    def supply_request_take_back():
        """Not coming taken back: the ERP holds the request after all (ambiguity #391, corrected (ii))."""
        who = who_fn(); ref = request.form.get("ref") or ""
        checks, placed = SR.take_back(who, ref)
        session.last = receipts.write("supply.request.take_back", who, ref, checks, placed)
        session.say(f"{ref} counts as sent again — not coming taken back" if placed else "refused: " + "; ".join(x["says"] for x in checks if not x["ok"]), placed)
        return redirect(_back())

    @bp.post("/purchasing/link")
    def supply_order_link():
        """The owner says what an order line answers: a request, or none and why it was bought. Kept in the plan, pushed with the orders."""
        who = who_fn(); p = _mine(who); f = request.form
        order, _, line = (f.get("order") or "").partition("|")
        link, reason = f.get("link") or "", f.get("reason") or ""
        o = None
        if p:
            o = next((x for pl in p["plants"] for x in W.structures(p, "dims.ref_open_order") if str(x.get("order_no")) == order and str(x.get("line_no")) == line and x.get("plant_code") == pl), None)
        reqs = SR.requests_all()
        r = reqs.get(link)
        checks = [{"check": "an order line in your plan", "ok": bool(o), "says": f"{order}/{line}" if o else f"{order}/{line} is not in a plan of yours"}]
        if o:
            checks.append(reads.entering(who, W.ORD_FACT, o["plant_code"]))
            checks.append({"check": "what it answers", "ok": link == W.NO_REQUEST or bool(r and r["input_code"] == o["input_code"] and r["plant_code"] == o["plant_code"]),
                           "says": "no request" if link == W.NO_REQUEST else f"{link}" if r and r["input_code"] == o["input_code"] and r["plant_code"] == o["plant_code"] else f"{link} is not a request on that material at that plant"})
            if link == W.NO_REQUEST:
                checks.append({"check": "why it was bought", "ok": reason in SR.REASONS, "says": SR.REASONS.get(reason, "an order that answers no request says why it was bought")})
        placed = receipts.judge(checks)
        if placed:
            W.set_link(p, order, line, link, reason if link == W.NO_REQUEST else "", who)
        session.last = receipts.write("supply.order.link", who, f"{order}/{line}", checks, placed)
        session.say(f"{order}/{line}: {'answers no request — ' + SR.REASONS[reason] if link == W.NO_REQUEST else 'answers ' + link}; goes into the main plan with your next push of the orders"
                    if placed else "refused: " + "; ".join(x["says"] for x in checks if not x["ok"]), placed)
        return redirect(_back())

    def _view():
        who = who_fn()
        side = W.side(who)
        mine = W.plans(who)                                   # My plan first, then the scenarios the newest first (#431 (i))
        chosen = W.plan(ctx_fn().get("purchasing"))
        chosen = chosen if W.may_open(who, chosen) and not chosen.get("branch_of") else (mine[0] if mine else None)
        plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
        names = {r["material_code"]: r["material_name"] for r in q("select material_code, material_name from dims.dim_input_material")}
        targets = W.sources()
        state = {v["version_id"]: v for v in targets}
        standing = W.standing_all()
        pv = W.plan_versions(targets)
        groups: list[dict] = []
        for v in targets:
            g = next((x for x in groups if x["plan"] == pv[v["version_id"]]["plan"]), None)
            if not g:
                groups.append(g := {"plan": pv[v["version_id"]]["plan"], "versions": []})
            g["versions"].append({**v, **pv[v["version_id"]]})
        for g in groups:
            g["versions"].sort(key=lambda x: x["n"])
        review_of = {r["version_id"]: r["state"] for r in q("""select s.version_id, s.state from plan.review_state s join dims.ref_fact f on f.review = s.review
                                                              where f.fact = 'purchases_under_contract'""")}      # the review what is pushed belongs to (#468 (b))

        memo: dict = {}                                       # the sources' rows now, read once for every plan on the page

        def line(p: dict) -> dict:
            rd = W.reads_of(p)
            moved = W.changed_since(p, memo)
            cons = rd["consumption"]
            got = [c for c in cons.values() if c]
            s = W.sent(p["id"])
            there = standing.get(s["version"]) if s else None
            kind = W.kind_of(p)
            of = ((W.plan(p["branch_of"]) or {}).get("name") or "") if kind == W.BRANCH else (p.get("made_from") or "nothing copied")
            role, role_how = W.role_of(p)                      # the plan's role, a column and a filter (#445 (a), (c))
            pushed = W.others_pushed(p) if kind != W.BRANCH else []      # another role's pushed figures, each a dependency (#450 (f))
            rs = W.role_side(role) if kind == W.MY_PLAN else {}
            return {"p": p, "rolled": W.rolled_to(p),          # the main side's plan where it has rolled past this one (#473 (b))
                    "kind": kind, "of": of, "until": W.until(side, p["id"]), "remove_says": _remove_says(p, kind) if kind != W.MY_PLAN else "",
                    "role": role, "role_said": W.role_name(role) if role else "no role", "role_how": role_how, "since": rs.get("since"), "how": rs.get("how") or "",
                    "since_by": rs.get("by"), "mark": W.swap_mark(who, p) if kind == W.MY_PLAN else None,
                    "made_by_said": "you" if p["owner"] == who else p["owner"],
                    "health": (levers.option_held(p) or {"state": None}) if kind == W.BRANCH else None,   # where a review has read it against the question's point (#447 (d), #448 (b))
                    "reads": rd, "sources": sorted({c["source"] for c in got}), "taken": sorted({c["taken_at"] for c in got}),
                    "received": len(got) + (3 if rd["structures"] else 0), "inputs": len(cons) + 3, "missing": [pl for pl, c in cons.items() if not c],
                    "typed": len(W.typed(p["id"])), "changed": len(W.changed(p["id"])), "sent": s, "moved": moved, "pushed": pushed,
                    "n_moved": sum(1 for x in moved["consumption"].values() if x) + sum(1 for k in ("structures", "opening", "contracted") if moved[k]) + sum(1 for x in pushed if x["changed"]),
                    "standing_here": bool(there and there.get("plan") == p["id"]),
                    "replaced_by": (there or {}).get("source") or "another", "closed": bool(s) and (state.get(s["version"]) or {}).get("status") != "open"}
        qs = questions.read(who, mine)                        # the person's own questions, and what answered each (ambiguity #428)
        q_of = request.args.get("q_of") if any(x["id"] == request.args.get("q_of") for x in qs) else ""
        for x in qs:                                         # the wording each was answered under (#440 (d))
            x["wording_said"] = x.get("wording") or ("the script" if x.get("answered_by") in (None, "", "script") else "before wordings were named")
        q_pick = one_table.pick(qs, [("plan_name", "Plan asked on"), ("agent_name", "Agent"), ("answered_by", "Answered by"), ("wording_said", "Wording"), ("stands_said", "How it stands")], request.args)
        # one table of the person's side (#431 (j)): My plan, the branches asked on it, then each scenario with its branches
        # beneath it — a branch only while its question is open
        open_runs = {x["id"] for x in qs if x["stands"] in ("open", "answering")}
        my_branches = [b for b in W.plans(who, branches=True) if b.get("branch_of")]
        ordered = []
        for p in mine:
            ordered += [p] + sorted([b for b in my_branches if b["branch_of"] == p["id"] and b.get("run") in open_runs], key=lambda b: b["made_at"])
        rows = [line(p) for p in ordered]
        kind_pick = one_table.pick(rows, [("kind", "Kind"), ("role_said", "Role")], request.args)
        tops = [r for r in rows if r["kind"] == W.MY_PLAN]    # a My plan for each role held (#445 (a))
        top = next((r for r in tops if chosen and r["p"]["id"] == chosen["id"]), tops[0] if tops else None)
        plan_rows = [r for r in kind_pick["rows"] if not q_of or r["p"].get("run") == q_of]
        if not q_of:                                          # each My plan always among the first rows, whatever the table is filtered by
            plan_rows = [r for r in tops if r not in plan_rows] + plan_rows
        cur = next((r for r in rows if chosen and r["p"]["id"] == chosen["id"]), None)
        gap_all = _your_gaps(who, tops)
        gap_pick = one_table.pick(gap_all or [], ([("gap_role", "Role")] if len(tops) > 1 else []) + [("gap_material", "Material"), ("gap_plant", "Plant"), ("gap_kind", "Kind")], request.args)
        ctx: dict = {}
        if chosen:
            open_ids = [v["version_id"] for v in targets if v["status"] == "open"]
            last = (cur["sent"] or {}).get("version") or (((W.role_side(cur["role"]).get("pushes") or side["pushes"]) or [{}])[-1].get("version") if cur["kind"] == W.MY_PLAN else None)
            first = next((c["source"] for c in cur["reads"]["consumption"].values() if c), None)
            into = request.args.get("into") if request.args.get("into") in state else \
                next((x for x in (last, first, reads.default_version()) if x in open_ids), open_ids[0] if open_ids else None)
            there = standing.get(into) if into else None
            at_there = {W._cell(r): (r["quantity"], r["price"]) for r in (there or {}).get("receipts", [])}
            typed = W.typed(chosen["id"])
            preview = [{**t, "since": "as last sent" if at_there.get(W._cell(t)) == (t["quantity"], t["price"]) else ("changed" if W._cell(t) in at_there else "new")} for t in typed]
            preview.sort(key=lambda t: (t["since"] == "as last sent", t["input_code"], t["plant_code"], t["period"]))
            into_periods = set(reads.version_periods(into)["plan"]) if into else set()
            owned = W.role_pieces(cur["role"]) if cur["role"] else W.held_by(who)     # what goes up from this plan: its role's (#445 (b))
            mine_pieces = [x for x in owned if x in set(W.held_by(who))]
            cut = W.split({"receipts": typed, "transfers": W.transfers(chosen["id"]), "bills": W.bills(chosen["id"])})
            # what a pull puts in doubt (ambiguity #378 (i)): the plan's own entries decided in light of what the copy brings, at its plant
            pull_doubt = {pl: _pull_doubt(chosen["id"], pl) for pl, why in cur["moved"]["consumption"].items() if why}
            kept_o = [pl for pl in chosen["plants"] if W.keeps_orders(chosen, pl)]
            across = W.left_behind(chosen, cur["rolled"]) if cur["rolled"] else []      # what a pull across the roll would leave behind, asked first (#473 (d))
            goods = {r["material_code"]: r["material_name"] for r in q("select material_code, material_name from dims.dim_material")} if across else {}
            for x in across:
                x.update(lb_fact=x["fact"][:1].upper() + x["fact"][1:], lb_place=" to ".join(plants.get(c, c) for c in x["place"].split(" to ")),
                         lb_period=per(x["period"]), lb_material=names.get(x["material"]) or goods.get(x["material"], x["material"]))
            across_pick = one_table.pick(across, [("lb_fact", "Fact"), ("lb_place", "Place"), ("lb_period", "Period"), ("lb_material", "Material")], request.args)
            from . import again
            hist = W.history(chosen["id"])
            agents = {r["principal"]: r["agent_name"] for r in q("select principal, agent_name from dims.agent")} if _has_agents() else {}
            hist_rows = []
            for h in reversed(hist["steps"]):
                rows_ch = [c for c in h.get("changes") or [] if c["file"] in W.KEYS]
                copy = any(c["file"] == "reads" for c in h.get("changes") or [])
                hist_rows.append({**h, "said": W.said(h), "n_rows": len(rows_ch), "agent_name": agents.get((h.get("adopted") or {}).get("agent") or ""),
                                  "may_out": bool(rows_ch) and not copy and not h.get("took_out"),
                                  "not_out": "a copy taken" if copy else ("a taking-out" if h.get("took_out") else "")})
            record = set()
            if hist.get("chain"):
                from . import history as H
                record = H.record(W.chain(chosen["id"], chosen))
            for h in hist_rows:                            # a step at or before the last push is record: not taken out (#444 (f))
                if h["id"] in record:
                    h["may_out"], h["not_out"] = False, "before your last push"
            from . import history as _HM
            ctx = dict(stood=W.stands_on(chosen), across_all=len(across), across_rows=across_pick["rows"], across_filters=across_pick["filters"], hist_style=_HM.STYLE, hist=hist, hist_rows=hist_rows, chain=_chain_view(chosen, hist, request.args.get("hfrom")), note_start=questions.note_for(chosen, qs), not_pushed=_not_pushed(who, chosen), pull_doubt=pull_doubt, again_of=again.marks(into), orders_kept=kept_o, orders_other=[pl for pl in chosen["plants"] if pl not in kept_o],
                       **_tie(chosen, who, into, kept_o), mine_pieces=mine_pieces, piece_said=W.PIECE_SAID, there_pieces={(x["fact"], x["place"] or ""): x for x in (there or {}).get("pieces") or []},
                       not_mine=[f"{W.PIECE_SAID[k[0]]}{' at ' + plants.get(k[1], k[1]) if k[1] else ''} — {W.whose_piece(k, who)}"
                                 for k, x in sorted(cut.items()) if k not in mine_pieces and any(x.values())],
                       into_shut=reviews.closed_says(into, "purchases_under_contract") if into else None,
                       cur=cur, into=into, since=W.typed_since(into) if into else [], into_open=bool(into) and (state.get(into) or {}).get("status") == "open", there=there, preview=preview,
                       n_new=sum(1 for t in preview if t["since"] != "as last sent"),
                       left_out=sorted({t["period"] for t in typed if t["period"] not in into_periods}),
                       gone=sorted({x["plant_code"] for x in (there or {}).get("receipts", [])} - {t["plant_code"] for t in typed}),
                       change=request.args.get("change") if request.args.get("change") in chosen["plants"] else None, how=request.args.get("how"),
                       same_close=[v for v in W.sources(chosen["actuals_to"]) if pv.get(v["version_id"], {}).get("n") == 0],
                       mine_asked=[{**r, "taken": (cur["reads"]["consumption"].get(r["plant"]) or {}).get("request") == r["id"]} for r in W.requests_all() if r["plan"] == chosen["id"]])
        st_asked = W.asked_of("consumption")
        asked = {**st_asked, "holders": reads.holders(st_asked["verb"])}
        asked_of_me = [r for r in W.requests_all() if roles.may(who, r["verb"])]
        view = request.args.get("view")
        open_sources = [v for v in targets if v["status"] == "open"]
        start = request.args.get("start") if any(x["id"] == request.args.get("start") for x in mine) else None
        start_name = next((x["name"] for x in mine if x["id"] == start), None)
        ctx.setdefault("tie_rows", None)
        if ctx.get("tie_rows") is not None:
            ctx.update(tie_said=SR.TIE, reasons=SR.REASONS)
        return page(PAGE, title="My plan", active="my_plans", width="1240px", rows=rows, chosen=chosen, plants=plants, names=names, targets=targets,
                    pv=pv, groups=groups, review_of=review_of,
                    standing=standing, n_standing=sum(1 for s in standing.values() if s.get("owner") == who),
                    n_changed=top["changed"] if top else 0, n_scenarios=sum(1 for r in rows if r["kind"] == W.SCENARIO),
                    n_branches=sum(1 for r in rows if r["kind"] == W.BRANCH), side=side, my=top["p"] if top else None, tops=tops,
                    remove_all_says=_remove_all_says(who, side),
                    chosen_kind=W.kind_of(chosen) if chosen else None, kind_filters=kind_pick["filters"],
                    view=view if view in standing else None, viewing=standing.get(view) if view else None,
                    may=reads.entering(who, PLAN_FACTS)["ok"], start=start, new_name=f"{start_name} — scenario" if start_name else "",
                    all_sources=[v for v in targets if pv[v["version_id"]]["n"] == 0], default_source=(open_sources[0]["version_id"] if open_sources else None),
                    asked=asked, asked_of_me=asked_of_me, answerable=lambda r: W.sources(r["actuals_to"]),
                    pn=lambda codes, sep: sep.join(plants.get(c, c) for c in codes), key_plants=W.key_plants(), sheet_columns=W.sheet_columns(), per=per, when=when,
                    agent=agent.offered(who), questions=qs, words_of={x["id"]: x["words"] for x in qs}, q_of=q_of, q_rows=q_pick["rows"], q_filters=q_pick["filters"],
                    ticked={f"{request.args.get('purchasing')}::{t}" for t in request.args.getlist("tick")},
                    gap_all=gap_all, gap_rows=gap_pick["rows"], gap_filters=gap_pick["filters"], gap_roles=len(tops) > 1,
                    plan_rows=plan_rows, cut_card=_cut_card(who, top["p"] if top else None), roles_held=W.mat_roles(who), **ctx)

    @bp.get("/purchasing")
    def purchasing_plans():
        try:
            with agent.LOCK:                                  # a run's act and this page's reading of the plans it writes take turns
                return _view()
        except Busy as e:
            return busy("My plan", e)

    def _mine(who: str) -> dict | None:
        p = W.plan(request.form.get("plan") or ctx_fn().get("purchasing"))
        return p if W.may_open(who, p) and not p.get("branch_of") else None      # a branch is read, never pushed or pulled (#430 (b))

    @bp.app_errorhandler(W.BranchRefused)
    def branch_refused(e):
        """A write to a branch by anyone but its agent on its run, refused in the act wherever a page reaches it (#430 (b))."""
        session.say(f"refused: {e}", False)
        back = request.referrer or url_for("plan.purchasing_plans")
        return redirect(back if back.startswith(request.host_url) or back.startswith("/") else url_for("plan.purchasing_plans"))

    @bp.get("/purchasing/question")
    def purchasing_question():
        """A question answered in branches, opened from its line (#430 (j)): what answered it, the profile of its responses,
        one table a row a step of each branch, and what the agent read (#434 (j), (k)). Drawn while a run writes its branches,
        it takes its turn with the run's acts (`agent.LOCK`)."""
        with agent.LOCK:
            return _question()

    def _question():
        try:
            who = who_fn()
            plans = W.plans(who)
            r = next((x for x in questions.read(who, plans) if x["id"] == request.args.get("q") and x.get("branched")), None)
            if not r:
                return page(QUESTION_PAGE, title="A question asked", active="my_plans", r=None, rows=[], filters=[], when=when, shown=0, of_all=0, last=session.last)
            rows = questions.review(r)
            # the lever table (#438): each plan's balance at the demand chosen and, as planned, its gaps — held by the plan's state
            demand = request.args.get("f_demand") if request.args.get("f_demand") in dict(levers.DEMANDS) else "planned"
            at = levers.share(r.get("agent"))
            money = not r.get("running")
            plans_of = ([W.plan(r["plan"])] if r.get("own_there") else []) + list((r.get("made") or {}).values())
            held = {p_["id"]: levers.worked(p_, demand, at, money) for p_ in plans_of if p_} if r.get("made") else {}
            planned_ = {p_["id"]: levers.worked(p_, "planned", at, money) for p_ in plans_of if p_} if r.get("made") else {}
            about = questions.profile(r, balances={k: v["rows"] for k, v in planned_.items()})
            if r.get("gaps") and money and r.get("own_there") and r["plan"] not in planned_:      # the plan asked on read for its gaps, branches or none
                planned_[r["plan"]] = levers.worked(W.plan(r["plan"]), "planned", at, money)
            ga_pick = one_table.pick(questions.gaps_left(r, about["cols"], planned_) if r.get("gaps") else [],
                                     [("ga_option", "Option"), ("ga_material", "Material"), ("ga_plant", "Plant"), ("ga_kind", "Kind")], request.args)
            sl_pick = one_table.pick(questions.lost_by_priority(r, about["cols"], planned_) if r.get("gaps") else [],
                                     [("sl_option", "Option"), ("sl_priority", "Priority")], request.args)
            prof = questions.profile(r, request.args.get("f_material"), request.args.get("f_plant"), balances={k: v["rows"] for k, v in held.items()})
            gz0 = next((v["gaps"] for v in planned_.values() if v.get("gaps")), None)
            gap_ms = [(m["measure"], m["name"]) for m in (gz0 or {}).get("measures", [])]
            mnames = list(dict.fromkeys([m for _, m in questions.MEASURES] + [n for _, n in gap_ms] + ["Freight in", "Freight out"]))
            measure = request.args.get("f_measure") if request.args.get("f_measure") in mnames else ""
            money_m = next((k for k, n in gap_ms if n == measure), gap_ms[0][0] if gap_ms else "")
            money_name = dict(gap_ms).get(money_m, "")
            lmat = request.args.get("f_material") if request.args.get("f_material") in prof["materials"] else ""     # every material, every plant (#446 (a))
            lpl = request.args.get("f_plant") if request.args.get("f_plant") in prof["plants"] else ""
            lev = levers.table(r, lmat, lpl, money_m, (about["material"], about["plant"]), demand, who, request.args.get("f_from") or "asked") if r.get("made") else {"rows": [], "left": [], "disturbs": [], "storage": []}
            lever_rows = _lever_rows(r, lev, about) if r.get("made") or r.get("lever_lines") else []
            if prof["cols"] and money:                     # the profile gains the gaps' measures and the freight on transfers (#438 (h))
                pers = W.periods(prof["cols"][0]["p"])["plan"]
                for k, n in gap_ms:
                    byc = [levers.by_period((planned_.get(c["key"]) or {}).get("gaps"), prof["material"], prof["plant"], k) for c in prof["cols"]]
                    prof["rows"] += [{"measure": n, "material": prof["material"], "plant": prof["plant"], "period": per,
                                      "v": [None if b is None else b.get(per) for b in byc]} for per in pers]
                fr = [levers.freight_by(c["p"], prof["material"], prof["plant"]) for c in prof["cols"]]
                for way, n in (("in", "Freight in"), ("out", "Freight out")):
                    prof["rows"] += [{"measure": n, "material": prof["material"], "plant": prof["plant"], "period": per,
                                      "v": [f[way].get(per, 0.0) for f in fr]} for per in pers]
            for x in rows:
                x["branch_name"] = (x["branch"] or {}).get("name") or x["response"]
                x["step_says"] = "in step" if x["in_step"] else "out of step"
            seen = set()
            for x in rows:                                 # the branch's own acts offered once, on its first row
                k_ = (x["branch"] or {}).get("id") or x["response"]
                x["first"] = k_ not in seen
                seen.add(k_)
                x["row"] = {"p": x["branch"], "kind": W.BRANCH, "remove_says": _remove_says(x["branch"], W.BRANCH)} if x["branch"] and x["first"] else None
            picked = one_table.pick(rows, [("response", "Option"), ("how", "How the step stands")], request.args)
            names = {m["material_code"]: m["material_name"] for m in q("select material_code, material_name from dims.dim_input_material")}
            plants = {x["node_code"]: x["node_name"] for x in q("select node_code, node_name from dims.dim_node")}
            place = lambda m, pl: f"{names.get(m, m)} at {plants.get(pl, pl)}" if m else ""
            at_name = f"{names.get(lmat, lmat) if lmat else 'every material'} at {plants.get(lpl, lpl) if lpl else 'every plant'}"
            rx, rec_rows = _rec_rows(lev, at_name, place(about.get("material"), about.get("plant")), money_name, names, plants)
            for x in lev.get("storage") or []:             # one table, Option, Plant and Class each a filter (#446 (d))
                x.update(s_option=x["response"], s_plant=plants.get(x["plant"], x["plant"]), s_class=x["class"])
            st_pick = one_table.pick(lev.get("storage") or [], [("s_option", "Option"), ("s_plant", "Plant"), ("s_class", "Class")], request.args)
            for x in lev.get("left") or []:                # one table, Option, Fact and How it stands each a filter (#449 (e))
                x.update(l_option=x["response"], l_fact=x.get("fact") or "", l_how=x.get("how") or "")
            l_pick = one_table.pick(lev.get("left") or [], [("l_option", "Option"), ("l_fact", "Fact"), ("l_how", "How it stands")], request.args)
            hrows = [{**h, "h_option": x["response"], "h_fact": h["fact"], "h_state": h["state"], "h_against": "measured from" if x.get("base") else h["against"],
                      "h_worst": (h.get("worst_new") or h["worst"]) if not x.get("base") else h["worst"],
                      "h_whose": (h.get("whose_new") or h["whose"]) if not x.get("base") else h["whose"]}
                     for x in lev.get("rows") or [] for h in x.get("health") or []]
            for h in hrows:                                # the row measured from reads its issues as standing, held against none (#448 (b))
                if h["h_against"] == "measured from":
                    h["n_new"], h["n_standing"] = 0, len(h.get("issues") or [])
            h_pick = one_table.pick(hrows, [("h_option", "Option"), ("h_fact", "Fact"), ("h_state", "State"), ("h_against", "Against")], request.args)     # #447 (d), #448 (b)
            return page(QUESTION_PAGE, title="A question asked", active="my_plans", width="none", r=r, rx=rx, ga_rows=ga_pick["rows"], ga_filters=ga_pick["filters"], ga_all=ga_pick["of_all"], sl_rows=sl_pick["rows"], sl_filters=sl_pick["filters"], sl_all=sl_pick["of_all"],
                        steered_name=next((m["name"] for m in (gz0 or {}).get("measures", []) if m.get("steered")), ""), rec_rows=rec_rows, rows=picked["rows"], filters=picked["filters"], shown=picked["shown"],
                        of_all=picked["of_all"], when=when, prof=prof, prof_rows=[x for x in prof["rows"] if not measure or x["measure"] == measure],
                        measures=mnames, measure=measure, lever_rows=lever_rows, unseen=r.get("unseen") or [], rec=r.get("recommended"), names=names, plants=plants, per=per, lev=lev, money_name=money_name, demands=levers.DEMANDS, demand=demand, at=at,
                        about_name=f"{names.get(about['material'], about['material'])} at {plants.get(about['plant'], about['plant'])}" if about.get("material") else "",
                        st_rows=st_pick["rows"], st_filters=st_pick["filters"], lmat=lmat, lpl=lpl, l_rows=l_pick["rows"], l_filters=l_pick["filters"],
                        health_rows=h_pick["rows"], h_filters=h_pick["filters"], n_health=len(hrows),
                        readings=r.get("readings") or [], tested=agent.tested(r.get("answered_by"), r.get("wording")), last=session.last if isinstance(session.last, dict) and session.last.get("act") in ("plan.adopt", "plan.adopt_all", "plan.remove", "plan.fork") else None)
        except Busy as e:
            return busy("A question asked", e)

    @bp.post("/purchasing/adopt")
    def purchasing_adopt():
        """Adopt, on a step of a branch (#430 (f)): one act, one receipt — the step made again in the plan asked on, as the person's."""
        who = who_fn(); f = request.form
        b = W.plan(f.get("branch"))
        r = next((x for x in questions.read(who, W.plans(who)) if b and x["id"] == b.get("run")), None)
        checks, done = plan_acts.adopt(who, b if b and b.get("owner") == who else None, f.get("step") or "", r)
        session.last = receipts.write("plan.adopt", who, f"a step of {b['name'] if b else 'no branch'}", checks, done)
        session.say(f"adopted into {(W.plan(b['branch_of']) or {}).get('name', 'your plan')} — the step is yours, marked as the agent's" if done
                    else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), done)
        return redirect(url_for("plan.purchasing_question", q=(b or {}).get("run")))

    @bp.post("/purchasing/adopt_all")
    def purchasing_adopt_all():
        """Adopt all its steps, beside a response (#438 (i)): one act, one receipt — each step adopted as a single adoption is,
        in order, marked as adopted together; it stops at the first refused."""
        who = who_fn(); f = request.form
        b = W.plan(f.get("branch"))
        r = next((x for x in questions.read(who, W.plans(who)) if b and x["id"] == b.get("run")), None)
        checks, done = plan_acts.adopt_all(who, b if b and b.get("owner") == who else None, r)
        session.last = receipts.write("plan.adopt_all", who, f"every step of {b['name'] if b else 'no branch'}", checks, done)
        n = sum(1 for c in checks if c["ok"] and not c.get("left"))
        left = sum(1 for c in checks if c.get("left"))
        session.say(f"{n} step{'s' if n != 1 else ''} adopted together into {(W.plan(b['branch_of']) or {}).get('name', 'your plan')}"
                    + (f"; {left} left in the option, another role's to push" if left else "")
                    + ("; " + next(c["says"] for c in checks if not c["ok"]) if not all(c["ok"] for c in checks) else "") if done
                    else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), done)
        return redirect(url_for("plan.purchasing_question", q=(b or {}).get("run")))

    @bp.post("/purchasing/history")
    def purchasing_history():
        """An act on a plan's History (#444 (c), (e)): go to a step — Undo, Redo, any step or line — or set a reference point."""
        who = who_fn(); f = request.form
        p = _mine(who)
        act = f.get("act") or ""
        checks = [plan_acts.may_work(who, p)]
        done = False
        if all(c["ok"] for c in checks):
            if act == "go":
                to = f.get("id") or ""
                if to == "@root":                              # where the History of a plan kept before the chain begins
                    W.ensure(p["id"])
                    to = W.history(p["id"]).get("root") or ""
                done, said_ = W.go(p["id"], to, who)
                checks.append({"check": "gone to the step", "ok": done, "says": "the plan as it stood there; the steps after it are kept" if done else said_})
            elif act == "mark":
                done, _ = W.set_point(p["id"], f.get("at") or None, f.get("name") or "", f.get("id") or "", who)
                checks.append({"check": "reference point set", "ok": done, "says": (" ".join((f.get("name") or "").split()) or "the reference point") + " — your changes are compared with it from now"})
            else:
                checks.append({"check": "an act on History", "ok": False, "says": f"{act or 'nothing'} is not one"})
        session.last = receipts.write("plan.history", who, f"History of {p['name'] if p else 'no plan'}", checks, done)
        session.say(checks[-1]["says"] if done else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), done)
        return redirect(url_for("plan.purchasing_plans", purchasing=p["id"] if p else None, hfrom=f.get("hfrom") or None) + "#history")

    @bp.post("/purchasing/take_out")
    def purchasing_take_out():
        """Take out, on a step of the plan's History (#430 (h)): one act, one receipt."""
        who = who_fn(); p = _mine(who)
        checks, done, left = plan_acts.take_out(who, p, request.form.get("step") or "")
        session.last = receipts.write("plan.take_out", who, f"a step of {p['name'] if p else 'no plan'}", checks, done)
        session.say(next((c["says"] for c in checks if c["check"] == "put back"), "taken out") if done else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), done)
        return redirect(url_for("plan.purchasing_plans", purchasing=p["id"] if p else None) + "#history")

    @bp.post("/purchasing/fork")
    def purchasing_fork():
        """Fork, on My plan, a scenario or a branch (#431 (d)): one act, one receipt — a scenario of the person's, whole."""
        who = who_fn(); src = W.plan(request.form.get("plan"))
        checks, done, p = plan_acts.fork(who, src, (request.form.get("name") or "").strip(), request.form.get("held") or None)
        session.last = receipts.write("plan.fork", who, f"a fork of {src['name'] if src else 'no plan'}", checks, done)
        session.say(f"{p['name']} forked from {src['name']} — a scenario of yours" if done else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), done)
        if not done and src and src.get("branch_of"):
            return redirect(url_for("plan.purchasing_question", q=src.get("run")))
        return redirect(url_for("plan.purchasing_plans", purchasing=p["id"] if done else None))

    @bp.post("/purchasing/remove")
    def purchasing_remove():
        """Remove, on a scenario or a branch (#432 (a), (b), (h)): one act, one receipt — a line for each plan that went."""
        who = who_fn(); p = W.plan(request.form.get("plan")); back = request.form.get("back") or ""
        checks, done = plan_acts.remove(who, p)
        session.last = receipts.write("plan.remove", who, f"{p['name'] if p else 'no plan'} removed", checks, done)
        gone = [c["says"].split(":")[0] for c in checks if c["check"].startswith("removed")]
        session.say(("removed: " + "; ".join(gone) + " — nothing brings it back") if done else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), done)
        if back and any(x["id"] == back for x in questions.asked_by(who)):
            return redirect(url_for("plan.purchasing_question", q=back))
        return redirect(url_for("plan.purchasing_plans"))

    @bp.post("/purchasing/remove_all")
    def purchasing_remove_all():
        """Remove all scenarios and branches (#432 (e)): one act, one receipt — My plan left as it stands."""
        who = who_fn()
        checks, done = plan_acts.remove_all(who)
        session.last = receipts.write("plan.remove_all", who, "every scenario and branch", checks, done)
        n = sum(1 for c in checks if c["check"].startswith("removed"))
        session.say(f"removed {n} plan{'s' if n != 1 else ''} — My plan stands as it was" if done else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), done)
        return redirect(url_for("plan.purchasing_plans"))

    @bp.post("/purchasing/swap")
    def purchasing_swap():
        """Swap in, on a scenario (#431 (e)): one act, one receipt — it is named My plan, and the plan it replaces a scenario."""
        who = who_fn(); p = W.plan(request.form.get("plan"))
        checks, done = plan_acts.swap(who, p)
        session.last = receipts.write("plan.swap", who, f"{p['name'] if p else 'no plan'} swapped in", checks, done)
        session.say(next(c["says"] for c in checks if c["check"] == "swapped") if done else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), done)
        return redirect(url_for("plan.purchasing_plans", purchasing=p["id"] if done else None))

    def _refused(who: str) -> str | None:
        """A purchasing plan is kept, refreshed and sent by whoever prepares one of the facts it holds (DEC-20261208-01; ambiguity #297)."""
        c = reads.entering(who, PLAN_FACTS)
        return None if c["ok"] else c["says"]

    @bp.post("/purchasing/agent")
    def purchasing_agent():
        """An agent invoked on a plan of the person's own (#426 (f); #434 (h)): the ask checks, records the question as being
        answered, starts the run behind the page and returns — to the question's review, which draws itself again while the
        run goes. The receipt is the run's, written when it ends; an ask refused has its own. The question asked is the
        person's own and is not on the receipt; it is kept beside their plans (#428)."""
        who = who_fn()
        ticks = [x.partition("::") for x in request.form.getlist("gap")]
        of = {pid for pid, _, _ in ticks}
        p = W.plan(next(iter(of))) if len(of) == 1 else None
        p = p if p and W.may_open(who, p) and not p.get("branch_of") else None
        if not ticks:                                     # no gap, no question (#455 (c))
            checks, run_id = [{"check": "a gap named", "ok": False, "says": "a question starts from a gap of your plan — tick one"}], None
        elif len(of) > 1:                                 # a question is of one plan (#455 (d))
            checks, run_id = [{"check": "one plan", "ok": False, "says": "the gaps ticked are of more than one plan — a question is of one plan"}], None
        else:
            checks, run_id = agent.ask(who, p, [k for _, _, k in ticks], request.form.get("question") or "")
        if not run_id:
            session.last = receipts.write("agent.run", who, f"{(agent.offered(who) or {}).get('principal', 'an agent')} on {p['name'] if p else 'no plan'}", checks, False)
            session.say("refused: " + "; ".join(x["says"] for x in checks if not x["ok"]), False)
            return redirect(url_for("plan.purchasing_plans", purchasing=p["id"] if p else None) + "#gaps")
        session.say(next(c["says"] for c in checks if c["check"] == "started") + " — its branches appear here as they are made", True)
        return redirect(url_for("plan.purchasing_question", q=run_id))

    @bp.post("/purchasing/agent/stop")
    def purchasing_agent_stop():
        """Stop, on a question being answered (#434 (h)): the run ends after what is in flight; what it made stands. Its receipt
        is the run's, written when it ends."""
        who = who_fn(); run_id = request.form.get("q") or ""
        ok = agent.stop(who, run_id)
        session.say("stopping — it ends after what is in flight; what it made stands" if ok else "refused: nothing of yours is being answered under that question", ok)
        return redirect(url_for("plan.purchasing_question", q=run_id) if ok else url_for("plan.purchasing_plans") + "#questions")

    @bp.post("/purchasing/new")
    def purchasing_new():
        who = who_fn(); f = request.form
        name = (f.get("name") or "").strip()
        covers = f.get("covers") or "ALL"
        plants = W.key_plants() if covers == "ALL" else [covers] if covers in W.key_plants() else []
        checks, made, p = plan_acts.start(who, who, name, f.get("source") or "", plants, f.get("start_from") or None, role=f.get("role") or None)     # one checked act (#426 (d))
        if not made:
            session.say("refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), False)
            return redirect(url_for("plan.purchasing_plans") + "#new")
        receipts.act("purchasing.plan.make", who, p["name"], True, f"made {p['name']}{' from ' + p['made_from'] if p.get('made_from') else ''}: actuals to {p['actuals_to']}, through {p['through']}, for {', '.join(plants)}")
        session.say(f"{p['name']} made — consumption copied from {reads.plan_codes().get(f.get('source'), (f.get('source'),) * 2)[1]}", True)
        return redirect(url_for("plan.material_purchases", purchasing=p["id"]))

    @bp.post("/purchasing/take")
    def purchasing_take():
        who = who_fn(); p = _mine(who)
        plant, source = request.form.get("plant") or "", request.form.get("source") or ""
        try:
            if _refused(who) or not p:
                raise ValueError(_refused(who) or "no plan of yours is chosen")
            c = W.change(p["id"], plant, source, who)
            session.say(f"{p['name']} reads a copy of {plant}'s consumption from {reads.plan_codes().get(source, (source,) * 2)[1]}, taken {when(c['taken_at'])}", True)
        except ValueError as e:
            session.say(f"refused: {e}", False)
        return redirect(url_for("plan.purchasing_plans") + "#chosen")

    @bp.post("/purchasing/ask")
    def purchasing_ask():
        """A copy asked for (by request): a plant's consumption, of the holders of the right of the stage it comes from."""
        who = who_fn(); p = _mine(who)
        try:
            if _refused(who) or not p:
                raise ValueError(_refused(who) or "no plan of yours is chosen")
            r = W.ask(p, request.form.get("plant") or "", who, (request.form.get("message") or "").strip())
            receipts.act("purchasing.ask", who, r["id"], True, f"asked {r['stage_name']} for {r['plant']}'s consumption for {p['name']}")
            session.say("request sent — you will see the answer here under Asked for", True)
        except ValueError as e:
            session.say(f"refused: {e}", False)
        return redirect(url_for("plan.purchasing_plans") + "#chosen")

    @bp.post("/purchasing/answer")
    def purchasing_answer():
        """A request answered by one who holds the right it was asked of: one copy shared, or declined."""
        who = who_fn(); f = request.form
        r = W.request(f.get("request"))
        try:
            if not r or not roles.may(who, r["verb"]):
                raise ValueError(f"{who} was not asked" if r else "no such request")
            share = f.get("do") == "share"
            W.answer(r["id"], who, f.get("source") if share else None, (f.get("says") or "").strip())
            receipts.act("purchasing.answer", who, r["id"], True, f"{'shared a copy from ' + (f.get('source') or '') if share else 'declined'} for {r['by']}")
            session.say(f"{'one copy shared with' if share else 'declined for'} {r['by']}", True)
        except ValueError as e:
            session.say(f"refused: {e}", False)
        return redirect(url_for("plan.purchasing_plans") + "#asked")

    @bp.post("/purchasing/take_shared")
    def purchasing_take_shared():
        who = who_fn(); p = _mine(who)
        try:
            if _refused(who) or not p:
                raise ValueError(_refused(who) or "no plan of yours is chosen")
            c = W.take_shared(p["id"], request.form.get("request") or "", who)
            session.say(f"{p['name']} reads the copy shared by {c['shared_by']} for {c['plant']}", True)
        except ValueError as e:
            session.say(f"refused: {e}", False)
        return redirect(url_for("plan.purchasing_plans") + "#chosen")

    @bp.post("/purchasing/across")
    def purchasing_across():
        """The pull that crosses a roll (#473): one act, one receipt — what was taken, what was left behind, the plan stood on."""
        who = who_fn(); p = _mine(who)
        checks, done, r = plan_acts.pull_across(who, p, request.form.get("seen"))
        session.last = receipts.write("purchasing.pull_across", who, f"{p['name']} across the roll" if p else "no plan", checks, done)
        n = len(r["left"]) if r else 0
        session.say(f"{p['name']} stands on {r['to_name']}" + (f"; {n} entr{'ies' if n != 1 else 'y'} left behind, on the step before in its History" if n else "") if done
                    else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), done)
        return redirect(url_for("plan.purchasing_plans", purchasing=p["id"] if p else None) + ("#chosen" if done else "#across"))

    @bp.post("/purchasing/refresh")
    def purchasing_refresh():
        who = who_fn(); p = _mine(who)
        try:
            if _refused(who) or not p:
                raise ValueError(_refused(who) or "no plan of yours is chosen")
            n = len(W.refresh(p["id"], who)) - 1
            took = W.take_pushed_changed(p, who)            # another role's figures pushed again since they were taken (#450 (f))
            session.say(f"{p['name']}: a new copy of the structures and of {n} plant{'s' if n != 1 else ''}' consumption" + (f"; {W.pushed_said(took)}" if took else ""), True)
        except ValueError as e:
            session.say(f"refused: {e}", False)
        return redirect(url_for("plan.purchasing_plans") + "#chosen")

    @bp.post("/purchasing/refresh_one")
    def purchasing_refresh_one():
        """One dependency taken again: a plant's consumption, or one part of the structures (ambiguity #311)."""
        who = who_fn(); p = _mine(who); f = request.form
        try:
            if _refused(who) or not p:
                raise ValueError(_refused(who) or "no plan of yours is chosen")
            if f.get("what") == "pushed":                    # another role's pushed figure, a fact at a place (#450 (f))
                session.say(f"{p['name']}: " + W.take_pushed(p, f.get("fact") or "", f.get("plant") or "", who)["says"], True)
                return redirect(url_for("plan.purchasing_plans") + "#dependencies")
            said = W.refresh_one(p["id"], f.get("what") or "", who, f.get("plant") or None)
            session.say(f"{p['name']}: a new copy of {said}", True)
        except ValueError as e:
            session.say(f"refused: {e}", False)
        return redirect(url_for("plan.purchasing_plans") + "#dependencies")

    def _not_pushed(who: str, p: dict) -> str:
        """Why the last push of this plan was refused, said where it was pressed: the page opens there, past the message at its head."""
        x = session.last if isinstance(session.last, dict) else {}
        if x.get("act") != "purchase.send" or x.get("placed") or x.get("by") != who or not str(x.get("subject") or "").startswith(f"a copy of {p['name']} ("):
            return ""
        return "; ".join(c["says"] for c in x.get("checks") or [] if not c["ok"])

    def _sent(who: str, into: str, checks: list, placed: bool, copy: dict, what: str):
        checks = [reads.entering(who, PLAN_FACTS)] + checks
        placed = placed and not _refused(who)
        session.last = receipts.write("purchase.send", who, what, checks, placed)
        name = reads.plan_codes().get(into, (into, into))[1]
        if overrides.released(who, "purchase", session, f"{what} stands in {name}, replacing whatever stood there", placed):
            return redirect(url_for("plan.run"))
        if not placed:
            session.say("refused: " + "; ".join(x["says"] for x in checks if not x["ok"]), False)
        return redirect(url_for("plan.purchasing_plans", view=into if placed else None) + ("#standing" if placed else "#send"))

    @bp.post("/purchasing/send")
    def purchasing_send():
        """The chosen plan's receipts, as they stand, sent into an IBP plan: they replace what stood there for purchasing."""
        who = who_fn(); p = _mine(who); into = request.form.get("into") or ""
        if not p or _refused(who):
            session.say("refused: " + (_refused(who) or "no plan of yours is chosen"), False)
            return redirect(url_for("plan.purchasing_plans"))
        pick = [tuple(x.split("|", 1)) for x in request.form.getlist("piece")] if request.form.get("picking") else None
        checks, placed, copy = W.send(into, W.typed(p["id"]), p["name"], who, p, note=(request.form.get("note") or "").strip(), pick=pick)
        return _sent(who, into, checks, placed, copy, f"a copy of {p['name']} ({len(copy['receipts'])} receipt{'' if len(copy['receipts']) == 1 else 's'})")

    @bp.post("/purchasing/sheet")
    def purchasing_sheet():
        """Receipts from a spreadsheet: the same checks, and they replace what stood there the same way."""
        who = who_fn(); into = request.form.get("into") or ""
        fs = request.files.get("sheet")
        rows = W.read_sheet(fs.read().decode("utf-8-sig")) if fs else []
        if _refused(who):
            session.say("refused: " + _refused(who), False)
            return redirect(url_for("plan.purchasing_plans"))
        checks, placed, copy = W.send(into, rows, "a spreadsheet", who, note=(request.form.get("note") or "").strip())
        return _sent(who, into, checks, placed, copy, f"a spreadsheet ({len(copy['receipts'])} receipt{'' if len(copy['receipts']) == 1 else 's'})")
