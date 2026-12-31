"""Planning roles under Admin (DEC-20261124-07): the role architecture, in four steps.

1. **Role types** — the kinds of job: a cardinality (single, or multiple with the dimensions and levels that tell its
   roles apart).
2. **Entitlements** — which role type owns each planning fact: exactly one type prepares a fact, and every other is
   taken to read it.
3. **Roles** — each a role type at one member of its level, with its own number and name.
4. **Assignments** — who fills each role. People change; the role does not.

Each step is a register (plan/reg_role_type, reg_planning_entitlement, reg_planning_role, reg_planning_assignment) read
as a model; what follows — a person's authority over a fact, in a place — is dims.planning_authority, and a right a fact
names is held through it. Registered on the plan's blueprint by `register(...)`, called from `face/__main__.py`.

Each step is read within one planning process (DEC-20261124-08), a selection of the context carried in the address
(`?process=`): the process is set on a fact and on a role type, and an entitlement, a role and an assignment inherit it.

A save places its register and returns (DEC-20261124-10): the screens read the four registers from their files as they
stand — the generated set-up and every act placed since — never from the last run, and a run started in the background
takes them into the rest of the plan. Deleting (DEC-20261124-09) is a row in the same register: a role type whose
cardinality reads `deleted`, a role whose status does, an assignment that ends the day before it begins."""
from __future__ import annotations

import csv
import datetime as dt
import re
import subprocess
import threading
import time

from chassis import CONFIG, receipts
from chassis.landing import LogLanding
from chassis.warehouse import Busy
from flask import jsonify, redirect, request, url_for

from . import figures, session as _session, steady_q as q
from . import reads as _day_of
from .words import dim, said

VERB = "register.roles.maintain"
TYPES = LogLanding("plan", "reg_role_type", ["type_code", "type_name", "purpose", "cardinality", "site_level", "customer_level", "cost_centre_level", "process", "domain", "set_by", "set_on"])
DEFAULT_PROCESS = "ibp"
ENTITLEMENTS = LogLanding("plan", "reg_planning_entitlement", ["fact", "type_code", "level", "set_by", "set_on"])
ACCESS = LogLanding("plan", "reg_fact_access", ["fact", "access", "set_by", "set_on"])      # who sees a fact: open or controlled (ambiguity #364); set on the Fact library
ROLES = LogLanding("plan", "reg_planning_role", ["role_no", "type_code", "role_name", "purpose", "site", "customer", "cost_centre", "status", "set_by", "set_on"])
ASSIGNMENTS = LogLanding("plan", "reg_planning_assignment", ["person", "role_no", "valid_from", "valid_to", "plan", "set_by", "set_on"])
DIMS = (("site", "Site"), ("customer", "Customer"), ("cost_centre", "Cost centre"))
# each dimension's levels: what it is called, and its members
LEVELS = {
    "site": {"plant": ("Plant", "select node_code as code, node_name as name from dims.dim_node where can_make order by 2"),
             "site": ("Any site", "select node_code as code, node_name as name from dims.dim_node order by 2")},
    "customer": {"planning_unit": ("Planning unit", "select distinct planning_unit as code, planning_unit_name as name from dims.dim_account where planning_unit is not null order by 2"),
                 "account": ("Account", "select distinct account_code as code, account_name as name from dims.dim_account order by 2")},
    "cost_centre": {"function": ("Function", "select descendant_code as code, descendant_code as name from dims.dim_organisation_hierarchy where depth = 0 and descendant_level = 'function' order by 1"),
                    "cost_centre": ("Cost centre", "select descendant_code as code, descendant_code as name from dims.dim_organisation_hierarchy where depth = 0 and descendant_is_leaf order by 1")},
}
# the names shown for the dimensions and levels above are the business's, read when a page is drawn (ambiguity #414 (e)): the
# constants are the keys; a role type's level `site` is any site at all, said through the dimension's name
_REGISTER_LEVEL = {("site", "plant"): "plant", ("customer", "planning_unit"): "planning unit", ("customer", "account"): "account",
                   ("cost_centre", "function"): "function", ("cost_centre", "cost_centre"): "cost centre"}


def dims() -> tuple:
    """Each dimension a role type may be told apart by, and its name as shown."""
    return tuple((d, dim(d)) for d, _ in DIMS)


def levels() -> dict:
    """Each such dimension's levels, the name of each as shown, and its members' query."""
    return {d: {lv: (dim(d, _REGISTER_LEVEL[(d, lv)]) if (d, lv) in _REGISTER_LEVEL else f"Any {dim(d).lower()}", sql) for lv, (_, sql) in v.items()}
            for d, v in LEVELS.items()}


STEPS = (("types", "Role types", "the kinds of job", "plan.planning_types"), ("entitlements", "Entitlements", "which type owns each fact", "plan.planning_entitlements"),
         ("roles", "Roles", "each type in a business context", "plan.planning_roles"), ("assignments", "Assignments", "who fills each role", "plan.planning_assignments"))

FLOW = """{% macro flow(on) %}<div class="flow">{% for k, name, says, ep in steps %}{% if not loop.first %}<span class="arrow">→</span>{% endif %}<a href="{{ url_for(ep, process=process) }}" class="{{ 'on' if k == on }}"><span class="step">{{ loop.index }}</span><b>{{ name }}</b><span class="small muted">{{ says }}</span></a>{% endfor %}</div>
{% set fail %}The changes saved are not yet applied to the rest of the plan: the run stopped{{ ' at ' ~ applying.failed if applying.failed }}. What was saved stands, and the next save tries again — <a href="{{ url_for('plan.run') }}">Run and health</a> has the log.{% endset %}
{% if applying.running %}<p class="applying hint" data-applying data-poll="{{ url_for('plan.planning_applying') }}">Applying the changes to the rest of the plan — who may enter what elsewhere follows when it is done.</p>{% elif applying.failed %}<p class="applying hint no">{{ fail }}</p>{% endif %}
<template id="applying-failed">{{ fail }}</template>
<script>(function(){var p=document.querySelector('[data-applying]');if(!p)return;var t=setInterval(function(){fetch(p.dataset.poll).then(function(r){return r.json();}).then(function(j){if(j.running)return;clearInterval(t);if(j.failed){p.innerHTML=document.getElementById('applying-failed').innerHTML.replace(/the run stopped[^.]*\\./,'the run stopped at '+j.failed+'.');p.classList.add('no');}else{p.remove();}}).catch(function(){});},3000);})();</script>
<style>.procs{display:flex;gap:.4rem;align-items:center;margin:0 0 .7rem}.procs a{border:1px solid var(--rule);border-radius:999px;padding:.2rem .8rem;text-decoration:none;color:inherit}.procs a.on{border-color:var(--ink);background:var(--ink);color:var(--paper)}.procs .muted{margin-right:.3rem}
.flow{display:flex;align-items:stretch;gap:.6rem;margin:0 0 1.2rem}.flow a{flex:1;display:flex;flex-direction:column;gap:.15rem;border:1px solid var(--rule);border-radius:.6rem;padding:.55rem .8rem;text-decoration:none;color:inherit}.flow a.on{border-color:var(--ink);box-shadow:inset 0 0 0 1px var(--ink);background:var(--panel)}.flow .arrow{align-self:center;color:var(--muted)}
.step{display:inline-block;border:1px solid var(--ink);border-radius:999px;width:1.5rem;height:1.5rem;line-height:1.4rem;text-align:center;font-size:.8rem}
.tick{display:grid;grid-template-columns:1.4rem 9rem 1fr;gap:.2rem .4rem;align-items:baseline;margin:.3rem 0}.two{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:1.4rem;align-items:start}
tr.type td{background:var(--soft);font-weight:600}tr.type td .small{font-weight:400}td.in{padding-left:1.6rem}td.no{font-variant-numeric:tabular-nums;white-space:nowrap}
.indent{margin:.4rem 0 0 1.8rem;padding-left:.9rem;border-left:2px solid var(--ink)}.pn{display:none}.allproc .pn{display:inline}
table.own th{vertical-align:bottom;position:sticky;top:0;z-index:2;background:var(--soft);min-width:5.5rem;white-space:normal}table.own td:first-child{min-width:13rem;position:sticky;left:0;z-index:1;background:var(--panel)}table.own th:first-child{left:0;z-index:3}.ownwrap{overflow:auto;max-height:75vh}table.own{overflow:visible;width:max-content;min-width:100%}table.own td.prepare{box-shadow:inset 0 0 0 1px var(--ink)}</style><script>document.addEventListener('DOMContentLoaded',function(){[].forEach.call(document.querySelectorAll('form.inplace'),function(f){var es=[].slice.call(f.querySelectorAll('.edit'));
function was(e){if(e.tagName!=='SELECT')return e.defaultValue;var d=[].filter.call(e.options,function(o){return o.defaultSelected;})[0]||e.options[0];return d?d.value:'';}
function say(){var n=0;es.forEach(function(e){var c=e.value!==was(e);e.classList.toggle('changed',c);if(c)n++;});var b=f.querySelector('.savebar'),c=b&&b.querySelector('.savecount');if(c){c.textContent=n?n+' change'+(n==1?'':'s')+' not saved':'nothing changed';b.classList.toggle('dirty',n>0);}}
f.addEventListener('input',say);f.addEventListener('change',say);f.addEventListener('click',function(e){if(e.target.closest('[data-discard="reset"]')){es.forEach(function(x){x.value=was(x);});setTimeout(say,0);}});setTimeout(say,0);});});</script>{% endmacro %}
{% macro ctx(persons=none) %}<div class="ctx"><span class="cap">Filter</span><div class="ctxrow">
<label>Responsibility<select data-f="level"><option value="">All</option><option value="whole">Whole business</option>{% for d, dn in dims %}{% for lv, (ln, _) in levels[d].items() %}<option value="{{ d }}:{{ lv }}">{{ ln }}{{ ' (site)' if d == 'site' and lv == 'site' }}</option>{% endfor %}{% endfor %}</select></label>
<label>Domain<select data-f="domain"><option value="">All</option>{% for p in processes %}{% if p.process == process %}{% for d in domains if d.process == p.process %}<option value="{{ d.process }}:{{ d.domain }}">{{ d.domain_name }}</option>{% endfor %}{% endif %}{% endfor %}<option value="none">Not categorised</option></select></label>
{% if persons %}<label>Person<select data-f="person"><option value="">All</option>{% for p in persons %}<option value="{{ p }}">{{ p.split('@')[0] }}</option>{% endfor %}</select></label>{% endif %}</div></div>
<script>document.addEventListener('DOMContentLoaded',function(){var box=document.querySelector('.ctx');if(!box)return;var side=box.parentNode;function v(k){var e=box.querySelector('[data-f="'+k+'"]');return e?e.value:'';}
function go(){var p=v('proc'),l=v('level'),w=v('person'),d=v('domain');[].forEach.call(side.querySelectorAll('[data-proc]'),function(e){e.hidden=!((!p||e.dataset.proc===p)&&(!l||e.dataset.level.split(' ').indexOf(l)>=0)&&(!w||!e.dataset.person||e.dataset.person===w)&&(!d||e.dataset.domain===d));});
[].forEach.call(side.querySelectorAll('[data-n]'),function(c){c.textContent=[].filter.call(side.querySelectorAll('[data-row="'+c.dataset.n+'"]'),function(e){return !e.hidden;}).length;});}
box.addEventListener('change',go);go();});</script>{% endmacro %}
{% macro at(x, row='') %}data-proc="{{ x.process }}" data-level="{{ x.levels }}" data-domain="{{ x.process ~ ':' ~ x.domain if x.domain else 'none' }}"{% if row %} data-row="{{ row }}"{% endif %}{% if x.person %} data-person="{{ x.person }}"{% endif %}{% endmacro %}
{% macro pn(x) %}<span class="pn small muted"> · {{ x.process_name }}</span>{% endmacro %}
{% macro receipt(last) %}{% if last %}<h2>Receipt</h2><table><thead><tr><th>Check</th><th></th><th>Says</th></tr></thead><tbody>{% for c in last.checks %}<tr><td>{{ c.check }}</td><td class="{{ 'ok' if c.ok else 'no' }}">{{ '✓' if c.ok else '✕' }}</td><td>{{ c.says }}</td></tr>{% endfor %}</tbody></table>{% endif %}{% endmacro %}"""

