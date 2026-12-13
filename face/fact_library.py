"""The Fact library under Admin (ambiguity #351): every planning fact the build declares, and for each what explains it,
defines it, aggregates it and manages it — read from what is declared (dims.ref_fact and its relations, the
entitlements (who owns each fact, and nothing else — ambiguity #363), the responses to a gap, the measures and their limits, the register of processes, and the planning graph's objects — which
object includes each fact, ambiguity #368).
Whatever is not declared is said as not declared yet: the screen is also the list of what is left to do.

One thing is set here (ambiguity #364): who sees a fact — open, everyone in the main plan, or controlled, kept to those let
in — by whoever sets up the roles of the fact's planning process. A screen that shows a controlled fact is closed to all
but whoever prepares one of its facts or holds the screen's own right (face/__init__.py). Everything else is read.

A fact is an outcome (someone is judged on it: a call to action), a managed number (someone sets it in the cycle: a
working sheet), a step worked on the way, or a given of the cycle. For an outcome the page follows the responses to its
kind of gap to the managed numbers that answer it, and says of each whether it is the same role's or another's.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import datetime as dt

from calc import held
from chassis import receipts
from chassis.warehouse import Busy, q
from flask import abort, redirect, request, url_for

from . import FACT, _entries as menu_entries, graph, planning_roles

ROLES = (("outcome", "Outcome", "someone is judged on it — a call to action"), ("managed", "Managed number", "someone sets it in the cycle — a working sheet"),
         ("step", "Step", "worked from others on the way"), ("given", "Given", "standing: maintained, not planned in the cycle"),
         ("set_up", "Set-up", "not a fact of the plan"))
ROLE_NAME = {k: n for k, n, _ in ROLES}
KIND_SAYS = {"calculated": "worked in the cycle", "standing": "set on its own, when its own event happens, and dated", "administrative": "set-up, not a fact of the plan"}
GAP_NAME = {"short": "short", "excess": "excess", "above_cover": "held above cover"}
WAY_SAYS = {"worked_from": "worked from it", "decided_in_light_of": "decided in light of it"}      # the two ways a fact uses another (ambiguity #365)
SETUP_PART = "Set-up"
NOT_PLACED = "-"                                # the filter's choice for a fact no object on the graph includes (ambiguity #368)
# who sees a fact (ambiguity #364): the two words, as said and what each means — the one place they are named
ACCESS = (("open", "Open", "everyone sees it in the main plan, to look at"),
          ("controlled", "Controlled", "seen only by whoever prepares a fact on a screen that shows it, or has been given that screen"))
ACCESS_NAME = {k: n for k, n, _ in ACCESS}

STYLE = """<style>table.lib td{vertical-align:top}table.lib td:first-child{min-width:12rem}table.lib td:nth-child(2){min-width:18rem}
table.attr td{vertical-align:top}table.attr td:first-child{width:13rem}table.attr td:nth-child(2){width:14rem;color:var(--muted)}
.nd{color:var(--faint);font-style:italic}
.cross{color:var(--muted)}
.shut{font-weight:700}select.access{font:inherit;font-size:.85rem;border:1px solid var(--line,#ccc);border-radius:.3rem;background:var(--panel);color:inherit;padding:.1rem .3rem}</style>"""

LIST = """<h1>Fact library<small>every planning fact · what explains it, defines it, aggregates it and manages it</small></h1>
<p class="hint">A fact is something the plan holds at a grain and someone answers for. An <b>outcome</b> is what someone is judged on — a call to action. A <b>managed number</b> is what someone sets in the cycle — the basis of a working sheet. A <b>step</b> is worked from others on the way; a <b>given</b> is standing — maintained, not planned in the cycle. Open a fact to see everything declared about it, and what is not declared yet.</p>
<form class="toolbar" method="get">{{ context_fields() }}{% for f in filters %}<label>{{ f.label }}<select name="{{ f.key }}" onchange="this.form.submit()"><option value="">all</option>{% for v, l in f.options %}<option value="{{ v }}" {{ 'selected' if f.on == v }}>{{ l }}</option>{% endfor %}</select></label>{% endfor %}<span class="small muted">{{ rows|length }} of {{ total }} facts</span></form>
<form method="post" action="{{ url_for('plan.fact_library_access') }}">{% for f in filters if f.on %}<input type="hidden" name="{{ f.key }}" value="{{ f.on }}">{% endfor %}
<table class="lib"><thead><tr><th>Fact</th><th>Description</th><th>Part of the chain</th><th title="The object on the planning graph that includes the fact.">On the graph</th><th>What it is</th><th>Held by</th><th>Physical</th><th>Financial</th><th>Figures held in</th><th>Answered for by</th><th title="Open: everyone sees it in the main plan. Controlled: a screen that shows it opens only for whoever prepares one of the screen's facts, or has been given the screen.">Seen by</th><th>Not declared yet</th></tr></thead><tbody>
{% for r in rows %}<tr><td><a href="{{ url_for('plan.fact_library_fact', fact=r.fact) }}"><b>{{ r.fact_name }}</b></a></td><td class="small">{{ r.says }}</td>
<td class="small">{{ r.part }}</td>
<td class="small">{% if r.object %}{{ r.object }}{% elif r.fact_role != 'set_up' %}<span class="nd">not placed yet</span>{% endif %}</td>
<td>{% if r.fact_role %}{{ role_name[r.fact_role] }}{% else %}<span class="nd">not declared yet</span>{% endif %}<div class="small muted">{{ r.kind }}</div></td>
<td class="small">{{ r.grain }}</td>
<td class="small">{% if r.physical is none %}<span class="nd">not declared yet</span>{% elif r.physical != 'none' %}{{ r.physical }}{% endif %}</td>
<td class="small">{% if r.valued_name %}{{ r.valued_name }}{% elif r.financial is none %}<span class="nd">not declared yet</span>{% elif r.financial != 'none' %}{{ r.financial }}{% endif %}</td>
<td class="small">{% if r.held_in %}{{ r.held_in }}{% elif r.fact_role != 'set_up' %}<span class="nd">{{ 'worked when the graph opens' if r.gap_kind else 'not tied yet' }}</span>{% endif %}</td>
<td class="small">{% for i in r.answers %}{% if i.href %}<a href="{{ i.href }}">{{ i.text }}</a>{% else %}{{ i.text }}{% endif %}{{ ', ' if not loop.last }}{% else %}nobody yet{% endfor %}</td>
<td class="small">{% if r.access is none %}{% elif r.may %}<select name="a|{{ r.fact }}" class="access{{ ' shut' if r.access == 'controlled' }}">{% for k, n, s in access %}<option value="{{ k }}" title="{{ s }}" {{ 'selected' if r.access == k }}>{{ n }}</option>{% endfor %}</select>{% else %}<span class="{{ 'shut' if r.access == 'controlled' }}">{{ access_name[r.access] }}</span>{% endif %}{% if r.closes %}<div class="small muted">closes {{ r.closes|join(', ') }}</div>{% endif %}</td>
<td class="small">{% if r.missing %}{{ r.missing|length }} of {{ r.asked }}{% endif %}</td></tr>{% else %}<tr><td colspan="12" class="muted">No fact matches.</td></tr>{% endfor %}
</tbody></table>
{% if may_any %}<p><button class="primary">Save who sees each fact</button> <span class="hint">saved by {{ who }} — the menu follows when the run that comes after is done</span></p>{% endif %}</form>
<p class="hint">The facts and what each carries are declared in the build; who answers for each is set under <a href="{{ url_for('plan.planning_entitlements') }}">Planning roles › Entitlements</a>. Who sees a fact is the one thing set on this page, by whoever sets up its planning process's roles{% if not may_any %} — {{ setters|join(', ') or 'nobody yet' }}{% endif %}: an <b>open</b> fact is seen by everyone in the main plan, to look at; a screen that shows a <b>controlled</b> fact opens only for whoever prepares one of the screen's facts, or has been given the screen.</p>""" + STYLE

FACT_PAGE = """<h1>{{ f.fact_name }}<small>{{ role_name.get(f.fact_role, 'a fact') }} · {{ f.business_process or 'set-up' }} · <a href="{{ url_for('plan.fact_library') }}">Fact library</a></small></h1>
<p class="lede">{{ f.says }}</p>
<table class="attr"><thead><tr><th>Group</th><th>Attribute</th><th>Declared</th></tr></thead><tbody>
{% for title, says, rows in groups %}{% for a in rows %}<tr><td>{% if loop.first %}<b>{{ title }}</b><div class="small muted">{{ says }}</div>{% endif %}</td><td>{{ a.label }}</td>
<td>{% if a['items'] %}{% for i in a['items'] %}<div>{% if i.href %}<a href="{{ i.href }}">{{ i.text }}</a>{% else %}{{ i.text }}{% endif %}{% if i.note %} <span class="small muted">— {{ i.note }}</span>{% endif %}</div>{% endfor %}{% else %}<span class="nd">{{ a.none or 'not declared yet' }}</span>{% endif %}{% if a.says %}<div class="small muted">{{ a.says }}</div>{% endif %}</td></tr>{% endfor %}{% endfor %}
</tbody></table>
<p class="hint">{{ missing|length }} of {{ asked }} attributes are not declared yet{% if missing %}: {{ missing|join(' · ') }}{% endif %}.</p>""" + STYLE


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
    measures = {m["measure"]: m for m in q("select * from dims.ref_gap_measure")}
    limits = {l["measure"]: l for l in q("select * from dims.ref_delegation_limit")}
    responses = q("select * from dims.ref_response order by ord")
    grid = q("select relation, label, unit, rollup_says, grid_label from plan.ref_grid_measure order by grid, ord")
    processes = {p["process"]: p["process_name"] for p in q("select process, process_name from dims.ref_process")}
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
    said = planning_roles.reg_access()        # as last saved, read from the register itself: it shows at once, the menu after the run
    access = {f["fact"]: None if f["kind"] == "administrative" else said.get(f["fact"], "open") for f in facts}
    return {"facts": facts, "names": names, "rel": rel, "types": types, "ent": ent, "people": people, "measures": measures,
            "limits": limits, "responses": responses, "grid": grid, "processes": processes, "pages": pages, "type_href": type_href, "access": access,
            "object": graph.included_in()}      # the object on the graph that includes each fact (ambiguity #368)


def _groups(f: dict, d: dict) -> list[tuple]:
    """A fact's attributes in the four groups, each attribute what is declared or nothing."""
    fact, names, ent, types = f["fact"], d["names"], d["ent"].get(f["fact"], {}), d["types"]
    link = lambda x, note=None: _item(names.get(x, x), url_for("plan.fact_library_fact", fact=x), note)
    role_of = {x["fact"]: x.get("fact_role") for x in d["facts"]}
    prep_of = lambda x: (d["ent"].get(x, {}).get("prepare") or [None])[0]
    setup = f.get("fact_role") == "set_up"
    outcome, managed = f.get("fact_role") == "outcome", f.get("fact_role") == "managed"
    measure = d["measures"].get(f.get("valued_in") or "")

    used = lambda way: [link(r["other_fact"], ROLE_NAME.get(role_of.get(r["other_fact"]), "").lower() or None) for r in d["rel"] if r["fact"] == fact and r["relation"] == "uses" and r["way"] == way]
    worked, decided = used("worked_from"), used("decided_in_light_of")      # a use says which of the two ways it is (ambiguity #365)
    used_by = [link(r["fact"], WAY_SAYS.get(r["way"])) for r in d["rel"] if r["other_fact"] == fact and r["relation"] == "uses"]
    recon = [link(r["other_fact"]) for r in d["rel"] if r["fact"] == fact and r["relation"] == "reconciled_with"] + \
            [link(r["fact"]) for r in d["rel"] if r["other_fact"] == fact and r["relation"] == "reconciled_with"]
    explain = [
        _attr("Definition", [_item(f["says"])] if f.get("says") else None),
        _attr("Planning process", [_item(d["processes"].get(f["process"], f["process"]))]),
        _attr("Part of the chain", [_item(f["business_process"])] if f.get("business_process") else None, optional=setup, none="none — set-up is not part of the chain"),
        _attr("On the graph", [_item(d["object"][fact][1], url_for("plan.graph"))] if fact in d["object"] else None, optional=setup,
              says="The object on the planning graph that includes it." if fact in d["object"] else None,
              none="none — set-up is not on the graph" if setup else "not placed yet — no object on the planning graph includes it"),
        _attr("Worked from", worked, says="Its figure is calculated from these, and worked again when one of them moves." if worked else None, optional=True, none="nothing — its figure is calculated from no other fact"),
        _attr("Decided in light of", decided, says="Entered by its owner, who reads these. When one of them moves nothing is worked again: what was entered may need another look." if decided else None, optional=True, none="nothing declared"),
        _attr("Used by", used_by, optional=True, none="nothing declared"),
        _attr("Reconciled with", recon, says="Each is set on its own and compared; a difference is an alert to both owners." if recon else None, optional=True, none="nothing declared"),
    ]

    held_in = f.get("held_in")
    if held_in:
        schema, table = held_in.split(".", 1)
        by_plan = bool(q("select 1 from information_schema.columns where table_schema = ? and table_name = ? and column_name = 'version_id' limit 1", schema, table))
        closes = ("no plan's own — the same whichever plan is read, and not written when one closes" if schema == "plan" and held.is_figure(table) and not by_plan
                  else "written with the plan's figures when a plan closes" if schema == "plan" and held.is_figure(table)
                  else "a register of acts — read as it stands, never written at a close" if schema == "plan" else "written whole, as a structure, when a plan closes")
        where = [_item(held_in, note=closes)]
    else:
        where = None
    gridrows = [_item(f"{g['label']} ({g['unit']})", note=g["rollup_says"]) for g in d["grid"] if held_in and g["relation"] == held_in]
    define = [
        _attr("What it is", [_item(ROLE_NAME[f["fact_role"]], note=next(s for k, _, s in ROLES if k == f["fact_role"]))] if f.get("fact_role") else None),
        _attr("How it comes to be", [_item(f["kind"], note=KIND_SAYS.get(f["kind"]))]),
        _attr("Held by", [_item(x.strip()) for x in (f.get("grain") or "").replace(";", "×").split("×") if x.strip()],
              says="Its dimensions, in words — not yet tied to the structures themselves."),
        _attr("Physical", [_item(f["physical"])] if f.get("physical") not in (None, "none") else None, optional=f.get("physical") == "none",
              none="none — it has no quantity" if f.get("physical") == "none" else None, says="The unit its quantity is in." if f.get("physical") not in (None, "none") else None),
        _attr("Financial", [_item(measure["measure_name"], note="valued in it; the rate that values it is in the calculation, not declared")] if measure
              else [_item(f["financial"])] if f.get("financial") not in (None, "none") else None, optional=f.get("financial") == "none" and not measure,
              none="none — it has no reading in money" if f.get("financial") == "none" else None),
        _attr("Its figures are held in", where, optional=setup,
              none="worked when the graph opens — held nowhere, so not compared between plans and not written when a plan closes" if f.get("gap_kind")
              else "declared, not worked yet" if outcome else "not tied to its figures yet"),
        _attr("Measures that carry it", gridrows, optional=setup or not held_in, none="none tied yet — the measures are a list of their own, by page"),
    ]

    aggregate = [
        _attr("Across each dimension", None, optional=setup, none="not declared yet — whether its members add, or overlap and carry a line of their own"),
        _attr("Over time", [_item("a balance" if measure["stock"] else "a flow", note="read at its largest in a window, not summed" if measure["stock"] else "summed over a window")] if measure else None,
              optional=setup or not measure, none="not declared yet"),
        _attr("Which way is better", None, optional=not outcome, none="not declared yet — the graph's page decides it today" if outcome else "not judged"),
        _attr("Movements up and down", None, optional=not outcome, none="not declared yet — to be shown apart, never netted" if outcome else "not judged"),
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
    lim = d["limits"].get(f.get("valued_in") or "")
    seen = d["access"].get(fact)
    leaks = [r["other_fact"] for r in d["rel"] if r["fact"] == fact and r["relation"] == "uses" and d["access"].get(r["other_fact"]) == "controlled"] if seen == "open" else []
    manage = [
        _attr("Answers for it" if not managed else "Sets it", who, none="nobody yet", says="Exactly one role type: for an outcome, the one judged on it; for a managed number, the one who sets it."),
        _attr("Seen by", [_item(ACCESS_NAME[seen], note=next(s for k, _, s in ACCESS if k == seen))] if seen else None, optional=True, none="not a fact of the plan",
              says=("It closes the screens that show it: " + ", ".join(p["text"] for p in d["pages"].get(fact, [])) + "." if seen == "controlled" and d["pages"].get(fact)
                    else "No screen is marked as showing it, so nothing closes yet." if seen == "controlled"
                    else "Worked from a controlled fact — " + ", ".join(names.get(x, x) for x in leaks) + ": its figures can be read back from this one." if leaks else None)),
        _attr("Right asked to enter it", [_item(f["right_verb"])] if f.get("right_verb") else None, optional=not managed, none="none of its own — its page asks for a right from the roles" if managed else "not entered"),
        _attr("Limits and triggers", [_item(f"a planner alone up to {_money(lim['local_up_to'])} · the function's review up to {_money(lim['function_up_to'])}",
                                            note=f"held for {measure['measure_name']} as a whole, not yet for this fact")] if lim and outcome else None,
              optional=not outcome, none="not declared yet" if outcome else "none — limits hang on outcomes"),
        _attr("Answered through", answered, says="The responses to this kind of gap, and the managed number each enters." if answered else None,
              optional=not outcome, none="not declared yet — no response names this outcome" if outcome else "not an outcome"),
        _attr("Answers", answers, says="The outcomes a response entered here answers." if answers else None, optional=True, none="no response enters it" if managed else "not a managed number"),
        _attr("Pages that work on it", d["pages"].get(fact), optional=not managed, none="none yet"),
        _attr("Due and status in the cycle", None, optional=setup or f["kind"] == "standing", none="not declared yet" if not (setup or f["kind"] == "standing") else "not in the cycle"),
    ]
    return [("Explain", "what it is and where it stands", explain), ("Define", "what it is made of and where it is held", define),
            ("Aggregate", "how it adds up", aggregate), ("Manage", "who answers for it and what acts on it", manage)]      # one table, the group a column (ambiguity #352)


def _missing(groups: list[tuple]) -> tuple[list[str], int]:
    """The attributes that apply to a fact and are not declared, and how many apply."""
    asked = [a for _, _, rows in groups for a in rows if not a["optional"]]
    return [a["label"].lower() for a in asked if not a["items"]], len(asked)


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    @bp.get("/facts")
    def fact_library():
        try:
            d = _load()
            pick = {k: request.args.get(k) or "" for k in ("process", "part", "object", "access")}; who = who_fn()
            setters = {p: planning_roles.sets_up(p) for p in d["processes"]}
            parts = [p for p in dict.fromkeys((f.get("business_process") or SETUP_PART) for f in d["facts"])]

            # each a filter of its own, in the page's bar (ambiguity #352)
            filters = [{"key": "part", "label": "Part of the chain", "on": pick["part"], "options": [(x, x) for x in parts]},
                       {"key": "object", "label": "On the graph", "on": pick["object"], "options": list(dict.fromkeys(d["object"].values())) + [(NOT_PLACED, "not placed yet")]},
                       {"key": "process", "label": "Planning process", "on": pick["process"], "options": list(d["processes"].items())},
                       {"key": "access", "label": "Seen by", "on": pick["access"], "options": [(k, n) for k, n, _ in ACCESS]}]
            rows = []                                   # one table (ambiguity #352): the part of the chain is a column and a filter, never a heading
            for f in d["facts"]:
                part = f.get("business_process") or SETUP_PART
                obj = d["object"].get(f["fact"])                # the object that includes it: its key and what it is called
                if (pick["process"] and f["process"] != pick["process"]) or (pick["part"] and part != pick["part"]) or (pick["access"] and d["access"].get(f["fact"]) != pick["access"]) \
                        or (pick["object"] and (obj[0] if obj else NOT_PLACED if f["kind"] != "administrative" else "") != pick["object"]):
                    continue
                missing, asked = _missing(_groups(f, d))
                ent = d["ent"].get(f["fact"], {})
                rows.append({**f, "part": part, "object": obj[1] if obj else None, "process_name": d["processes"].get(f["process"], f["process"]), "missing": missing, "asked": asked,
                             "access": d["access"].get(f["fact"]), "may": who in setters.get(f["process"], []),
                             "closes": [p["text"].split(" › ")[-1] for p in d["pages"].get(f["fact"], [])] if d["access"].get(f["fact"]) == "controlled" else [],
                             "valued_name": (d["measures"].get(f.get("valued_in") or "") or {}).get("measure_name"),
                             "answers": [_item(d["types"].get(t, t), d["type_href"].get(t)) for t in ent.get("prepare", [])]})      # one role owns a fact: review is not shown (ambiguity #355)
            rows.sort(key=lambda r: (parts.index(r["part"]), r["ord"]))
            return page(LIST, title="Fact library", active="fact_library", filters=filters, role_name=ROLE_NAME, rows=rows, total=len(d["facts"]),
                        access=ACCESS, access_name=ACCESS_NAME, may_any=any(r["may"] and r["access"] for r in rows),
                        setters=list(dict.fromkeys(x for p in setters.values() for x in p)))
        except Busy as e:
            return busy("Fact library", e)

    @bp.post("/facts/access")
    def fact_library_access():
        """Who sees each fact, as the list was saved (ambiguity #364): only what differs from what stands is placed. Asked
        of whoever sets up the roles of the fact's planning process — never of the fact's owner."""
        f = request.form; who = who_fn()
        back = url_for("plan.fact_library", **{k: f.get(k) for k in ("process", "part", "object", "access") if f.get(k)})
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

    @bp.get("/facts/<fact>")
    def fact_library_fact(fact: str):
        try:
            d = _load()
            f = next((x for x in d["facts"] if x["fact"] == fact), None)
            if not f:
                abort(404)
            groups = _groups(f, d)
            missing, asked = _missing(groups)
            return page(FACT_PAGE, title=f["fact_name"], active="fact_library", f=f, groups=groups, missing=missing, asked=asked, role_name=ROLE_NAME)
        except Busy as e:
            return busy("Fact library", e)
