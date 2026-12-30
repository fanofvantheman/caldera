"""Cost pools (DEC-20261116-03): the short set of pools the cost of a case is made of, each in one of the four components,
and the map of the plan's cost centre × account onto them — kept on this page by whoever keeps the cost centre map, each
rule set or removed an act (`reg_cost_pool_rule`), the latest per key standing. Every cell carrying a cost resolves to a
pool or to *not in cost of goods*; a cell with no rule is marked here and waits on the worklist until a rule reaches it.
The pool declares the component; a schedule line whose driver disagrees is marked, never a second answer.
The same map says the statement line a cost is on (ambiguity #420 (β)): a cell in a pool reaches cost of goods sold through the
cost of a case; a cell the pools put outside cost of goods is asked its line by the most specific rule naming one, and with
none waits on the same worklist. The Statement lines page lists the plan's lines and what of the ledgers is on each.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import datetime as dt

from chassis import receipts
from chassis.landing import LogLanding
from chassis.warehouse import Busy, q
from flask import redirect, request, url_for

from . import figures, one_table
from .costs import pay_withheld, planning_cost_centres, rolling_year
from .figures import Filter, Measure
from .words import said

VERB = "register.cost_centre_map.maintain"
RULE_COLUMNS = ["act_id", "action", "entity_code", "cost_centre_code", "account_code", "pool_code", "statement_line", "set_by", "set_at", "reason"]
RULES = LogLanding("plan", "reg_cost_pool_rule", RULE_COLUMNS)
COMPONENTS = [("material", "Material"), ("labour", "Labour"), ("variable_overhead", "Variable overhead"), ("fixed_overhead", "Fixed overhead"), (None, "Not in cost of goods")]

POOLS = """<h1>Cost pools<small>{{ version|plan }} · the kinds of cost a case is made of, each in one of the four components — where a rate is set and read</small></h1>
{{ grid_choice(g) }}
{{ grid_table(g) }}
<p class="hint">A row is a pool at a plant; its name's line says its component, how it reaches a case and how many cells of the map are in it. <b>Per case</b>: the pool's cost in a case made at the plant in the period, weighted by the period's cases. <b>Cost</b>: for an overhead pool, its schedule lines at the plant in the period — indirect labour less the direct labour the routes' crews take for the plan's cases; for material and direct labour, the cases planned at the plant × their cost per case. A variable pool's per case is its lines' rates per case made; a fixed pool's is its cost for the year ÷ the planned cases at the plant, both set on the business plan of the year and held on every plan of it. The year is its plan periods: cost summed; a per-case figure is not added. The cost centre stops at the map: from here on a rate is a pool's at a plant. <a href="{{ url_for('plan.cost_pool_map') }}">The map</a> says which cost centre × GL account is in which pool, and which statement line a cost outside cost of goods is on.</p>
<p class="hint">{% for pl, sh in other_share %}Other factory is {{ '{:.1%}'.format(sh) }} of fixed overhead at {{ pl }}{{ '; ' if not loop.last else '.' }}{% endfor %} A catch-all that grows is a rule to write. Not in cost of goods over the plan: {{ money0(not_cogs) }}.</p>
{% if waiting %}<p class="hint"><b>{{ waiting }}</b> cell{{ '' if waiting == 1 else 's' }} carrying a cost the map leaves unanswered — in no pool, or not in cost of goods and on no statement line — <a href="{{ url_for('plan.cost_pool_map') }}#unmapped">set a rule for each</a>.</p>{% endif %}
{{ grid_style() }}"""

MAP = """<h1>The map<small>{{ version|plan }} · the plan's cost centre × GL account onto the cost pools and the statement lines · the cost over its {{ n_sched }} planned periods{% if pool %} · {{ pool_name }} only{% endif %}</small></h1>
<form class="toolbar" method="get">{{ context_fields() }}{% if pool %}<input type="hidden" name="pool" value="{{ pool }}">{% endif %}<label>each cell shows<select name="show" onchange="this.form.submit()"><option value="">its cost pool</option><option value="line" {{ 'selected' if show == 'line' }}>its statement line</option></select></label></form>
<p class="hint">A rule says the pool a cell is in, the statement line it is on, or both; each is answered by the most specific rule that says it: a cost centre × GL account rule, then a cost centre whatever the GL account, then a GL account whatever the cost centre; a rule naming the entity before one that does not. Whether a cost is in cost of goods is asked first, of its pool: a cost in a pool reaches cost of goods sold through the cost of a case — shown under it, never added to it. A cost not in cost of goods is asked its statement line. {% if may %}You keep the map: a rule set or removed is in force after the next run.{% else %}The map is kept by {{ holders|join(', ') or 'nobody yet' }}.{% endif %}{% if pool %} <a href="{{ url_for('plan.cost_pool_map', pool=None, show=show or None) }}">Every pool</a>.{% endif %}</p>
<div class="cards"><div class="card stat"><b>{{ counts.cells }}</b><span>cells carrying a cost</span></div><div class="card stat"><b>{{ counts.in_cogs }}</b><span>in a pool of cost of goods</span></div>
<div class="card stat"><b>{{ counts.on_line }}</b><span>not in cost of goods, on a statement line</span></div>
<div class="card stat"><b>{{ counts.unmapped }}</b><span>in no pool{% if counts.unmapped %} — marked ✕{% endif %}</span></div><div class="card stat"><b>{{ counts.no_line }}</b><span>on no statement line{% if counts.no_line %} — marked ✕{% endif %}</span></div><div class="card stat"><b>{{ counts.disagree }}</b><span>whose driver disagrees with the pool{% if counts.disagree %} — marked ▲{% endif %}</span></div></div>
<div style="overflow-x:auto"><table class="poolmap"><thead><tr><th>{{ dim('cost_centre', 'cost centre') }}</th><th>{{ dim('site', 'plant') }}</th>{% for a in accounts %}<th class="n" title="{{ a.account_name }}">{{ a.account_code }}<br><span class="small">{{ a.account_name }}</span></th>{% endfor %}</tr></thead><tbody>
{% for r in rows %}<tr class="{{ 'out' if r.all_out }}"><td style="white-space:nowrap">{{ r.cost_centre_name }} <span class="small muted">{{ r.cost_centre_code }}{% if r.entity_code %} · {{ r.entity_code }}{% endif %}</span></td><td class="small">{{ r.plant_name or '' }}</td>
{% for a in accounts %}{% set c = r.cells.get(a.account_code) %}{% set bad = c and (c.unmapped or (show == 'line' and c.no_line)) %}<td class="n small {{ 'none' if bad }}{{ ' dis' if c and c.driver_disagrees and show != 'line' }}{{ ' dim' if c and pool and c.pool_code != pool }}{{ ' cogs' if c and show == 'line' and c.line_by == 'pool' }}">{% if c %}<span class="pool" title="{{ c.why }}">{% if c.unmapped %}✕ no pool{% elif show == 'line' %}{% if c.no_line %}✕ on no statement line{% else %}{{ c.line_name }}{% endif %}{% else %}{{ c.pool_name }}{% if c.driver_disagrees %} ▲{% endif %}{% endif %}</span><br>{{ c.shown }}{% endif %}</td>{% endfor %}</tr>{% endfor %}
</tbody></table></div>
<p class="hint">Amounts are this plan's schedule over its planned periods; a cell carried only in the ledgers' actuals shows the last twelve closed periods' actuals, in italics. {% if show == 'line' %}Shown faint: cost of goods sold reached through the cost of a case. ✕: a cost not in cost of goods that no rule puts on a statement line — a reading by statement line shows it apart until a rule reaches it.{% else %}▲: the pool's component and the line's driver disagree — a variable pool whose line is not driven by cases made at the plant, or a fixed pool whose line is; the pool decides, the driver is the check.{% endif %} Hover a cell for the rules that reach it.{% if withheld %} Labour in the cost centres planned by name is individual pay and is not shown here.{% endif %}</p>
{% if unmapped %}<h2 id="unmapped">Waiting on the map<span class="count">{{ unmapped|length }} · a cost the plan cannot place — set a rule for each</span></h2>
<table><thead><tr><th>{{ dim('cost_centre', 'cost centre') }}</th><th>{{ dim('gl_account', 'GL account') }}</th><th>{{ dim('entity', 'entity') }}</th><th>Waiting for</th><th>Driver</th></tr></thead><tbody>{% for u in unmapped %}<tr><td>{{ u.cost_centre_name }} <span class="small muted">{{ u.cost_centre_code }}</span></td><td>{{ u.account_code }} {{ u.account_name }}</td><td>{{ u.entity_code }}</td><td>{{ 'a cost pool' if u.waiting_for == 'pool' else 'a statement line' }}</td><td class="small">{{ u.drivers or 'actuals only' }}</td></tr>{% endfor %}</tbody></table>{% endif %}
{% if may %}<h2 id="rule">Set a rule<span class="count">the pool a cost centre × GL account is in, the statement line it is on, or both — leave either blank for any</span></h2>
<form class="entry" method="post" action="{{ url_for('plan.cost_pool_rule') }}">
<label>entity<select name="entity_code"><option value="">any</option>{% for e in entities %}<option value="{{ e.entity_code }}">{{ e.entity_name }}</option>{% endfor %}</select></label>
<label>cost centre<select name="cost_centre_code"><option value="">any</option>{% for c in centres %}<option value="{{ c.cost_centre_code }}">{{ c.cost_centre_name }} · {{ c.cost_centre_code }}</option>{% endfor %}</select></label>
<label>GL account<select name="account_code"><option value="">any</option>{% for a in all_accounts %}<option value="{{ a.account_code }}">{{ a.account_code }} {{ a.account_name }}</option>{% endfor %}</select></label>
<label>pool<select name="pool_code"><option value="">— none</option>{% for comp, label in components %}<optgroup label="{{ label }}">{% for pl in pools_by[comp] if pl.component != 'labour' %}<option value="{{ pl.pool_code }}">{{ pl.pool_name }}</option>{% endfor %}</optgroup>{% endfor %}</select></label>
<label>statement line<select name="statement_line"><option value="">— none</option>{% for sec, ls in line_options %}<optgroup label="{{ sec }}">{% for l in ls %}<option value="{{ l.statement_line }}">{{ l.line_name }}</option>{% endfor %}</optgroup>{% endfor %}</select></label>
<label class="wide">why<input name="reason" required placeholder="what the rule is for"></label>
<div class="actions"><button class="primary">Set the rule</button><span class="hint">by {{ who }} — in force after the next run. A rule replaces the one on its key whole; neither a pool nor a line removes it. Cost of goods sold is not offered: the pools answer for it.</span></div></form>{% endif %}
<h2>Rules in force<span class="count">{{ rules|length }} · the latest act per key</span></h2>
<table><thead><tr><th>{{ dim('entity', 'entity') }}</th><th>{{ dim('cost_centre', 'cost centre') }}</th><th>{{ dim('gl_account', 'GL account') }}</th><th>Pool</th><th>Statement line</th><th>Why</th><th>Set by</th><th>When</th></tr></thead><tbody>
{% for r in rules %}<tr><td>{{ r.entity_code or 'any' }}</td><td>{{ r.cost_centre_code or 'any' }}</td><td>{{ r.account_code or 'any' }}</td><td>{{ r.pool_name or r.pool_code or '' }}</td><td>{{ r.line_name or r.statement_line or '' }}</td><td class="small">{{ r.reason or '' }}</td><td class="small">{{ r.set_by }}</td><td class="small">{{ r.set_at|shown }}</td></tr>{% endfor %}</tbody></table>
{% if last %}<h2>Receipt</h2><table><thead><tr><th>Check</th><th></th><th>Says</th></tr></thead><tbody>
{% for c in last.checks %}<tr><td>{{ c.check }}</td><td class="{{ 'ok' if c.ok else 'no' }}">{{ '✓' if c.ok else ('!' if c.flag else '✕') }}</td><td>{{ c.says }}</td></tr>{% endfor %}</tbody></table>{% endif %}
<style>table.poolmap td{vertical-align:top}table.poolmap td .pool{font-size:.72rem;color:var(--muted)}table.poolmap td.none .pool{color:var(--bad,#a33);font-weight:600}
table.poolmap td.dis .pool{color:var(--warn,#a60);font-weight:600}table.poolmap td.dim{opacity:.35}table.poolmap td.cogs{opacity:.55}table.poolmap tr.out td{color:var(--muted)}</style>"""

LINES = """<h1>Statement lines<small>where a cost lands on the statement — the plan's lines, each laid out under one section, with the cells of the map on it and their last twelve closed periods' actuals ({{ year[0] }}–{{ year[-1] }})</small></h1>
<p class="hint">The lines are the plan's and do not change by business: what a margin or a profit is struck over them is the business's own. A cost reaches a line through <a href="{{ url_for('plan.cost_pool_map', show='line') }}">the map</a>: in a cost pool, cost of goods sold through the cost of a case; outside cost of goods, the line the most specific rule names. A figure the plan works from operations — sales, the cost of goods, freight planned — reaches its line by what it is.</p>
""" + one_table.BAR + """
<table><thead><tr><th>Statement line</th><th>Laid out under</th><th>Normal balance</th><th>Statement</th><th>Meaning</th><th class="n">Cells of the map</th><th class="n">Last twelve closed periods</th></tr></thead><tbody>
{% for l in rows %}<tr class="{{ 'off' if l.apart }}"><td>{{ l.line_name }}{% if l.apart %} <a class="small" href="{{ url_for('plan.cost_pool_map', show='line') }}#unmapped">set a rule</a>{% endif %}</td><td>{{ l.section_name or '' }}</td><td>{{ l.normal_balance or '' }}</td><td class="small">{{ l.statement or '' }}</td><td class="small">{{ l.says or '' }}</td>
<td class="n">{{ l.cells or '' }}</td><td class="n">{{ l.year|aud if l.year else '' }}</td></tr>{% endfor %}</tbody></table>
<p class="hint">Cost of goods sold's actuals are the spend in the cost pools, which the cost of a case is worked from: shown under the line, not the line's figure. A line with no cell has no cost of the ledgers on it yet. The balance sheet is a section with no statement line of its own.{% if withheld %} Labour in the cost centres planned by name is individual pay and is left out of these figures.{% endif %}</p>"""

MACRO = """{% macro money(x) %}{{ '' if x is none else '{:,.2f}'.format(x) }}{% endmacro %}{% macro money0(x) %}{{ '' if x is none else '{:,.0f}'.format(x) }}{% endmacro %}"""


def pools() -> list[dict]:
    return q("select * from dims.ref_cost_pool order by sort_order")


def statement_lines() -> list[dict]:
    """The plan's statement lines in the statement's order, each with the section it is laid out under (ambiguity #420 (α))."""
    return q("""select s.*, p.line_name as section_name, p.ord as section_ord from dims.ref_statement_line s
                left join dims.ref_pnl_line p on p.pnl_line = s.pnl_line order by s.ord""")


def line_options(lines: list[dict]) -> list[tuple[str, list[dict]]]:
    """The lines a rule may name, grouped by their section: every line but cost of goods sold, which the pools answer for."""
    out: dict = {}
    for l in lines:
        if l["statement_line"] != "cost_of_goods_sold":
            out.setdefault(l["section_name"] or l["pnl_line"], []).append(l)
    return list(out.items())


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    from . import reads

    def version_of() -> str:
        return ctx_fn().get("version") or reads.default_version()

    @bp.get("/costs/pools")
    def cost_pools():
        try:
            version = version_of()
            plants = [{"code": r["node_code"], "name": r["node_name"]} for r in q(
                "select distinct n.node_code, n.node_name from dims.dim_node n join plan.ref_cost_centre_plant c on c.plant_code = n.node_code order by 1")]
            ps = pools()
            cells = {r["pool_code"]: r["n"] for r in q("select pool_code, count(*) n from plan.cost_pool_cell where pool_code is not null group by 1")}
            by: dict = {}                                 # (pool, plant) → period → {cost, per_case}
            # overheads: the pool's cost at the plant in the period, from the schedule (DEC-20261119-05: by period)
            for r in q("""select plant_code, pool_code, period, sum(case when component = 'variable_overhead' then lines_amount else amount end) as "cost"
                          from plan.cost_pool_rate where version_id = ? group by all""", version):
                by.setdefault((r["pool_code"], r["plant_code"]), {}).setdefault(r["period"], {})["cost"] = r["cost"]
            cases = """(select material_code, period, sum(cases) c from plan.demand_financialised where version_id = ? group by all)"""
            for r in q(f"""select s.plant_code, s.pool_code, s.component, s.period, sum(s.per_case * d.c) / nullif(sum(d.c), 0) per_case, sum(s.per_case * d.c) as "cost"
                           from plan.planned_unit_cost_pool s join {cases} d using (material_code, period)
                           where s.version_id = ? group by all""", version, version):
                f = by.setdefault((r["pool_code"], r["plant_code"]), {}).setdefault(r["period"], {})
                f["per_case"] = r["per_case"]
                if r["component"] in ("material", "labour"):  # no schedule line: the plan's cases × the cost per case
                    f["cost"] = r["cost"]
            comp_name = dict(COMPONENTS)
            pname = {p["code"]: p["name"] for p in plants}
            reach = {"material": "read from the input", "labour": "read from the route"}
            rows = [{"code": f"{pl['pool_code']}~{p['code']}", "label": pl["pool_name"], "lvl": None,
                     "level": " · ".join(x for x in [comp_name.get(pl["component"], ""), p["name"], pl.get("reaches") or "",
                                                     f"{cells[pl['pool_code']]} cells" if cells.get(pl["pool_code"]) else reach.get(pl["component"], "")] if x),
                     "attrs": {"component": pl["component"], "plant": p["code"]}, "by": by[(pl["pool_code"], p["code"])]}
                    for pl in ps if pl["component"] for p in plants if (pl["pool_code"], p["code"]) in by]
            measures = [Measure("per_case", "per case", shown="price", year=None, total=False), Measure("cost", "cost", shown="money")]
            filters = [Filter("component", "component", tuple((c, l) for c, l in COMPONENTS if c and any(r["attrs"]["component"] == c for r in rows))),
                       Filter("plant", "plant", tuple((p["code"], p["name"]) for p in plants))]
            g = figures.table("pools", rows, measures, "per_case", figures.columns(reads.version_periods(version), actuals=False, quarters=False),
                              row_head="Pool at a plant", filters=filters, total="Every pool", year_says="plan periods", empty="No pool carries a cost on this plan.")
            fixed = {p: sum((f.get("cost") or 0) for (pc, pl), per in by.items() if pl == p for f in per.values()
                            if next((x["component"] for x in ps if x["pool_code"] == pc), None) == "fixed_overhead") for p in pname}
            other = {p: sum((f.get("cost") or 0) for f in (by.get(("OTHER_FACTORY", p)) or {}).values()) for p in pname}
            other_share = [(pname[p], other[p] / fixed[p]) for p in pname if fixed.get(p)]
            not_cogs = q("""select sum(s.amount) a from plan.opex_schedule s join plan.cost_pool_cell c using (entity_code, cost_centre_code, account_code)
                            where s.version_id = ? and c.pool_code = 'NOT_COGS'""", version)[0]["a"]
            waiting = q("select count(*) n from plan.worklist_cost_pool_unmapped")[0]["n"]
            return page(figures.MACROS + MACRO + POOLS, title="Cost pools", active="pools_set", width="none", version=version, g=g,
                        other_share=other_share, not_cogs=not_cogs, waiting=waiting)
        except Busy as e:
            return busy("Cost pools", e)

    @bp.get("/costs/pool_map")
    def cost_pool_map():
        try:
            who = who_fn(); version = version_of()
            pool = request.args.get("pool") or ""
            show = "line" if request.args.get("show") == "line" else ""
            ps = pools(); names = {p["pool_code"]: p["pool_name"] for p in ps}
            lines = statement_lines(); line_names = {l["statement_line"]: l["line_name"] for l in lines}
            cond, named = pay_withheld(roles, who)
            labour = {r["account_code"] for r in q("select account_code from dims.dim_gl_account where is_labour")}
            cells = q("""select c.*, coalesce(cc.cost_centre_name, c.cost_centre_code) cost_centre_name from plan.cost_pool_cell c
                         left join plan.planning_cost_centre cc on cc.cost_centre_code = c.cost_centre_code""")
            amounts = {(r["entity_code"], r["cost_centre_code"], r["account_code"]): r["a"] for r in q(
                "select entity_code, cost_centre_code, account_code, sum(amount) a from plan.opex_schedule where version_id = ? group by all", version)}
            year = [r["period"] for r in q("select period from dims.dim_period where period_state = 'CLOSED' order by period desc limit 12")]
            actual = {}
            if year:
                ph = ",".join("?" * len(year))
                actual = {(r["entity_code"], r["cost_centre_code"], r["account_code"]): r["a"] for r in q(
                    f"select entity_code, cost_centre_code, account_code, sum(amount) a from plan.cost_actual where state = 'mapped' and period in ({ph}) group by all", *year)}
            plant_names = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
            accounts = sorted({c["account_code"] for c in cells})
            acct_names = {r["account_code"]: r["account_name"] for r in q("select account_code, account_name from dims.dim_gl_account")}
            rows: dict = {}
            for c in cells:
                key = (c["cost_centre_code"], c["entity_code"])
                r = rows.setdefault(key, {"cost_centre_code": c["cost_centre_code"], "cost_centre_name": c["cost_centre_name"], "entity_code": c["entity_code"],
                                          "plant_name": plant_names.get(c["plant_code"]) if c["plant_code"] else "", "cells": {}, "all_out": True})
                k = (c["entity_code"], c["cost_centre_code"], c["account_code"])
                hide = c["cost_centre_code"] in named and c["account_code"] in labour
                if k in amounts:
                    shown = "" if hide else f"{amounts[k]:,.0f}"
                elif k in actual:
                    shown = "" if hide else f"<i>{actual[k]:,.0f}</i>"
                else:
                    shown = ""
                if c["unmapped"]:
                    why = "no rule puts this cell in a pool"
                else:
                    rule = " × ".join(x for x in [c["rule_cost_centre"] or "", c["rule_account"] or ""] if x) or "?"
                    why = f"{c['pool_name']} by the rule {rule}{' for ' + c['entity_code'] if c['rule_names_entity'] else ''}" + (f" · driver: {c['drivers']}" if c["drivers"] else "")
                    if c["line_by"] == "pool":
                        why += " · cost of goods sold, through the cost of a case"
                    elif c["line_by"] == "rule":
                        lrule = " × ".join(x for x in [c["line_rule_cost_centre"] or "", c["line_rule_account"] or ""] if x) or "?"
                        why += f" · {c['line_name']} by the rule {lrule}{' for ' + c['entity_code'] if c['line_rule_names_entity'] else ''}"
                    elif c["no_line"]:
                        why += " · no rule puts it on a statement line"
                r["cells"][c["account_code"]] = {**c, "shown": shown, "why": why}
                r["all_out"] &= c["pool_code"] == "NOT_COGS"
            order = {cc["code"]: i for i, cc in enumerate(planning_cost_centres())}
            shown_rows = sorted(rows.values(), key=lambda r: (r["all_out"], order.get(r["cost_centre_code"], 999), r["entity_code"]))
            if pool:
                shown_rows = [r for r in shown_rows if any(c["pool_code"] == pool for c in r["cells"].values())]
            rules = [{**r, "pool_name": names.get(r["pool_code"]), "line_name": line_names.get(r["statement_line"])}
                     for r in q("select * from plan.cost_pool_map order by tier, cost_centre_code, account_code, entity_code")]
            counts = {"cells": len(cells), "in_cogs": sum(1 for c in cells if c["component"]), "unmapped": sum(1 for c in cells if c["unmapped"]),
                      "on_line": sum(1 for c in cells if c["line_by"] == "rule"), "no_line": sum(1 for c in cells if c["no_line"]),
                      "disagree": sum(1 for c in cells if c["driver_disagrees"])}
            pools_by = {comp: [p for p in ps if p["component"] == comp] for comp, _ in COMPONENTS}
            n_sched = q("select count(distinct period) n from plan.opex_schedule where version_id = ?", version)[0]["n"]
            return page(MACRO + MAP, title="The map", active="pools_map", width="none", version=version, pool=pool, pool_name=names.get(pool, ""), show=show,
                        line_options=line_options(lines),
                        accounts=[{"account_code": a, "account_name": acct_names.get(a, a)} for a in accounts], rows=shown_rows, counts=counts,
                        unmapped=q("select * from plan.worklist_cost_pool_unmapped order by waiting_for, cost_centre_code, account_code"), rules=rules,
                        may=roles.may(who, VERB), holders=reads.holders(VERB), entities=q("select entity_code, entity_name from dims.dim_entity order by 1"),
                        centres=q("select cost_centre_code, cost_centre_name from plan.planning_cost_centre where kind not in ('company', 'function') order by 1"),
                        all_accounts=q("select account_code, account_name from dims.dim_gl_account order by 1"), components=COMPONENTS, pools_by=pools_by,
                        withheld=bool(named), n_sched=n_sched, last=session.last, receipt_acts=("pool",))
        except Busy as e:
            return busy("The map", e)

    @bp.get("/costs/statement_lines")
    def statement_lines_page():
        """The plan's statement lines (ambiguity #420 (α)), one table: each line's section, normal balance, statement and meaning,
        the cells of the map on it and their actuals over the last twelve closed periods; the cells on no line a row apart."""
        try:
            who = who_fn()
            year = rolling_year()
            cond, named = pay_withheld(roles, who)
            lines = statement_lines()
            cells = {r["k"]: r["n"] for r in q("select coalesce(statement_line, '') k, count(*) n from plan.cost_pool_cell where not unmapped group by 1")}
            amounts = {}
            if year:
                amounts = {r["k"]: r["a"] for r in q(f"""select coalesce(c.statement_line, '') k, sum(a.amount) a from plan.cost_actual a
                    join plan.cost_pool_cell c on c.entity_code = a.entity_code and c.cost_centre_code = a.cost_centre_code and c.account_code = a.account_code
                    where a.state = 'mapped' and not c.unmapped and a.period in ({','.join('?' * len(year))})
                    and {cond.replace('is_labour', 'a.is_labour').replace('cost_centre_code,', 'a.cost_centre_code,')} group by 1""", *year)}
            rows = [{**l, "cells": cells.get(l["statement_line"]), "year": amounts.get(l["statement_line"]), "apart": False} for l in lines]
            if cells.get(""):
                rows.append({"line_name": "On no statement line", "cells": cells[""], "year": amounts.get(""), "apart": True})
            return page(LINES, title="Statement lines", active="pools_lines", width="none", year=year or ["", ""], withheld=bool(named),
                        **one_table.pick(rows, [("section_name", "laid out under"), ("normal_balance", "normal balance")], request.args))
        except Busy as e:
            return busy("Statement lines", e)

    @bp.post("/costs/pool_map/rule")
    def cost_pool_rule():
        """A rule set or removed: one act in the map's register. A rule names a pool, a statement line or both (ambiguity #420
        (β)); the rule in force for the key is replaced whole by the latest act; naming neither removes it, and removing a key
        that has no rule is refused. Cost of goods sold is never named as a line: the pools answer for it."""
        f = request.form; who = who_fn()
        e, cc, acct = (f.get("entity_code") or "").strip(), (f.get("cost_centre_code") or "").strip(), (f.get("account_code") or "").strip()
        pool, line, reason = (f.get("pool_code") or "").strip(), (f.get("statement_line") or "").strip(), (f.get("reason") or "").strip()
        may = roles.may(who, VERB)
        known = {p["pool_code"]: p for p in pools()}
        lines = {l["statement_line"]: l for l in statement_lines()}
        existing = q("select * from plan.cost_pool_map where entity_code = ? and cost_centre_code = ? and account_code = ?", e, cc, acct)
        key = " × ".join(x for x in [cc or "any cost centre", acct or "any GL account"]) + (f" for {e}" if e else "")
        settable = pool in known and known[pool]["component"] != "labour"         # material pools take the ledgers' material consumed (DEC-20261117-01 point 6)
        line_ok = line in lines and line != "cost_of_goods_sold"
        removes = not pool and not line

        def was(r: dict) -> str:
            return " and ".join(x for x in [known[r["pool_code"]]["pool_name"] if r.get("pool_code") in known else r.get("pool_code"),
                                             lines[r["statement_line"]]["line_name"] if r.get("statement_line") in lines else r.get("statement_line")] if x)
        checks = [
            {"check": "who may keep the map", "ok": may, "says": f"{who} holds {said(VERB)}" if may else f"{who} does not hold {said(VERB)} — the map is kept by {', '.join(reads.holders(VERB))}"},
            {"check": "a cost centre or a GL account", "ok": bool(cc or acct), "says": key if (cc or acct) else "a rule names a cost centre, a GL account, or both"},
            {"check": "the pool", "ok": settable if pool else True,
             "says": (known[pool]["pool_name"] if settable else f"{pool} is not a pool the map can name — direct labour is read from the route") if pool
                     else "none — the rule says only its statement line" if line else "none"},
            {"check": "the statement line", "ok": line_ok if line else True,
             "says": (lines[line]["line_name"] + " — read where the pools put the cost outside cost of goods" if line_ok
                      else f"{line} is not a statement line a rule can name — cost of goods sold is reached through the cost of a case") if line
                     else "none — the rule says only its pool" if pool else "none"},
            {"check": "the rule it replaces", "ok": bool(existing) if removes else True,
             "says": (f"removes the rule {key} → {was(existing[0])}" if existing else f"there is no rule for {key} to remove") if removes
                     else (f"replaces {was(existing[0])} on this key" if existing else "no rule on this key yet")},
            {"check": "a reason", "ok": bool(reason), "says": reason or "a rule says why"},
        ]
        placed = receipts.judge(checks)
        if placed:
            now = dt.datetime.now()
            RULES.place([{"act_id": f"POOL-{now:%Y%m%d%H%M%S%f}", "action": "remove" if removes else "set", "entity_code": e, "cost_centre_code": cc,
                          "account_code": acct, "pool_code": pool, "statement_line": line, "set_by": who, "set_at": now.isoformat(timespec="seconds"),
                          "reason": reason}], who)
        session.last = receipts.write("pool.rule", who, key, checks, placed)
        now_says = " and ".join(x for x in [known[pool]["pool_name"] if pool in known else "", lines[line]["line_name"] if line in lines else ""] if x)
        session.say((f"{key} → {now_says}" if not removes else f"the rule for {key} removed") + " — in force after the next run" if placed
                    else "rule refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), placed)
        return redirect(url_for("plan.cost_pool_map") + "#rule")