P_TYPES = FLOW + figures.SAVE_BAR + """{{ flow('types') }}<div class="make"><div>
{% if may %}<form class="card lead" method="post" action="{{ url_for('plan.planning_type_add') }}"><input type="hidden" name="process" value="{{ process }}"><h2>Create a role type</h2>
<label class="field small">Role type name <input name="type_name" required placeholder="Category buyer" autofocus></label>
<label class="field small">Domain <select name="domain"><option value="">— not categorised</option>{% for d in domains if d.process == process %}<option value="{{ d.domain }}">{{ d.domain_name }}</option>{% endfor %}</select></label>
<label class="field small">Description <span class="muted">(optional)</span> <textarea name="purpose" rows="2"></textarea></label>
<h3 style="margin-top:1rem">Cardinality</h3>
<div class="tick" title="One role, for the whole business"><input type="radio" name="cardinality" value="single" checked id="c-single"><label for="c-single">Single</label></div>
<div class="tick" title="Several roles, told apart by the dimensions ticked below"><input type="radio" name="cardinality" value="multiple" id="c-multiple"><label for="c-multiple">Multiple</label></div>
<div class="indent" id="dims" hidden><h3 style="margin:.2rem 0" title="The dimensions that tell its roles apart, and the level each is held at">One role for each</h3>
{% for d, dn in dims %}<div class="tick"><input type="checkbox" name="dim" value="{{ d }}" id="d-{{ d }}"><label for="d-{{ d }}">{{ dn }}</label><label class="small">level <select name="level_{{ d }}">{% for lv, (ln, _) in levels[d].items() %}<option value="{{ lv }}">{{ ln }}</option>{% endfor %}</select></label></div>{% endfor %}</div>
<div class="actions"><button class="primary" onclick="this.textContent='Creating…'">Create role type</button></div></form>
<script>(function(){var f=document.querySelector('form[action$="/planning/types/add"]');if(!f)return;function show(){document.getElementById('dims').hidden=!f.querySelector('#c-multiple').checked;}f.addEventListener('change',show);show();})();</script>
{% else %}<p class="hint">Role types are created by {{ holders|join(', ') or 'nobody yet' }}.</p>{% endif %}
{% if last and last.placed and last.act == 'planning.type.add' %}{% set nt = types|selectattr('type_name', 'equalto', last.subject)|first %}{% if nt %}<p class="next"><a href="{{ url_for('plan.planning_entitlements', process=process, type=nt.type_code) }}"><b>Next, {{ nt.type_name }}'s entitlements →</b></a></p>{% endif %}{% endif %}{{ receipt(last) }}
</div><div class="stands quiet"><h2>Role types<span class="count" data-n="type">{{ types|length }}</span></h2>{{ ctx() }}
<form class="inplace" method="post" action="{{ url_for('plan.planning_types_set') }}"><input type="hidden" name="process" value="{{ process }}">
<style>table.types th{white-space:normal;vertical-align:bottom}table.types td{vertical-align:top}table.types td.says{min-width:12rem}html main,html.side-closed main{max-width:none}</style><div class="scroll"><table class="types"><thead><tr><th>Domain</th><th>Role type</th><th>Cardinality</th><th>Dimension</th><th>Level</th><th title="Set at step 2">Owns</th><th class="n" title="Created at step 3">Roles</th><th>Not covered</th>{% if may %}<th></th>{% endif %}</tr></thead><tbody>
{% for t in types %}<tr {{ at(t, 'type') }}><td class="small{{ ' muted' if not t.domain }}">{% if may %}<select class="edit" name="d|{{ t.type_code }}"><option value="">Not categorised</option>{% for d in domains if d.process == process %}<option value="{{ d.domain }}" {{ 'selected' if d.domain == t.domain }}>{{ d.domain_name }}</option>{% endfor %}</select>{% else %}{{ t.domain_name }}{% endif %}</td>
<td>{% if may %}<input class="edit" name="n|{{ t.type_code }}" value="{{ t.type_name }}" style="font-weight:700">{% else %}<b>{{ t.type_name }}</b>{% endif %}{% if t.purpose %}<div class="small muted">{{ t.purpose }}</div>{% endif %}</td><td class="small">{{ 'Multiple' if t.cardinality == 'multiple' else 'Single' }}</td>
<td class="small">{{ t.dims|map(attribute='dim_name')|join(' × ') }}</td><td class="small">{{ t.dims|map(attribute='level_name')|join(' × ') }}</td>
<td class="small says">{{ t.prepares|join('; ') }}</td><td class="n">{{ t.n_roles }}</td><td class="small">{{ t.gaps|join('; ') }}</td>{% if may %}<td class="acts"><button class="act" formaction="{{ url_for('plan.planning_type_delete') }}" formnovalidate name="type_code" value="{{ t.type_code }}" title="Delete {{ t.type_name }} — a role type with no role and no fact it owns">Delete</button></td>{% endif %}</tr>{% endfor %}
</tbody></table></div>
{% if may %}{{ save_bar(discard='reset', note='saved by ' ~ who) }}{% endif %}</form></div></div>"""

