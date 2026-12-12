"""The Fact library under Admin (ambiguity #351): every planning fact the build declares, and for each what explains it,
defines it, aggregates it and manages it — read from what is declared (dims.ref_fact and its relations, the
entitlements, the responses to a gap, the measures and their limits, the register of processes) and changing nothing.
Whatever is not declared is said as not declared yet: the screen is also the list of what is left to do.

A fact is an outcome (someone is judged on it: a call to action), a managed number (someone sets it in the cycle: a
working sheet), a step worked on the way, or a given of the cycle. For an outcome the page follows the responses to its
kind of gap to the managed numbers that answer it, and says of each whether it is the same role's or another's.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

from calc import held
from chassis.warehouse import Busy, q
from flask import abort, request, url_for

from . import FACT, _entries as menu_entries

ROLES = (("outcome", "Outcome", "someone is judged on it — a call to action"), ("managed", "Managed number", "someone sets it in the cycle — a working sheet"),
         ("step", "Step", "worked from others on the way"), ("given", "Given", "standing: maintained, not planned in the cycle"),
         ("set_up", "Set-up", "not a fact of the plan"))
ROLE_NAME = {k: n for k, n, _ in ROLES}
KIND_SAYS = {"calculated": "worked in the cycle", "standing": "set on its own, when its own event happens, and dated", "administrative": "set-up, not a fact of the plan"}
GAP_NAME = {"short": "short", "excess": "excess", "above_cover": "held above cover"}
SETUP_PART = "Set-up"
MEASURED = (("physical", "Physical only"), ("financial", "Financial only"), ("both", "Both"), ("neither", "Neither"))      # ambiguity #353

STYLE = """<style>table.lib td{vertical-align:top}table.lib td:first-child{min-width:12rem}table.lib td:nth-child(2){min-width:18rem}
table.attr td{vertical-align:top}table.attr td:first-child{width:13rem}table.attr td:nth-child(2){width:14rem;color:var(--muted)}
.nd{color:var(--faint);font-style:italic}
.cross{color:var(--muted)}</style>"""

LIST = """<h1>Fact library<small>every planning fact · what explains it, defines it, aggregates it and manages it</small></h1>
<p class="hint">A fact is something the plan holds at a grain and someone answers for. An <b>outcome</b> is what someone is judged on — a call to action. A <b>managed number</b> is what someone sets in the cycle — the basis of a working sheet. A <b>step</b> is worked from others on the way; a <b>given</b> is standing — maintained, not planned in the cycle. Open a fact to see everything declared about it, and what is not declared yet.</p>
<form class="toolbar" method="get">{{ context_fields() }}{% for f in filters %}<label>{{ f.label }}<select name="{{ f.key }}" onchange="this.form.submit()"><option value="">all</option>{% for v, l in f.options %}<option value="{{ v }}" {{ 'selected' if f.on == v }}>{{ l }}</option>{% endfor %}</select></label>{% endfor %}<span class="small muted">{{ rows|length }} of {{ total }} facts</span></form>
<table class="lib"><thead><tr><th>Fact</th><th>Description</th><th>Part of the chain</th><th>Planning process</th><th>What it is</th><th>Held by</th><th>Physical</th><th>Financial</th><th>Figures held in</th><th>Answered for by</th><th>Reviewed by</th><th>Not declared yet</th></tr></thead><tbody>
{% for r in rows %}<tr><td><a href="{{ url_for('plan.fact_library_fact', fact=r.fact) }}"><b>{{ r.fact_name }}</b></a></td><td class="small">{{ r.says }}</td>
<td class="small">{{ r.part }}</td><td class="small">{{ r.process_name }}</td>
<td>{% if r.fact_role %}{{ role_name[r.fact_role] }}{% else %}<span class="nd">not declared yet</span>{% endif %}<div class="small muted">{{ r.kind }}</div></td>
<td class="small">{{ r.grain }}</td>
<td class="small">{% if r.physical is none %}<span class="nd">not declared yet</span>{% elif r.physical != 'none' %}{{ r.physical }}{% endif %}</td>
<td class="small">{% if r.valued_name %}{{ r.valued_name }}{% elif r.financial is none %}<span class="nd">not declared yet</span>{% elif r.financial != 'none' %}{{ r.financial }}{% endif %}</td>
<td class="small">{% if r.held_in %}{{ r.held_in }}{% elif r.fact_role != 'set_up' %}<span class="nd">{{ 'worked when the graph opens' if r.gap_kind else 'not tied yet' }}</span>{% endif %}</td>
<td class="small">{{ r.answers|join(', ') or 'nobody yet' }}</td>
<td class="small">{{ r.reviews|join(', ') }}</td>
<td class="small">{% if r.missing %}{{ r.missing|length }} of {{ r.asked }}{% endif %}</td></tr>{% else %}<tr><td colspan="12" class="muted">No fact matches.</td></tr>{% endfor %}
</tbody></table>
<p class="hint">The facts and what each carries are declared in the build; who prepares, reviews and reads each is set under <a href="{{ url_for('plan.planning_entitlements') }}">Planning roles › Entitlements</a>. Nothing is changed on this page.</p>""" + STYLE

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


def _measured(f: dict) -> str:
    """Whether a fact has a physical reading, a financial one, both or neither — a blank counts as none until it is said."""
    ph = f.get("physical") not in (None, "none"); fi = bool(f.get("valued_in")) or f.get("financial") not in (None, "none")
    return "both" if ph and fi else "physical" if ph else "financial" if fi else "neither"


def _money(x) -> str:
    return f"{float(x):,.0f}"


def _load() -> dict:
    """Everything declared about the facts, read once a page."""
    facts = q("select * from dims.ref_fact order by ord")
    names = {f["fact"]: f["fact_name"] for f in facts}
    rel = q("select fact, relation, other_fact from dims.ref_fact_relation")
    types = {t["type_code"]: t["type_name"] for t in q("select type_code, type_name from dims.planning_role_type")}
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
    return {"facts": facts, "names": names, "rel": rel, "types": types, "ent": ent, "people": people, "measures": measures,
            "limits": limits, "responses": responses, "grid": grid, "processes": processes, "pages": pages}


def _groups(f: dict, d: dict) -> list[tuple]:
    """A fact's attributes in the four groups, each attribute what is declared or nothing."""
    fact, names, ent, types = f["fact"], d["names"], d["ent"].get(f["fact"], {}), d["types"]
    link = lambda x, note=None: _item(names.get(x, x), url_for("plan.fact_library_fact", fact=x), note)
    role_of = {x["fact"]: x.get("fact_role") for x in d["facts"]}
    prep_of = lambda x: (d["ent"].get(x, {}).get("prepare") or [None])[0]
    setup = f.get("fact_role") == "set_up"
    outcome, managed = f.get("fact_role") == "outcome", f.get("fact_role") == "managed"
    measure = d["measures"].get(f.get("valued_in") or "")

    uses = [link(r["other_fact"], ROLE_NAME.get(role_of.get(r["other_fact"]), "").lower() or None) for r in d["rel"] if r["fact"] == fact and r["relation"] == "uses"]
    used_by = [link(r["fact"]) for r in d["rel"] if r["other_fact"] == fact and r["relation"] == "uses"]
    recon = [link(r["other_fact"]) for r in d["rel"] if r["fact"] == fact and r["relation"] == "reconciled_with"] + \
            [link(r["fact"]) for r in d["rel"] if r["other_fact"] == fact and r["relation"] == "reconciled_with"]
    explain = [
        _attr("Definition", [_item(f["says"])] if f.get("says") else None),
        _attr("Planning process", [_item(d["processes"].get(f["process"], f["process"]))]),
        _attr("Part of the chain", [_item(f["business_process"])] if f.get("business_process") else None, optional=setup, none="none — set-up is not part of the chain"),
        _attr("Uses", uses, says="It is worked from these and waits for them." if uses else None, optional=True, none="nothing — it is worked from no other fact"),
        _attr("Used by", used_by, optional=True, none="nothing declared"),
        _attr("Reconciled with", recon, says="Each is set on its own and compared; a difference is an alert to both owners." if recon else None, optional=True, none="nothing declared"),
    ]

    held_in = f.get("held_in")
    if held_in:
        schema, table = held_in.split(".", 1)
        closes = ("written with the plan's figures when a plan closes" if schema == "plan" and held.is_figure(table)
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

    who = lambda level: [_item(types.get(t, t), note=", ".join(d["people"].get((fact, t), [])) or ("nobody fills this role yet" if level == "prepare" else None))
                         if level == "prepare" else _item(types.get(t, t)) for t in ent.get(level, [])]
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
    manage = [
        _attr("Answers for it" if not managed else "Sets it", who("prepare"), none="nobody yet", says="Exactly one role type: for an outcome, the one judged on it; for a managed number, the one who sets it."),
        _attr("Reviews it", who("review"), optional=True, none="nobody"),
        _attr("Reads it", who("read"), optional=True, none="every other role type, by default"),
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
            pick = {k: request.args.get(k) or "" for k in ("process", "part", "is", "measured")}
            parts = [p for p in dict.fromkeys((f.get("business_process") or SETUP_PART) for f in d["facts"])]

            # each a filter of its own, in the page's bar (ambiguity #352)
            filters = [{"key": "part", "label": "Part of the chain", "on": pick["part"], "options": [(x, x) for x in parts]},
                       {"key": "process", "label": "Planning process", "on": pick["process"], "options": list(d["processes"].items())},
                       {"key": "is", "label": "What it is", "on": pick["is"], "options": [(k, n) for k, n, _ in ROLES]},
                       {"key": "measured", "label": "Physical or financial", "on": pick["measured"], "options": list(MEASURED)}]
            rows = []                                   # one table (ambiguity #352): the part of the chain is a column and a filter, never a heading
            for f in d["facts"]:
                part = f.get("business_process") or SETUP_PART
                if (pick["process"] and f["process"] != pick["process"]) or (pick["part"] and part != pick["part"]) or (pick["is"] and f.get("fact_role") != pick["is"]) \
                        or (pick["measured"] and _measured(f) != pick["measured"]):
                    continue
                missing, asked = _missing(_groups(f, d))
                ent = d["ent"].get(f["fact"], {})
                rows.append({**f, "part": part, "process_name": d["processes"].get(f["process"], f["process"]), "missing": missing, "asked": asked,
                             "valued_name": (d["measures"].get(f.get("valued_in") or "") or {}).get("measure_name"),
                             "answers": [d["types"].get(t, t) for t in ent.get("prepare", [])], "reviews": [d["types"].get(t, t) for t in ent.get("review", [])]})
            rows.sort(key=lambda r: (parts.index(r["part"]), r["ord"]))
            return page(LIST, title="Fact library", active="fact_library", filters=filters, role_name=ROLE_NAME, rows=rows, total=len(d["facts"]))
        except Busy as e:
            return busy("Fact library", e)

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
