"""Dimensions, under Admin › Business set-up (ambiguity #414 (a), (c), (d)): the dimensions a fact can be held by and the
levels of each, one table, a row a level — the register's own grain, in its order. For each level: where the build totals it
to, the words a fact holds it by where it holds it twice, whether a planning role may be held at it, and how many facts are
held at it — and, since #419, what kind of thing it is, what a member of it is, and how many things the plan does or will not do
there. The attributes the plan reads (channel, the stores a ship-to serves …) are rows of the same table, each said to be an
attribute and of which level: they select figures, never hold them, so the grain picker never offers one.

A second page, *What each dimension does*, lists the behaviours (dims.ref_dimension_behaviour): one table, a row a behaviour,
a filter each for dimension, level or attribute, and does or does not; what keeps each said as refused by the plan, done by
the plan, or stated only.

One thing is set here: the business's own name for a dimension or a level (a business that says banner for account, SKU for
material) — by whoever holds the right to set up the business (`register.dimensions.maintain`). The name is what every
heading, filter and choice of the context block shows; the meaning stays the build's: the code, the place in the structure,
what a fact's grain and the checks rest on. An act a save, in a register (plan/reg_dimension_name); the latest act on a
dimension or a level stands, an empty name giving the build's word back. The page reads the register as it stands, so a
name shows here at once and everywhere else after the run that follows the save.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import datetime as dt
import re

from chassis import receipts
from chassis.landing import LogLanding
from chassis.warehouse import Busy
from flask import redirect, request, url_for

from . import planning_roles, steady_q as q
from .words import plural

VERB = "register.dimensions.maintain"
NAMES = LogLanding("plan", "reg_dimension_name", ["dimension", "level", "name", "plural", "set_by", "set_on"])
NOT_IN_A_NAME = re.compile(r"[:×()\[\]]")       # the grain's words are read by these (ambiguity #414 (d))
OPENABLE = ("dimension", "level")               # the plus beside each opens its code and plural
KEPT = {"refused": "refused by the plan", "done": "done by the plan"}     # what keeps a behaviour, as the page says it (#419 (g))

STYLE = """<style>table.dims td{vertical-align:top}table.dims th{white-space:normal;vertical-align:bottom}table.dims td.says{min-width:20rem}table.dims td.dsays{min-width:11rem}input.nm{font:inherit;width:9.5rem;border:1px solid var(--line,#ccc);border-radius:.3rem;background:var(--panel);color:inherit;padding:.1rem .3rem}
input.nm.pl{width:9rem}.nd{color:var(--faint);font-style:italic}
a.plus{display:inline-block;width:1.2rem;height:1.2rem;line-height:1.1rem;margin-right:.4rem;text-align:center;border:1px solid var(--ink);border-radius:.3rem;background:var(--panel);color:var(--ink);text-decoration:none;font-weight:600;font-size:.85rem;letter-spacing:0}a.plus:hover{background:var(--ink);color:var(--paper)}</style>"""

# The Dimensions table reads two sentences a row beside nine other columns: it takes the window's width, never the page's usual one.
WIDE = "<style>html main,html.side-closed main{max-width:none}main>p.hint{max-width:62rem}</style>"

PAGE = """<h1>Dimensions<small>what a fact can be held by · each dimension's levels, in order</small></h1>
<p class="hint">A fact is held by dimensions, each at a level — a plant, an account, a period. A <b>level</b> holds figures: each of its members belongs to one member of the level it <b>totals to</b>, so a figure held at the first can be read at the second, and a fact's grain may be set at it. An <b>attribute</b> is a column of a level's members — an account's channel, the stores a ship-to serves: it selects and groups figures and never holds them, so no fact's grain is set at it and no planning role is held at it. <b>What it does</b> counts what the plan does, and will not do, at the row; it opens the list — check a process against it before you design one. The <b>name</b> is the business's word for a dimension or a level, and is what every heading, filter and choice shows; <b>a name changes the word and nothing the dimension does</b> — its meaning, beside it, and what the plan does there stay as they are. {% if may %}Type a name to set it; empty it to give the build's word back.{% else %}Names are set by whoever sets up the business{{ ' — ' ~ setters|join(', ') if setters else '' }}.{% endif %} Page names, menu entries, a fact's name and the sentences of hints keep the build's words. <a href="{{ url_for('plan.dimension_behaviours', dimension='every') }}">What holds of every dimension</a>.</p>
<form class="toolbar" method="get">{{ context_fields() }}{% if opened %}<input type="hidden" name="open" value="{{ opened|join(',') }}">{% endif %}<label>Dimension<select name="dimension" onchange="this.form.submit()"><option value="">all</option>{% for k, n in dim_options %}<option value="{{ k }}" {{ 'selected' if k == pick }}>{{ n }}</option>{% endfor %}</select></label><label>Kind<select name="kind" onchange="this.form.submit()"><option value="">all</option>{% for k in ('level', 'attribute') %}<option value="{{ k }}" {{ 'selected' if k == kind }}>{{ k }}</option>{% endfor %}</select></label><span class="small muted">{{ rows|length }} of {{ total }} rows</span></form>
<form method="post" action="{{ url_for('plan.dimensions_names') }}">{% if pick %}<input type="hidden" name="dimension_filter" value="{{ pick }}">{% endif %}{% if kind %}<input type="hidden" name="kind_filter" value="{{ kind }}">{% endif %}{% if opened %}<input type="hidden" name="open" value="{{ opened|join(',') }}">{% endif %}
<table class="dims"><thead><tr>
<th title="The dimension, under the business's name for it. The plus opens its code and its plural."><a class="plus" href="{{ toggle.dimension }}" title="{{ 'Close' if 'dimension' in opened else 'Open' }} the dimension's code and plural">{{ '−' if 'dimension' in opened else '+' }}</a>Dimension</th>{% if 'dimension' in opened %}<th title="The build's word for the dimension: what a fact's rows and the checks refer to. A name never changes it.">Dimension code</th><th>Dimension plural</th>{% endif %}
<th title="What a member of the dimension is. A name never changes it.">Dimension meaning</th>
<th title="The level or the attribute, under the business's name for it. The plus opens its code and its plural."><a class="plus" href="{{ toggle.level }}" title="{{ 'Close' if 'level' in opened else 'Open' }} the level's code and plural">{{ '−' if 'level' in opened else '+' }}</a>Level or attribute</th>{% if 'level' in opened %}<th title="The build's word for the level. A name never changes it.">Level code</th><th>Level plural</th>{% endif %}
<th title="A level holds figures; an attribute selects them and holds none.">Kind</th><th title="The level whose members carry the attribute.">Attribute of</th><th title="What a member of it is, in the business's terms — and what it is not, where that is the mistake people make. A name never changes it.">Meaning</th>
<th title="The level the build totals this one into, and through what.">Totals to</th><th title="Where a fact holds this level twice: the words each is held by.">Held twice as</th><th title="Whether a planning role may be held at this level — a role type told apart by it.">Planning roles</th><th title="How many facts are held at this level. Opens the Fact library on them.">Facts</th><th title="How many things the plan does, or will not do, because a figure is held here — at the row and across its dimension. Opens them.">What it does</th></tr></thead><tbody>
{% for r in rows %}<tr>
<td>{% if may and r.first %}<input class="nm" name="n|{{ r.dimension }}|" value="{{ r.dimension_set }}" placeholder="{{ r.dimension_word }}" title="The business's name for the dimension; empty gives the build's word, {{ r.dimension_word }}. A name changes the word and nothing the dimension does.">{% else %}{{ r.dimension_name }}{% endif %}</td>
{% if 'dimension' in opened %}<td class="small"><code>{{ r.dimension }}</code></td><td class="small">{% if may and r.first %}<input class="nm pl" name="p|{{ r.dimension }}|" value="{{ r.dimension_plural_set }}" placeholder="{{ r.dimension_plural }}">{% else %}{{ r.dimension_plural }}{% endif %}</td>{% endif %}
<td class="small dsays">{% if r.first %}{{ r.dimension_says or '' }}{% endif %}</td>
<td>{% if may and r.kind == 'level' %}<input class="nm" name="n|{{ r.dimension }}|{{ r.level }}" value="{{ r.level_set }}" placeholder="{{ r.level_shown }}" title="The business's name for the level; empty gives {{ r.level_shown }}. A name changes the word and nothing the level does.">{% else %}{{ r.level_shown }}{% endif %}</td>
{% if 'level' in opened %}<td class="small">{% if r.kind == 'level' %}<code>{{ r.level }}</code>{% endif %}</td><td class="small">{% if r.kind != 'level' %}{% elif may %}<input class="nm pl" name="p|{{ r.dimension }}|{{ r.level }}" value="{{ r.level_plural_set }}" placeholder="{{ r.level_plural }}">{% else %}{{ r.level_plural }}{% endif %}</td>{% endif %}
<td class="small">{{ r.kind }}</td><td class="small">{{ r.of_level or '' }}</td><td class="small says">{{ r.says or '' }}</td>
<td class="small">{% for t in r.totals %}<span title="through {{ t.through }}">{{ t.words }}</span>{{ ', ' if not loop.last }}{% endfor %}</td>
<td class="small">{{ r.twice|join(', ') }}</td>
<td class="small">{% if r.role_level %}<a href="{{ url_for('plan.planning_types') }}" title="A role type may be told apart by this level">{{ r.role_types or 'may be held here' }}</a>{% endif %}</td>
<td class="small">{% if r.facts %}<a href="{{ url_for('plan.fact_library', held=r.dimension ~ '|' ~ r.level) }}">{{ r.facts }}</a>{% endif %}</td>
<td class="small">{% if r.behaviours %}<a href="{{ url_for('plan.dimension_behaviours', dimension=r.dimension, level=r.level) }}">{{ r.behaviours }}</a>{% endif %}</td></tr>{% else %}<tr><td colspan="99" class="muted">No level matches.</td></tr>{% endfor %}
</tbody></table>
{% if may %}<p><button class="primary">Save the names</button> <span class="hint">saved by {{ saver }} — shown here at once, and everywhere else when the run that comes after is done. A name changes the word and nothing the dimension does.</span></p>
{% if standing_n %}<p><button formaction="{{ url_for('plan.dimensions_names_reset') }}" onclick="return confirm({{ ('Put the build’s words back? ' ~ standing_say ~ ' It changes every name at once, whatever this page is filtered to; anything typed above and not saved is dropped.')|tojson|forceescape }})">Put the build’s words back</button> <span class="hint">gives the build’s word back for everything the business has named: {{ standing_say }}. Every dimension and level at once, not only the rows shown; it asks first.</span></p>
{% else %}<p class="hint">No name or plural is set: every dimension and level is under the build’s word.</p>{% endif %}{% endif %}</form>""" + STYLE + WIDE


BEHAVIOURS = """<h1>What each dimension does<small>what the plan does, and will not do, because a figure is held by a dimension, a level or an attribute</small></h1>
<p class="hint">Before you design a process on a dimension, check it here: a row says what the plan <b>does</b> or <b>does not</b> do there, whichever fact it is. <b>Refused by the plan</b>: the plan stops whatever would make the sentence false. <b>Done by the plan</b>: its own working does it. <b>Stated only</b>: not supported, and nothing will stop you — the costliest kind to miss. A fact's own rules are in the <a href="{{ url_for('plan.fact_library') }}">Fact library</a>; what each level and attribute is, on <a href="{{ url_for('plan.dimensions') }}">Dimensions</a>. A name a business gives a dimension changes none of this.</p>
<form class="toolbar" method="get">{{ context_fields() }}<label>Dimension<select name="dimension" onchange="this.form.submit()"><option value="">all</option>{% for k, n in dim_options %}<option value="{{ k }}" {{ 'selected' if k == pick }}>{{ n }}</option>{% endfor %}</select></label><label>Level or attribute<select name="level" onchange="this.form.submit()"><option value="">all</option>{% for k, n in level_options %}<option value="{{ k }}" {{ 'selected' if k == level }}>{{ n }}</option>{% endfor %}</select></label><label>Does<select name="does" onchange="this.form.submit()"><option value="">both</option>{% for k in ('does', 'does not') %}<option value="{{ k }}" {{ 'selected' if k == does }}>{{ k }}</option>{% endfor %}</select></label><label>Kept<select name="kept" onchange="this.form.submit()"><option value="">all</option>{% for k in kept_options %}<option value="{{ k }}" {{ 'selected' if k == kept }}>{{ k }}</option>{% endfor %}</select></label><span class="small muted">{{ rows|length }} of {{ total }} behaviours</span></form>
<table><thead><tr><th>Dimension</th><th title="Empty: the dimension as a whole.">Level or attribute</th><th>Kind</th><th>Does</th><th>What the plan does there</th><th title="Refused by the plan: it stops what would make the sentence false. Done by the plan: its own working does it. Stated only: nothing stops you.">Kept</th></tr></thead><tbody>
{% for r in rows %}<tr><td>{{ r.dimension_shown }}</td><td>{{ r.level_shown }}</td><td class="small">{{ r.kind_shown }}</td><td>{{ 'does' if r.does else 'does not' }}</td><td>{{ r.says }}</td><td class="small">{{ r.kept_said }}</td></tr>{% else %}<tr><td colspan="99" class="muted">No behaviour matches.</td></tr>{% endfor %}
</tbody></table>"""


def standing() -> dict:
    """The names as last set, read from the register itself: {(dimension, level or ''): {name, plural, set_by, set_on}};
    an empty name gives the build's word back."""
    return {(r["dimension"], r.get("level") or ""): r for r in planning_roles._latest(NAMES, ("dimension", "level"))}


def _build_words() -> list[dict]:
    """The register's rows in its order, with the build's own words (a warehouse not yet run with the names: the name is the word)."""
    try:
        return q("select dimension, coalesce(dimension_word, dimension_name) as dimension_word, level, ord, role_type, role_level, says, dimension_says from dims.ref_dimension order by ord")
    except Busy:
        raise
    except Exception:                                   # noqa: BLE001 — a warehouse not yet built with dimension_word or the meanings
        try:
            return q("select dimension, coalesce(dimension_word, dimension_name) as dimension_word, level, ord, role_type, role_level, null as says, null as dimension_says from dims.ref_dimension order by ord")
        except Busy:
            raise
        except Exception:                               # noqa: BLE001
            return q("select dimension, dimension_name as dimension_word, level, ord, role_type, role_level, null as says, null as dimension_says from dims.ref_dimension order by ord")


def _standing_say() -> dict:
    """What a reset would put back, in the page's words: how many names and plurals stand, and of which."""
    held = {k: r for k, r in standing().items() if (r.get("name") or "").strip() or (r.get("plural") or "").strip()}
    n = sum(1 for r in held.values() if (r.get("name") or "").strip())
    p = sum(1 for r in held.values() if (r.get("plural") or "").strip())
    d = sorted(k[0] for k in held if not k[1])
    lv = sorted(f"{k[0]} {k[1]}" for k in held if k[1])
    say = f"{n} name{'' if n == 1 else 's'} and {p} plural{'' if p == 1 else 's'}"
    if held:
        say += " — " + "; ".join(x for x in (("dimensions " + ", ".join(d).replace("_", " ")) if d else "", ("levels " + ", ".join(lv).replace("_", " ")) if lv else "") if x) + " —"
    return {"standing_n": len(held), "standing_say": say}


def attributes() -> list[dict]:
    """The attributes the plan reads, each of a level (ambiguity #419 (b)); none where the warehouse is not yet run with them."""
    try:
        return q("select dimension, level, attribute, ord, says from dims.ref_attribute order by ord")
    except Busy:
        raise
    except Exception:                                   # noqa: BLE001
        return []


def behaviours() -> list[dict]:
    """What the plan does and will not do because a figure is held by a dimension, a level or an attribute (#419 (d)), with
    what keeps each said in the page's words; none where the warehouse is not yet run with them."""
    try:
        rows = q("select ord, dimension, level, kind, does, says, kept from dims.ref_dimension_behaviour order by ord")
    except Busy:
        raise
    except Exception:                                   # noqa: BLE001
        return []
    return [{**r, "kept_said": KEPT.get(r["kept"] or "", "stated only")} for r in rows]


def applies(b: dict, dimension: str, level: str | None) -> bool:
    """Whether a behaviour holds at a dimension's level or attribute: said of it, or of the dimension as a whole."""
    return b["dimension"] == dimension and (b["level"] is None or b["level"] == level)


def does_not(dimension: str, level: str) -> list[dict]:
    """What the plan does not do at a level, for the grain-change page (#419 (e)): said of the level or of its dimension."""
    return [b for b in behaviours() if not b["does"] and applies(b, dimension, level)]


def resolve(rows: list[dict], names: dict) -> list[dict]:
    """Each level with the names in force: what the run will make of the register, worked here so a name shows at once."""
    out = []
    for r in rows:
        d = names.get((r["dimension"], ""), {})
        lv = names.get((r["dimension"], r["level"]), {})
        dn = (d.get("name") or "").strip() or r["dimension_word"]
        own = r["level"].lower() == r["dimension_word"].lower()
        ln = (lv.get("name") or "").strip() or (dn if own else r["level"])
        out.append({**r, "dimension_name": dn, "dimension_set": (d.get("name") or "").strip(),
                    "dimension_plural_set": (d.get("plural") or "").strip(), "dimension_plural": (d.get("plural") or "").strip() or plural(dn),
                    "level_shown": ln, "level_set": (lv.get("name") or "").strip(), "level_plural_set": (lv.get("plural") or "").strip(),
                    "level_plural": (lv.get("plural") or "").strip() or plural(ln),
                    "level_words": dn if ln.lower() == dn.lower() else f"{dn}: {ln}"})
    return out


def clashes(rows: list[dict]) -> list[str]:
    """Two dimensions under one name, or two levels of one dimension (ambiguity #414 (d))."""
    out, dims, levels = [], {}, {}
    for r in rows:
        dims.setdefault(r["dimension_name"].lower(), set()).add(r["dimension"])
        levels.setdefault((r["dimension"], r["level_shown"].lower()), set()).add(r["level"])
    out += [f"{n} would name {len(ds)} dimensions" for n, ds in dims.items() if len(ds) > 1]
    out += [f"{n} would name {len(ls)} levels of {d.replace('_', ' ')}" for (d, n), ls in levels.items() if len(ls) > 1]
    # nor the word or the name of a level of another dimension (ambiguity #420 (δ)): account is a level of customer, and a grain
    # holding both would read 'account × account'
    taken: dict = {}
    for r in rows:
        for w in {r["level"].lower(), r["level_shown"].lower()}:
            taken.setdefault(w, set()).add(r["dimension"])
    for r in rows:
        for shown, what in ((r["dimension_name"], "dimension"), (r["level_shown"], "level")):
            other = sorted(taken.get(shown.lower(), set()) - {r["dimension"]})
            if other:
                out.append(f"{shown} would name a {what} of {r['dimension'].replace('_', ' ')} and is a level of {other[0].replace('_', ' ')}")
    return sorted(set(out))


def register(bp, page, who_fn, busy, session) -> None:
    @bp.get("/dimensions")
    def dimensions():
        try:
            who = who_fn()
            rows = resolve(_build_words(), standing())
            words = {(r["dimension"], r["level"]): r["level_words"] for r in rows}
            totals: dict = {}
            for t in q("select dimension, level, to_dimension, to_level, through from dims.ref_level_total"):
                totals.setdefault((t["dimension"], t["level"]), []).append({"words": words.get((t["to_dimension"], t["to_level"]), t["to_level"]), "through": t["through"]})
            twice: dict = {}
            for x in q("select dimension, level, role from dims.ref_fact_dimension where role is not null order by ord"):
                twice.setdefault((x["dimension"], x["level"]), [])
                if x["role"] not in twice[(x["dimension"], x["level"])]:
                    twice[(x["dimension"], x["level"])].append(x["role"])
            facts = {(x["dimension"], x["level"]): x["n"] for x in q("select dimension, level, count(distinct fact) n from dims.ref_fact_dimension group by 1, 2")}
            tcol = {"site": "site_level", "customer": "customer_level", "cost_centre": "cost_centre_level"}
            types: dict = {}
            for t in planning_roles.reg_types():
                for dname, col in tcol.items():
                    if t.get(col):
                        types.setdefault((dname, t[col]), []).append(t["type_name"])
            pick = request.args.get("dimension") or ""
            kind = request.args.get("kind") if request.args.get("kind") in ("level", "attribute") else ""
            opened = [x for x in (request.args.get("open") or "").split(",") if x in OPENABLE]
            on = {k: v for k, v in (("dimension", pick), ("kind", kind)) if v}
            toggle = {x: url_for("plan.dimensions", **on, open=",".join(y for y in OPENABLE if (y in opened) != (y == x)) or None) for x in OPENABLE}
            dim_options = list(dict.fromkeys((r["dimension"], r["dimension_name"]) for r in rows))
            # the attributes the plan reads, each after the levels of its dimension (#419 (b)): a row of the one table
            attrs: dict = {}
            for a in attributes():
                attrs.setdefault(a["dimension"], []).append(a)
            lname = {(r["dimension"], r["level"]): r["level_shown"] for r in rows}
            bs = behaviours()
            every, seen = [], set()
            for i, r in enumerate(rows):
                every.append({**r, "kind": "level", "of_level": None, "first": r["dimension"] not in seen})
                seen.add(r["dimension"])
                if i + 1 == len(rows) or rows[i + 1]["dimension"] != r["dimension"]:
                    every += [{**r, "kind": "attribute", "level": a["attribute"], "level_shown": a["attribute"], "of_level": lname.get((a["dimension"], a["level"]), a["level"]),
                               "says": a["says"], "first": False, "role_type": None, "role_level": None} for a in attrs.get(r["dimension"], [])]
            shown = []
            for r in every:
                if (pick and r["dimension"] != pick) or (kind and r["kind"] != kind):
                    continue
                lvl = r["kind"] == "level"
                shown.append({**r, "totals": totals.get((r["dimension"], r["level"]), []) if lvl else [], "twice": twice.get((r["dimension"], r["level"]), []) if lvl else [],
                              "facts": facts.get((r["dimension"], r["level"]), 0) if lvl else 0,
                              "behaviours": sum(1 for b in bs if applies(b, r["dimension"], r["level"])),
                              "role_types": ", ".join(sorted(types.get((r["role_type"], r["role_level"]), []))) if r.get("role_type") else ""})
            setters = planning_roles.holders(VERB)
            return page(PAGE, title="Dimensions", active="dimensions", rows=shown, total=len(every), dim_options=dim_options, pick=pick, kind=kind, opened=opened,
                        toggle=toggle, may=who in setters, setters=setters, saver=who, **_standing_say())
        except Busy as e:
            return busy("Dimensions", e)

    @bp.get("/dimensions/behaviours")
    def dimension_behaviours():
        """What each dimension does (ambiguity #419 (d), (e)): one table, a row a behaviour; a filter each for dimension, level
        or attribute, does or does not, and what keeps it. A level chosen shows what is said of it and of its dimension as a
        whole; *every* shows what holds of every dimension."""
        try:
            rows = resolve(_build_words(), standing())
            bs = behaviours()
        except Busy as e:
            return busy("What each dimension does", e)
        dname = {r["dimension"]: r["dimension_name"] for r in rows}
        lname = {(r["dimension"], r["level"]): r["level_shown"] for r in rows}
        pick = request.args.get("dimension") or ""
        level = request.args.get("level") or ""
        does = request.args.get("does") if request.args.get("does") in ("does", "does not") else ""
        kept = request.args.get("kept") or ""
        dim_options = [("every", "every dimension")] + list(dict.fromkeys((r["dimension"], r["dimension_name"]) for r in rows))
        level_options = ([(r["level"], r["level_shown"]) for r in rows if r["dimension"] == pick]
                         + [(a["attribute"], a["attribute"]) for a in attributes() if a["dimension"] == pick]) if pick and pick != "every" else []
        if level not in {k for k, _ in level_options}:
            level = ""
        shown = []
        for b in bs:
            if pick == "every" and b["dimension"] is not None:
                continue
            if pick and pick != "every" and b["dimension"] != pick:
                continue
            if level and not applies(b, pick, level):
                continue
            if does and b["does"] != (does == "does"):
                continue
            if kept and b["kept_said"] != kept:
                continue
            shown.append({**b, "dimension_shown": dname.get(b["dimension"], b["dimension"]) if b["dimension"] else "every dimension",
                          "level_shown": lname.get((b["dimension"], b["level"]), b["level"]) if b["level"] else "",
                          "kind_shown": b["kind"] or ("the dimension as a whole" if b["dimension"] else "")})
        return page(BEHAVIOURS, title="What each dimension does", active="dimension_behaviours", rows=shown, total=len(bs), dim_options=dim_options,
                    level_options=level_options, pick=pick, level=level, does=does, kept=kept,
                    kept_options=["refused by the plan", "done by the plan", "stated only"])

    @bp.post("/dimensions/names")
    def dimensions_names():
        """The names as the table was saved: only what differs from what stands is placed, one act a save. Asked of whoever
        holds the right to set up the business; refused here where the run would refuse it after."""
        f = request.form; who = who_fn()
        back = url_for("plan.dimensions", dimension=f.get("dimension_filter") or None, kind=f.get("kind_filter") or None, open=f.get("open") or None)
        try:
            build = _build_words()
            stands = standing()
            setters = planning_roles.holders(VERB)
        except Busy as e:
            return busy("Dimensions", e)
        keys = {(r["dimension"], "") for r in build} | {(r["dimension"], r["level"]) for r in build}
        typed: dict = {}
        wrong = []
        for name, v in f.items():
            tag, _, rest = name.partition("|")
            if tag not in ("n", "p"):
                continue
            d, _, lv = rest.partition("|")
            if (d, lv) not in keys:
                wrong.append(f"{d or 'nothing'}{' ' + lv if lv else ''} is no dimension or level the build holds")
                continue
            typed.setdefault((d, lv), {})["name" if tag == "n" else "plural"] = v.strip()
        changed = {}
        for k, t in typed.items():
            was = stands.get(k, {})
            now = {"name": t.get("name", (was.get("name") or "").strip()), "plural": t.get("plural", (was.get("plural") or "").strip())}
            if now["name"] != (was.get("name") or "").strip() or now["plural"] != (was.get("plural") or "").strip():
                changed[k] = now
        marked = [n for t in changed.values() for n in (t["name"], t["plural"]) if n and NOT_IN_A_NAME.search(n)]
        after = resolve(build, {**stands, **changed})
        clash = clashes(after)
        word = {(r["dimension"], ""): r["dimension_word"] for r in build} | {(r["dimension"], r["level"]): r["level"] for r in build}
        says = "; ".join(f"{word[k]} — {t['name'] or 'the build’s word'}" + (f" (plural {t['plural']})" if t["plural"] else "") for k, t in sorted(changed.items()))
        checks = [{"check": "who may name the dimensions", "ok": who in setters,
                   "says": f"{who} sets up the business" if who in setters else f"{who} does not hold the right to set up the business — held by {', '.join(setters) or 'nobody yet'}"},
                  {"check": "a dimension or level the build holds", "ok": not wrong, "says": "each is" if not wrong else "; ".join(wrong)},
                  {"check": "no colon, multiplication sign or bracket in a name", "ok": not marked,
                   "says": "none" if not marked else ", ".join(marked) + " — a grain's words are read by these"},
                  {"check": "one name, one dimension or level", "ok": not clash, "says": "no two share a name" if not clash else "; ".join(clash)},
                  {"check": "a name changed", "ok": bool(changed), "says": says or "no name differs from what stands"},
                  {"check": "what the dimension does", "ok": True, "says": "unchanged — a name changes the word wherever it is shown, and nothing the dimension or level means or does"}]
        placed = receipts.judge(checks)
        if placed:
            at = dt.datetime.now().isoformat(timespec="seconds")
            NAMES.place([{"dimension": d, "level": lv, "name": t["name"], "plural": t["plural"], "set_by": who, "set_on": at}
                         for (d, lv), t in sorted(changed.items())], who)
        session.last = receipts.write("dimensions.names.set", who, f"{len(changed)} names", checks, placed)
        if placed:
            planning_roles.apply_later(who)             # saved and back at once; the run follows (DEC-20261124-10)
            session.say(f"saved: {says} — a name changes the word and nothing the dimension does; every other page follows when the run is done", True)
        else:
            session.say("not saved: " + "; ".join(c["says"] for c in checks if not c["ok"]), False)
        return redirect(back)

    @bp.post("/dimensions/names/reset")
    def dimensions_names_reset():
        """Every name and plural standing given back to the build's word, at once: one empty act for each dimension or level
        that stands with either (ambiguity #421). Asked of whoever may set the names, as the save is."""
        who = who_fn()
        back = url_for("plan.dimensions", dimension=request.form.get("dimension_filter") or None, kind=request.form.get("kind_filter") or None,
                       open=request.form.get("open") or None)
        try:
            build = _build_words()
            stands = standing()
            setters = planning_roles.holders(VERB)
        except Busy as e:
            return busy("Dimensions", e)
        held = {k: r for k, r in stands.items() if (r.get("name") or "").strip() or (r.get("plural") or "").strip()}
        after = resolve(build, {k: {"name": "", "plural": ""} for k in stands})
        clash = clashes(after)
        n = sum(1 for r in held.values() if (r.get("name") or "").strip())
        p = sum(1 for r in held.values() if (r.get("plural") or "").strip())
        says = f"{n} name{'' if n == 1 else 's'} and {p} plural{'' if p == 1 else 's'} given back to the build’s words" if held else "no name or plural is set"
        checks = [{"check": "who may name the dimensions", "ok": who in setters,
                   "says": f"{who} sets up the business" if who in setters else f"{who} does not hold the right to set up the business — held by {', '.join(setters) or 'nobody yet'}"},
                  {"check": "a name or plural to give back", "ok": bool(held), "says": says},
                  {"check": "one name, one dimension or level", "ok": not clash, "says": "no two share a name" if not clash else "; ".join(clash)},
                  {"check": "what the dimension does", "ok": True, "says": "unchanged — a name changes the word wherever it is shown, and nothing the dimension or level means or does"}]
        placed = receipts.judge(checks)
        if placed:
            at = dt.datetime.now().isoformat(timespec="seconds")
            NAMES.place([{"dimension": d, "level": lv, "name": "", "plural": "", "set_by": who, "set_on": at} for (d, lv) in sorted(held)], who)
        session.last = receipts.write("dimensions.names.reset", who, f"{len(held)} names", checks, placed)
        if placed:
            planning_roles.apply_later(who)
            session.say(f"saved: {says} — every other page follows when the run is done", True)
        else:
            session.say("not saved: " + "; ".join(c["says"] for c in checks if not c["ok"]), False)
        return redirect(back)