P_ENT = FLOW + figures.SAVE_BAR + """{{ flow('entitlements') }}<h2 title="One role type owns each planning fact">Entitlements{% if one %} of {{ one.type_name }}{% endif %}<span class="count">{{ facts|length }} planning facts</span></h2>
<form class="ctx" method="get" action="{{ url_for('plan.planning_entitlements') }}"><input type="hidden" name="process" value="{{ process }}"><span class="cap">Filter</span><div class="ctxrow">
<label>Role type<select name="type" onchange="this.form.submit()"><option value="">All role types</option>{% for t in every_type %}<option value="{{ t.type_code }}" {{ 'selected' if one and one.type_code == t.type_code }}>{{ t.type_name }}</option>{% endfor %}</select></label>
<label>Business process<select name="area" onchange="this.form.submit()"><option value="">All business processes</option>{% for a in areas %}<option value="{{ a }}" {{ 'selected' if a == area }}>{{ a }}</option>{% endfor %}</select></label></div></form>
<form method="post" action="{{ url_for('plan.planning_entitlements_set') }}"><input type="hidden" name="process" value="{{ process }}">{% if one %}<input type="hidden" name="type" value="{{ one.type_code }}">{% endif %}{% if area %}<input type="hidden" name="area" value="{{ area }}">{% endif %}
{% if one %}<div class="ownwrap"><table class="own one"><thead><tr><th>Planning fact</th><th>Owned by now</th><th><div class="cap">{{ one.domain_name }}</div>{{ one.type_name }}<div class="small muted">{{ 'Multiple' if one.cardinality == 'multiple' else 'Single' }} · {{ one.n_roles }} role{{ '' if one.n_roles == 1 else 's' }}{% if one.dims %}, by {{ one.dims|map(attribute='level_name')|join(' × ')|lower }}{% endif %}</div></th></tr></thead><tbody>
{% for f in facts %}{% set o = cells.get((f.fact, one.type_code)) == 'prepare' %}{% if f.kind == 'administrative' and (loop.first or loop.previtem.kind != 'administrative') %}<tr class="grp"><td colspan="99">Set-up</td></tr>{% endif %}<tr class="{{ 'mine' if o }}"><td><b>{{ f.fact_name }}</b><div class="small muted">{{ f.kind_says }}</div></td><td class="small{{ ' muted' if not f.prepared_by }}">{{ f.prepared_by or 'nobody' }}</td>
<td class="{{ 'prepare' if o }}">{% if o %}<span class="ownmark">Owner</span>{% if may %}<select class="give" name="o|{{ f.fact }}" data-fact="{{ f.fact_name }}" data-from="{{ one.type_name }}"><option value="{{ one.type_code }}" selected>Give to…</option>{% for t in every_type if t.type_code != one.type_code %}<option value="{{ t.type_code }}">Give to {{ t.type_name }}</option>{% endfor %}</select>{% endif %}
{% elif may %}<label class="take"><input type="checkbox" name="o|{{ f.fact }}" value="{{ one.type_code }}" data-fact="{{ f.fact_name }}" data-from="{{ f.prepared_by or 'nobody' }}" data-to="{{ one.type_name }}"><span>Take from {{ f.prepared_by or 'nobody' }}</span></label>{% else %}<span class="muted">—</span>{% endif %}</td></tr>{% endfor %}
</tbody></table></div>
{% else %}<div class="ownwrap"><table class="own"><thead><tr><th>Planning fact</th>{% for t in types %}<th><div class="cap">{{ t.domain_name }}</div><a href="{{ url_for('plan.planning_entitlements', process=process, type=t.type_code) }}" title="Open {{ t.type_name }}'s entitlements">{{ t.type_name }}</a><div class="small muted">{{ 'Multiple' if t.cardinality == 'multiple' else 'Single' }} · {{ t.n_roles }} role{{ '' if t.n_roles == 1 else 's' }}{% if t.dims %}, by {{ t.dims|map(attribute='level_name')|join(' × ')|lower }}{% endif %}</div></th>{% endfor %}</tr></thead><tbody>
{% for f in facts %}{% if f.kind == 'administrative' and (loop.first or loop.previtem.kind != 'administrative') %}<tr class="grp"><td colspan="99">Set-up</td></tr>{% endif %}<tr><td><b>{{ f.fact_name }}</b><div class="small muted">{{ f.kind_says }}</div></td>
{% for t in types %}{% set o = cells.get((f.fact, t.type_code)) == 'prepare' %}<td class="{{ 'prepare' if o }}">{% if may %}<label class="owner"><input type="radio" name="o|{{ f.fact }}" value="{{ t.type_code }}" {{ 'checked' if o }} data-fact="{{ f.fact_name }}" data-to="{{ t.type_name }}"><span>Owner</span></label>{% else %}{{ 'Owner' if o else '—' }}{% endif %}</td>{% endfor %}</tr>{% endfor %}
</tbody></table></div>{% endif %}
{% if may %}{% call save_bar(discard='reset', note='saved by ' ~ who) %}<ul class="moves" hidden></ul>{% endcall %}{% endif %}</form>
{{ receipt(last) }}
<style>table.own tr.grp td{text-align:left;font-size:.68rem;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);padding-top:1.1rem;border-bottom:1px solid var(--ink)}table.own th .cap{font-size:.68rem;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);font-weight:400}table.own th a{color:inherit}table.own td{text-align:center}table.own td:first-child,table.own td.small{text-align:left}label.owner{display:flex;gap:.35rem;align-items:center;justify-content:center;cursor:pointer;min-height:1.6rem}label.owner input{opacity:0;margin:0}table.own td:hover label.owner input,label.owner input:focus-visible{opacity:1}label.owner span{visibility:hidden;font-weight:700;font-size:.85rem}label.owner input:checked+span{visibility:visible}
table.own.one td:last-child{text-align:left;min-width:16rem}table.own.one .ownmark{font-weight:700;font-size:.85rem;margin-right:.6rem}table.own.one select.give{font:inherit;font-size:.85rem;border:1px solid var(--line,#ccc);border-radius:.3rem;background:var(--panel);color:inherit;padding:.1rem .3rem}
label.take{display:inline-flex;gap:.4rem;align-items:center;cursor:pointer;font-size:.85rem;border:1px solid var(--line,#ccc);border-radius:999px;padding:.12rem .7rem}label.take:hover{border-color:var(--ink)}label.take input{margin:0}label.take:has(input:checked){border-color:var(--ink);background:var(--ink);color:var(--paper,#fff)}
.savebar .moves{flex-basis:100%;order:-1;margin:0;padding:0 0 0 1.1rem;font-size:.85rem}</style>
<h2>What follows</h2>
<table><thead><tr><th>Role type</th><th>Owns</th><th>Through its roles</th><th>Uses the facts of</th><th>Its facts are used by</th></tr></thead><tbody>
{% for r in follows %}<tr><td><b>{{ r.type_name }}</b></td><td class="small">{{ r.prepares|join('; ') }}</td><td class="small{{ ' muted' if not r.roles }}">{{ r.roles|join(' · ') or 'no role defined yet' }}</td>
<td class="small">{% for o, fs in r.uses_of.items() %}{{ o }} <span class="muted">({{ fs|join(', ') }})</span>{{ '; ' if not loop.last }}{% else %}<span class="muted">nobody — set on its own</span>{% endfor %}</td>
<td class="small">{% for o, fs in r.used_by.items() %}{{ o }} <span class="muted">({{ fs|join(', ') }})</span>{{ '; ' if not loop.last }}{% else %}<span class="muted">nobody</span>{% endfor %}</td></tr>{% else %}<tr><td colspan="5" class="muted">{{ one.type_name ~ ' owns no fact yet' if one else 'No role type owns a fact yet' }}</td></tr>{% endfor %}
</tbody></table>
<script>(function(){var f=document.querySelector('form[action$="/planning/entitlements/set"]');if(!f)return;var ins=[].slice.call(f.querySelectorAll('label.owner input,label.take input,select.give'));
function owner(fact){var c=[].filter.call(f.querySelectorAll('label.owner input'),function(r){return r.dataset.fact===fact&&r.defaultChecked;})[0];return c?c.dataset.to:'nobody';}
function moves(){var out=[];ins.forEach(function(e){if(e.tagName==='SELECT'){var d=[].filter.call(e.options,function(o){return o.defaultSelected;})[0];if(d&&e.value!==d.value)out.push(e.dataset.fact+': from '+e.dataset.from+' to '+e.options[e.selectedIndex].text.replace(/^Give to /,''));}
else if(e.type==='checkbox'){if(e.checked)out.push(e.dataset.fact+': from '+e.dataset.from+' to '+e.dataset.to);}
else if(e.checked&&!e.defaultChecked)out.push(e.dataset.fact+': from '+owner(e.dataset.fact)+' to '+e.dataset.to);});return out;}
function say(){[].forEach.call(f.querySelectorAll('label.owner input'),function(r){if(r.checked)r.closest('td').className='prepare';else r.closest('td').className='';});
var m=moves(),b=f.querySelector('.savebar'),c=b&&b.querySelector('.savecount'),ul=b&&b.querySelector('.moves');if(!c)return;c.textContent=m.length?m.length+' fact'+(m.length==1?'':'s')+' moved and not saved':'nothing changed';b.classList.toggle('dirty',m.length>0);
ul.innerHTML='';m.forEach(function(x){var li=document.createElement('li');li.textContent=x;ul.appendChild(li);});ul.hidden=!m.length;}
f.addEventListener('change',say);f.addEventListener('click',function(e){if(e.target.closest('[data-discard="reset"]')){ins.forEach(function(x){if(x.tagName==='SELECT'){[].forEach.call(x.options,function(o){o.selected=o.defaultSelected;});}else x.checked=x.defaultChecked;});say();}});setTimeout(say,0);})();</script>"""

