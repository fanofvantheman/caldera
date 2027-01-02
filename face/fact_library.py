"""The Fact library under Admin (ambiguity #351): every planning fact the build declares, and for each what explains it,
defines it, aggregates it and manages it — read from what is declared (dims.ref_fact and its relations, the
entitlements (who owns each fact, and nothing else — ambiguity #363), the responses to a gap, the measures, the limits of delegation by fact, the register of processes, and the planning graph's objects — which
object includes each fact, ambiguity #368).
Whatever is not declared is said as not declared yet: the screen is also the list of what is left to do.

One thing is set here (ambiguity #364): who sees a fact — open, everyone in the main plan, or controlled, kept to those let
in — by whoever sets up the roles of the fact's planning process. A screen that shows a controlled fact is closed to all
but whoever prepares one of its facts or holds the screen's own right (face/__init__.py). Everything else is read.

A fact is atomic (entered or loaded), calculated (worked from others on the way) or for consumption (read, judged or decided
on); when it is set — in the cycle, or standing — is a column of its own (ambiguity #407). For a fact for consumption the page
follows the responses to its kind of gap to the atomic facts in the cycle that answer it, and says of each whether it is the
same role's or another's.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import datetime as dt

from calc import held
from chassis import receipts
from chassis.landing import LogLanding
from chassis.warehouse import Busy, q
from flask import abort, redirect, request, url_for

from . import FACT, _entries as menu_entries, closed_plan, conform, dimensions, graph, planning_roles, reads
from .words import dim

# what a fact is (ambiguity #407): who moves the number — the word, as shown, and what it means; the one place they are named
ROLES = (("atomic", "Atomic", "entered or loaded — a person's act or a load sets it, and its owner pushes it"),
         ("calculated", "Calculated", "worked from others on the way, to be worked into something else"),
         ("consumption", "For consumption", "read, judged or decided on — a line of a statement, or a gap someone answers for"),
         ("set_up", "Set-up", "not a fact of the plan"))
ROLE_NAME = {k: n for k, n, _ in ROLES}
KIND_NAME = {"calculated": "in the cycle", "standing": "standing", "administrative": "set-up"}      # "calculated" is a plan's word (ambiguity #404 (b))
KIND_SAYS = {"calculated": "set in the cycle", "standing": "set on its own, when its own event happens, and dated", "administrative": "set-up, not a fact of the plan"}
WHEN = (("calculated", "in the cycle"), ("standing", "standing"))      # When it is set: its filter's choices; set-up has none (#407 (e))
GAP_NAME = {"short": "short", "excess": "excess", "above_cover": "held above cover"}
WAY_SAYS = {"worked_from": "worked from it", "decided_in_light_of": "decided in light of it"}      # the two ways a fact uses another (ambiguity #365)
# how a dimension's members combine (ambiguity #373 (c)): the four words, and what each means for the total and the split
COMBINE = {"add": "its members add", "overlap": "its members overlap — the total is their union, the overlap a line of its own",
           "balance": "a balance over it — read at the end, never summed",
           "apart": "each by itself, no total"}
READING = {"physical": "Physical", "financial": "Financial", "text": "Words"}      # words: shown, never totalled or split (ambiguity #409 (d))
# how a plan — the IBP plan, the forecast, the budget (ambiguity #398) — comes by a fact (#395 (c), (j)): the word, and what it
# means — the one place they are named. A fact taken says whether the plan adjusts it; the key is the filter's choice
COMES_BY = (("source", "Source", "owns the number: entered here, or loaded from outside"),
            ("worked", "Calculated", "calculated here by the one rule, from what this plan holds — never loaded"),
            ("taken_adjusted", "Taken, adjusted", "loaded from the plan that owns the number, then adjusted here: the total is the original plus the adjustment"),
            ("taken_whole", "Taken whole", "loaded from the plan that owns the number and used as it is"),
            ("allocated", "Allocated", "a finer reading of a number owned coarser, worked from the amount and a basis; it adds back to the amount"),
            ("rests_on", "Rested on", "not held here, and a figure this plan works rests on it"),
            ("not_held", "Not held", "this plan neither holds it nor rests on it"))
COMES_NAME = {k: n for k, n, _ in COMES_BY}
COMES_SAYS = {k: s for k, _, s in COMES_BY}


def _comes(r: dict) -> str:
    """The key of how a process comes by a fact: a fact taken is adjusted there or used whole."""
    return ("taken_adjusted" if r["adjusted"] else "taken_whole") if r["comes_by"] == "taken" else r["comes_by"]
FILTER_KEYS = ("function", "object", "access", "category", "when", "measure", "held", "closed")      # the list's filters, kept across its forms
SPLIT_SHOWN = 12                                # the members a split shows, the largest first; the rest are counted
FUNCTIONS = ("Demand", "Distribution", "Supply", "Materials")      # where a fact sits in the chain (ambiguity #412); set-up has none
NOT_PLACED = "-"                                # the filter's choice for a fact no object on the graph includes (ambiguity #368)
# who sees a fact (ambiguity #364): the two words, as said and what each means — the one place they are named
ACCESS = (("open", "Open", "everyone sees it in the main plan, to look at"),
          ("controlled", "Controlled", "seen only by whoever prepares a fact on a screen that shows it, or has been given that screen"))
ACCESS_NAME = {k: n for k, n, _ in ACCESS}
# a fact's grain, set here by whoever sets up the business (ambiguity #414 (b), (f), #415)
GRAIN_VERB = "register.dimensions.maintain"
GRAIN = LogLanding("plan", "reg_fact_grain", ["act_id", "fact", "dimension", "level", "role", "ord", "set_by", "set_on"])
# the words a fact holds one level twice by, a pair each — the build's (ambiguity #408 (e))
PAIRS = (("from", "to"), ("parent", "component"), ("drawn", "made"), ("short", "not made"))


def _grain_dims(levels: list[dict]) -> list[dict]:
    """The dimensions and their levels for the picker, under the names in force."""
    out: dict = {}
    for x in levels:
        g = out.setdefault(x["dimension"], {"dimension": x["dimension"], "name": dim(x["dimension"]), "levels": []})
        g["levels"].append({"level": x["level"], "name": dim(x["dimension"], x["level"]), "says": x.get("says") or ""})    # its sentence (#419 (e))
    return list(out.values())

STYLE = """<style>table.lib td{vertical-align:top}table.lib td:first-child{min-width:8rem;max-width:10rem;overflow-wrap:anywhere}table.lib td:nth-child(2){min-width:13rem}table.lib td:nth-child(3){min-width:26rem;max-width:34rem}
main:has(table.lib){max-width:none}main:has(table.lib) form.toolbar{flex-wrap:wrap}.libwrap{overflow:auto;max-height:78vh}table.lib{overflow:visible;width:max-content;min-width:100%}
table.lib thead th{position:sticky;top:0;z-index:2;background:var(--soft);vertical-align:bottom}
table.lib td:nth-child(-n+2){position:sticky;left:0;z-index:1;background:var(--panel)}table.lib thead th:nth-child(-n+2){left:0;z-index:3}
table.lib td:nth-child(2),table.lib thead th:nth-child(2){box-shadow:inset -1px 0 0 var(--line,#ccc)}
table.attr td{vertical-align:top}table.attr td:first-child{width:13rem}table.attr td:nth-child(2){width:14rem;color:var(--muted)}
.nd{color:var(--faint);font-style:italic}
a.plus{display:inline-block;width:1.2rem;height:1.2rem;line-height:1.1rem;margin-right:.4rem;text-align:center;border:1px solid var(--ink);border-radius:.3rem;background:var(--panel);color:var(--ink);text-decoration:none;font-weight:600;font-size:.85rem;letter-spacing:0}a.plus:hover{background:var(--ink);color:var(--paper)}
.cross{color:var(--muted)}
dialog.owner-dlg{border:1px solid var(--ink);border-radius:.4rem;background:var(--panel);color:var(--ink);padding:1rem 1.2rem;max-width:34rem}dialog.owner-dlg::backdrop{background:rgba(0,0,0,.25)}
.shut{font-weight:700}select.access{font:inherit;font-size:.85rem;border:1px solid var(--line,#ccc);border-radius:.3rem;background:var(--panel);color:inherit;padding:.1rem .3rem}</style>"""

LIST = """<h1>Fact library<small>every planning fact · what explains it, defines it, aggregates it and manages it</small></h1>
<p class="hint">A fact is something the plan holds at a grain and someone answers for. An <b>atomic</b> fact is entered or loaded. A <b>calculated</b> fact is worked from others on the way. A fact <b>for consumption</b> is read, judged or decided on. <b>When it is set</b> says whether it is set in the cycle or standing — maintained on its own, when its own event happens. Open a fact to see everything declared about it, and what is not declared yet.</p>
<form class="toolbar" method="get">{{ context_fields() }}{% if opened %}<input type="hidden" name="open" value="{{ opened|join(',') }}">{% endif %}{% for f in filters %}<label>{{ f.label }}<select name="{{ f.key }}" onchange="this.form.submit()"><option value="">all</option>{% for v, l in f.options %}<option value="{{ v }}" {{ 'selected' if f.on == v }}>{{ l }}</option>{% endfor %}</select></label>{% endfor %}<span class="small muted">{{ rows|length }} of {{ total }} facts</span></form>
<form method="post" action="{{ url_for('plan.fact_library_access') }}">{% for f in filters if f.on %}<input type="hidden" name="{{ f.key }}" value="{{ f.on }}">{% endfor %}{% if opened %}<input type="hidden" name="open" value="{{ opened|join(',') }}">{% endif %}
<div class="libwrap"><table class="lib"><thead><tr><th title="The fact's code: what the registers, the rights and the addresses refer to, and what a number's source is named by.">Code</th><th>Fact</th><th>Description</th><th title="Where the fact sits in the chain: Demand, Distribution, Supply or Materials. A finance fact sits where its numbers arise; set-up has none.">Function</th>{% for rv, rn in review_cols %}<th title="The report the fact is on in {{ rn|lower }}{% if rv in reviews %}, and a mark where closing the review approves the fact{% else %}, which has no review: what it reads is agreed when the plan closes{% endif %}. The plus opens the page's cut, its condition, who produces it and its commentary fact."><a class="plus" href="{{ toggle[rv] }}" title="{{ 'Close' if rv in opened else 'Open' }} the page's own fields in the {{ rn|lower }}">{{ '−' if rv in opened else '+' }}</a>{{ rn }}</th>{% if rv in opened %}<th>Cut, in {{ rn|lower }}</th><th>Condition, in {{ rn|lower }}</th><th>Produced by, in {{ rn|lower }}</th><th>Commentary fact, in {{ rn|lower }}</th>{% endif %}{% endfor %}<th title="The object on the planning graph that includes the fact.">On the graph</th><th>What it is</th><th title="How the fact reads on a closed plan, in the reports the plan is read through: held — written at the close; from held figures — worked when read, from nothing else; live — read from something that can change after the close.">On a closed plan</th><th title="In the cycle: set as the plan is made. Standing: maintained on its own, when its own event happens, and dated.">When it is set</th><th>Held by</th><th title="How much of its figures in {{ version_name }} reads in a no member at the grain it is held at: written at a coarser grain, and not yet spread by a planner. Empty: none can.">In a no member</th><th title="How many times its grain has been changed. Its page lists each change — who, when, from what to what.">Grain changes</th>{% for p, n in plans %}<th title="How the {{ n }} comes by the fact. The plus opens the grain it holds it at, who owns it there, the plan it is taken from and the plan it is read against."><a class="plus" href="{{ toggle[p] }}" title="{{ 'Close' if p in opened else 'Open' }} the grain, the owner, where it is taken from and what it is read against in the {{ n }}">{{ '−' if p in opened else '+' }}</a>In {{ n }}</th>{% if p in opened %}<th>Grain in {{ n }}</th><th>Owner in {{ n }}</th><th title="The plan the {{ n }} takes the fact from.">Taken from, in {{ n }}</th><th title="What the {{ n }} calculates the fact from, by code.">Calculated from, in {{ n }}</th><th title="The plan the {{ n }} is read against, where both hold the fact.">Read against, in {{ n }}</th>{% endif %}{% endfor %}<th>Physical</th><th>Financial</th><th title="The line of the statement the fact carries money into — a trial-balance number. Empty: no money, or money that is no such number.">Measure</th><th title="The tables that hold its figures.">Figures held in</th><th>Answered for by</th><th title="Open: everyone sees it in the main plan. Controlled: a screen that shows it opens only for whoever prepares one of the screen's facts, or has been given the screen.">Seen by</th><th>Not declared yet</th></tr></thead><tbody>
{% for r in rows %}<tr><td class="small"><code>{{ r.fact }}</code></td><td><a href="{{ url_for('plan.fact_library_fact', fact=r.fact) }}"><b>{{ r.fact_name }}</b></a></td><td class="small">{{ r.says }}</td>
<td class="small">{{ r.function or '' }}</td>
{% for rv, rn in review_cols %}{% set x = r.in_review.get(rv) %}<td class="small">{% if x and x.page %}<a href="{{ x.page.href or '#' }}">{{ x.page.page_label }}</a>{% endif %}{% if x and x.approved %} <span class="mark" title="Closing the {{ rn|lower }} approves the fact as it stands">✓ approved here</span>{% endif %}</td>{% if rv in opened %}<td class="small">{{ x.page.cut if x and x.page }}</td><td class="small">{{ x.page.condition if x and x.page }}</td><td class="small">{{ x.page.by if x and x.page }}</td><td class="small">{% if x and x.page and x.page.commentary_fact %}<a href="{{ url_for('plan.fact_library_fact', fact=x.page.commentary_fact) }}">{{ x.page.commentary_name }}</a>{% elif x and x.page %}<span class="nd">none yet</span>{% endif %}</td>{% endif %}{% endfor %}
<td class="small">{% if r.object %}{{ r.object }}{% elif r.category != 'set_up' %}<span class="nd">not placed yet</span>{% endif %}</td>
<td>{% if r.category %}{{ role_name[r.category] }}{% else %}<span class="nd">not declared yet</span>{% endif %}</td>
<td class="small">{% if r.category != 'set_up' %}<span title="{{ r.closed.why }}"{% if r.closed.kind == 'no_report' %} class="nd"{% endif %}>{{ r.closed.name }}</span>{% endif %}</td>
<td class="small">{{ kind_name.get(r.kind, '') if r.kind != 'administrative' }}</td>
<td class="small">{% if may_grain and r.kind != 'administrative' %}<a href="#" class="grain-pick" data-fact="{{ r.fact }}" data-name="{{ r.fact_name }}" data-parts="{{ r.parts|tojson|forceescape }}" title="Set the grain of {{ r.fact_name }}{{ ' — set by ' ~ r.grain_set_by ~ ' on ' ~ r.grain_set_on[:10] if r.grain_set_by }}">{{ r.grain or 'none — choose' }}</a>{% else %}<span{% if r.grain_set_by %} title="set by {{ r.grain_set_by }} on {{ r.grain_set_on[:10] }}"{% endif %}>{{ r.grain }}</span>{% endif %}</td>
<td class="small n">{% if r.no_member is not none %}<a href="{{ url_for('plan.fact_library_fact', fact=r.fact) }}" title="{{ r.no_member_says }}">{{ r.no_member }}</a>{% endif %}</td>
<td class="small n">{% if r.changes %}<a href="{{ url_for('plan.fact_library_fact', fact=r.fact) }}">{{ r.changes }}</a>{% endif %}</td>
{% for p, n in plans %}{% set x = r.within.get(p) %}<td class="small">{% if x %}<span title="{{ x.says }}"{% if x.key == 'not_held' %} class="nd"{% endif %}>{{ x.name }}</span>{% endif %}</td>{% if p in opened %}<td class="small">{% if x and x.grain %}{{ x.grain }}{% endif %}</td><td class="small">{% if x %}{% if x.may_own %}<a href="{{ (x.owner and x.owner.href) or url_for('plan.planning_entitlements', process=x.process) }}" class="owner-pick" data-fact="{{ r.fact }}" data-name="{{ r.fact_name }}" data-process="{{ x.process }}" data-type="{{ x.owner_type or '' }}">{{ x.owner.text if x.owner else 'no owner named — choose' }}</a>{% elif x.owner %}{% if x.owner.href %}<a href="{{ x.owner.href }}">{{ x.owner.text }}</a>{% else %}{{ x.owner.text }}{% endif %}{% elif x.key != 'not_held' %}<span class="nd">no owner named</span>{% endif %}{% endif %}</td><td class="small">{% if x and x.taken_from %}{{ x.taken_from }}{% endif %}</td><td class="small">{% if x and x.key == 'worked' %}{% for c in r.components %}<a href="{{ url_for('plan.fact_library_fact', fact=c) }}"><code>{{ c }}</code></a>{{ ', ' if not loop.last }}{% endfor %}{% endif %}</td><td class="small">{% if x and x.read_against %}{{ x.read_against }}{% endif %}</td>{% endif %}{% endfor %}
<td class="small">{% if r.physical is none %}<span class="nd">not declared yet</span>{% elif r.physical != 'none' %}{{ r.physical }}{% endif %}</td>
<td class="small">{% if r.valued_name %}{{ r.valued_name }}{% elif r.rates %}{{ r.financial or '$' }}, at {% for x in r.rates %}<a href="{{ url_for('plan.fact_library_fact', fact=x.fact) }}">{{ x.name }}</a>{{ ' and ' if not loop.last }}{% endfor %}{% elif r.financial is none %}<span class="nd">not declared yet</span>{% elif r.financial != 'none' %}{{ r.financial }}{% endif %}</td>
<td class="small">{{ pnl.get(r.pnl_line, '') }}</td>
<td class="small">{% if r.held_in %}{{ r.held_in }}{% elif r.category != 'set_up' %}<span class="nd">not tied yet</span>{% endif %}</td>
<td class="small">{% for i in r.answers %}{% if r.own_may %}<a href="{{ i.href or '#' }}" class="owner-pick" data-fact="{{ r.fact }}" data-name="{{ r.fact_name }}" data-process="{{ r.process }}" data-type="{{ r.own_type or '' }}">{{ i.text }}</a>{% elif i.href %}<a href="{{ i.href }}">{{ i.text }}</a>{% else %}{{ i.text }}{% endif %}{{ ', ' if not loop.last }}{% else %}{% if r.own_may %}<a href="{{ url_for('plan.planning_entitlements', process=r.process) }}" class="owner-pick" data-fact="{{ r.fact }}" data-name="{{ r.fact_name }}" data-process="{{ r.process }}" data-type="">nobody yet — choose</a>{% else %}nobody yet{% endif %}{% endfor %}</td>
<td class="small">{% if r.access is none %}{% elif r.may %}<select name="a|{{ r.fact }}" class="access{{ ' shut' if r.access == 'controlled' }}">{% for k, n, s in access %}<option value="{{ k }}" title="{{ s }}" {{ 'selected' if r.access == k }}>{{ n }}</option>{% endfor %}</select>{% else %}<span class="{{ 'shut' if r.access == 'controlled' }}">{{ access_name[r.access] }}</span>{% endif %}{% if r.closes %}<div class="small muted">closes {{ r.closes|join(', ') }}</div>{% endif %}</td>
<td class="small">{% if r.missing %}{{ r.missing|length }} of {{ r.asked }}{% endif %}</td></tr>{% else %}<tr><td colspan="99" class="muted">No fact matches.</td></tr>{% endfor %}
</tbody></table></div>
<script>(() => { const t = document.querySelector("table.lib"); if (!t) return;        // the Code and Fact columns stay in view across: the second sits where the first ends
  const pin = () => { const c = t.querySelector("thead th"); if (!c) return; const w = c.getBoundingClientRect().width + "px";
    t.querySelectorAll("thead th:nth-child(2), tbody td:nth-child(2)").forEach(x => x.style.left = w); };
  pin(); addEventListener("resize", pin); if (window.ResizeObserver) new ResizeObserver(pin).observe(t.querySelector("thead th")); })();</script>
{% if may_any %}<p><button class="primary">Save who sees each fact</button> <span class="hint">saved by {{ who }} — the menu follows when the run that comes after is done</span></p>{% endif %}</form>
<dialog id="owner-dlg" class="owner-dlg"><form method="post" action="{{ url_for('plan.fact_library_owner') }}">{% for f in filters if f.on %}<input type="hidden" name="{{ f.key }}" value="{{ f.on }}">{% endfor %}{% if opened %}<input type="hidden" name="open" value="{{ opened|join(',') }}">{% endif %}
<input type="hidden" name="fact"><input type="hidden" name="owner_process">
<h3>Who owns <span data-say="name"></span> in <span data-say="process"></span></h3>
<p class="small muted">One owner holds for every plan of <span data-say="process"></span>: the one chosen here owns it in each of them. A role type is chosen from those standing; none is made here.</p>
<table class="pick"><thead><tr><th></th><th>Role type</th><th>Domain</th></tr></thead><tbody data-say="types"></tbody></table>
<p><button class="primary" value="choose">Choose</button> <button type="button" data-close>Cancel</button></p></form></dialog>
<script>(() => { const dlg = document.getElementById("owner-dlg"), CH = {{ choices|tojson }}, PN = {{ processes|tojson }};
  if (!dlg || !dlg.showModal) return;          // a browser without the dialogue: the name stays the link to the entitlements
  const esc = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"})[c]);
  document.addEventListener("click", e => { const a = e.target.closest("a.owner-pick"); if (!a) return; e.preventDefault();
    const fm = dlg.querySelector("form"), pr = a.dataset.process, cur = a.dataset.type;
    fm.fact.value = a.dataset.fact; fm.owner_process.value = pr;
    dlg.querySelectorAll("[data-say=name]").forEach(x => x.textContent = a.dataset.name); dlg.querySelectorAll("[data-say=process]").forEach(x => x.textContent = PN[pr] || pr);
    dlg.querySelector("[data-say=types]").innerHTML = (CH[pr] || []).map(t => "<tr><td><input type='radio' name='type_code' required value='" + esc(t.code) + "'" + (t.code === cur ? " checked" : "") + " id='ot-" + esc(t.code) + "'></td><td><label for='ot-" + esc(t.code) + "'>" + esc(t.name) + "</label></td><td>" + esc(t.domain) + "</td></tr>").join("") || "<tr><td colspan='3' class='muted'>No role type stands in this planning process.</td></tr>";
    dlg.showModal(); });
  dlg.querySelector("[data-close]").addEventListener("click", () => dlg.close()); })();</script>
{% if may_grain %}<dialog id="grain-dlg" class="owner-dlg"><form method="post" action="{{ url_for('plan.fact_library_grain') }}">{% for f in filters if f.on %}<input type="hidden" name="{{ f.key }}" value="{{ f.on }}">{% endfor %}{% if opened %}<input type="hidden" name="open" value="{{ opened|join(',') }}">{% endif %}
<input type="hidden" name="fact"><h3>The grain of <span data-say="gname"></span></h3>
<p class="small muted">Each dimension it is held by, at a level; where it is held twice at one level, the words each is held by. One grain for every period. A change writes nothing: its figures stay at the grain they were written at and are read at the new one — the next page says how, before anything is set.</p>
<table class="pick"><thead><tr><th>Dimension</th><th>Level</th><th>Held twice as</th><th>What a member of the level is</th></tr></thead><tbody>{% for d in grain_dims %}<tr><td>{{ d.name }}</td><td><select name="l|{{ d.dimension }}" class="access"><option value="" data-mean="">not held</option>{% for lv in d.levels %}<option value="{{ lv.level }}" data-mean="{{ lv.says }}" title="{{ lv.says }}">{{ lv.name }}</option>{% endfor %}</select></td><td><select name="t|{{ d.dimension }}" class="access"><option value="">once</option>{% for a, b in pairs %}<option value="{{ loop.index0 }}">{{ a }} and {{ b }}</option>{% endfor %}</select></td><td class="small muted" data-says-of="{{ d.dimension }}"></td></tr>{% endfor %}</tbody></table>
<p class="small muted">Only levels are offered: an attribute — an account's channel, the stores a ship-to serves — selects figures and holds none. What the plan does and does not do at each level: <a href="{{ url_for('plan.dimension_behaviours') }}">What each dimension does</a>.</p>
<p><button class="primary" value="set">Set the grain</button> <button type="button" data-close>Cancel</button></p></form></dialog>
<script>(() => { const dlg = document.getElementById("grain-dlg"), PAIRS = {{ pairs|tojson }};
  if (!dlg || !dlg.showModal) return;
  const says = () => dlg.querySelectorAll("select[name^='l|']").forEach(s => { const c = dlg.querySelector("[data-says-of='" + s.name.slice(2) + "']");
    if (c) c.textContent = (s.selectedOptions[0] || {}).dataset ? s.selectedOptions[0].dataset.mean || "" : ""; });
  dlg.addEventListener("change", says);
  document.addEventListener("click", e => { const a = e.target.closest("a.grain-pick"); if (!a) return; e.preventDefault();
    const fm = dlg.querySelector("form"), parts = JSON.parse(a.dataset.parts || "[]");
    fm.fact.value = a.dataset.fact; dlg.querySelector("[data-say=gname]").textContent = a.dataset.name;
    fm.querySelectorAll("select").forEach(s => s.value = "");
    parts.forEach(p => { const l = fm.elements["l|" + p.dimension]; if (l) l.value = p.level;
      if (p.role) { const i = PAIRS.findIndex(x => x.includes(p.role)); const t = fm.elements["t|" + p.dimension]; if (t && i >= 0) t.value = String(i); } });
    says(); dlg.showModal(); });
  dlg.querySelector("[data-close]").addEventListener("click", () => dlg.close()); })();</script>{% endif %}
<p class="hint">The facts and what each carries are declared in the build; who answers for each is set under <a href="{{ url_for('plan.planning_entitlements') }}">Planning roles › Entitlements</a>. Two things are set on this page. A fact's grain — what it is <b>held by</b> — by whoever sets up the business{% if not may_grain %} ({{ grain_setters|join(', ') or 'nobody yet' }}){% endif %}: a change writes nothing — its figures stay at the grain they were written at and are read at the new one, a level they were never written at in its no member. Who sees a fact, by whoever sets up its planning process's roles{% if not may_any %} — {{ setters|join(', ') or 'nobody yet' }}{% endif %}: an <b>open</b> fact is seen by everyone in the main plan, to look at; a screen that shows a <b>controlled</b> fact opens only for whoever prepares one of the screen's facts, or has been given the screen.</p>""" + STYLE

FACT_PAGE = """<h1>{{ f.fact_name }}<small>{{ role_name.get(f.category, 'a fact') }} · {{ f.function or ('set-up' if f.category == 'set_up' else 'in no part of the chain') }} · <a href="{{ url_for('plan.fact_library') }}">Fact library</a></small></h1>
<p class="lede">{{ f.says }}</p>
<p class="small muted">Code <code>{{ f.fact }}</code></p>
<table class="attr"><thead><tr><th>Group</th><th>Attribute</th><th>Declared</th></tr></thead><tbody>
{% for title, says, rows in groups %}{% for a in rows %}<tr><td>{% if loop.first %}<b>{{ title }}</b><div class="small muted">{{ says }}</div>{% endif %}</td><td>{{ a.label }}</td>
<td>{% if a['items'] %}{% for i in a['items'] %}<div>{% if i.href %}<a href="{{ i.href }}">{{ i.text }}</a>{% else %}{{ i.text }}{% endif %}{{ i.mark or '' }}{% if i.note %} <span class="small muted">— {{ i.note }}</span>{% endif %}</div>{% endfor %}{% else %}<span class="nd">{{ a.none or 'not declared yet' }}</span>{% endif %}{% if a.says %}<div class="small muted">{{ a.says }}</div>{% endif %}</td></tr>{% endfor %}{% endfor %}
</tbody></table>
<p class="hint">{{ missing|length }} of {{ asked }} attributes are not declared yet{% if missing %}: {{ missing|join(' · ') }}{% endif %}.</p>
{% if nm_rows %}<p id="no-members"><b>In a no member in {{ version|planfull }}</b> — what its figures written at a coarser grain read in, in the plan's own periods{% if not nm_open %}; this plan is closed or actual, so nothing in it is spread{% endif %}. {% if nm_may %}A spread moves a share of a no member's figures to each member under its parent: it is your edit, saved and owned like any other; what is not shared stays in the no member.{% elif nm_why %}{{ nm_why }}{% endif %}</p>
<table class="nm"><thead><tr><th>Held by</th><th>Under</th><th class="n">In the no member</th><th>Periods</th><th>Spread standing</th>{% if nm_may %}<th></th>{% endif %}</tr></thead><tbody>
{% for r in nm_rows %}<tr><td>{{ r.part_words }}</td><td>{{ r.under or 'nothing — never held by it' }}</td><td class="n">{{ r.amount }}</td><td>{{ r.first }} to {{ r.last }}</td><td class="small">{% for x in r.standing %}{{ x.member }} {{ '%.0f'|format(x.share * 100) }}%{{ ', ' if not loop.last }}{% else %}<span class="nd">none</span>{% endfor %}</td>{% if nm_may %}<td>{% if not r.answers %}<span class="nd" title="Spread by whoever prepares it where {{ r.under or 'the whole fact' }} stands">another's</span>{% elif r.members %}<a href="#" class="spread-pick" data-row="{{ loop.index0 }}">Spread</a>{% else %}<span class="nd" title="The build does not list the members of this level">no members listed</span>{% endif %}</td>{% endif %}</tr>{% endfor %}
</tbody></table>
{% if nm_may %}<dialog id="spread-dlg" class="owner-dlg"><form method="post" action="{{ url_for('plan.fact_library_spread', fact=f.fact) }}"><input type="hidden" name="row">
<h3>Spread the no member under <span data-say="under"></span></h3>
<p class="small muted">A share of what reads in it, in {{ version|planfull }}'s own periods, to each member under it. Leave a member empty to give it nothing; all empty takes the spread back.</p>
<table class="pick"><thead><tr><th>Member</th><th class="n">Share, %</th></tr></thead><tbody data-say="members"></tbody></table>
<p><button class="primary">Spread</button> <button type="button" data-close>Cancel</button></p></form></dialog>
<script>(() => { const dlg = document.getElementById("spread-dlg"), ROWS = {{ nm_js|tojson }}; if (!dlg || !dlg.showModal) return;
  const esc = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"})[c]);
  document.addEventListener("click", e => { const a = e.target.closest("a.spread-pick"); if (!a) return; e.preventDefault();
    const r = ROWS[+a.dataset.row], fm = dlg.querySelector("form"); fm.row.value = a.dataset.row;
    dlg.querySelector("[data-say=under]").textContent = r.under || "nothing";
    dlg.querySelector("[data-say=members]").innerHTML = r.members.map(m => "<tr><td>" + esc(m) + "</td><td><input name='s|" + esc(m) + "' inputmode='decimal' size='6' value='" + (r.shares[m] != null ? esc(Math.round(r.shares[m] * 1000) / 10) : "") + "'></td></tr>").join("");
    dlg.showModal(); });
  dlg.querySelector("[data-close]").addEventListener("click", () => dlg.close()); })();</script>{% endif %}{% endif %}""" + STYLE

CONFIRM = """<h1>Set the grain of {{ fact_name }}<small><a href="{{ back }}">Fact library</a></small></h1>
<p class="lede">From {{ was or 'nothing' }} to <b>{{ now }}</b>.</p>
<p>Nothing written changes. Its {{ '{:,}'.format(total) }} figures stay at the grain they were written at, and are read at the new grain: each part of it reads as below.</p>
<table><thead><tr><th>Held by</th><th>How its figures read</th></tr></thead><tbody>{% for x in parts %}<tr><td>{{ x.words }}</td><td>{{ x.how }}</td></tr>{% endfor %}</tbody></table>
<p>How much will read in a no member, in each plan:</p>
<table><thead><tr><th>Plan</th><th>Reading</th><th class="n" title="How many cells its figures make at the new grain">Cells read</th><th class="n">Total</th><th class="n">In a no member</th><th class="n">Share</th><th>Periods in a no member</th></tr></thead><tbody>{% for x in preview %}<tr><td>{{ x.plan|planfull if x.plan else 'every plan alike' }}</td><td>{{ x.reading }}</td><td class="n">{{ '{:,}'.format(x.n or 0) }}</td><td class="n">{{ x.total_said }}</td><td class="n">{{ x.none_said }}</td><td class="n">{{ x.share_said }}</td><td>{{ x.periods_said }}</td></tr>{% endfor %}</tbody></table>
{% if limits %}<p>What the plan does not do at the levels of the new grain — check the process you have in mind against it:</p>
<table><thead><tr><th>Held by</th><th>What the plan does not do there</th><th>Kept</th></tr></thead><tbody>{% for x in limits %}<tr><td>{{ x.words }}</td><td>{{ x.says }}</td><td class="small">{{ x.kept_said }}</td></tr>{% endfor %}</tbody></table>{% endif %}
<p class="hint">One grain for every period. Actuals and closed plans are never rewritten: they read at the new grain as they were written. A figure reads in a no member only where it was never held by the level; an open plan's figures leave it when a planner spreads them on the fact's page, and nothing is entered or loaded into one. Setting the grain back reads every figure as before.</p>
<form method="post" action="{{ url_for('plan.fact_library_grain') }}">{% for k, v in form %}<input type="hidden" name="{{ k }}" value="{{ v }}">{% endfor %}<input type="hidden" name="confirm" value="{{ total }}">
<p><button class="primary">Set the grain — nothing written changes</button> <a href="{{ back }}">Cancel</a></p></form>"""


def _item(text, href=None, note=None) -> dict:
    return {"text": text, "href": href, "note": note}


def _attr(label, items=None, says=None, none=None, optional=False) -> dict:
    """One attribute of a fact: what is declared (a list of things said, each perhaps a link), or nothing — said as
    not declared yet, and counted as missing unless the attribute does not apply to this fact (`optional`)."""
    return {"label": label, "items": [i for i in (items or []) if i], "says": says, "none": none, "optional": optional}


def _money(x) -> str:
    return f"{float(x):,.0f}"


def _load() -> dict:
    """Everything declared about the facts, read once a page."""
    facts = q("select * from dims.ref_fact order by ord")
    names = {f["fact"]: f["fact_name"] for f in facts}
    rel = q("select fact, relation, way, other_fact from dims.ref_fact_relation")
    type_rows = q("select type_code, type_name, process from dims.planning_role_type")
    types = {t["type_code"]: t["type_name"] for t in type_rows}
    # a role type's name opens its entitlements, in its own planning process: where who answers for a fact is set
    type_href = {t["type_code"]: url_for("plan.planning_entitlements", process=t["process"], type=t["type_code"]) for t in type_rows}
    ent: dict[str, dict[str, list[str]]] = {}
    for e in q("select fact, type_code, level from dims.planning_entitlement order by fact, type_code"):
        ent.setdefault(e["fact"], {}).setdefault(e["level"], []).append(e["type_code"])
    people: dict[tuple, list[str]] = {}
    for a in q("select distinct fact, type_code, person, site from dims.planning_authority where level = 'prepare' order by person"):
        people.setdefault((a["fact"], a["type_code"]), []).append(a["person"] + (f" at {a['site']}" if a.get("site") else ""))
    # what a fact is valued in, in words (ambiguity #425 (e)): the profit steered by — whichever definition the business names —
    # working capital, or its own money
    steered = (q("select measure_name from dims.ref_gap_measure where steered") or [{}])[0].get("measure_name")
    measures = {"steered": {"measure": "steered", "stock": False, "measure_name": f"the profit steered by ({steered.lower()})" if steered else "the profit steered by — none named yet"},
                "working_capital": {"measure": "working_capital", "stock": True, "measure_name": "working capital"},
                "own_money": {"measure": "own_money", "stock": False, "measure_name": "its own money"}}
    limits = {l["fact"]: l for l in q("select * from dims.ref_delegation_limit")}      # by fact (ambiguity #383 (a))
    responses = q("select * from dims.ref_response order by ord")
    grid = q("select relation, label, unit, rollup_says, grid_label from plan.ref_grid_measure order by grid, ord")
    processes = {p["process"]: p["process_name"] for p in q("select process, process_name from dims.ref_process")}
    pnl = {p["pnl_line"]: p["line_name"] for p in q("select pnl_line, line_name from dims.ref_pnl_line order by ord")}      # ambiguity #410
    try:                                                # the review each fact belongs to (ambiguity #377 (a), (h))
        reviews = {r["review"]: r["review_name"] for r in q("select review, review_name from dims.ref_review order by process, ord")}
    except Exception:                                   # noqa: BLE001 — a warehouse not yet built with the reviews
        reviews = {}
    figures: dict[str, list[dict]] = {}                 # where each fact's figures are held (ambiguity #373 (a))
    for g in q("select * from dims.ref_fact_figure order by fact, reading desc"):
        figures.setdefault(g["fact"], []).append(g)
    held_by: dict[str, list[dict]] = {}                 # what each is held by, and how its members combine (#373 (c))
    # each part in the register's words, its role after it where the fact holds the level twice (#408 (f))
    for x in q("select x.*, r.level_words || coalesce(' (' || x.role || ')', '') as words from dims.ref_fact_dimension x "
               "join dims.ref_dimension r on r.dimension = x.dimension and r.level = x.level order by x.ord"):
        held_by.setdefault(x["fact"], []).append(x)
    written: dict[str, list[dict]] = {}                 # the grain its figures are written at (ambiguity #417 (a))
    for x in q("select x.*, r.level_words || coalesce(' (' || x.role || ')', '') as words from dims.ref_fact_written x "
               "join dims.ref_dimension r on r.dimension = x.dimension and r.level = x.level order by x.ord"):
        written.setdefault(x["fact"], []).append(x)
    lw = {(x["dimension"], x["level"]): x["level_words"] for x in q("select dimension, level, level_words from dims.ref_dimension")}
    for xs in written.values():                         # entered at one level, held beneath it by a declared spread (#418 (b))
        for x in xs:
            x["held_words"] = lw.get((x["dimension"], x.get("held_level")), x.get("held_level")) if x.get("held_level") else None
    pages: dict[str, list[dict]] = {}
    for where, e in menu_entries():
        for v in e.verbs:
            if v.startswith(FACT):
                try:
                    href = url_for(e.endpoint, **(getattr(e, "args", None) or {}))
                except Exception:              # an entry whose address needs more than the menu gives: named, not linked
                    href = None
                rows = pages.setdefault(v[len(FACT):], [])
                if not any(x["text"] == where for x in rows):
                    rows.append(_item(where, href))
    # each fact in each plan a planning process keeps (ambiguity #395, #398): how the plan comes by it, at what grain, who owns
    # it there, the plan it is taken from and the plan it is read against
    within: dict[str, dict[str, dict]] = {}
    plans: dict[str, str] = {}
    try:
        plans = {p["plan"]: p["plan_name"] for p in q("select plan, plan_name from dims.ref_process_plan order by ord")}
        for x in q("select * from dims.fact_in_plan"):
            within.setdefault(x["fact"], {})[x["plan"]] = x
    except Busy:
        raise
    except Exception:                                   # noqa: BLE001 — a warehouse not yet built with it
        within, plans = {}, {}
    # who owns each fact in each planning process, read from the register as it stands (ambiguity #404 (a)): a choice shows
    # at once, the rights after the run. A role type made a moment ago is there too
    reg_t = planning_roles.reg_types()
    tproc = {t["type_code"]: t["process"] for t in reg_t}
    types = {**types, **{t["type_code"]: t["type_name"] for t in reg_t}}
    type_href = {**type_href, **{t["type_code"]: url_for("plan.planning_entitlements", process=t["process"], type=t["type_code"]) for t in reg_t}}
    owner_reg = {(c["fact"], tproc[c["type_code"]]): c["type_code"] for c in planning_roles.reg_cells() if c["type_code"] in tproc}
    dom = {(x["process"], x["domain"]): x["domain_name"] for x in planning_roles.domains()}
    choices: dict[str, list[dict]] = {}
    for t in sorted(reg_t, key=lambda t: (dom.get((t["process"], t["domain"])) or "", t["type_name"])):
        choices.setdefault(t["process"], []).append({"code": t["type_code"], "name": t["type_name"], "domain": dom.get((t["process"], t["domain"])) or ""})
    plan_process = {p["plan"]: p["process"] for p in q("select plan, process from dims.ref_process_plan")} if plans else {}
    said = planning_roles.reg_access()        # as last saved, read from the register itself: it shows at once, the menu after the run
    access = {f["fact"]: None if f["kind"] == "administrative" else said.get(f["fact"], "open") for f in facts}
    # review pages (ambiguity #409 (i)): the page each fact is on in each review, read back from the pages — declared nowhere on a fact
    from . import review_pages
    words = {(x["dimension"], x["level"]): x["level_words"] for x in q("select dimension, level, level_words from dims.ref_dimension")}
    on_page: dict[tuple, dict] = {}
    set_pages = review_pages.pages()
    for rp in set_pages:
        rp = {**rp, "cut": words.get((rp["cut_dimension"], rp["cut_level"]), rp["cut_level"]) or "the whole business",
              "condition": f"{names.get(rp['condition_fact'], rp['condition_fact'])} is {rp['condition_value']}" if rp.get("condition_fact") else "every member" if rp["cut_dimension"] else "one copy",
              "by": ", ".join(sorted({c["role_name"] for c in rp["copies"] if c.get("role_name")})) or "nobody yet",
              "commentary_name": names.get(rp["commentary_fact"], rp["commentary_fact"]) if rp["commentary_fact"] else "none yet"}
        for x in rp["facts"] + ([rp["commentary_fact"]] if rp["commentary_fact"] else []):
            on_page.setdefault((x, rp["group_key"]), rp)
    levels = q("select * from dims.ref_dimension order by ord")
    return {"levels": levels, "at_close": closed_plan.facts(), "on_page": on_page, "pnl": pnl, "reviews": reviews, "sets": review_pages.groups(set_pages), "set_pages": set_pages, "facts": facts, "names": names, "rel": rel, "types": types, "ent": ent, "people": people, "measures": measures,
            "limits": limits, "responses": responses, "grid": grid, "processes": processes, "pages": pages, "type_href": type_href, "access": access,
            "figures": figures, "held_by": held_by, "written": written, "within": within, "plans": plans, "owner_reg": owner_reg, "choices": choices, "plan_process": plan_process,
            "object": graph.included_in()}      # the object on the graph that includes each fact (ambiguity #368)


def _num(x: float, unit: str) -> str:
    x = float(x or 0.0)
    if abs(x) < 0.005:
        return f"0 {unit}"
    return (f"{x:,.0f}" if abs(x) >= 100 else f"{x:,.2f}") + f" {unit}"


def _by_plan(table: str) -> bool:
    schema, name = table.split(".", 1)
    return bool(q("select 1 from information_schema.columns where table_schema = ? and table_name = ? and column_name = 'version_id' limit 1", schema, name))


def _total_and_split(f: dict, d: dict, version: str | None) -> list[dict]:
    """A fact's total in each reading and its split by each part of its grain, for the plan presenting (ambiguity #373 (d)),
    read at the grain set (#417): the figures as written, conformed when read — summed where the members add; each member by
    itself where they stand apart; the closing figure where it is a balance; a no member a row of its own under its parent,
    and what a planner's spread moved out of it marked. Structure, never a rule a person writes. What cannot be read is said,
    and why."""
    fact = f["fact"]
    members = [x["fact"] for x in d["rel"] if x["relation"] == "part_of" and x["other_fact"] == fact]
    out = []
    if members:                                  # a whole whose members are facts (#373 (e)): the union is not worked yet
        out.append(_attr("Total", None, none="not worked — its members overlap, a case lost counted once in the total; the union waits on every constraint being worked together",
                         says="Its members are shown each by itself under Members.", optional=True))
        return out
    figs = d["figures"].get(fact, [])
    if not figs:
        return [_attr("Total", None, optional=True, none="not tied to its figures yet, so not read")]
    if any(g["reading"] == "text" for g in figs):      # words are shown where they are written, never totalled or split (#409 (d))
        out.append(_attr("Total · words", None, optional=True, none="none — words are shown, never totalled or split"))
    p = conform.plan(fact)
    why = conform.readable(p)
    words = {(x["dimension"], x["level"]): x["level_words"] for x in d["levels"]}
    pw = lambda s: words.get((s["dimension"], s["level"]), s["level"]) + (f" ({s['role']})" if s.get("role") else "")
    level_of = {(x["dimension"], x["level"]): x for x in d["levels"]}
    none_of = lambda s, under: f"no {level_of.get((s['dimension'], s['level']), {}).get('level_name', s['level'])}" + (f" · {under}" if under else "")
    for g in conform.readings(fact):
        label = READING[g["reading"]].lower()
        scope = f" of {version}" if conform._by_plan(g["held_in"]) else ""
        if why:
            out.append(_attr(f"Total · {label}", None, optional=True, none=f"not read — {why}"))
            continue
        sm = next(x for x in conform.summary(fact, version) if x["reading"] == g["reading"])
        balance = [s for s in p["parts"] if s["how"] in ("held", "spread", "total") and s["from"]["combine"] == "balance"]
        if sm["adds"]:
            out.append(_attr(f"Total · {label}", [_item(_num(sm["total"], g["unit"]), note=f"at the last {pw(balance[0])}, a balance" if balance else None)] if sm["total"] is not None else None,
                             optional=True, none=f"nothing held{scope}", says=f"Summed over every dimension{', at the last ' + pw(balance[0]) if balance else ''}{scope}."))
        else:
            apart = [s for s in p["parts"] if s["from"] and s["from"]["combine"] not in conform.SPLITS]
            out.append(_attr(f"Total · {label}", None, optional=True,
                             none=f"none — its members are read one at a time across {', '.join(pw(s) for s in apart)}, never combined"))
        if p["finer"]:                               # what reads in a no member at the grain set (#417 (h))
            nm = (f"{_num(sm['in_none'], g['unit'])} — {sm['share']:.0%} of it" if sm["adds"] else f"{sm['n_none']:,} of its {sm['n']:,} figures") if sm["n_none"] else None
            out.append(_attr(f"In a no member · {label}", [_item(nm, note=(f"over {sm['periods']} periods, {sm['first_p']} to {sm['last_p']}" if sm["periods"] else "it is held by no period")
                                                                     + (f"; {_num(sm['spread'], g['unit'])} spread out of it by a planner" if sm.get("spread") else ""))] if nm else None,
                             optional=True, none="nothing — every figure reads at a member" + (f"; {_num(sm['spread'], g['unit'])} spread out of it by a planner" if sm.get("spread") else ""),
                             says="Its figures were written at a coarser grain than it is held at now, and are read there under the deepest member they were written at. "
                                  "Nothing is allocated: a planner moves an open plan's figures out of a no member by a spread."))
        for i, s in enumerate(p["parts"]):
            others = [o for j, o in enumerate(p["parts"]) if j != i and o["from"] and o["from"]["combine"] not in conform.SPLITS]
            if others:
                out.append(_attr(f"Split by {pw(s)} · {label}", None, optional=True,
                                 none=f"not read — it would be summed over {', '.join(pw(o) for o in others)}, whose members are not added"))
                continue
            rows = conform.split(fact, g, version, i, p)
            bal = s["how"] in ("held", "spread", "total") and s["from"]["combine"] == "balance"
            rows.sort(key=(lambda r: str(r["m"])) if bal else (lambda r: -abs(float(r["v"] or 0))))
            shown = rows[:SPLIT_SHOWN]
            items = [_item(f"{none_of(s, r['under']) if r['is_none'] else r['m']}: {_num(r['v'], g['unit'])}", note=("spread here by a planner" if r["spread"] and not r["is_none"] and s["how"] in ("under", "none") else None)) for r in shown]
            if len(rows) > len(shown):
                items.append(_item(f"… and {len(rows) - len(shown)} more", note="the largest are shown" if not bal else "the first are shown"))
            how = {"held": "", "spread": f" Held here by the plan, spread from the {words.get((s['dimension'], s['from'].get('entered')), s['from'].get('entered'))} it is entered at by {s['from'].get('spread_by')}.", "total": f" Added up from the {pw(s['from'])} it was written at.", "under": f" Written at {pw(s['from'])}: each reads in the no member under it.",
                   "none": " Never written by it: every figure reads in its no member."}[s["how"]]
            comb = (s["from"] or {}).get("combine")
            out.append(_attr(f"Split by {pw(s)} · {label}", items, optional=True, none=f"nothing held{scope}",
                             says=("Each member by itself; they are not added." if comb in (None, "overlap", "apart") and s["from"]
                                   else "Each member's closing figure, never summed." if bal
                                   else f"Summed over the rest{', at the last ' + pw(balance[0]) if balance and not bal else ''}.") + how + (f" Of {version}." if scope else "")))
        if p["added"]:
            out.append(_attr(f"Added away · {label}", [_item(f"{words.get((w['dimension'], w['level']), w['level'])}", note=COMBINE.get(w["combine"] or "", "")) for w in p["added"]],
                             optional=True, says="Its figures were written by these; the grain does not hold them, so they are added up over them when read. Nothing written is lost: a finer grain finds them again."))
    return out


def _groups(f: dict, d: dict, version: str | None = None, split: bool = False) -> list[tuple]:
    """A fact's attributes in the four groups, each attribute what is declared or nothing. `split`: with its total and its
    split for the plan presenting (the fact's own page)."""
    fact, names, ent, types = f["fact"], d["names"], d["ent"].get(f["fact"], {}), d["types"]
    link = lambda x, note=None: _item(names.get(x, x), url_for("plan.fact_library_fact", fact=x), note)
    role_of = {x["fact"]: x.get("category") for x in d["facts"]}
    prep_of = lambda x: (d["ent"].get(x, {}).get("prepare") or [None])[0]
    setup = f.get("category") == "set_up"
    # judged is for consumption; what the page asked of a managed number is asked of a fact atomic and in the cycle (ambiguity #407 (d))
    outcome, managed = f.get("category") == "consumption", f.get("category") == "atomic" and f.get("kind") == "calculated"
    measure = d["measures"].get(f.get("valued_in") or "")

    used = lambda way: [link(r["other_fact"], ROLE_NAME.get(role_of.get(r["other_fact"]), "").lower() or None) for r in d["rel"] if r["fact"] == fact and r["relation"] == "uses" and r["way"] == way]
    worked, decided = used("worked_from"), used("decided_in_light_of")      # a use says which of the two ways it is (ambiguity #365)
    used_by = [link(r["fact"], WAY_SAYS.get(r["way"])) for r in d["rel"] if r["other_fact"] == fact and r["relation"] == "uses"]
    recon = [link(r["other_fact"]) for r in d["rel"] if r["fact"] == fact and r["relation"] == "reconciled_with"] + \
            [link(r["fact"]) for r in d["rel"] if r["other_fact"] == fact and r["relation"] == "reconciled_with"]
    part_of = [link(r["other_fact"]) for r in d["rel"] if r["fact"] == fact and r["relation"] == "part_of"]      # ambiguity #373 (e)
    rates = [r["other_fact"] for r in d["rel"] if r["fact"] == fact and r["relation"] == "valued_at"]               # ambiguity #374
    values = [link(r["fact"]) for r in d["rel"] if r["other_fact"] == fact and r["relation"] == "valued_at"]
    parts = [link(r["fact"], "a reason") for r in d["rel"] if r["other_fact"] == fact and r["relation"] == "part_of"]
    explain = [
        _attr("Definition", [_item(f["says"])] if f.get("says") else None),
        _attr("Code", [_item(fact)], says="What the registers, the rights and the addresses refer to, and what a number's source is named by."),
        _attr("Planning process", [_item(d["processes"].get(f["process"], f["process"]), note=None if setup else "a plan of this process owns the number — see Integrate for each plan")]),
        _attr("Function", [_item(f["function"], note="where it sits in the chain")] if f.get("function") else None, optional=setup, none="none — set-up has no function" if setup else "none — it is in no part of the chain"),
        # a review each (ambiguity #409 (i)): the page the fact is on there, read back from the pages, and the mark where its close approves it
        *[_attr(f"In {rn}", [_item(x["page_label"], x.get("href"), f"cut at {x['cut']}; {x['condition']}; produced by {x['by']}; its commentary, {x['commentary_name']}" if x["commentary_fact"] else f"cut at {x['cut']}; {x['condition']}")
                             if (x := d["on_page"].get((fact, rv))) else None,
                             _item("approved here", url_for("plan.reviews", review=rv, via="finplan" if f["process"] == "financial" else None), "closing it approves the fact as it stands")
                             if f.get("review") == rv else None],
                optional=setup or f.get("review") != rv, none="none — set-up is no review's" if setup else "on no page of it")
          for rv, rn in d["sets"].items()],
        _attr("On the graph", [_item(d["object"][fact][1], url_for("plan.graph"))] if fact in d["object"] else None, optional=setup,
              says="The object on the planning graph that includes it." if fact in d["object"] else None,
              none="none — set-up is not on the graph" if setup else "not placed yet — no object on the planning graph includes it"),
        _attr("Worked from", worked, says="Its figure is calculated from these, and worked again when one of them moves." if worked else None, optional=True, none="nothing — its figure is calculated from no other fact"),
        _attr("Decided in light of", decided, says="Entered by its owner, who reads these. When one of them moves nothing is worked again: what was entered may need another look." if decided else None, optional=True, none="nothing declared"),
        _attr("Used by", used_by, optional=True, none="nothing declared"),
        _attr("Reconciled with", recon, says="Each is set on its own and compared; a difference is an alert to both owners." if recon else None, optional=True, none="nothing declared"),
        _attr("Valued at", [link(x) for x in rates], says="The rate its value is worked at: not a use — nothing waits on it, and the quantity is worked without it." if rates else None, optional=True, none="no rate"),
        _attr("Values", values, says="The facts whose value is worked at this rate." if values else None, optional=True, none="nothing declared"),
        _attr("Part of", part_of, says="A member of a whole's reasons: still its own role's. Members may overlap, so the whole is their union." if part_of else None, optional=True, none="nothing"),
        _attr("Members", parts, says="The facts it is made of, one a reason. Each is one role's; they overlap, a case counted under two." if parts else None, optional=True, none="none — it is no whole"),
    ]

    figs = d["figures"].get(fact, [])                    # where its figures are held (ambiguity #373 (a))
    where = []
    for g in figs:
        schema, table = g["held_in"].split(".", 1)
        closes = ("no plan's own — the same whichever plan is read, and not written when one closes" if schema == "plan" and held.is_figure(table) and not _by_plan(g["held_in"])
                  else "written with the plan's figures when a plan closes" if schema == "plan" and held.is_figure(table)
                  else "a register of acts — read as it stands, never written at a close" if schema == "plan" else "written whole, as a structure, when a plan closes")
        where.append(_item(f"{READING[g['reading']]}: {g['held_in']} · {g['column_name']}" + (f", its rows of this fact" if g.get("keyed_by") else ""), note=f"in {g['unit']}; {closes}"))
    tables = {g["held_in"] for g in figs}
    gridrows = [_item(f"{g['label']} ({g['unit']})", note=g["rollup_says"]) for g in d["grid"] if g["relation"] in tables]
    dims = d["held_by"].get(fact, [])
    define = [
        _attr("What it is", [_item(ROLE_NAME[f["category"]], note=next(s for k, _, s in ROLES if k == f["category"]))] if f.get("category") else None),
        _attr("When it is set", [_item(KIND_NAME.get(f["kind"], f["kind"]), note=KIND_SAYS.get(f["kind"]))] if not setup else None, optional=setup, none="none — set-up is not set in the plan"),
        _attr("In each plan", [_item("no — one register across every plan" if f.get("no_plan") else "yes — each plan holds its own",
                                     note="pushed into no plan, and not saved while its review is closed in any plan still open" if f.get("no_plan") else None)]
              if f.get("no_plan") is not None else None, optional=setup, none="none — set-up is no plan's"),      # ambiguity #386 (e)
        _attr("Held by", [_item(x["words"], note=f"carried by {x['column_name']}" if x["column_name"] else ("carried by no column of its figures yet" if figs else None)) for x in dims],
              says="Its dimensions, each at the level it is held at."),
        # the grain its figures are stored at, and each change of the grain it is held at (ambiguity #417 (a), (g)) — audit only
        _attr("Written at", [_item(" × ".join(x["words"] for x in d["written"].get(fact, [])))]
              + [_item(f"entered at {x['words']}, held at {x['held_words']}", note=f"spread by {x['spread_by']}") for x in d["written"].get(fact, []) if x.get("held_words")]
              if d["written"].get(fact) else None, optional=True,
              none="nothing — it is held by nothing yet",
              says=("The grain the build writes its figures at. " if d["written"].get(fact) and [x["words"] for x in d["written"][fact]] != [x["words"] for x in dims] else "")
                   + ("Entered at one level and held beneath it: the plan spreads what is entered to the level held by the rule named, so set at that level its figures read as the plan's own, never in a no member. "
                      if any(x.get("held_words") for x in d["written"].get(fact, [])) else "")
                   + ("A change of grain writes nothing: they stay here and are read at the grain it is held at."
                      if d["written"].get(fact) and [x["words"] for x in d["written"][fact]] != [x["words"] for x in dims] else "") or None),
        _attr("Grain history", [_item(f"{x['on'][:10]}, {x['by']}: from {x['from']} to {x['to']}") for x in conform.grain_history(fact)] if split else None,
              optional=True, none="never changed — held at the grain the build sets" if split else "on the fact's own page",
              says="Each change of the grain it is held at, oldest first. A record only: how a figure reads is never decided from it." if split else None),
        _attr("Grain against what it is calculated from", [_item(f"In {d['plans'].get(p, p)}: {x['grain']} — " + (
                  "the finest of what it is calculated from" if x["grain_against"] == "same" else "the levels of what it is calculated from, one held twice" if x["grain_against"] == "twice"
                  else f"a total of what it is calculated from, over {x['beyond']}" if x["grain_within"] else "finer than what it is calculated from — refused"),
                  note=f"the finest of what it is calculated from there: {x['finest_grain']}") for p, x in d["within"].get(fact, {}).items() if x.get("comes_by") == "worked" and x.get("finest_grain")] or None,
              optional=True, none="not calculated from other facts",
              says="The finest grain of what it is calculated from is its grain where it says none, and the finest it may say: a level none of them reaches would be an allocation."
                   if any(x.get("comes_by") == "worked" and x.get("finest_grain") for x in d["within"].get(fact, {}).values()) else None),
        _attr("Physical", [_item(f["physical"])] if f.get("physical") not in (None, "none") else None, optional=f.get("physical") == "none",
              none="none — it has no quantity" if f.get("physical") == "none" else None, says="The unit its quantity is in." if f.get("physical") not in (None, "none") else None),
        _attr("Financial", [_item(measure["measure_name"], note="valued in it; the rate that values it is in the calculation, not declared")] if measure
              else [_item(f"{f.get('financial') or '$'}, at {names.get(x, x)}", url_for("plan.fact_library_fact", fact=x), "its total value, at the rate") for x in rates] if rates
              else [_item(f["financial"])] if f.get("financial") not in (None, "none") else None, optional=f.get("financial") == "none" and not measure and not rates,
              none="none — it has no reading in money" if f.get("financial") == "none" else None),
        _attr("Measure", [_item(d["pnl"].get(f["pnl_line"], f["pnl_line"]), note="the line of the statement it carries money into")] if f.get("pnl_line") else None, optional=True,
              none="none — set-up carries no money" if setup else "none — no line of the statement: it has no money, or its money is no trial-balance number"),      # ambiguity #410
        _attr("On a closed plan", [_item(x["name"], note=x["why"])] if (x := d["at_close"].get(fact)) and not setup else None, optional=True, none="none — set-up is not held in a plan"),      # ambiguity #472 (j)
        _attr("Its figures are held in", where, optional=setup or (f.get("physical") == "none" and f.get("financial") == "none"),
              none="none — it has no quantity and no reading in money" if f.get("physical") == "none" and f.get("financial") == "none"
              else "declared, not worked yet" if outcome else "not tied to its figures yet"),
        _attr("Measures that carry it", gridrows, optional=setup or not figs, none="none tied yet — the measures are a list of their own, by page"),
    ]

    aggregate = [
        _attr("Across each dimension", [_item(x["words"], note=COMBINE[x["combine"]]) for x in dims if x["combine"]] or None, optional=setup,
              says=("Not declared across " + ", ".join(x["words"] for x in dims if not x["combine"]) + "." if any(not x["combine"] for x in dims) and any(x["combine"] for x in dims) else None),
              none="not declared yet — whether its members add, overlap and carry a line of their own, or are a balance"),
        *(_total_and_split(f, d, version) if split and not setup else []),
        _attr("Over time", [_item("a balance" if measure["stock"] else "a flow", note="read at its largest in a window, not summed" if measure["stock"] else "summed over a window")] if measure else None,
              optional=setup or not measure, none="not declared yet"),
        _attr("Which way is better", None, optional=not outcome, none="not declared yet — the graph's page decides it today" if outcome else "not judged"),
        _attr("Movements up and down", None, optional=not outcome, none="not declared yet — to be shown apart, never netted" if outcome else "not judged"),
        *([_attr("Why it moved", [_item("what it is worked from, up to the figures people enter, and how each moved", url_for("plan.why_moved", fact=fact),
                                         "against the plan's Reference")], optional=True)] if split and outcome else []),      # ambiguity #378 (f)
        _attr("Across objects", None, optional=not outcome, none="not declared yet — whether the business's figure is the sum of each object's, or counts a case once" if outcome else "not judged"),
    ]

    who = [_item(types.get(t, t), d["type_href"].get(t), note=", ".join(d["people"].get((fact, t), [])) or "nobody fills this role yet") for t in ent.get("prepare", [])]
    mine = prep_of(fact)
    answered = []
    if outcome and f.get("gap_kind"):
        for r in d["responses"]:
            if f["gap_kind"] in (r.get("answers") or "").split(","):
                theirs = prep_of(r["fact"])
                answered.append(link(r["fact"], f"{r['response_name'].lower()} · " + ("the same role's" if theirs == mine else f"another's: {types.get(theirs, theirs or 'nobody')} — a decision that crosses")))
    answers = []
    if managed:
        gaps = {x.get("gap_kind"): x for x in d["facts"] if x.get("gap_kind")}
        for r in d["responses"]:
            if r["fact"] == fact:
                for k in (r.get("answers") or "").split(","):
                    if k in gaps:
                        answers.append(link(gaps[k]["fact"], r["response_name"].lower()))
    lim = d["limits"].get(fact)                          # held on the fact, and so its owner's (ambiguity #383 (a), (f))
    in_money = bool(measure) or f.get("financial") not in (None, "none")
    seen = d["access"].get(fact)
    leaks = [r["other_fact"] for r in d["rel"] if r["fact"] == fact and r["relation"] == "uses" and d["access"].get(r["other_fact"]) == "controlled"] if seen == "open" else []
    # a value over its quantity gives the rate away (ambiguity #374 (f)): said, not withheld
    rate_leaks = [x for x in rates if d["access"].get(x) == "controlled"] if seen == "open" else []
    # what it closes on the planning graph (ambiguity #376 (f)): the object that includes it shows no figures; the graph stays open
    graph_says = (f"On the planning graph, {d['object'][fact][1]} shows no figures to anyone else; the graph stays open." if fact in d["object"]
                  else "No object on the planning graph includes it: the graph holds nothing of it back.")
    manage = [
        _attr("Answers for it" if not managed else "Sets it", who, none="nobody yet", says="Exactly one role type: for a fact for consumption, the one judged on it; for an atomic fact in the cycle, the one who sets it."),
        _attr("Seen by", [_item(ACCESS_NAME[seen], note=next(s for k, _, s in ACCESS if k == seen))] if seen else None, optional=True, none="not a fact of the plan",
              says=(("It closes the screens that show it: " + ", ".join(p["text"] for p in d["pages"].get(fact, [])) + "." if d["pages"].get(fact)
                     else "No screen is marked as showing it, so no screen closes.") + " " + graph_says if seen == "controlled"
                    else " ".join(([("Worked from a controlled fact — " + ", ".join(names.get(x, x) for x in leaks) + ": its figures can be read back from this one.")] if leaks else [])
                                  + ([("Valued at a controlled fact — " + ", ".join(names.get(x, x) for x in rate_leaks) + ": its value over its quantity gives the rate away.")] if rate_leaks else [])) or None)),
        _attr("Right asked to enter it", [_item(f["right_verb"])] if f.get("right_verb") else None, optional=not managed, none="none of its own — its page asks for a right from the roles" if managed else "not entered"),
        _attr("Limits and triggers", [_item(f"{', '.join(types.get(t, t) for t in ent.get('prepare', [])) or 'its owner'} alone up to {_money(lim['owner_up_to'])}"
                                            f" · {d['reviews'].get(f.get('review'), 'its review')} up to {_money(lim['review_up_to'])} · above that, the reviews after it",
                                            note=f"in {measure['measure_name'] if measure else 'money'}, over the horizon; the figure is the role's at each of its places")] if lim else None,
              optional=not outcome, none="none declared — a gap on it is not judged" if in_money else "none — it has no reading in money",
              says="Whose decision a gap on it is: what remains of the gap, or what a response commits in it, read against these." if lim else None),
        _attr("Answered through", answered, says="The responses to this kind of gap, and the fact each enters." if answered else None,
              optional=not outcome, none="not declared yet — no response names this fact" if outcome else "not for consumption"),
        _attr("Answers", answers, says="The facts for consumption a response entered here answers." if answers else None, optional=True, none="no response enters it" if managed else "not entered in the cycle"),
        _attr("Pages that work on it", d["pages"].get(fact), optional=not managed, none="none yet"),
        *([_attr("Upstream change", _doubt(fact, version), optional=True, none="nowhere — nothing it depends on has been pushed since it was",
                 says="Where something it depends on has been pushed since its owner last pushed it there: the figure stands and nothing is worked again; pushing it again, changed or not, takes the mark away.")]
          if split and decided else []),                                                            # ambiguity #378 (g)–(i)
        _attr("Due and status in the cycle", None, optional=setup or f["kind"] == "standing", none="not declared yet" if not (setup or f["kind"] == "standing") else "not in the cycle"),
    ]
    # each plan and the fact (ambiguity #395 (j), #398): how it comes by it, the grain it holds it at, who owns it there, what it is read against
    integrate = []
    for p, pname in d["plans"].items():
        x = d["within"].get(fact, {}).get(p)
        if not x or setup:                               # set-up is not a fact of the plan: its own process's, and nothing to integrate
            continue
        k = _comes(x)
        how = _item(COMES_NAME[k] + (f", from {x['taken_from_name']}" if x.get("taken_from_name") else ""),
                    note=COMES_SAYS[k] + (f": {x['rested_by']}" if k == "rests_on" else "")
                    + (f" — the basis is {names.get(x['basis_fact'], x['basis_fact'])}" if x.get("basis_fact") else ""))
        grain = (_item(f"at {x['grain']}", note=("the grain of the plan that owns the number" if not x["grain_differs"]
                                                 else f"the owner's {f.get('grain')} read as a ratio: the value over the quantity of {x.get('weighted_by_name') or 'what it values'}" if x.get("grain_way") == "ratio"
                                                 else f"totalled from the owner's {f.get('grain')}" + (f", over {x['totalled_over']}" if x.get("totalled_over") else "")))
                 if k not in ("rests_on", "not_held") and x.get("grain") else None)
        owner = (_item(x["owner_name"], d["type_href"].get(x["owner_type"]),
                       "owns it here" + (": takes it in and answers for it in this plan's review; enters nothing in the plan that owns the number" if x["comes_by"] == "taken"
                                         else "" if x["own"] else ": answers for the figure as this plan works it" if k == "worked"
                                         else ": answers for it beneath what rests on it, though this plan does not show it" if k == "rests_on" else ""))
                 if x.get("owner_type") else _item("no owner named", note=f"it falls to {x['falls_to_name']}, who runs the process" if x.get("falls_to_name") else None)
                 if k == "not_held" else _item("no owner of its own", note="a whole: each of its members has its owner") if x.get("whole")
                 else _item("no owner named", note="one is asked for"))
        also = _item(f"beneath {x['rested_by']}", note="figures worked here rest on it") if x.get("rested_by") and k not in ("rests_on", "not_held") else None
        against = _item(x["read_against_name"], note="the two are read against each other: the gap is between them") if x.get("read_against_name") else None
        integrate += [_attr(f"In {pname}", [how], optional=True), _attr(f"Grain in {pname}", [grain], optional=True, none="not held there"),
                      _attr(f"Owner in {pname}", [owner], optional=True), *([_attr(f"Rested on in {pname}", [also], optional=True)] if also else []),
                      *([_attr(f"Read against, in {pname}", [against], optional=True)] if against else [])]
    return [("Explain", "what it is and where it stands", explain), ("Define", "what it is made of and where it is held", define),
            ("Aggregate", "how it adds up", aggregate), ("Manage", "who answers for it and what acts on it", manage),
            *([("Integrate", "how each plan comes by it", integrate)] if integrate else [])]      # one table, the group a column (ambiguity #352)



def _reach() -> dict:
    """Every level each level totals into, itself included, through the build's levels and structures (dims.ref_level_total)."""
    step: dict = {}
    for t in q("select dimension, level, to_dimension, to_level from dims.ref_level_total"):
        step.setdefault((t["dimension"], t["level"]), set()).add((t["to_dimension"], t["to_level"]))
    out = {}
    for x in q("select dimension, level from dims.ref_dimension"):
        k = (x["dimension"], x["level"]); seen = {k}; todo = [k]
        while todo:
            for n in step.get(todo.pop(), ()):
                if n not in seen:
                    seen.add(n); todo.append(n)
        out[k] = seen
    return out


def grain_refused(fact: str, parts: list[dict]) -> list[str]:
    """What the run would refuse of a fact held at these parts (ambiguity #415 (c)), said; empty where it holds. Read from the
    warehouse as it stands: a calculated fact held at a level no level of what it is calculated from reaches; a fact another
    plan takes at a grain the new one does not reach; a fact calculated from this one that would then be held at a level its
    components no longer reach; a review page's cut that a fact on it, its commentary or its condition would no longer carry."""
    from . import review_pages
    reach = _reach()
    words = {(x["dimension"], x["level"]): x["level_words"] for x in q("select dimension, level, level_words from dims.ref_dimension")}
    names = {f["fact"]: f["fact_name"] for f in q("select fact, fact_name from dims.ref_fact")}
    own: dict = {}
    for x in q("select fact, dimension, level from dims.ref_fact_dimension"):
        own.setdefault(x["fact"], []).append((x["dimension"], x["level"]))
    own[fact] = [(p["dimension"], p["level"]) for p in parts]
    declared: dict = {}
    for x in q("select fact, plan, dimension, level from dims.ref_fact_plan_dimension"):
        declared.setdefault((x["fact"], x["plan"]), []).append((x["dimension"], x["level"]))
    inplan = {(x["fact"], x["plan"]): x for x in q("select fact, plan, plan_name, comes_by from dims.fact_in_plan")}
    plans = list(dict.fromkeys(p for _, p in inplan))
    comps: dict = {}
    for r in q("select fact, other_fact from dims.ref_fact_relation where relation = 'uses' and way = 'worked_from'"):
        comps.setdefault(r["fact"], set()).add(r["other_fact"])
    lev = lambda f, p: declared.get((f, p)) or own.get(f, [])
    out = []
    for x in [fact] + sorted(f for f, cs in comps.items() if fact in cs):
        for p in plans:
            c = inplan.get((x, p))
            if not c or c["comes_by"] != "worked" or not comps.get(x):
                continue
            within = {t for cf in comps[x] for lv in lev(cf, p) for t in reach.get(lv, {lv})}
            beyond = [lv for lv in lev(x, p) if lv not in within]
            if beyond:
                out.append(f"{names.get(x, x)} would be held in the {c['plan_name']} at {', '.join(words.get(b, b[1]) for b in beyond)}, "
                           f"which nothing it is calculated from reaches")
    for p in plans:
        c = inplan.get((fact, p))
        if c and c["comes_by"] == "taken" and (fact, p) in declared:
            gone = [a for a in declared[(fact, p)] if not any(a in reach.get(lv, {lv}) for lv in own[fact])]
            if gone:
                out.append(f"the {c['plan_name']} takes it at {', '.join(words.get(a, a[1]) for a in gone)}, which the new grain does not reach")
    held = set(own[fact])
    for rp in review_pages.pages():
        cut = (rp["cut_dimension"], rp["cut_level"])
        cw = words.get(cut, rp["cut_level"])
        if not rp["cut_dimension"]:                     # read whole: it carries no cut to lose (ambiguity #472 (e))
            continue
        if fact == rp["commentary_fact"] and own[fact] != [cut]:
            out.append(f"it is the commentary of {rp['page_label']}, held at its cut alone: {cw}")
        elif fact == rp.get("condition_fact") and (not held or held != {cut}):
            out.append(f"it says which members {rp['page_label']} is copied at, held by its cut alone: {cw}")
        elif fact in rp["facts"] and not any(cut in reach.get(lv, {lv}) for lv in held):      # carried, or read up to it (#417)
            out.append(f"it is on {rp['page_label']}, whose cut it must carry: {cw}")
    return out


def figures_held(fact: str) -> list[dict]:
    """What a fact holds now, by plan: [{plan, n}] — the plan empty where its figures are no plan's own."""
    out: dict = {}
    for g in q("select held_in, keyed_by from dims.ref_fact_figure where fact = ?", fact):
        t = g["held_in"]
        where, args = ([f"{g['keyed_by']} = ?"], [fact]) if g.get("keyed_by") else ([], [])
        sql = " where " + " and ".join(where) if where else ""
        try:
            if _by_plan(t):
                for r in q(f"select version_id v, count(*) n from {t}{sql} group by 1", *args):
                    out[r["v"]] = out.get(r["v"], 0) + r["n"]
            else:
                n = q(f"select count(*) n from {t}{sql}", *args)[0]["n"]
                if n:
                    out[""] = out.get("", 0) + n
        except Busy:
            raise
        except Exception:                               # noqa: BLE001 — a table named and not built: nothing to say of it
            continue
    return [{"plan": k, "n": v} for k, v in sorted(out.items()) if v]


def _doubt(fact: str, version: str | None) -> list[dict]:
    """The places where the fact is marked with an upstream change (ambiguity #378 (g), (h), #393, #394): read from the times of the acts."""
    from . import again
    m = again.marks(version)
    return [_item(x["role_name"] or x["place"] or "the whole", url_for("plan.reviews"), x["says"]) | {"mark": x["mark"]}
            for (f, _), x in sorted(m.items(), key=lambda kv: kv[0][1]) if f == fact]


def _missing(groups: list[tuple]) -> tuple[list[str], int]:
    """The attributes that apply to a fact and are not declared, and how many apply."""
    asked = [a for _, _, rows in groups for a in rows if not a["optional"]]
    return [a["label"].lower() for a in asked if not a["items"]], len(asked)


def _preview(fact: str, parts: list[dict], cp: dict, held: list[dict], words: dict) -> tuple[list[dict], list[dict]]:
    """What the grain-change page says before the act (ambiguity #417 (d), (h)): how each part of the new grain reads from the
    figures as written, and in each plan how much of them will read in a no member, over which periods. Nothing is destroyed,
    so there is nothing to warn of."""
    pw = lambda x: words.get((x["dimension"], x["level"]), x["level"]) + (f" ({x['role']})" if x.get("role") else "")
    names = {x["level"]: x["level_name"] for x in q("select level, level_name from dims.ref_dimension")}
    how = []
    for x in cp["parts"]:
        how.append({"words": pw(x), "how": {"held": "as written",
                                            "spread": f"as the plan holds it — spread from the {words.get((x['dimension'], x['from'].get('entered')), x['from'].get('entered'))} it is entered at by {x['from'].get('spread_by')}; nothing reads in a no member" if x["from"] else "",
                                            "total": f"added up from the {pw(x['from'])} it was written at" if x["from"] else "",
                                            "under": f"in the no {names.get(x['level'], x['level'])} under each {pw(x['from'])} it was written at" if x["from"] else "",
                                            "none": f"in the no {names.get(x['level'], x['level'])}: it was never written by it"}[x["how"]]})
    for w in cp["added"]:
        how.append({"words": pw(w), "how": "added away: the new grain does not hold it, so its figures are added up over it when read — nothing is lost"})
    preview = []
    for h in held:
        for sm in conform.summary(fact, h["plan"] or None, parts):
            u = sm["unit"]
            if sm["why"]:
                preview.append({"plan": h["plan"], "reading": READING[sm["reading"]], "n": None, "total_said": "", "none_said": "not read", "share_said": "", "periods_said": sm["why"]})
                continue
            preview.append({"plan": h["plan"], "reading": READING[sm["reading"]], "n": sm["n"],
                            "total_said": _num(sm["total"], u) if sm["adds"] and sm["total"] is not None else "",
                            "none_said": (_num(sm["in_none"], u) if sm["adds"] else f"{sm['n_none']:,} figures") if sm["n_none"] else "nothing",
                            "share_said": f"{sm['share']:.0%}",
                            "periods_said": f"{sm['periods']}, {sm['first_p']} to {sm['last_p']}" if sm["periods"] else ("every figure, held by no period" if sm["n_none"] else "")})
    return preview, how


def _spreadable(f: dict, version: str | None, who: str | None) -> dict:
    """The no members of a fact's grain in a plan's own periods, a row a part and parent, and whether this person may spread
    them (ambiguity #417 (c)): an open plan; an atomic fact, a planner's own figures — a calculated fact reads as it is worked;
    a fact whose members add or balance — a rate has no share to split; and whoever prepares the fact."""
    out = {"rows": [], "may": False, "open": False, "why": ""}
    if not f or f.get("kind") == "administrative" or not conform.held_finer(f["fact"]):
        return out
    p = conform.plan(f["fact"])
    if conform.readable(p):
        return out
    v = reads.version(version) if version else None
    out["open"] = bool(v) and v.get("status") == "open" and v.get("version_kind") != "actual"
    words = {(x["dimension"], x["level"]): x["level_words"] for x in q("select dimension, level, level_words from dims.ref_dimension")}
    standing = conform.spreads(f["fact"], version)
    for r in conform.no_members(f["fact"], version, p):
        s = r["part"]
        out["rows"].append({"dimension": r["dimension"], "level": r["level"], "under": r["under"], "first": r["first_p"], "last": r["last_p"],
                            "part_words": words.get((r["dimension"], r["level"]), r["level"]), "amount": _num(r["v"], r["unit"]),
                            "members": conform.members_under(s, r["under"]), "answers": conform.answers_for(who, f["fact"], s, r["under"]),
                            "standing": [x for x in standing if (x["dimension"], x["level"], x["parent"]) == (r["dimension"], r["level"], r["under"])]})
    cat = next(iter(q("select category from dims.ref_fact where fact = ?", f["fact"])), {}).get("category")
    out["why"] = ("Only an open plan's figures are spread." if not out["open"] else
                  "It is calculated: it reads as it is worked, and is spread where what it is worked from is." if cat != "atomic" else
                  "Its members are read one at a time: a rate has no share to split." if not p["splits"] else
                  "" if any(r["answers"] for r in out["rows"]) else
                  f"Spread by whoever prepares it where the no member's parent stands — {reads.fact_preparer(f['fact']).get('type_name') or 'nobody yet'}; one with no parent, by a role of the whole fact.")
    out["may"] = out["open"] and not out["why"]
    return out


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    @bp.get("/facts")
    def fact_library():
        try:
            d = _load()
            keys = FILTER_KEYS + tuple(f"in_{p}" for p in d["plans"]) + tuple(f"rv_{r}" for r in d["sets"])
            pick = {k: request.args.get(k) or "" for k in keys}; who = who_fn()
            # the plans whose plus is opened (a cell holds one field: the grain, the owner, the plan it is taken from and the plan
            # it is read against are columns of their own)
            openable = list(d["plans"]) + list(d["sets"])      # a plan's plus, and a review's (ambiguity #409 (i))
            opened = [p for p in (request.args.get("open") or "").split(",") if p in openable]
            on = {k: v for k, v in pick.items() if v}
            toggle = {p: url_for("plan.fact_library", **on, open=",".join(x for x in openable if (x in opened) != (x == p)) or None) for p in openable}
            setters = {p: planning_roles.sets_up(p) for p in d["processes"]}
            grain_setters = planning_roles.holders(GRAIN_VERB)

            # each a filter of its own, in the page's bar (ambiguity #352)
            filters = [{"key": "function", "label": "Function", "on": pick["function"], "options": [(x, x) for x in FUNCTIONS]},
                       {"key": "category", "label": "What it is", "on": pick["category"], "options": [(k, n) for k, n, _ in ROLES]},
                       {"key": "closed", "label": "On a closed plan", "on": pick["closed"], "options": [(k, n) for k, n, _ in closed_plan.KINDS]},
                       {"key": "when", "label": "When it is set", "on": pick["when"], "options": list(WHEN)},
                       {"key": "measure", "label": "Measure", "on": pick["measure"], "options": list(d["pnl"].items())},
                       {"key": "object", "label": "On the graph", "on": pick["object"], "options": list(dict.fromkeys(d["object"].values())) + [(NOT_PLACED, "not placed yet")]},
                       {"key": "access", "label": "Seen by", "on": pick["access"], "options": [(k, n) for k, n, _ in ACCESS]},
                       # the levels a fact can be held at, as a grain words them (ambiguity #414 (c)): one list, the Dimensions page's rows
                       {"key": "held", "label": "Held by", "on": pick["held"], "options": [(f"{x['dimension']}|{x['level']}", x["level_words"]) for x in d["levels"]]},
                       # how each plan comes by the fact, a filter a plan (ambiguity #395 (j), #398)
                       *({"key": f"in_{p}", "label": f"In {n}", "on": pick[f"in_{p}"], "options": [(k, m) for k, m, _ in COMES_BY]} for p, n in d["plans"].items()),
                       # a filter a review (ambiguity #409 (i)): its pages, and the facts it approves
                       *({"key": f"rv_{rv}", "label": rn, "on": pick[f"rv_{rv}"],
                          "options": list(dict.fromkeys((x["page"], x["page_label"]) for (_, r2), x in d["on_page"].items() if r2 == rv)) + ([("approved", "approved here")] if rv in d["reviews"] else [])}
                         for rv, rn in d["sets"].items())]
            version = ctx_fn().get("version") or reads.default_version()
            changes = conform.grain_changes()           # each change of a fact's grain, counted (ambiguity #417 (g))
            at_close = d["at_close"]                     # how each reads on a closed plan (ambiguity #472 (j))
            rows = []                                   # one table (ambiguity #352): the function is a column and a filter, never a heading
            for f in d["facts"]:
                obj = d["object"].get(f["fact"])                # the object that includes it: its key and what it is called
                if (pick["function"] and f.get("function") != pick["function"]) or (pick["access"] and d["access"].get(f["fact"]) != pick["access"]) \
                        or (pick["closed"] and (f["kind"] == "administrative" or at_close[f["fact"]]["kind"] != pick["closed"])) \
                        or (pick["category"] and f.get("category") != pick["category"]) or (pick["when"] and f["kind"] != pick["when"]) or (pick["measure"] and f.get("pnl_line") != pick["measure"]) \
                        or (pick["object"] and (obj[0] if obj else NOT_PLACED if f["kind"] != "administrative" else "") != pick["object"]) \
                        or (pick["held"] and not any(f"{x['dimension']}|{x['level']}" == pick["held"] for x in d["held_by"].get(f["fact"], []))):
                    continue
                within = {}
                for p, x in d["within"].get(f["fact"], {}).items() if f["kind"] != "administrative" else ():
                    k = _comes(x)
                    otype = d["owner_reg"].get((f["fact"], x["process"]), x.get("owner_type"))
                    within[p] = {"key": k, "name": COMES_NAME[k], "says": COMES_SAYS[k] + (f": {x['rested_by']} ({x.get('rested_by_code') or ''})" if k == "rests_on" else ""),
                                 "grain": x["grain"] if k not in ("rests_on", "not_held") else None,
                                 "taken_from": x.get("taken_from_name"), "read_against": x.get("read_against_name"),
                                 "owner": _item(d["types"].get(otype, otype), d["type_href"].get(otype)) if otype
                                          else _item("its members' owners") if x.get("whole") else None,
                                 "owner_type": otype, "process": x["process"], "may_own": who in setters.get(x["process"], []) and k != "not_held"}
                if any(pick[f"in_{p}"] and within.get(p, {}).get("key") != pick[f"in_{p}"] for p in d["plans"]):
                    continue
                in_review = {rv: {"page": d["on_page"].get((f["fact"], rv)), "approved": f.get("review") == rv} for rv in d["sets"]}
                if any(pick[f"rv_{rv}"] and not (in_review[rv]["approved"] if pick[f"rv_{rv}"] == "approved" else (in_review[rv]["page"] or {}).get("page") == pick[f"rv_{rv}"])
                       for rv in d["sets"]):
                    continue
                missing, asked = _missing(_groups(f, d))
                nm, nm_says = None, ""                  # what reads in a no member at the grain it is held at (ambiguity #417 (h))
                if f["kind"] != "administrative" and conform.held_finer(f["fact"]) and d["figures"].get(f["fact"]):
                    sm = next(iter(conform.summary(f["fact"], version)), None)
                    if sm and sm["why"]:
                        nm, nm_says = "not read", sm["why"]
                    elif sm:
                        nm = f"{sm['share']:.0%}" if sm["n_none"] else "0%"
                        nm_says = (f"{_num(sm['in_none'], sm['unit'])} of {_num(sm['total'], sm['unit'])}" if sm["adds"] else f"{sm['n_none']:,} of {sm['n']:,} figures") + \
                                  (f", over {sm['periods']} periods, {sm['first_p']} to {sm['last_p']}" if sm["periods"] else "")
                ent = d["ent"].get(f["fact"], {})
                rows.append({**f, "closed": at_close[f["fact"]], "no_member": nm, "no_member_says": nm_says, "changes": changes.get(f["fact"], 0), "rates": [{"fact": r["other_fact"], "name": d["names"].get(r["other_fact"], r["other_fact"])} for r in d["rel"] if r["fact"] == f["fact"] and r["relation"] == "valued_at"],
                         "held_in": ", ".join(dict.fromkeys(g["held_in"] for g in d["figures"].get(f["fact"], []))), "in_review": in_review, "object": obj[1] if obj else None, "process_name": d["processes"].get(f["process"], f["process"]), "missing": missing, "asked": asked,
                             "access": d["access"].get(f["fact"]), "may": who in setters.get(f["process"], []), "within": within,
                             "parts": [{"dimension": x["dimension"], "level": x["level"], "role": x["role"]} for x in d["held_by"].get(f["fact"], [])],
                             "grain_set_by": next((x.get("grain_set_by") for x in d["held_by"].get(f["fact"], []) if x.get("grain_set_by")), None),
                             "grain_set_on": next((x.get("grain_set_on") for x in d["held_by"].get(f["fact"], []) if x.get("grain_set_on")), "") or "",
                             "closes": ([p["text"].split(" › ")[-1] for p in d["pages"].get(f["fact"], [])] + ([f"{obj[1]} on the graph"] if obj else []))
                                       if d["access"].get(f["fact"]) == "controlled" else [],
                             "valued_name": (d["measures"].get(f.get("valued_in") or "") or {}).get("measure_name"),
                             "components": list(dict.fromkeys(r["other_fact"] for r in d["rel"] if r["fact"] == f["fact"] and r["relation"] == "uses" and r["way"] == "worked_from")),
                             "own_type": d["owner_reg"].get((f["fact"], f["process"])), "own_may": who in setters.get(f["process"], []) and f["kind"] != "administrative",
                             "answers": [_item(d["types"].get(t, t), d["type_href"].get(t)) for t in ([d["owner_reg"][(f["fact"], f["process"])]] if (f["fact"], f["process"]) in d["owner_reg"] else ent.get("prepare", []))]})      # one role owns a fact: review is not shown (ambiguity #355)
            rows.sort(key=lambda r: (FUNCTIONS.index(r["function"]) if r.get("function") in FUNCTIONS else len(FUNCTIONS), r["ord"]))
            return page(LIST, title="Fact library", active="fact_library", filters=filters, version_name=version or "the plan", pnl=d["pnl"], review_cols=list(d["sets"].items()), reviews=d["reviews"], role_name=ROLE_NAME, kind_name=KIND_NAME, choices=d["choices"], processes=d["processes"], rows=rows, total=len(d["facts"]), plans=list(d["plans"].items()), opened=opened, toggle=toggle,
                        access=ACCESS, access_name=ACCESS_NAME, may_any=any(r["may"] and r["access"] for r in rows),
                        may_grain=who in grain_setters, grain_setters=grain_setters, grain_dims=_grain_dims(d["levels"]), pairs=PAIRS,
                        setters=list(dict.fromkeys(x for p in setters.values() for x in p)))
        except Busy as e:
            return busy("Fact library", e)

    @bp.post("/facts/access")
    def fact_library_access():
        """Who sees each fact, as the list was saved (ambiguity #364): only what differs from what stands is placed. Asked
        of whoever sets up the roles of the fact's planning process — never of the fact's owner."""
        f = request.form; who = who_fn()
        back = url_for("plan.fact_library", **{k: v for k, v in f.items() if v and (k in FILTER_KEYS + ("open",) or k.startswith(("in_", "rv_")))})
        try:
            facts = {x["fact"]: x for x in q("select fact, fact_name, process, kind from dims.ref_fact")}
            stands = planning_roles.reg_access()
            changed, wrong = {}, []
            for name, v in f.items():
                tag, _, fact = name.partition("|")
                if tag != "a":
                    continue
                if fact not in facts or facts[fact]["kind"] == "administrative" or v not in ACCESS_NAME:
                    wrong.append(f"{fact.replace('_', ' ')}: {v or 'nothing'}")
                elif stands.get(fact, "open") != v:
                    changed[fact] = v
            setters = {p: planning_roles.sets_up(p) for p in {facts[x]["process"] for x in changed}}
        except Busy as e:
            return busy("Fact library", e)
        others = sorted({facts[x]["fact_name"] for x in changed if who not in setters[facts[x]["process"]]})
        says = "; ".join(f"{facts[x]['fact_name']} — {ACCESS_NAME[v].lower()}" for x, v in sorted(changed.items()))
        checks = [{"check": "who may say who sees a fact", "ok": not others,
                   "says": f"{who} sets up the roles of each fact's planning process" if not others
                   else f"{who} does not set up the roles of the planning process of {', '.join(others)}"},
                  {"check": "a fact of the plan, open or controlled", "ok": not wrong, "says": "each is a fact of the plan, and open or controlled" if not wrong else "; ".join(wrong)},
                  {"check": "a fact changed", "ok": bool(changed), "says": says or "no fact is seen differently from what stands"}]
        placed = receipts.judge(checks)
        if placed:
            at = dt.datetime.now().isoformat(timespec="seconds")
            planning_roles.ACCESS.place([{"fact": x, "access": v, "set_by": who, "set_on": at} for x, v in sorted(changed.items())], who)
        receipts.write("facts.access.set", who, f"{len(changed)} facts", checks, placed)
        if placed:
            planning_roles.apply_later(who)             # saved and back at once; the run follows, and the menu after it (DEC-20261124-10)
            session.say(f"saved: {says} — the menu follows when the run is done", True)
        else:
            session.say("not saved: " + "; ".join(c["says"] for c in checks if not c["ok"]), False)
        return redirect(back)

    @bp.post("/facts/owner")
    def fact_library_owner():
        """A fact's owner in a planning process, chosen from the role types standing there (ambiguity #404 (a)): the same register
        as the entitlements — the type chosen prepares it, the former owner in that process is emptied — and the same run after
        it. Asked of whoever sets up the roles of that process; refused at the save where the run would refuse it after."""
        f = request.form; who = who_fn()
        back = url_for("plan.fact_library", **{k: v for k, v in f.items() if v and (k in FILTER_KEYS + ("open",) or k.startswith(("in_", "rv_")))})
        fact, process, tc = f.get("fact") or "", f.get("owner_process") or "", f.get("type_code") or ""
        try:
            fx = next(iter(q("select fact, fact_name, process, kind from dims.ref_fact where fact = ?", fact)), None)
            pname = {p["process"]: p["process_name"] for p in q("select process, process_name from dims.ref_process")}
            types = {t["type_code"]: t for t in planning_roles.reg_types()}
            setters = planning_roles.sets_up(process) if process in pname else []
            was = [c["type_code"] for c in planning_roles.reg_cells() if c["fact"] == fact and (types.get(c["type_code"]) or {}).get("process") == process]
        except Busy as e:
            return busy("Fact library", e)
        t = types.get(tc)
        ok_t = bool(t) and t["process"] == process
        after = [tc] if ok_t else was
        pn = pname.get(process, process or "no planning process")
        checks = [{"check": "who may choose a fact's owner", "ok": who in setters,
                   "says": f"{who} sets up the roles of {pn}" if who in setters else f"{who} does not set up the roles of {pn}"},
                  {"check": "a fact of the plan", "ok": bool(fx) and fx["kind"] != "administrative",
                   "says": fx["fact_name"] if fx and fx["kind"] != "administrative" else "a set-up entry is owned under Planning roles" if fx else f"{fact or 'nothing'} is no fact"},
                  {"check": "a role type of the process", "ok": ok_t,
                   "says": t["type_name"] if ok_t else f"{t['type_name']} is of another planning process" if t else "one of the role types standing in it"},
                  {"check": "a different owner", "ok": ok_t and was != [tc], "says": f"{t['type_name']} owns it already" if ok_t and was == [tc] else "a change from the owner standing"},
                  {"check": "exactly one role type owns it in the process", "ok": len(after) == 1, "says": "one" if len(after) == 1 else "none" if not after else "more than one"}]
        placed = receipts.judge(checks)
        says = f"{fx['fact_name'] if fx else fact} — {t['type_name'] if t else tc}, in {pn}"
        if placed:
            at = dt.datetime.now().isoformat(timespec="seconds")
            planning_roles.ENTITLEMENTS.place([{"fact": fact, "type_code": tc, "level": "prepare", "set_by": who, "set_on": at}] +
                                              [{"fact": fact, "type_code": w, "level": "", "set_by": who, "set_on": at} for w in was if w != tc], who)
        receipts.write("facts.owner.set", who, says, checks, placed)
        if placed:
            planning_roles.apply_later(who)             # saved and back at once; the run follows (DEC-20261124-10)
            session.say(f"saved: {says} — the rights follow when the run is done", True)
        else:
            session.say("not saved: " + "; ".join(c["says"] for c in checks if not c["ok"]), False)
        return redirect(back)

    @bp.post("/facts/grain")
    def fact_library_grain():
        """A fact's grain, as the picker was saved (ambiguity #414 (f), #415): an act, its whole grain, standing in place of the
        build's rows for it. Asked of whoever holds the right to set up the business; refused here where the run would refuse
        it after, and a grain that drops or makes coarser a dimension its members are not added across (#417 (b)). Where the fact
        holds figures, the page first says how they will read at the new grain — how much in a no member, over which periods —
        and places the act only on a confirmation that repeats the count; nothing written changes (#417 (d), (h))."""
        f = request.form; who = who_fn()
        keep = {k: v for k, v in f.items() if v and (k in FILTER_KEYS + ("open",) or k.startswith(("in_", "rv_")))}
        back = url_for("plan.fact_library", **keep)
        fact = f.get("fact") or ""
        try:
            fx = next(iter(q("select fact, fact_name, kind, grain from dims.ref_fact where fact = ?", fact)), None)
            levels = {(x["dimension"], x["level"]) for x in q("select dimension, level from dims.ref_dimension")}
            dims_order = list(dict.fromkeys(x["dimension"] for x in q("select dimension from dims.ref_dimension order by ord")))
            now_rows = q("select dimension, level, role from dims.ref_fact_dimension where fact = ? order by ord", fact)
            setters = planning_roles.holders(GRAIN_VERB)
            wrong, parts = [], []
            first = list(dict.fromkeys(x["dimension"] for x in now_rows))      # the order it is held in now, then the register's
            for dmn in first + [x for x in dims_order if x not in first]:
                lv, tw = f.get(f"l|{dmn}") or "", f.get(f"t|{dmn}") or ""
                if not lv:
                    continue
                if (dmn, lv) not in levels:
                    wrong.append(f"{dmn.replace('_', ' ')} has no level {lv}")
                    continue
                if tw:
                    pair = PAIRS[int(tw)] if tw.isdigit() and int(tw) < len(PAIRS) else None
                    if not pair:
                        wrong.append(f"{tw} is no pair of words a level is held twice by")
                        continue
                    parts += [{"dimension": dmn, "level": lv, "role": pair[0]}, {"dimension": dmn, "level": lv, "role": pair[1]}]
                else:
                    parts.append({"dimension": dmn, "level": lv, "role": None})
            now = [{"dimension": x["dimension"], "level": x["level"], "role": x["role"]} for x in now_rows]
            refused = grain_refused(fact, parts) if fx and parts and not wrong else []
            cp = conform.plan(fact, parts) if fx and parts and not wrong else None      # how its figures would read (ambiguity #417)
            apart = conform.readable({**cp, "lacking": [], "unread": []}) if cp and cp["refused"] else None
            held = figures_held(fact) if fx else []
        except Busy as e:
            return busy("Fact library", e)
        words = {(x["dimension"], x["level"]): x["level_words"] for x in q("select dimension, level, level_words from dims.ref_dimension")}
        said = " × ".join(words.get((p["dimension"], p["level"]), p["level"]) + (f" ({p['role']})" if p["role"] else "") for p in parts)
        same = sorted((p["dimension"], p["level"], p["role"] or "") for p in parts) == sorted((p["dimension"], p["level"], p["role"] or "") for p in now)
        checks = [{"check": "who may set a fact's grain", "ok": who in setters,
                   "says": f"{who} sets up the business" if who in setters else f"{who} does not hold the right to set up the business — held by {', '.join(setters) or 'nobody yet'}"},
                  {"check": "a fact of the plan", "ok": bool(fx) and fx["kind"] != "administrative",
                   "says": fx["fact_name"] if fx and fx["kind"] != "administrative" else "a set-up entry has no grain to set" if fx else f"{fact or 'nothing'} is no fact"},
                  {"check": "levels the register holds", "ok": not wrong, "says": "each is" if not wrong else "; ".join(wrong)},
                  {"check": "held by something", "ok": bool(parts), "says": said or "a fact is held by one dimension at least"},
                  {"check": "a grain the plan can hold", "ok": not refused, "says": "nothing it rests on or rests on it refuses it" if not refused else "; ".join(refused)},
                  {"check": "a grain its figures can be read at", "ok": not apart, "says": "each part it drops or makes coarser adds" if not apart else apart},
                  {"check": "a change from the grain standing", "ok": bool(parts) and not same, "says": "it is held so already" if same else "a change"}]
        total = sum(x["n"] for x in held)
        if receipts.judge(checks) and total and (f.get("confirm") or "") != str(total):
            form = [(k, v) for k, v in f.items() if k != "confirm"]
            try:
                preview, how = _preview(fact, parts, cp, held, words)
                limits = [{"words": words.get((p["dimension"], p["level"]), p["level"]), **b}      # what the plan does not do there (#419 (e))
                          for p in {(x["dimension"], x["level"]): x for x in parts}.values() for b in dimensions.does_not(p["dimension"], p["level"])]
            except Busy as e:
                return busy("Fact library", e)
            return page(CONFIRM, title=f"Set the grain of {fx['fact_name']}", active="fact_library", fact_name=fx["fact_name"], was=fx.get("grain"), now=said,
                        parts=how, preview=preview, total=total, form=form, back=back, limits=limits)
        placed = receipts.judge(checks)
        if placed:
            at = dt.datetime.now().isoformat(timespec="seconds")
            act = f"GRN-{at.replace(':', '').replace('-', '')}-{fact}"
            GRAIN.place([{"act_id": act, "fact": fact, "dimension": p["dimension"], "level": p["level"], "role": p["role"], "ord": i,
                          "set_by": who, "set_on": at} for i, p in enumerate(parts, start=1)], who)
        receipts.write("facts.grain.set", who, f"{fx['fact_name'] if fx else fact} — {said}" + (f"; its {total:,} figures stay as written, read at the new grain" if placed and total else ""), checks, placed)
        if placed:
            planning_roles.apply_later(who)             # saved and back at once; the run follows (DEC-20261124-10)
            session.say(f"saved: {fx['fact_name']} held by {said} — the library follows when the run is done", True)
        else:
            session.say("not saved: " + "; ".join(c["says"] for c in checks if not c["ok"]), False)
        return redirect(back)

    @bp.post("/facts/<fact>/spread")
    def fact_library_spread(fact: str):
        """A planner's spread of a no member's figures (ambiguity #417 (c)): a share of what reads in the no member under a parent,
        in an open plan's own periods, to each member under it — the latest act on the part and parent standing, whole; all
        empty takes it back. Asked of whoever prepares the fact; read from the register at once, the warehouse's record after
        the next run. Refused here what the run would refuse."""
        fm = request.form; who = who_fn()
        back = url_for("plan.fact_library_fact", fact=fact) + "#no-members"
        try:
            fx = next(iter(q("select fact, fact_name, kind from dims.ref_fact where fact = ?", fact)), None)
            version = ctx_fn().get("version") or reads.default_version()
            nm = _spreadable(fx, version, who) if fx else {"rows": [], "may": False, "open": False, "why": "no such fact"}
        except Busy as e:
            return busy("Fact library", e)
        row = nm["rows"][int(fm.get("row"))] if (fm.get("row") or "").isdigit() and int(fm.get("row")) < len(nm["rows"]) else None
        shares, wrong = {}, []
        for k, v in fm.items():
            tag, _, m = k.partition("|")
            if tag != "s" or not (v or "").strip():
                continue
            try:
                x = float(v.replace("%", "").strip())
            except ValueError:
                wrong.append(f"{m}: {v}"); continue
            if row and m not in row["members"]:
                wrong.append(f"{m} is not under {row['under'] or 'it'}")
            elif not 0 < x <= 100:
                wrong.append(f"{m}: {x:g}% is not a share")
            else:
                shares[m] = x / 100.0
        was = {x["member"]: x["share"] for x in row["standing"]} if row else {}
        mine = bool(row) and nm["may"] and row["answers"]
        checks = [{"check": "who spreads it", "ok": mine, "says": f"{who} prepares {fx['fact_name'] if fx else fact} under {row['under'] or 'the whole'}" if mine
                   else (nm["why"] or (f"{who} does not prepare it under {row['under'] or 'the whole'}" if row else "not open to spread"))},
                  {"check": "a no member of its grain in an open plan", "ok": bool(row), "says": f"under {row['under'] or 'nothing'} in {version}" if row else "none chosen"},
                  {"check": "shares of what reads there", "ok": not wrong and sum(shares.values()) <= 1.000001,
                   "says": "; ".join(wrong) if wrong else f"{sum(shares.values()):.0%} of it" if sum(shares.values()) <= 1.000001 else f"{sum(shares.values()):.0%} — more than the whole"},
                  {"check": "a change", "ok": bool(row) and {k: round(v, 6) for k, v in shares.items()} != {k: round(v, 6) for k, v in was.items()}, "says": "a change" if shares != was else "it is spread so already"}]
        placed = receipts.judge(checks)
        says = f"{fx['fact_name'] if fx else fact}, no member under {(row or {}).get('under') or 'nothing'} in {version}: " + (", ".join(f"{m} {v:.0%}" for m, v in sorted(shares.items())) or "spread taken back")
        if placed:
            at = conform.stamp()
            act = f"SPR-{at.replace(':', '').replace('-', '')}-{fact}"
            base = {"act_id": act, "fact": fact, "version_id": version, "dimension": row["dimension"], "level": row["level"], "parent": row["under"] or "", "set_by": who, "set_on": at}
            conform.SPREAD.place([{**base, "member": m, "share": f"{v:.6f}"} for m, v in sorted(shares.items())] or [{**base, "member": "", "share": ""}], who)
        receipts.write("facts.spread", who, says, checks, placed)
        session.say(("saved: " + says) if placed else "not saved: " + "; ".join(c["says"] for c in checks if not c["ok"]), placed)
        return redirect(back)

    @bp.get("/facts/<fact>")
    def fact_library_fact(fact: str):
        try:
            d = _load()
            f = next((x for x in d["facts"] if x["fact"] == fact), None)
            if not f:
                abort(404)
            version = ctx_fn().get("version") or reads.default_version()
            groups = _groups(f, d, version, split=True)
            missing, asked = _missing(groups)
            nm = _spreadable(f, version, who_fn())
            return page(FACT_PAGE, title=f["fact_name"], active="fact_library", f=f, groups=groups, missing=missing, asked=asked, role_name=ROLE_NAME,
                        version=version, nm_rows=nm["rows"], nm_may=nm["may"], nm_open=nm["open"], nm_why=nm["why"],
                        nm_js=[{"under": r["under"], "members": r["members"], "shares": {x["member"]: x["share"] for x in r["standing"]}} for r in nm["rows"]])
        except Busy as e:
            return busy("Fact library", e)
