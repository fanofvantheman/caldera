"""What is the business's, under Admin › Business set-up (ambiguity #427): what the plan fixes and what a business sets, read from
the one list that says it (dims.ref_whose), with what each choice must respect (dims.ref_must_respect) — one table, a row a
thing, a filter each for the kind of thing, whose it is and how it is set. Nothing is set here.

Who may set a thing and on which page are read, never written: who, from who prepares the entry of the library or which roles
grant the right the thing names; the page, from the face's own menu (`_where`). A thing a sentence of *What each dimension does* bears on shows that sentence.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import inspect
import re

from chassis import CONFIG
from chassis.warehouse import Busy
from flask import current_app, url_for

from . import FACT, _entries, one_table, steady_q as q

WHOSE = {"model": "the model's", "business": "the business's"}
HOW = {"page": "set on a page", "supplied": "supplied with the business's rows", "loaded": "loaded from its systems"}

PAGE = """<h1>What is the business’s<small>what the plan fixes · what a business sets, and what its choice must respect</small></h1>
<p class="hint">Each row is a thing the plan is made of. <b>The model’s</b>: the same at every business; a new one is a capability asked for. <b>The business’s</b>: its own to say — <b>set on a page</b>, a recorded act by whoever is named; <b>supplied</b> with the business’s own rows when it is set up, on no page; or <b>loaded</b> from its systems, and changed there. A name beside a thing supplied is who answers for it. <b>Must respect</b> opens what a choice has to keep true: <b>refused by the plan</b>, which stops a choice that breaks it, or <b>stated only</b>, where nothing will stop you. The figures of a plan are not here: they are what is planned, entered by whoever prepares each fact — see the <a href="{{ url_for('plan.fact_library') }}">Fact library</a>. Nothing is set on this page.</p>
""" + one_table.BAR + """
<table class="whose"><thead><tr><th>Thing</th><th>Kind</th><th>What it is</th><th>Whose</th><th>How it is set</th><th>Who may set it</th><th>Where</th><th class="n">Must respect</th></tr></thead><tbody>
{% for r in rows %}<tr><td><b>{{ r.thing_name }}</b></td><td class="small">{{ r.kind }}</td><td class="small says">{{ r.says }}</td><td class="nw">{{ r.whose_said }}</td><td class="small">{{ r.how_said }}</td><td class="small">{{ r.who }}</td>
<td class="small">{% if r.where %}<a href="{{ r.where.url }}">{{ r.where.label }}</a>{% endif %}</td>
<td class="n">{% if r.respects %}<button type="button" class="act" aria-expanded="false" title="Open what the choice must respect" onclick="var t = document.getElementById('w-{{ r.thing }}'); t.hidden = !t.hidden; this.setAttribute('aria-expanded', String(!t.hidden))">{{ r.respects|length }}</button>{% endif %}</td></tr>
{% if r.respects %}<tr class="sub" id="w-{{ r.thing }}" hidden><td colspan="8"><table><thead><tr><th>What the choice must respect</th><th>Kept</th></tr></thead><tbody>
{% for x in r.respects %}<tr><td>{{ x.says }}</td><td class="small">{{ x.kept_said }}</td></tr>{% endfor %}</tbody></table></td></tr>{% endif %}
{% else %}<tr><td colspan="8" class="muted">Nothing matches.</td></tr>{% endfor %}
</tbody></table>
<style>table.whose td{vertical-align:top}table.whose th{white-space:normal;vertical-align:bottom}table.whose td.nw{white-space:nowrap}table.whose td.says{min-width:20rem}table.whose td:first-child{min-width:11rem}html main,html.side-closed main{max-width:none}main>p.hint{max-width:62rem}</style>"""


def _landed(held_in: str) -> set[str]:
    """The landing's registers the thing's tables are made from, read from their models."""
    out: set[str] = set()
    for t in held_in.split(";"):
        schema, _, name = t.partition(".")
        f = CONFIG.root / "models" / schema / f"{name}.sql"
        if f.is_file():
            out |= set(re.findall(r"bronze\.(\w+)", f.read_text(encoding="utf-8")))
    return out


def _where(entries: list[str], held_in: str) -> dict | None:
    """The page a thing is set on: of the menu's entries that name what sets it, one that posts to the act named for the
    register the thing is held in, then one whose module writes that register; between several, the entry naming the fewest rights and facts, which is the page
    kept for it and not one that only passes by it; then the menu's order."""
    marks = {e.removeprefix("right:") for e in entries}
    named = [(path, e) for path, e in _entries() if marks & set(e.verbs or [])]
    landed = _landed(held_in)

    def far(e) -> int:
        view = current_app.view_functions.get(e.endpoint)
        src = inspect.getsource(inspect.getmodule(inspect.unwrap(view))) if view else ""
        if any(f"url_for('plan.{t.removeprefix('reg_')}')" in src for t in landed):
            return 0
        return 1 if any(re.search(rf'LogLanding\([^)]*"{t}"', src) for t in landed) else 2
    if not named:
        return None
    path, e = min(named, key=lambda x: (far(x[1]), len(x[1].verbs)))
    parts = path.split(" › ")
    return {"label": " › ".join(parts[-2:]) if len(parts) > 3 else e.label, "url": url_for(e.endpoint, **(e.args or {}))}


def _who(entries: list[str]) -> str:
    """Who may set it: the role type that prepares each entry, and the roles that grant each right."""
    out: list[str] = []
    for e in entries:
        if e.startswith(FACT):
            out += [r["n"] for r in q("""select t.type_name as n from dims.planning_entitlement e join dims.planning_role_type t using (type_code)
                                         where e.fact = ? and e.level = 'prepare' order by 1""", e[len(FACT):])]
        else:
            out += [r["n"] for r in q("""select distinct d.role_name as n from dims.ctl_role_action a join dims.ctl_role_definition d using (role_code)
                                         where a.action = ? order by 1""", e.removeprefix("right:"))]
    return ", ".join(dict.fromkeys(out))


def things() -> list[dict]:
    """The list, each thing with who may set it, where, and what a choice must respect."""
    respects: dict[str, list[dict]] = {}
    for r in q("select thing, says, kept from dims.ref_must_respect order by ord"):
        respects.setdefault(r["thing"], []).append({**r, "kept_said": "refused by the plan" if r["kept"] else "stated only"})
    out = []
    for r in q("select thing, thing_name, kind, whose, how, entry, held_in, says from dims.ref_whose order by ord"):
        entries = [x for x in (r["entry"] or "").split(";") if x]
        out.append({**r, "whose_said": WHOSE[r["whose"]], "how_said": HOW.get(r["how"] or "", ""), "who": _who(entries),
                    "where": _where(entries, r["held_in"]) if r["how"] == "page" else None, "respects": respects.get(r["thing"], [])})
    return out


def register(bp, page, busy) -> None:
    from flask import request

    @bp.get("/whose")
    def whose():
        try:
            picked = one_table.pick(things(), [("kind", "Kind"), ("whose_said", "Whose"), ("how_said", "How it is set")], request.args)
            return page(PAGE, title="What is the business’s", active="whose", **picked)
        except Busy as e:
            return busy("What is the business’s", e)