P_ROLES = FLOW + figures.SAVE_BAR + """{{ flow('roles') }}<div class="make"><div id="new">
{% if may %}<div class="card lead"><h2>Create a role</h2>
<form method="get" action="{{ url_for('plan.planning_roles') }}#new"><input type="hidden" name="process" value="{{ process }}"><label class="field small">Role type <select name="type" onchange="this.form.submit()">{% for t in own %}<option value="{{ t.type_code }}" {{ 'selected' if chosen and t.type_code == chosen.type_code }} {{ 'disabled' if not t.can_add }}>{{ t.type_name }}{{ '' if t.can_add else ' — its one role exists' }}</option>{% endfor %}</select></label></form>
{% if chosen and chosen.can_add %}<form method="post" action="{{ url_for('plan.planning_role_add') }}"><input type="hidden" name="process" value="{{ process }}"><input type="hidden" name="type_code" value="{{ chosen.type_code }}">
{% if chosen.dims %}{% for d in chosen.dims %}<label class="field small" title="Business context: the {{ d.level_name|lower }} this role is held at">Business context — {{ d.dim_name|lower }} <select name="{{ d.dim }}">{% for m in d.members %}<option value="{{ m.code }}">{{ m.name }}</option>{% endfor %}</select></label>{% endfor %}
{% else %}<label class="field small">Business context <input value="Whole business" disabled></label>{% endif %}
{% for d, dn in dims if d not in chosen.dims|map(attribute='dim') %}<label class="field small" title="Optional: {{ chosen.type_name|lower }} is not told apart by {{ dn|lower }}">Business context — {{ dn|lower }} <span class="muted">(optional)</span> <select name="{{ d }}"><option value=""></option>{% for g in extra[d] if g.members %}<optgroup label="{{ g.level_name }}">{% for m in g.members %}<option value="{{ m.code }}">{{ m.name }}</option>{% endfor %}</optgroup>{% endfor %}</select></label>{% endfor %}
<div class="fields" style="margin-top:.6rem"><label class="field small" title="The next free number; a number is never reused">Role number <input name="role_no" value="{{ next_no }}" required></label>
<label class="field small" title="Left empty, the role type{{ ' and its business context' if chosen.dims }}">Role name <input name="role_name" placeholder="{{ chosen.type_name }}{{ ', business context' if chosen.dims }}"></label></div>
<label class="field small">Description <span class="muted">(optional)</span> <textarea name="purpose" rows="2"></textarea></label>
<div class="actions"><button class="primary" onclick="this.textContent='Creating…'">Create role</button></div></form>{% endif %}</div>
{% else %}<p class="hint">Roles are created by {{ holders|join(', ') or 'nobody yet' }}.</p>{% endif %}{{ receipt(last) }}
</div><div class="stands quiet"><h2>Roles<span class="count" data-n="role">{{ n_roles }}</span></h2>{{ ctx() }}
<form class="inplace" method="post" action="{{ url_for('plan.planning_roles_set') }}"><input type="hidden" name="process" value="{{ process }}">
<div class="scroll"><table><thead><tr><th>No.</th><th>Domain</th><th>Role type</th>{% for d, dn in dims %}<th>{{ dn }}</th>{% endfor %}<th>Role name</th><th title="Assigned at step 4">Held by</th>{% if may %}<th></th>{% endif %}</tr></thead><tbody>
{% for t in types %}{% for r in t.roles %}<tr {{ at(t, 'role') }}><td class="no">{{ r.role_no }}</td><td class="small{{ ' muted' if not t.domain }}">{{ t.domain_name }}</td><td><b>{{ t.type_name }}</b>{{ pn(t) }}</td>{% for d, dn in dims %}<td>{% set td = t.dims|selectattr('dim', 'equalto', d)|first %}{% if may and td %}<select class="edit" name="m|{{ r.role_no }}|{{ d }}">{% for m in td.members %}<option value="{{ m.code }}" {{ 'selected' if m.code == r[d] }}>{{ m.name }}</option>{% endfor %}</select>{% elif may %}<select class="edit" name="m|{{ r.role_no }}|{{ d }}" title="Optional: {{ t.type_name|lower }} is not told apart by {{ dn|lower }}"><option value=""></option>{% for g in extra[d] if g.members %}<optgroup label="{{ g.level_name }}">{% for m in g.members %}<option value="{{ m.code }}" {{ 'selected' if m.code == r[d] }}>{{ m.name }}</option>{% endfor %}</optgroup>{% endfor %}</select>{% else %}{{ r.place.get(d, '') }}{% endif %}</td>{% endfor %}<td class="small{{ '' if may else ' muted' }}">{% if may %}<input class="edit" name="t|{{ r.role_no }}" value="{{ r.role_name }}">{% else %}{{ r.role_name }}{% endif %}</td><td class="small{{ ' muted' if not r.held }}">{{ r.held|join(', ') or 'nobody yet' }}</td>{% if may %}<td class="acts"><button class="act" formaction="{{ url_for('plan.planning_role_delete') }}" formnovalidate name="role_no" value="{{ r.role_no }}" title="Delete role {{ r.role_no }} — a role nobody is assigned">Delete</button></td>{% endif %}</tr>{% endfor %}
{% if not t.roles %}<tr {{ at(t) }}><td class="no"></td><td class="small{{ ' muted' if not t.domain }}">{{ t.domain_name }}</td><td><b>{{ t.type_name }}</b>{{ pn(t) }}</td><td class="small muted" colspan="{{ dims|length + (3 if may else 2) }}"><i>no role yet</i></td></tr>
{% elif t.gaps %}<tr {{ at(t) }}><td class="no"></td><td></td><td class="small muted">{{ t.type_name }}</td>{% for d, dn in dims %}<td class="small muted">{% if t.dims and t.dims[0].dim == d %}<i>not covered: {{ t.gaps|join('; ') }}</i>{% endif %}</td>{% endfor %}<td colspan="{{ 3 if may else 2 }}"></td></tr>{% endif %}{% endfor %}
</tbody></table></div>
{% if may %}{{ save_bar(discard='reset', note='saved by ' ~ who) }}{% endif %}</form>


</div></div>"""

P_ASG = FLOW + """{{ flow('assignments') }}<div class="make"><div>
{% if may %}<form class="card lead" method="post" action="{{ url_for('plan.planning_assignment_give') }}"><input type="hidden" name="process" value="{{ process }}"><h2>Assign a role</h2>
<label class="field small">Person <select name="person">{% for p in people %}<option>{{ p }}</option>{% endfor %}</select></label>
<label class="field small">Role <select name="role_no">{% for r in roles %}<option value="{{ r.role_no }}">{{ r.role_no }} · {{ r.role_name }}</option>{% endfor %}</select></label>
<label class="field small" title="Who fills the role in one plan; left at every plan, in each plan the process keeps">Plan <select name="plan"><option value="">every plan</option>{% for p in plans %}<option value="{{ p.plan }}">{{ p.plan_name }}</option>{% endfor %}</select></label>
<div class="fields" style="grid-template-columns:1fr 1fr"><label class="field small">From <input type="date" name="valid_from" value="{{ today }}"></label><label class="field small" title="Left empty, the assignment is open-ended">To <input type="date" name="valid_to"></label></div>
<div class="actions"><button class="primary" onclick="this.textContent='Assigning…'">Assign role</button></div></form>{% else %}<p class="hint">Roles are assigned by {{ holders|join(', ') or 'nobody yet' }}.</p>{% endif %}{{ receipt(last) }}
</div><div class="stands quiet"><h2>Assignments<span class="count" data-n="asg">{{ rows|length }}</span></h2>{{ ctx(rows|map(attribute='person')|unique|sort) }}<p class="small muted">Who holds a role is read as at {{ the_day }}, the day the plan is worked on.</p>
<style>table.asg th{white-space:normal;vertical-align:bottom}table.asg td{vertical-align:top}table.asg td.says{min-width:16rem}</style><div class="scroll"><table class="asg"><thead><tr><th>Person</th><th>Domain</th><th>Role</th><th>Plan</th><th>From</th><th>To</th><th>Owns</th><th></th></tr></thead><tbody>
{% for a in rows %}<tr class="{{ 'muted' if not a.live }}" {{ at(a, 'asg') }}><td>{{ a.person }}</td><td class="small{{ ' muted' if not a.domain }}">{{ a.domain_name }}</td><td><span class="small muted">{{ a.role_no }}</span> {{ a.role_name }}{{ pn(a) }}</td><td class="small{{ ' muted' if not a.plan }}">{{ a.plan_name or 'every plan' }}</td><td class="small">{{ a.valid_from or '' }}</td><td class="small{{ ' muted' if not a.valid_to }}">{{ a.valid_to or 'open' }}</td><td class="small says">{{ a.prepares|join('; ') }}</td>
<td class="acts">{% if may and a.live %}<form class="inline" method="post" action="{{ url_for('plan.planning_assignment_end') }}"><input type="hidden" name="process" value="{{ a.process }}"><input type="hidden" name="person" value="{{ a.person }}"><input type="hidden" name="role_no" value="{{ a.role_no }}"><button class="act" title="It held until yesterday: kept here as history">End</button></form>{% endif %}{% if may %}<form class="inline" method="post" action="{{ url_for('plan.planning_assignment_delete') }}"><input type="hidden" name="process" value="{{ a.process }}"><input type="hidden" name="person" value="{{ a.person }}"><input type="hidden" name="role_no" value="{{ a.role_no }}"><button class="act" title="It should never have been there: it leaves this list">Delete</button></form>{% endif %}</td></tr>{% endfor %}
</tbody></table></div>
<div class="two" style="margin-top:1.2rem"><div class="card"><h3 style="margin-top:0">Roles nobody holds</h3>{% if empty %}<table><thead><tr><th>Role</th><th>Left without an owner</th></tr></thead><tbody>
{% for r in empty %}<tr {{ at(r) }}><td><span class="small muted">{{ r.role_no }}</span> {{ r.role_name }}</td><td class="small{{ ' muted' if not r.prepares }}">{{ r.prepares|join('; ') or '—' }}</td></tr>{% endfor %}</tbody></table>{% else %}<p class="hint">Every role is held.</p>{% endif %}</div>
<div class="card"><h3 style="margin-top:0">Roles with cover</h3>{% if cover %}<table><thead><tr><th>Role</th><th>Held by</th></tr></thead><tbody>
{% for r in cover %}<tr {{ at(r) }}><td><span class="small muted">{{ r.role_no }}</span> {{ r.role_name }}</td><td class="small">{{ r.held|join(', ') }}</td></tr>{% endfor %}</tbody></table>{% else %}<p class="hint">No role is held by more than one person.</p>{% endif %}</div></div></div></div>"""


def members(dim: str, level: str) -> list[dict]:
    return q(LEVELS[dim][level][1]) if dim in LEVELS and level in LEVELS[dim] else []


def every_member(dim: str) -> list[dict]:
    """A dimension's members at each of its levels, for a role that adds a dimension its type does not name (ambiguity
    #145): [{level, level_name, members}], a member listed under the first level that has it."""
    out, seen = [], set()
    for lv, (ln, _) in levels()[dim].items():
        ms = [m for m in members(dim, lv) if m["code"] not in seen]
        seen |= {m["code"] for m in ms}
        out.append({"level": lv, "level_name": ln, "members": ms})
    return out


def processes() -> list[dict]:
    return q("select process, process_name from dims.ref_process order by ord")


def setup_fact(process: str) -> str | None:
    """The entry whose owner sets up a planning process's roles (ambiguity #324): named by the process; none from a
    warehouse not yet rebuilt with it."""
    try:
        r = q("select setup_fact from dims.ref_process where process = ?", process)
    except Busy:
        raise
    except Exception:
        r = []
    return r[0]["setup_fact"] if r else None


