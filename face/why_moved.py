"""Why it moved (ambiguity #378 (a)–(f)): from a fact for consumption (an outcome, #407) that moved between two plans — the plan presenting and its
Reference, or any plan it is compared with — up what it is worked from, through every fact on the way, to the facts that
are entered. Each fact that moved is shown in its own measure, from its figures in the two plans (ambiguity #373 (a)),
over the part of it that reaches the outcome where the two share a dimension and over the whole of it where they share
none; up and down apart, never netted. With it: who answers for the fact, and the way from it to the outcome.

A list, not an attribution: no share of the outcome's movement is given to any fact, and the list does not add up to it.
A fact on the way whose figures are not tied, or that has no figure in the earlier plan, is said; a fact that did not
move is counted, not listed. Nothing here changes a figure.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import os

from calc import held
from chassis.warehouse import Busy, q
from flask import abort, request, url_for

from . import reads

MOVED = 0.005                     # a figure that differs by less than this in its own measure has not moved
READING = {"physical": "quantity", "financial": "value"}
ROLE_NAME = {"atomic": "Atomic", "calculated": "Calculated", "consumption": "For consumption"}      # the categories (ambiguity #407 (e))
# the levels a scope names, and the levels of a fact's dimensions each one reaches (ambiguity #373 (c))
SCOPE = (("material", "Material", ("material",)), ("plant", "Plant", ("plant",)))
FINISHED_COLUMNS = ("material_code", "parent_material")      # the columns that carry a finished good where a fact is held by material

PAGE = """<h1>Why it moved<small>{{ f.fact_name }} · {{ version|plan }} against {{ against|plan if against else 'nothing yet' }} · <a href="{{ url_for('plan.fact_library_fact', fact=f.fact) }}">the fact</a></small></h1>
<p class="lede">What {{ f.fact_name|lower }} is worked from, followed up to the figures people enter, and how each moved{% if against %} since {{ against|plan }}{% endif %}{% if scope_said %} — {{ scope_said }}{% endif %}.</p>
<form class="toolbar" method="get">{{ context_fields() }}<label>Against<select name="against" onchange="this.form.submit()">{% for v in comparators %}<option value="{{ v.version_id }}" {{ 'selected' if v.version_id == against }}>{{ v.version_id|plan }}{{ ' · the Reference' if v.version_id == reference }}</option>{% endfor %}</select></label>
{% for s in scopes %}<label>{{ s.label }}<select name="{{ s.key }}" onchange="this.form.submit()"><option value="">all</option>{% for v, l in s.options %}<option value="{{ v }}" {{ 'selected' if s.on == v }}>{{ l }}</option>{% endfor %}</select></label>{% endfor %}
<span class="small muted">{{ rows|length }} moved · {{ unmoved }} did not move</span></form>
{% if not against %}<p class="hint">There is no plan to compare {{ version|plan }} with: no earlier plan of its kind is closed, and none other is named.</p>{% else %}
<table><thead><tr><th>Fact</th><th>What it is</th><th>Who answers for it</th><th>Up</th><th>Down</th><th>The way to {{ f.fact_name|lower }}</th></tr></thead><tbody>
{% for r in rows %}<tr><td><a href="{{ url_for('plan.fact_library_fact', fact=r.fact) }}"><b>{{ r.name }}</b></a>{% if r.over %}<div class="small muted">{{ r.over }}</div>{% endif %}</td><td class="small">{{ r.role }}</td><td class="small">{{ r.who or 'nobody yet' }}</td>
<td class="small">{% for m in r.moves %}<div>{% if m.up %}↑ {{ m.up }}{% else %}<span class="muted">—</span>{% endif %} <span class="muted">{{ m.reading }}</span></div>{% else %}<span class="nd">{{ r.said }}</span>{% endfor %}</td>
<td class="small">{% for m in r.moves %}<div>{% if m.down %}↓ {{ m.down }}{% else %}<span class="muted">—</span>{% endif %} <span class="muted">{{ m.reading }}</span></div>{% endfor %}</td>
<td class="small">{{ r.way }}</td></tr>{% else %}<tr><td colspan="6" class="muted">Nothing on the way moved.</td></tr>{% endfor %}
</tbody></table>
<p class="hint">Each figure is in its own measure, up and down apart: what rose and what fell are never set against each other. This is a list of what moved on the way, not a share of {{ f.fact_name|lower }}'s movement — the figures are in different measures and do not add up to it. The walk stops where a person enters a figure: what lies beyond is their judgement.{% if unmoved %} {{ unmoved }} fact{{ ' that' if unmoved == 1 else 's that' }} did not move {{ 'is' if unmoved == 1 else 'are' }} not listed.{% endif %}</p>{% endif %}
<style>.nd{color:var(--faint);font-style:italic}</style>"""


def _num(x: float, unit: str) -> str:
    x = abs(float(x or 0.0))
    return (f"{x:,.0f}" if x >= 100 else f"{x:,.2f}") + f" {unit}"


def walk(outcome: str) -> list[tuple[str, list[str]]]:
    """Every fact the outcome is worked from, followed up worked from and nothing else (#378 (b)), each with the way from
    it down to the outcome — the shortest, the fact first. The outcome itself comes first, its way itself."""
    up: dict[str, list[str]] = {}
    for r in q("select fact, other_fact from dims.ref_fact_relation where relation = 'uses' and way = 'worked_from'"):
        up.setdefault(r["fact"], []).append(r["other_fact"])
    seen, out, todo = {outcome}, [(outcome, [outcome])], [(outcome, [outcome])]
    while todo:
        nxt = []
        for f, way in todo:
            for o in up.get(f, []):
                if o not in seen:
                    seen.add(o)
                    out.append((o, [o] + way))
                    nxt.append((o, [o] + way))
        todo = nxt
    return out


def _parquet(version: str, table: str) -> str | None:
    p = os.path.join(held.HELD_ROOT, version, f"{table}.parquet")
    return p if os.path.exists(p) else None


def _by_plan(table: str) -> bool:
    schema, name = table.split(".", 1)
    return bool(q("select 1 from information_schema.columns where table_schema = ? and table_name = ? and column_name = 'version_id' limit 1", schema, name))


def movement(fact: str, figs: list[dict], dims: list[dict], version: str, against: str, scope: dict[str, str]) -> dict:
    """How a fact moved between two plans, each reading in its own unit: {"moves": [{reading, up, down}], "said": why not
    read, "over": the part read}. Each cell of the fact — its dimensions' members together — is set against the same
    cell in the other plan; what rose is summed apart from what fell (#378 (c))."""
    if not figs:
        return {"moves": [], "said": "not tied to its figures yet, so not read", "over": None}
    keyed = [x for x in dims if x["column_name"]]
    where, args, over = [], [], []
    for key, label, levels in SCOPE:                      # the part that reaches the outcome: the dimensions the two share
        if not scope.get(key):
            continue
        # material is one dimension (ambiguity #408 (c)): the scope names a key material, so a finished good's column is not filtered by it
        cols = [x["column_name"] for x in keyed if x["level"] in levels and x["column_name"] not in FINISHED_COLUMNS]
        if cols:
            where.append("(" + " or ".join(f"{c} = ?" for c in cols) + ")"); args += [scope[key]] * len(cols)
            over.append(label.lower())
    balance = next((x["column_name"] for x in keyed if x["combine"] == "balance"), None)
    cols = list(dict.fromkeys(x["column_name"] for x in keyed))
    moves, said = [], None
    for g in figs:
        if g["reading"] not in READING:                   # words (ambiguity #409 (d)): shown, never summed — no movement to read
            continue
        t, col = g["held_in"], g["column_name"]
        w, a = list(where), list(args)
        if g.get("keyed_by"):
            w.append(f"{g['keyed_by']} = ?"); a.append(fact)
        try:
            if _by_plan(t):
                srcs = {"now": (t, ["version_id = ?"], [version]), "was": (t, ["version_id = ?"], [against])}
            else:                                         # a register no plan holds: the earlier plan's is what was written when it closed
                p = _parquet(against, t)
                if not p:
                    said = f"no figure in {against}: nothing of it was written when {against} closed"
                    continue
                srcs = {"now": (t, [], []), "was": (f"read_parquet('{p}')", [], [])}
            got = {}
            for k, (src, w0, a0) in srcs.items():
                ww, aa = w0 + w, a0 + a
                sql = f"select {', '.join(cols) + ', ' if cols else ''}sum({col}) v from {src}" + (" where " + " and ".join(ww) if ww else "") + (" group by all" if cols else "")
                got[k] = q(sql, *aa)
            if balance:                                   # a balance is read at its last member, never summed over it
                end = max((r[balance] for rs in got.values() for r in rs if r[balance] is not None), default=None)
                got = {k: [r for r in rs if r[balance] == end] for k, rs in got.items()}
        except Exception:                                 # noqa: BLE001 — a figure whose dimensions its table does not carry
            said = "its figures are not held by the dimensions declared for it, so not read"
            continue
        if not any(r["v"] is not None for r in got["was"]):
            said = f"no figure in {against}"
            continue
        key = lambda r: tuple(r[c] for c in cols)
        was = {key(r): float(r["v"] or 0) for r in got["was"]}
        now = {key(r): float(r["v"] or 0) for r in got["now"]}
        up = sum(max(now.get(k, 0.0) - was.get(k, 0.0), 0.0) for k in set(was) | set(now))
        dn = sum(min(now.get(k, 0.0) - was.get(k, 0.0), 0.0) for k in set(was) | set(now))
        if up > MOVED or dn < -MOVED:
            moves.append({"reading": READING.get(g["reading"], g["reading"]), "up": _num(up, g["unit"]) if up > MOVED else None,
                          "down": _num(dn, g["unit"]) if dn < -MOVED else None})
    return {"moves": moves, "said": said if not moves else None, "over": ("its " + " and ".join(over) + " alone") if over else None}


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    @bp.get("/facts/<fact>/moved")
    def why_moved(fact: str):
        try:
            facts = {f["fact"]: f for f in q("select * from dims.ref_fact")}
            f = facts.get(fact)
            if not f:
                abort(404)
            version = ctx_fn().get("version") or reads.default_version()
            vs = reads.version(version) or {}
            reference = vs.get("reference_plan")
            comparators = [v for v in reads.versions() if v["version_id"] != version and v.get("version_kind") != "actual"]
            pick = request.args.get("against")
            against = pick if any(v["version_id"] == pick for v in comparators) else reference or vs.get("reference_version") or None
            figs, dims = {}, {}
            for g in q("select * from dims.ref_fact_figure order by fact, reading desc"):
                figs.setdefault(g["fact"], []).append(g)
            for x in q("select * from dims.ref_fact_dimension order by ord"):
                dims.setdefault(x["fact"], []).append(x)
            scope = {k: request.args.get(k) or "" for k, _, _ in SCOPE}
            options = {"material": [(r["material_code"], r["material_name"]) for r in q("select material_code, material_name from dims.dim_input_material order by 1")],
                       "plant": [(r["node_code"], r["node_name"]) for r in q("select node_code, node_name from dims.dim_node where can_make order by 1")]}
            scopes = [{"key": k, "label": l, "on": scope[k], "options": options[k]} for k, l, _ in SCOPE]
            names = dict(options["material"] + options["plant"])
            rows, unmoved = [], 0
            if against:
                for x, way in walk(fact):
                    m = movement(x, figs.get(x, []), dims.get(x, []), version, against, scope)
                    if not m["moves"] and not m["said"]:
                        unmoved += 1
                        continue
                    fx = facts.get(x, {})
                    rows.append({"fact": x, "name": fx.get("fact_name", x), "role": ROLE_NAME.get(fx.get("category"), "a fact"),
                                 "who": reads.fact_preparer(x).get("type_name"), "moves": m["moves"], "said": m["said"], "over": m["over"],
                                 "way": " → ".join(facts.get(y, {}).get("fact_name", y) for y in way) if len(way) > 1 else "the fact itself"})
            said = " and ".join(names.get(scope[k], scope[k]) for k, _, _ in SCOPE if scope[k])
            return page(PAGE, title=f"Why it moved · {f['fact_name']}", active="fact_library", f=f, version=version, against=against, reference=reference,
                        comparators=comparators, scopes=scopes, rows=rows, unmoved=unmoved, scope_said=f"at {said}" if said else "")
        except Busy as e:
            return busy("Why it moved", e)
