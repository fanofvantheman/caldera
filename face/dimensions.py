"""Dimensions, under Admin › Business set-up (ambiguity #414 (a), (c), (d)): the dimensions a fact can be held by and the
levels of each, one table, a row a level — the register's own grain, in its order. For each level: where the build totals it
to, the words a fact holds it by where it holds it twice, whether a planning role may be held at it, and how many facts are
held at it.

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

STYLE = """<style>table.dims td{vertical-align:top}input.nm{font:inherit;width:11rem;border:1px solid var(--line,#ccc);border-radius:.3rem;background:var(--panel);color:inherit;padding:.1rem .3rem}
input.nm.pl{width:9rem}.nd{color:var(--faint);font-style:italic}
a.plus{display:inline-block;width:1.2rem;height:1.2rem;line-height:1.1rem;margin-right:.4rem;text-align:center;border:1px solid var(--ink);border-radius:.3rem;background:var(--panel);color:var(--ink);text-decoration:none;font-weight:600;font-size:.85rem;letter-spacing:0}a.plus:hover{background:var(--ink);color:var(--paper)}</style>"""

PAGE = """<h1>Dimensions<small>what a fact can be held by · each dimension's levels, in order</small></h1>
<p class="hint">A fact is held by dimensions, each at a level — a plant, an account, a period. A level <b>totals to</b> another where each of its members belongs to one member of it, so a figure held at the first can be read at the second. The <b>name</b> is the business's word for a dimension or a level, and is what every heading, filter and choice shows; the code, the place in the structure, and what a fact's grain and the checks rest on stay the build's. {% if may %}Type a name to set it; empty it to give the build's word back.{% else %}Names are set by whoever sets up the business{{ ' — ' ~ setters|join(', ') if setters else '' }}.{% endif %} Page names, menu entries, a fact's name and the sentences of hints keep the build's words.</p>
<form class="toolbar" method="get">{{ context_fields() }}{% if opened %}<input type="hidden" name="open" value="{{ opened|join(',') }}">{% endif %}<label>Dimension<select name="dimension" onchange="this.form.submit()"><option value="">all</option>{% for k, n in dim_options %}<option value="{{ k }}" {{ 'selected' if k == pick }}>{{ n }}</option>{% endfor %}</select></label><span class="small muted">{{ rows|length }} of {{ total }} levels</span></form>
<form method="post" action="{{ url_for('plan.dimensions_names') }}">{% if pick %}<input type="hidden" name="dimension_filter" value="{{ pick }}">{% endif %}{% if opened %}<input type="hidden" name="open" value="{{ opened|join(',') }}">{% endif %}
<table class="dims"><thead><tr>
<th title="The dimension, under the business's name for it. The plus opens its code and its plural."><a class="plus" href="{{ toggle.dimension }}" title="{{ 'Close' if 'dimension' in opened else 'Open' }} the dimension's code and plural">{{ '−' if 'dimension' in opened else '+' }}</a>Dimension</th>{% if 'dimension' in opened %}<th title="The build's word for the dimension: what a fact's rows and the checks refer to. A name never changes it.">Dimension code</th><th>Dimension plural</th>{% endif %}
<th title="The level, under the business's name for it. The plus opens its code and its plural."><a class="plus" href="{{ toggle.level }}" title="{{ 'Close' if 'level' in opened else 'Open' }} the level's code and plural">{{ '−' if 'level' in opened else '+' }}</a>Level</th>{% if 'level' in opened %}<th title="The build's word for the level. A name never changes it.">Level code</th><th>Level plural</th>{% endif %}
<th title="The level the build totals this one into, and through what.">Totals to</th><th title="Where a fact holds this level twice: the words each is held by.">Held twice as</th><th title="Whether a planning role may be held at this level — a role type told apart by it.">Planning roles</th><th title="How many facts are held at this level. Opens the Fact library on them.">Facts</th></tr></thead><tbody>
{% for r in rows %}<tr>
<td>{% if may and r.first %}<input class="nm" name="n|{{ r.dimension }}|" value="{{ r.dimension_set }}" placeholder="{{ r.dimension_word }}" title="The business's name for the dimension; empty gives the build's word, {{ r.dimension_word }}">{% else %}{{ r.dimension_name }}{% endif %}</td>
{% if 'dimension' in opened %}<td class="small"><code>{{ r.dimension }}</code></td><td class="small">{% if may and r.first %}<input class="nm pl" name="p|{{ r.dimension }}|" value="{{ r.dimension_plural_set }}" placeholder="{{ r.dimension_plural }}">{% else %}{{ r.dimension_plural }}{% endif %}</td>{% endif %}
<td>{% if may %}<input class="nm" name="n|{{ r.dimension }}|{{ r.level }}" value="{{ r.level_set }}" placeholder="{{ r.level_shown }}" title="The business's name for the level; empty gives {{ r.level_shown }}">{% else %}{{ r.level_shown }}{% endif %}</td>
{% if 'level' in opened %}<td class="small"><code>{{ r.level }}</code></td><td class="small">{% if may %}<input class="nm pl" name="p|{{ r.dimension }}|{{ r.level }}" value="{{ r.level_plural_set }}" placeholder="{{ r.level_plural }}">{% else %}{{ r.level_plural }}{% endif %}</td>{% endif %}
<td class="small">{% for t in r.totals %}<span title="through {{ t.through }}">{{ t.words }}</span>{{ ', ' if not loop.last }}{% endfor %}</td>
<td class="small">{{ r.twice|join(', ') }}</td>
<td class="small">{% if r.role_level %}<a href="{{ url_for('plan.planning_types') }}" title="A role type may be told apart by this level">{{ r.role_types or 'may be held here' }}</a>{% endif %}</td>
<td class="small">{% if r.facts %}<a href="{{ url_for('plan.fact_library', held=r.dimension ~ '|' ~ r.level) }}">{{ r.facts }}</a>{% endif %}</td></tr>{% else %}<tr><td colspan="99" class="muted">No level matches.</td></tr>{% endfor %}
</tbody></table>
{% if may %}<p><button class="primary">Save the names</button> <span class="hint">saved by {{ saver }} — shown here at once, and everywhere else when the run that comes after is done</span></p>{% endif %}</form>""" + STYLE


def standing() -> dict:
    """The names as last set, read from the register itself: {(dimension, level or ''): {name, plural, set_by, set_on}};
    an empty name gives the build's word back."""
    return {(r["dimension"], r.get("level") or ""): r for r in planning_roles._latest(NAMES, ("dimension", "level"))}


def _build_words() -> list[dict]:
    """The register's rows in its order, with the build's own words (a warehouse not yet run with the names: the name is the word)."""
    try:
        return q("select dimension, coalesce(dimension_word, dimension_name) as dimension_word, level, ord, role_type, role_level from dims.ref_dimension order by ord")
    except Busy:
        raise
    except Exception:                                   # noqa: BLE001 — a warehouse not yet built with dimension_word
        return q("select dimension, dimension_name as dimension_word, level, ord, role_type, role_level from dims.ref_dimension order by ord")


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
    return out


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
            opened = [x for x in (request.args.get("open") or "").split(",") if x in OPENABLE]
            on = {"dimension": pick} if pick else {}
            toggle = {x: url_for("plan.dimensions", **on, open=",".join(y for y in OPENABLE if (y in opened) != (y == x)) or None) for x in OPENABLE}
            dim_options = list(dict.fromkeys((r["dimension"], r["dimension_name"]) for r in rows))
            shown, seen = [], set()
            for r in rows:
                first = r["dimension"] not in seen
                seen.add(r["dimension"])
                if pick and r["dimension"] != pick:
                    continue
                shown.append({**r, "first": first, "totals": totals.get((r["dimension"], r["level"]), []), "twice": twice.get((r["dimension"], r["level"]), []),
                              "facts": facts.get((r["dimension"], r["level"]), 0),
                              "role_types": ", ".join(sorted(types.get((r["role_type"], r["role_level"]), []))) if r.get("role_type") else ""})
            setters = planning_roles.holders(VERB)
            return page(PAGE, title="Dimensions", active="dimensions", rows=shown, total=len(rows), dim_options=dim_options, pick=pick, opened=opened,
                        toggle=toggle, may=who in setters, setters=setters, saver=who)
        except Busy as e:
            return busy("Dimensions", e)

    @bp.post("/dimensions/names")
    def dimensions_names():
        """The names as the table was saved: only what differs from what stands is placed, one act a save. Asked of whoever
        holds the right to set up the business; refused here where the run would refuse it after."""
        f = request.form; who = who_fn()
        back = url_for("plan.dimensions", dimension=f.get("dimension_filter") or None, open=f.get("open") or None)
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
                  {"check": "a name changed", "ok": bool(changed), "says": says or "no name differs from what stands"}]
        placed = receipts.judge(checks)
        if placed:
            at = dt.datetime.now().isoformat(timespec="seconds")
            NAMES.place([{"dimension": d, "level": lv, "name": t["name"], "plural": t["plural"], "set_by": who, "set_on": at}
                         for (d, lv), t in sorted(changed.items())], who)
        session.last = receipts.write("dimensions.names.set", who, f"{len(changed)} names", checks, placed)
        if placed:
            planning_roles.apply_later(who)             # saved and back at once; the run follows (DEC-20261124-10)
            session.say(f"saved: {says} — every other page follows when the run is done", True)
        else:
            session.say("not saved: " + "; ".join(c["says"] for c in checks if not c["ok"]), False)
        return redirect(back)