def sets_up(process: str) -> list[str]:
    """Who sets up a planning process's roles: the people assigned a role of the type that owns its set-up entry, and
    whoever holds the right to maintain the roles — the one fixed way in."""
    fact = setup_fact(process)
    own = [r["person"] for r in q("select distinct person from dims.planning_authority where fact = ? and level = 'prepare' order by 1", fact)] if fact else []
    return list(dict.fromkeys(own + holders(VERB)))


def domains() -> list[dict]:
    return q("select process, domain, domain_name, ord from dims.ref_domain order by process, ord")


# ── the four registers as they stand: the generated set-up and every act placed since, the latest row per key ─────────
def _latest(landing: LogLanding, key: tuple[str, ...], keep=None) -> list[dict]:
    """What the register's model reads, read here from the files themselves, ordered as the model orders them; `keep`, where
    given, the rows the model reads at all (a row not yet arrived, or only one kind of act)."""
    rows = []
    master = CONFIG.root / "data" / "generated" / landing.group / f"{landing.table}.csv"
    if master.exists():
        with master.open(newline="", encoding="utf-8") as f:
            rows += [{**r, "source_file": master.name, "file_row_number": i} for i, r in enumerate(csv.DictReader(f), start=2)]
    rows += landing.rows()
    if keep:
        rows = [r for r in rows if keep(r)]
    best: dict = {}
    for r in rows:
        k = tuple(r.get(c) or "" for c in key)
        o = (r.get("set_on") or "", r["source_file"], r["file_row_number"])
        if k not in best or o > best[k][0]:
            best[k] = (o, r)
    return [r for _, r in best.values()]


def _e(v) -> str | None:
    return v if v not in (None, "") else None


def _day(v) -> dt.date | None:
    try:
        return dt.date.fromisoformat(v) if v else None
    except ValueError:
        return None


def reg_access() -> dict[str, str]:
    """Who sees each fact as last set — open or controlled; a fact nobody has set is open (ambiguity #364)."""
    return {r["fact"]: r["access"] for r in _latest(ACCESS, ("fact",)) if (r.get("access") or "") in ("open", "controlled")}


def reg_types() -> list[dict]:
    """Every role type standing — one whose latest row is a deletion is not."""
    out = []
    for r in _latest(TYPES, ("type_code",)):
        if r.get("cardinality") == "deleted":
            continue
        out.append({"type_code": r["type_code"], "type_name": r["type_name"], "purpose": r.get("purpose") or "", "cardinality": r.get("cardinality") or "single",
                    "site_level": _e(r.get("site_level")), "customer_level": _e(r.get("customer_level")), "cost_centre_level": _e(r.get("cost_centre_level")),
                    "process": r.get("process") or DEFAULT_PROCESS, "domain": _e(r.get("domain")), "set_by": r.get("set_by"), "set_on": r.get("set_on")})
    return out


def reg_roles() -> list[dict]:
    """Every role ever numbered, live or deleted — a number is never reused."""
    tproc = {t["type_code"]: t["process"] for t in reg_types()}
    out = [{"role_no": r["role_no"], "type_code": r["type_code"], "role_name": r.get("role_name") or "", "purpose": r.get("purpose") or "",
            "site": _e(r.get("site")), "customer": _e(r.get("customer")), "cost_centre": _e(r.get("cost_centre")),
            "live": (r.get("status") or "live") == "live", "process": tproc.get(r["type_code"]), "set_by": r.get("set_by"), "set_on": r.get("set_on")}
           for r in _latest(ROLES, ("role_no",))]
    return sorted(out, key=lambda r: r["role_no"])


def reg_assignments() -> list[dict]:
    """Every assignment standing — ended ones kept as history, deleted ones (ending before they begin) not."""
    today, out = _day_of.the_day(), []
    for r in _latest(ASSIGNMENTS, ("person", "role_no")):
        vf, vt = _day(r.get("valid_from")), _day(r.get("valid_to"))
        if vf and vt and vt < vf:
            continue
        out.append({"person": r["person"], "role_no": r["role_no"], "valid_from": vf, "valid_to": vt, "plan": r.get("plan") or "", "set_by": r.get("set_by"), "set_on": r.get("set_on"),
                    "live": (vf is None or vf <= today) and (vt is None or vt >= today)})
    return sorted(out, key=lambda a: (not a["live"], a["role_no"], a["person"]))


def _plans(process: str | None) -> list[dict]:
    """The plans a process keeps (dims.ref_process_plan) — every process's where none is given."""
    try:
        return q("select plan, plan_name, process from dims.ref_process_plan" + (" where process = ?" if process else "") + " order by ord", *([process] if process else []))
    except Exception:
        return []


def reg_cells() -> list[dict]:
    """Every entitlement standing: a fact and the role type that prepares it; an empty cell is none, and so is a review
    or a read cell, neither a level on a fact any longer (ambiguity #357, #363)."""
    return [{"fact": r["fact"], "type_code": r["type_code"], "level": r.get("level") or ""} for r in _latest(ENTITLEMENTS, ("fact", "type_code"))
            if (r.get("level") or "") == "prepare"]


# ── the run that follows a save, in the background: one at a time, saves made meanwhile taken by one run after it ────
APPLY: dict = {"running": False, "again": False, "failed": None, "who": ""}
_LOCK = threading.Lock()


def apply_later(who: str) -> None:
    with _LOCK:
        APPLY["who"] = who
        if APPLY["running"]:
            APPLY["again"] = True
            return
        APPLY.update(running=True, again=False)
    threading.Thread(target=_apply, daemon=True).start()


def _commands() -> list[list[str]]:
    """The four registers, who sees a fact beside them, and the business's set-up — the names of its dimensions and the grain
    set of its facts (ambiguity #414 (d), (f)) — loaded whole and every model after them evaluated — always all of them, so a
    run that stopped part-way is made good by the next, whatever it had already loaded."""
    from ingest import scope
    return scope.only([x.table for x in (TYPES, ENTITLEMENTS, ROLES, ASSIGNMENTS, ACCESS)] + ["reg_dimension_name", "reg_fact_grain"])


def _run_once() -> tuple[bool, str]:
    """One run; a page reading the warehouse at the moment the run opens it is waited for, a few times, not failed on."""
    for attempt in range(4):
        time.sleep(1.5)                                   # the page the save returns to reads first
        log, ok = [], True
        for cmd in _commands():
            r = subprocess.run(cmd, cwd=CONFIG.root, capture_output=True, text=True)
            log.append(r.stdout + r.stderr)
            if r.returncode:
                ok = False
                break
        out = "\n".join(log)
        if ok or "lock" not in out.lower():
            return ok, out
    return ok, out


def _apply() -> None:
    while True:
        ok, log = _run_once()
        if ok:                                            # the run's last step: the plan as built read into the store (face/graph.py)
            from . import graph as _g
            read = _g.read_into_store()
            ok, log = "✗" not in read, log + "\n" + read
        log = log[-1500:]
        receipts.act("run", APPLY["who"], "planning roles", ok, "run completed — the planning roles apply across the plan" if ok else "run stopped — see the log")
        if not ok:
            _session.run_log = "✗ the planning roles' run\n" + log
        with _LOCK:
            APPLY["failed"] = None if ok else dt.datetime.now().strftime("%H:%M")
            if APPLY["again"]:
                APPLY["again"] = False
                continue
            APPLY["running"] = False
            return


def current_process() -> str:
    """The process the screens read: from the address or the form, else integrated business planning."""
    p = request.values.get("process") or DEFAULT_PROCESS
    return p if p in {r["process"] for r in processes()} else DEFAULT_PROCESS


def state(process: str) -> dict:
    """The four steps as they stand within one process, and what is read across them. A role and an assignment are of
    the process of their type."""
    dom = {d["domain"]: d for d in domains() if d["process"] == process}
    types = [t for t in reg_types() if t["process"] == process]
    for t in types:
        t["domain_name"] = dom[t["domain"]]["domain_name"] if t.get("domain") in dom else "Not categorised"
    types.sort(key=lambda t: (dom[t["domain"]]["ord"] if t.get("domain") in dom else 99, t["type_name"]))
    tcodes = {t["type_code"] for t in types}
    every_role = reg_roles()
    roles = [r for r in every_role if r["live"] and r["type_code"] in tcodes]
    rnos = {r["role_no"] for r in roles}
    asg = [a for a in reg_assignments() if a["role_no"] in rnos]
    facts = q("select * from dims.ref_fact where process = ? order by ord", process)
    fnames = {f["fact"] for f in facts}
    cells = {(c["fact"], c["type_code"]): c["level"] for c in reg_cells() if c["fact"] in fnames and c["type_code"] in tcodes}
    names = {f["fact"]: f["fact_name"] for f in facts}
    extra = {d: every_member(d) for d, _ in DIMS}
    label: dict = {(d, m["code"]): m["name"] for d, g in extra.items() for lv in g for m in lv["members"]}
    for t in types:
        t["dims"] = []
        lvn = levels()
        for d, dn in dims():
            lv = t.get(f"{d}_level")
            if t["cardinality"] == "multiple" and lv in LEVELS[d]:
                ms = members(d, lv)
                label.update({(d, m["code"]): m["name"] for m in ms})
                t["dims"].append({"dim": d, "dim_name": dn, "level": lv, "level_name": lvn[d][lv][0], "says": f"{dn.lower()} at {lvn[d][lv][0].lower()}", "members": ms})
    held: dict = {}
    for a in asg:
        if a["live"]:
            held.setdefault(a["role_no"], []).append(a["person"].split("@")[0])
    pname = {p["process"]: p["process_name"] for p in processes()}
    for t in types:
        t["process_name"] = pname.get(t["process"], t["process"])
        t["scope"] = " ".join(x["dim"] for x in t["dims"]) or "whole"
        t["levels"] = " ".join(f"{x['dim']}:{x['level']}" for x in t["dims"]) or "whole"
        t["held_at"] = " × ".join(x["level_name"] for x in t["dims"])
    of = {t["type_code"]: t for t in types}
    for r in roles:
        r.update({k: of[r["type_code"]][k] for k in ("process", "process_name", "scope", "levels", "held_at", "type_name", "domain", "domain_name")})
        r["place"] = {d: label.get((d, r[d]), r[d]) for d, _ in DIMS if r.get(d)}
        r["context"] = " × ".join(label.get((d, r[d]), r[d]) for d, _ in DIMS if r.get(d))
        r["held"] = held.get(r["role_no"], [])
    for t in types:
        t["roles"] = [r for r in roles if r["type_code"] == t["type_code"]]
        t["n_roles"] = len(t["roles"])
        t["prepares"] = [names[f] for f in names if cells.get((f, t["type_code"])) == "prepare"]
        t["can_add"] = t["cardinality"] == "multiple" or not t["roles"]
        t["gaps"], t["taken"] = [], [r["context"] for r in t["roles"] if r["context"]]
        if len(t["dims"]) == 1:                               # one dimension: a member with no role is a gap; with two, only the combinations needed are defined
            d = t["dims"][0]
            used = {r[d["dim"]] for r in t["roles"]}
            t["gaps"] = [m["name"] for m in d["members"] if m["code"] not in used]
    return {"types": types, "roles": roles, "asg": asg, "facts": facts, "cells": cells, "names": names, "extra": extra, "label": label, "every_role": every_role}


def everything() -> tuple[dict, dict]:
    """The planning process of the context, and what stands in it — one process at a time (ambiguity #141); the filters
    above what stands narrow that."""
    s = state(current_process())
    return s, {k: s[k] for k in ("types", "roles", "asg")}


def holders(verb: str) -> list[str]:
    return [r["principal"] for r in q("select distinct principal from dims.effective_entitlements where action = ? order by 1", verb)]


def register(bp, page, who_fn, busy, session, roles, run_plan, scoped: dict) -> None:
    scoped["planning"] = {"what": "planning roles", "says": "run completed — the planning roles stand as set"}

    def show(tpl: str, title: str, active: str, **kw):
        who = who_fn(); ps = processes(); pr = current_process()
        return page(tpl, title=title, active=active, width="none", steps=STEPS, may=who in sets_up(pr), holders=sets_up(pr), last=session.last,
                    receipt_acts=("planning.",), dims=dims(), levels=levels(), domains=domains(), processes=ps, process=pr, process_name=next((p["process_name"] for p in ps if p["process"] == pr), pr),
                    applying=APPLY, **kw)

    def who_may(who: str) -> dict:
        pr = current_process(); people = sets_up(pr); may = who in people      # of the process the screens are open on
        name = next((p["process_name"] for p in processes() if p["process"] == pr), pr).lower()
        return {"check": "who may set up planning roles", "ok": may,
                "says": f"{who} sets up the roles of {name}" if may else f"{who} does not set up the roles of {name} — set up by {', '.join(people) or 'nobody yet'}"}

    def done(act: str, who: str, subject: str, checks: list, place, ok_says: str, back: str):
        """Placed and back at once; the run follows in the background (DEC-20261124-10)."""
        placed = receipts.judge(checks)
        if placed:
            place()
        session.last = receipts.write(act, who, subject, checks, placed)
        if not placed:
            session.say("not saved: " + "; ".join(c["says"] for c in checks if not c["ok"]), False)
            return redirect(back)
        apply_later(who)
        session.say(ok_says, True)
        return redirect(back)

    @bp.get("/planning/applying")
    def planning_applying():
        return jsonify(running=APPLY["running"], failed=APPLY["failed"])

    now = lambda: dt.datetime.now().isoformat(timespec="seconds")

    # ── 1 · role types ───────────────────────────────────────────────────────────────────────────────────────────────
    @bp.get("/planning/types")
    def planning_types():
        try:
            return show(P_TYPES, "Role types", "planning_roles", types=everything()[1]["types"])
        except Busy as e:
            return busy("Role types", e)

    @bp.post("/planning/types/add")
    def planning_type_add():
        f = request.form; who = who_fn(); pr = current_process(); s = state(pr)
        name, card = (f.get("type_name") or "").strip(), f.get("cardinality") or "single"
        code = re.sub(r"[^A-Z0-9]+", "_", name.upper()).strip("_")
        elsewhere = {t["type_code"] for t in reg_types() if t["process"] != pr}
        if code in elsewhere:                                 # a type of the same name in another process is another type (DEC-20261124-08 point 4)
            code = f"{pr.upper()}_{code}"
        domain = (f.get("domain") or "").strip()
        dname = {d["domain"]: d["domain_name"] for d in domains() if d["process"] == pr}
        chosen = [d for d in f.getlist("dim") if d in LEVELS] if card == "multiple" else []
        lv = {d: f.get(f"level_{d}") or "" for d in chosen}
        taken = {t["type_code"] for t in s["types"]} | {t["type_name"].lower() for t in s["types"]}
        checks = [who_may(who),
                  {"check": "a name", "ok": bool(code), "says": f"{name} ({code})" if code else "a role type is named"},
                  {"check": "a name not taken", "ok": code not in taken and name.lower() not in taken, "says": "no other role type is called that" if code not in taken and name.lower() not in taken else f"there is already a role type {name}"},
                  {"check": "its domain", "ok": not domain or domain in dname, "says": dname.get(domain, "not categorised") if not domain or domain in dname else f"{domain} is not a domain of this planning process"},
                  {"check": "its cardinality", "ok": card == "single" or (bool(chosen) and all(lv[d] in LEVELS[d] for d in chosen)),
                   "says": "single — one role for the whole business" if card == "single" else ("multiple, by " + " × ".join(f"{dim(d).lower()} at {levels()[d][lv[d]][0].lower()}" for d in chosen) if chosen else "a multiple type says what tells its roles apart")}]
        return done("planning.type.add", who, name or "a role type", checks,
                    lambda: TYPES.place([{"type_code": code, "type_name": name, "purpose": (f.get("purpose") or "").strip(), "cardinality": card,
                                          "site_level": lv.get("site", ""), "customer_level": lv.get("customer", ""), "cost_centre_level": lv.get("cost_centre", ""),
                                          "process": pr, "domain": domain, "set_by": who, "set_on": now()}], who),
                    f"{name} added — next, its entitlements", url_for("plan.planning_types", process=current_process()))

    @bp.post("/planning/types/set")
    def planning_types_set():
        """Role types changed where they are listed (ambiguity #144): the name and the domain. The code, the cardinality
        and the levels stand — its roles are made of them."""
        f = request.form; who = who_fn(); pr = current_process(); s = state(pr)
        dname = {d["domain"]: d["domain_name"] for d in domains() if d["process"] == pr}
        rows, says, bad = [], [], []
        names = {t["type_code"]: t["type_name"] for t in s["types"]}
        for t in s["types"]:
            tc = t["type_code"]
            name = f.get(f"n|{tc}"); name = t["type_name"] if name is None else name.strip()
            dom = f.get(f"d|{tc}"); dom = (t.get("domain") or "") if dom is None else dom.strip()
            if not name:
                bad.append(f"{t['type_name']}: a role type is named"); continue
            if dom and dom not in dname:
                bad.append(f"{name}: {dom} is not a domain of this planning process"); continue
            if name == t["type_name"] and dom == (t.get("domain") or ""):
                continue
            names[tc] = name
            rows.append({"type_code": tc, "type_name": name, "purpose": t.get("purpose") or "", "cardinality": t["cardinality"], "site_level": t.get("site_level") or "",
                         "customer_level": t.get("customer_level") or "", "cost_centre_level": t.get("cost_centre_level") or "", "process": pr, "domain": dom, "set_by": who, "set_on": now()})
            says.append(f"{name} — {dname.get(dom, 'not categorised')}")
        low = [n.lower() for n in names.values()]
        twice = sorted({n for n in names.values() if low.count(n.lower()) > 1})
        checks = [who_may(who),
                  {"check": "a role type changed", "ok": bool(rows), "says": "; ".join(says) or "no role type differs from the list standing"},
                  {"check": "a name and a domain of its process", "ok": not bad, "says": "every one named, in a domain of its process or none" if not bad else "; ".join(bad)},
                  {"check": "a name not taken", "ok": not twice, "says": "no two role types share a name" if not twice else "two role types called " + ", ".join(twice)}]
        return done("planning.types.set", who, f"{len(rows)} role types", checks, lambda: TYPES.place(rows, who),
                    f"{len(rows)} role type{'s' if len(rows) != 1 else ''} changed — {'; '.join(says)}", url_for("plan.planning_types", process=pr))

    @bp.post("/planning/types/delete")
    def planning_type_delete():
        """A role type deleted (DEC-20261124-09): only with no role and no fact it owns; its other cells go with it."""
        f = request.form; who = who_fn(); pr = current_process(); s = state(pr)
        t = next((x for x in s["types"] if x["type_code"] == f.get("type_code")), None)
        roles_ = [f"{r['role_no']} {r['role_name']}" for r in (t["roles"] if t else [])]
        owns = t["prepares"] if t else []
        checks = [who_may(who),
                  {"check": "a role type", "ok": bool(t), "says": t["type_name"] if t else "a role type that stands"},
                  {"check": "no role of it", "ok": bool(t) and not roles_, "says": "it has no role" if not roles_ else "delete its roles first: " + "; ".join(roles_)},
                  {"check": "no fact it owns", "ok": bool(t) and not owns, "says": "it owns no fact" if not owns else "give these to another role type first, at step 2: " + "; ".join(owns)}]
        def place():
            at = now()
            TYPES.place([{**{k: t.get(k) or "" for k in TYPES.columns}, "cardinality": "deleted", "set_by": who, "set_on": at}], who)
            gone = [{"fact": fa, "type_code": tc, "level": "", "set_by": who, "set_on": at} for (fa, tc) in s["cells"] if tc == t["type_code"]]
            if gone:
                ENTITLEMENTS.place(gone, who)
        return done("planning.type.delete", who, t["type_name"] if t else "a role type", checks, place,
                    f"{t['type_name'] if t else ''} deleted", url_for("plan.planning_types", process=pr))

    # ── 2 · entitlements ─────────────────────────────────────────────────────────────────────────────────────────────
    def follows(s: dict) -> tuple[set, list]:
        prep = {f: t for (f, t), lv in s["cells"].items() if lv == "prepare"}
        tname = {t["type_code"]: t["type_name"] for t in s["types"]}
        uses = [(r["fact"], r["other_fact"]) for r in q("select fact, other_fact from dims.ref_fact_relation where relation = 'uses'")]
        implied = {(o, prep[f]) for f, o in uses if f in prep and prep.get(o) != prep[f]}
        out = []
        for t in s["types"]:
            if not t["prepares"]:
                continue
            tc = t["type_code"]; takes, gives = {}, {}      # whose facts its own use, either way, and who uses its own (ambiguity #365)
            for f, o in uses:
                if prep.get(f) == tc and prep.get(o) and prep[o] != tc:
                    takes.setdefault(tname[prep[o]], set()).add(s["names"][o])
                if prep.get(o) == tc and prep.get(f) and prep[f] != tc:
                    gives.setdefault(tname[prep[f]], set()).add(s["names"][o])
            out.append({"type_name": t["type_name"], "prepares": t["prepares"], "roles": [f"{r['role_no']}{' at ' + r['context'] if r['context'] else ''}" for r in t["roles"]],
                        "uses_of": {k: sorted(v) for k, v in takes.items()}, "used_by": {k: sorted(v) for k, v in gives.items()}})
        return implied, out

    @bp.get("/planning/entitlements")
    def planning_entitlements():
        try:
            s = state(current_process())
            _, fol = follows(s)
            tname = {t["type_code"]: t["type_name"] for t in s["types"]}
            prep = {fa: tc for (fa, tc), lv in s["cells"].items() if lv == "prepare"}
            for f in s["facts"]:
                f["kind_says"] = "in the cycle" if f["kind"] == "calculated" else "set up by whoever owns it" if f["kind"] == "administrative" else "standing"
                f["prepared_by"] = tname.get(prep.get(f["fact"]))
            # ownership alone is shown and set (ambiguity #137): the matrix opens; opened on one type, the page is that
            # type's entry — every fact, the ones it owns first, the act written out in its cell (ambiguity #264)
            one = next((t for t in s["types"] if t["type_code"] == request.args.get("type")), None)
            facts, types = s["facts"], s["types"]
            if one:
                types = [one]
                fol = [r for r in fol if r["type_name"] == one["type_name"]]
                facts = sorted(facts, key=lambda f: (f["kind"] == "administrative", prep.get(f["fact"]) != one["type_code"]))
            # a second filter, the part of the chain (ambiguity #322): the parts the planning graph's foot names, in its order
            from . import graph as _graph
            areas = [p["label"] for p in _graph.PROCESSES]
            area = request.args.get("area") if request.args.get("area") in areas else ""
            if area:
                facts = [f for f in facts if f.get("function") == area]      # the fact's function (ambiguity #412 (d))
            return show(P_ENT, "Entitlements", "planning_roles", facts=facts, types=types, every_type=s["types"], one=one,
                        cells=s["cells"], follows=fol, areas=areas, area=area)
        except Busy as e:
            return busy("Entitlements", e)

    @bp.post("/planning/entitlements/set")
    def planning_entitlements_set():
        f = request.form; who = who_fn(); s = state(current_process())
        tname = {t["type_code"]: t["type_name"] for t in s["types"]}
        fproc = {r["fact"]: r["process"] for r in q("select fact, process from dims.ref_fact")}
        tproc = {t["type_code"]: t["process"] for t in reg_types()}
        changed, across = {}, []
        for name, tc in f.items():                            # one mark a fact: the role type that owns it
            tag, _, fact = name.partition("|")
            if tag != "o":
                continue
            if fact in fproc and tc in tproc and fproc[fact] != tproc[tc]:
                across.append(f"{fact.replace('_', ' ')} — {tc.replace('_', ' ').lower()}")
            elif fact in s["names"] and tc in tname and s["cells"].get((fact, tc)) != "prepare":
                changed[(fact, tc)] = "prepare"
                for (x, was), lv in s["cells"].items():       # moving a fact clears its former owner
                    if x == fact and was != tc and lv == "prepare":
                        changed[(fact, was)] = ""
        after = {**s["cells"], **changed}
        wrong = []
        for fact, nm in s["names"].items():
            ps = [tname[tc] for (x, tc), lv in after.items() if x == fact and lv == "prepare"]
            if len(ps) != 1:
                wrong.append(f"{nm}: {'nobody owns it' if not ps else ' and '.join(ps) + ' both own it'}")
        moved = sorted((fa, tc) for (fa, tc), v in changed.items() if v == "prepare")
        says = "; ".join(f"{s['names'][fa]} — {tname[tc]}" for fa, tc in moved)
        checks = [who_may(who),
                  {"check": "a fact moved", "ok": bool(moved), "says": says or "no fact has a different owner from the table standing"},
                  {"check": "within one planning process", "ok": not across,
                   "says": "every fact is owned by a role type of its own process" if not across else "no ownership across processes: " + "; ".join(across)},
                  {"check": "exactly one role type owns each fact", "ok": not wrong, "says": "every fact has one" if not wrong else "; ".join(wrong)}]
        at = now()
        return done("planning.entitlements.set", who, f"{len(moved)} facts", checks,
                    lambda: ENTITLEMENTS.place([{"fact": fa, "type_code": tc, "level": v, "set_by": who, "set_on": at} for (fa, tc), v in sorted(changed.items())], who),
                    f"{len(moved)} fact{'s' if len(moved) != 1 else ''} moved — {says}", url_for("plan.planning_entitlements", type=f.get("type") or None, facts=f.get("facts") or None, area=f.get("area") or None, process=current_process()))

    # ── 3 · roles ────────────────────────────────────────────────────────────────────────────────────────────────────
    def next_no() -> str:
        used = [int(r["role_no"]) for r in reg_roles() if str(r["role_no"]).isdigit()]
        return str(max(used) + 1 if used else 1000)

    @bp.get("/planning/roles")
    def planning_roles():
        try:
            s, every = everything()
            chosen = next((t for t in s["types"] if t["type_code"] == request.args.get("type")), None) or next((t for t in s["types"] if t["can_add"]), None)
            return show(P_ROLES, "Roles", "planning_roles", own=s["types"], types=every["types"], n_roles=len(every["roles"]), chosen=chosen, next_no=next_no(), extra=s["extra"])
        except Busy as e:
            return busy("Roles", e)

    @bp.post("/planning/roles/add")
    def planning_role_add():
        f = request.form; who = who_fn(); s = state(current_process())
        t = next((x for x in s["types"] if x["type_code"] == f.get("type_code")), None)
        no = (f.get("role_no") or "").strip()
        own = {d["dim"] for d in (t["dims"] if t else [])}
        place_ = {d: (f.get(d) or "") for d, _ in DIMS if d in own or f.get(d)}      # the type's dimensions, and any the role adds
        valid = all(place_[d["dim"]] in {m["code"] for m in d["members"]} for d in (t["dims"] if t else [])) \
            and all((d, v) in s["label"] for d, v in place_.items() if d not in own)
        ctx = " × ".join(s["label"].get((d, place_[d]), place_[d]) for d, _ in DIMS if place_.get(d))
        clash = [r["role_no"] for r in (t["roles"] if t else []) if all((r.get(d) or "") == place_.get(d, "") for d, _ in DIMS)]
        ever = {str(r["role_no"]) for r in reg_roles()}
        name = (f.get("role_name") or "").strip() or (f"{t['type_name']}, {ctx}" if t and ctx else (t["type_name"] if t else ""))
        checks = [who_may(who),
                  {"check": "a role type", "ok": bool(t), "says": t["type_name"] if t else "a role is of a role type"},
                  {"check": "its number", "ok": no.isdigit() and no not in ever, "says": f"{no} — not used before" if no.isdigit() and no not in ever else (f"{no} has been used — a number is never reused" if no in ever else "a role has a number")},
                  {"check": "its place", "ok": bool(t) and valid and not clash,
                   "says": (f"role {clash[0]} already covers {ctx or 'the whole business'}" if clash else (ctx or "the whole business") if valid else "a member at the type's level for each of its dimensions, and a member the dimension has for any it adds")}]
        return done("planning.role.add", who, f"{no} {name}", checks,
                    lambda: ROLES.place([{"role_no": no, "type_code": t["type_code"], "role_name": name, "purpose": (f.get("purpose") or "").strip(),
                                          "site": place_.get("site", ""), "customer": place_.get("customer", ""), "cost_centre": place_.get("cost_centre", ""),
                                          "status": "live", "set_by": who, "set_on": now()}], who),
                    f"role {no} defined — {name}; nobody holds it until it is assigned", url_for("plan.planning_roles", type=f.get("type_code") or None, process=current_process()))

    @bp.post("/planning/roles/set")
    def planning_roles_set():
        """Roles changed where they are listed (ambiguity #142): a member in a dimension of the type, or the title; the
        number and the type stand. A change is a new row for the same number."""
        f = request.form; who = who_fn(); s = state(current_process())
        of = {t["type_code"]: t for t in s["types"]}
        def title(t: dict, place: dict) -> str:
            ctx = " × ".join(s["label"].get((d, place[d]), place[d]) for d, _ in DIMS if place.get(d))
            return f"{t['type_name']}, {ctx}" if ctx else t["type_name"]
        rows, says, bad = [], [], []
        after = {r["role_no"]: {d: r.get(d) or "" for d, _ in DIMS} for r in s["roles"]}
        for r in s["roles"]:
            t = of[r["type_code"]]; no = r["role_no"]
            old = {d: r.get(d) or "" for d, _ in DIMS}; new = dict(old)
            for d in t["dims"]:
                v = f.get(f"m|{no}|{d['dim']}")
                if v is None:
                    continue
                if v not in {m["code"] for m in d["members"]}:
                    bad.append(f"{no}: {v or 'nothing'} is not a {d['level_name'].lower()}")
                else:
                    new[d["dim"]] = v
            for d, dn in DIMS:                                 # a dimension the type does not name: nothing, or a member it has
                v = f.get(f"m|{no}|{d}")
                if v is None or d in {x["dim"] for x in t["dims"]}:
                    continue
                if v and (d, v) not in s["label"]:
                    bad.append(f"{no}: {v} is not a member of {dn.lower()}")
                else:
                    new[d] = v
            name = f.get(f"t|{no}"); name = r["role_name"] if name is None else name.strip()
            if not name or (new != old and name == r["role_name"] and r["role_name"] == title(t, old)):
                name = title(t, new)                           # a title left as the type and place follows the place
            if new == old and name == r["role_name"]:
                continue
            after[no] = new
            rows.append({"role_no": no, "type_code": r["type_code"], "role_name": name, "purpose": r.get("purpose") or "", **new, "status": "live", "set_by": who, "set_on": now()})
            says.append(f"{no} {name}" + (f" — now at {title(t, new).split(', ', 1)[-1]}" if new != old else ""))
        seen, clash = {}, []
        for r in s["roles"]:
            if of[r["type_code"]]["cardinality"] == "multiple":
                k = (r["type_code"], *(after[r["role_no"]][d] for d, _ in DIMS))
                if k in seen:
                    clash.append(f"{seen[k]} and {r['role_no']}")
                seen[k] = r["role_no"]
        checks = [who_may(who),
                  {"check": "a role changed", "ok": bool(rows), "says": "; ".join(says) or "no role differs from the list standing"},
                  {"check": "each at a member of its type's level", "ok": not bad, "says": "every member is at its type's level, or one the dimension has where the role adds it" if not bad else "; ".join(bad)},
                  {"check": "one role of a type at a place", "ok": not clash, "says": "no two roles of a type share a place" if not clash else "the same type at the same place: " + "; ".join(clash)}]
        return done("planning.roles.set", who, f"{len(rows)} roles", checks, lambda: ROLES.place(rows, who),
                    f"{len(rows)} role{'s' if len(rows) != 1 else ''} changed — {'; '.join(says)}", url_for("plan.planning_roles", process=current_process()))

    @bp.post("/planning/roles/delete")
    def planning_role_delete():
        """A role deleted (DEC-20261124-09): only when nobody is assigned it, ended assignments included; its number is
        not used again."""
        f = request.form; who = who_fn(); s = state(current_process())
        r = next((x for x in s["roles"] if x["role_no"] == f.get("role_no")), None)
        def when(a: dict) -> str:
            if a["live"]:
                return ""
            return f" (ended {a['valid_to']})" if a["valid_to"] and a["valid_to"] < _day_of.the_day() else f" (from {a['valid_from']})"
        held = [a["person"].split("@")[0] + when(a) for a in s["asg"] if r and a["role_no"] == r["role_no"]]
        checks = [who_may(who),
                  {"check": "a role", "ok": bool(r), "says": f"{r['role_no']} {r['role_name']}" if r else "a role that stands"},
                  {"check": "nobody assigned it", "ok": bool(r) and not held, "says": "nobody is assigned it" if not held else "delete its assignments first, at step 4: " + ", ".join(held)}]
        return done("planning.role.delete", who, f"{r['role_no']} {r['role_name']}" if r else "a role", checks,
                    lambda: ROLES.place([{**{k: r.get(k) or "" for k in ROLES.columns}, "status": "deleted", "set_by": who, "set_on": now()}], who),
                    f"role {r['role_no'] if r else ''} deleted — its number is not used again", url_for("plan.planning_roles", process=current_process()))

    # ── 4 · assignments ──────────────────────────────────────────────────────────────────────────────────────────────
    @bp.get("/planning/assignments")
    def planning_assignments():
        try:
            s, every = everything()
            by_no = {r["role_no"]: r for r in every["roles"]}
            tprep = {t["type_code"]: t["prepares"] for t in every["types"]}
            def prepares(r: dict) -> list[str]:
                return [f"{x}{' at ' + r['context'] if r['context'] else ''}" for x in tprep.get(r["type_code"], [])]
            rows = [{**a, **{k: by_no[a["role_no"]][k] for k in ("role_name", "process", "process_name", "scope", "levels", "domain", "domain_name")},
                     "prepares": prepares(by_no[a["role_no"]]) if a["live"] else []} for a in every["asg"] if a["role_no"] in by_no]
            people = [r["principal"] for r in q("select distinct principal from dims.ctl_role_assignment order by 1")]
            plans = _plans(current_process())
            pname = {p["plan"]: p["plan_name"] for p in _plans(None)}
            for r in rows:
                r["plan_name"] = pname.get(r.get("plan") or "", r.get("plan") or "")
            return show(P_ASG, "Assignments", "planning_roles", rows=rows, roles=s["roles"], people=people, today=_day_of.the_day().isoformat(), the_day=f"{_day_of.the_day():%A} {_day_of.the_day().day} {_day_of.the_day():%B %Y}", plans=plans,
                        empty=[{**r, "prepares": prepares(r)} for r in every["roles"] if not r["held"]], cover=[r for r in every["roles"] if len(r["held"]) > 1])
        except Busy as e:
            return busy("Assignments", e)

    def _assign(end: bool):
        f = request.form; who = who_fn(); s = state(current_process())
        person, no = (f.get("person") or "").strip(), (f.get("role_no") or "").strip()
        role = next((r for r in s["roles"] if r["role_no"] == no), None)
        cur = next((a for a in s["asg"] if a["person"] == person and a["role_no"] == no), None)
        known = person in {r["principal"] for r in q("select distinct principal from dims.ctl_role_assignment")}
        today = _day_of.the_day()
        vf = (cur["valid_from"].isoformat() if cur and cur["valid_from"] else "") if end else (f.get("valid_from") or today.isoformat())
        vt = (today - dt.timedelta(days=1)).isoformat() if end else (f.get("valid_to") or "")
        plan = (cur.get("plan") or "") if end and cur else (f.get("plan") or "").strip()
        kept = {p["plan"]: p["plan_name"] for p in _plans(role.get("process") if role else current_process())}
        checks = [who_may(who),
                  {"check": "a plan its process keeps", "ok": not plan or plan in kept,      # the run refuses one too (ambiguity #429 (c))
                   "says": (f"held for the {kept[plan].lower()}" if plan in kept else f"{plan} is not a plan of the role's process") if plan else "held for every plan"},
                  {"check": "a person", "ok": known, "says": person if known else "a person the plan knows"},
                  {"check": "a role", "ok": bool(role), "says": f"{no} {role['role_name']}" if role else "a role that is defined"},
                  {"check": "holding it" if end else "the dates", "ok": bool(cur and cur["live"]) if end else (not vt or vt >= vf),
                   "says": (f"held since {vf}; ended as of {vt}" if cur and cur["live"] else "not holding it") if end else (f"from {vf}" + (f" to {vt}" if vt else ", open") if not vt or vt >= vf else "it ends before it starts")}]
        return done("planning.assignment.end" if end else "planning.assignment.give", who, f"{person} · {no}", checks,
                    lambda: ASSIGNMENTS.place([{"person": person, "role_no": no, "valid_from": vf, "valid_to": vt, "plan": plan, "set_by": who, "set_on": now()}], who),
                    f"{person} {'no longer holds' if end else 'is assigned'} {role['role_name'] if role else no}", url_for("plan.planning_assignments", process=current_process()))

    @bp.post("/planning/assignments/give")
    def planning_assignment_give():
        return _assign(False)

    @bp.post("/planning/assignments/end")
    def planning_assignment_end():
        return _assign(True)

    @bp.post("/planning/assignments/delete")
    def planning_assignment_delete():
        """An assignment deleted (DEC-20261124-09): it should never have been there, so it leaves the screens — written
        as one that ends the day before it begins. Ending it keeps it as history."""
        f = request.form; who = who_fn(); s = state(current_process())
        person, no = (f.get("person") or "").strip(), (f.get("role_no") or "").strip()
        a = next((x for x in s["asg"] if x["person"] == person and x["role_no"] == no), None)
        role = next((r for r in s["roles"] if r["role_no"] == no), None)
        vf = (a["valid_from"] if a and a["valid_from"] else _day_of.the_day())
        checks = [who_may(who),
                  {"check": "an assignment", "ok": bool(a), "says": f"{person} · {no} {role['role_name'] if role else ''}" if a else f"{person} is not assigned {no}"}]
        return done("planning.assignment.delete", who, f"{person} · {no}", checks,
                    lambda: ASSIGNMENTS.place([{"person": person, "role_no": no, "valid_from": vf.isoformat(), "valid_to": (vf - dt.timedelta(days=1)).isoformat(), "set_by": who, "set_on": now()}], who),
                    f"{person}'s assignment to {role['role_name'] if role else no} deleted", url_for("plan.planning_assignments", process=current_process()))
