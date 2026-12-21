"""Entitlements under Labour (DEC-20261114-03): the closed list of kinds the labour model can price, and the
entitlements beneath them — each a row under a kind with the clause it came from, quoted — by layer: the statutory floor
for the jurisdiction, then the entity's agreement; the one in force for a classification is the upper layer where it
speaks and the floor where it does not, and the page says which.

What it is for: pricing a roster for a plan. It is not an interpretation of an agreement for payroll, and the page says
so. The register is kept by the holder of `register.agreement.maintain`, who also takes an agreement in at the door
beneath (`face/agreements.py`): its entitlements proposed as rows, each accepted or altered before anything reads it. Registered on the plan's blueprint by
`register(...)`, called from `face/__main__.py`."""
from __future__ import annotations

from collections import defaultdict

from chassis.warehouse import Busy, q

# the page opens on its act — an agreement taken in and its rows decided, in the leading card, its receipt beneath — and
# what is on file stands beneath it, quieter (ambiguity #266). The commentary is the heading's tooltip
HEAD = """<h1 title="What the labour model prices: a closed list of kinds, and each agreement's entitlements beneath them, every one with the clause it came from. For pricing a roster for a plan — not an interpretation of any agreement for payroll. The plan reads the rows on file, never the document; a clause that fits none of the kinds is an item to resolve, not forced into one. Entitlements are kept by {{ holders|join(', ') or 'nobody yet' }}.">Entitlements</h1>
{% if not may_door %}<p class="hint">Kept by {{ holders|join(', ') or 'nobody yet' }} — ask them for a change.</p>{% endif %}
<div class="card lead">"""
RECEIPT = """{% if last %}<h3 style="margin-top:1.2rem">Receipt</h3><table><thead><tr><th>Check</th><th></th><th>Says</th></tr></thead><tbody>
{% for c in last.checks %}<tr><td>{{ c.check }}</td><td class="{{ 'ok' if c.ok else 'no' }}">{{ '✓' if c.ok else ('!' if c.flag else '✕') }}</td><td>{{ c.says }}</td></tr>{% endfor %}</tbody></table>{% endif %}
</div><div class="stands quiet" style="margin-top:1.2rem">"""
PAGE = """<h2>Kinds<span class="count">what the labour model has a calculation for</span></h2>
<table><thead><tr><th>Kind</th><th>What it is</th><th>How the labour model prices it</th><th>Today</th><th class="n">Rows</th></tr></thead><tbody>
{% for k in kinds %}<tr class="{{ '' if k.priced else 'off' }}"><td><b>{{ k.kind_label }}</b></td><td class="small">{{ k.what }}</td><td class="small">{{ k.calculates }}</td>
<td class="small">{% if k.priced %}priced{% else %}<span class="state">not yet priced</span>{% endif %}</td><td class="n">{{ k.n or '' }}</td></tr>{% endfor %}</tbody></table>
{% macro instrument(inst) %}<h3>{{ inst.instrument_name }}<span class="count">{{ inst.layer_said }} · {{ inst.where }}{% if inst.specimen %} · <b>specimen — awaiting sources</b>{% endif %}</span></h3>
{% if inst.specimen %}<p class="flash no">{{ inst.specimen_says }}</p>{% endif %}
<table><thead><tr><th>Kind</th><th>Classification</th><th>Applies to</th><th class="n">Value</th><th>From</th><th>Clause</th></tr></thead><tbody>
{% for e in inst.rows %}<tr class="{{ 'off' if not e.priced }}"><td class="small">{{ e.kind_label }}</td><td class="small">{{ e.classification_name or 'every classification' }}</td><td class="small">{{ e.applies_to or '' }}</td>
<td class="n">{{ e.shown }}</td><td class="small">{{ e.valid_from_period }}</td><td class="small"><b>{{ e.clause_ref }}</b> “{{ e.clause }}”</td></tr>{% endfor %}</tbody></table>{% endmacro %}
<h2 id="statutory">Statutory<span class="count">the floor for the entity's jurisdiction</span></h2>
{% for inst in statutory %}{{ instrument(inst) }}{% endfor %}
<h2 id="non-statutory">Non-statutory<span class="count">the award, and the entity's agreement over it</span></h2>
{% for inst in non_statutory %}{{ instrument(inst) }}{% endfor %}
{% if layers %}<h2>In force, by layer<span class="count">the upper layer where it speaks, the floor where it does not</span></h2>
<table><thead><tr><th>{{ dim('entity', 'entity') }}</th><th>Kind</th><th>Classification</th><th>Applies to</th><th class="n">In force</th><th>Which layer speaks</th><th class="n">The floor</th><th class="n">The plan uses today</th></tr></thead><tbody>
{% for r in layers %}<tr class="{{ 'off' if r.awaiting_source }}"><td class="small">{{ r.entity_code }}</td><td class="small">{{ r.kind_label }}</td><td class="small">{{ r.classification_name or 'every classification' }}</td><td class="small">{{ r.applies_to or '' }}</td>
<td class="n">{% if r.awaiting_source %}<span class="state">awaiting source</span>{% else %}{{ r.shown }}{% endif %}</td><td class="small">{{ r.layer_said }}{% if r.layer == 'agreement' and r.floor_speaks %} — over the floor{% endif %}{% if r.specimen %} <span class="state">specimen</span>{% endif %}</td>
<td class="n small muted">{% if r.floor_speaks %}{{ r.floor_shown or 'awaiting source' }}{% else %}—{% endif %}</td><td class="n small">{{ r.used_shown }}</td></tr>{% endfor %}</tbody></table>
<p class="hint">The plan uses today: the on-cost register the labour model reads, as generated — not drafted from a source. It moves onto the floor's rows when the statutory set is drafted from its sources and accepted.</p>{% endif %}
</div>"""


def _page_text() -> str:
    from chassis import door
    from .agreements import SECTION
    return HEAD + SECTION.replace("{door_queue}", door.QUEUE).replace("{door_decided}", door.DECIDED) + RECEIPT + PAGE

LAYER_SAID = {"statute": "the statutory floor", "award": "the award", "agreement": "the entity's agreement"}


def shown(e: dict) -> str:
    v = e.get("value")
    if v is None:
        return ""
    if e["kind"] in ("base_rate", "allowance", "one_off"):
        return f"${v:,.2f}" + (" an hour" if e["kind"] == "base_rate" else "")
    return f"{v:.2%}".replace(".00%", "%")


def view(layers: list[dict] | None = None) -> dict:
    kinds = q("""select k.*, count(e.entitlement_id) n from dims.ref_entitlement_kind k left join dims.reg_entitlement e using (kind)
                 group by all order by k.ord""")
    label = {k["kind"]: k["kind_label"] for k in kinds}
    order = {k["kind"]: k["ord"] for k in kinds}
    by = defaultdict(list)
    for e in q("select * from dims.reg_entitlement order by instrument, valid_from_period, classification"):
        by[(e["layer"], e["instrument"])].append({**e, "kind_label": label.get(e["kind"], e["kind"]), "shown": shown(e)})
    inst = []
    for (layer, code), rows in sorted(by.items(), key=lambda x: (["statute", "award", "agreement"].index(x[0][0]) if x[0][0] in LAYER_SAID else 9, x[0][1])):
        rows.sort(key=lambda e: (order.get(e["kind"], 99), e["classification"] or "", e["valid_from_period"]))
        sp = any(e["specimen"] for e in rows)
        inst.append({"layer": layer, "instrument": code, "instrument_name": rows[0]["instrument_name"], "layer_said": LAYER_SAID.get(layer, layer), "rows": rows,
                     "where": rows[0]["entity_code"] or rows[0]["jurisdiction"] or "", "specimen": sp,
                     "specimen_says": "These rows are a specimen: no source document for this jurisdiction's statute has been given, so nothing here is "
                                      "drafted from one. They show the shape a maintained set takes; each is replaced when the set is drafted from its "
                                      "sources, dated and accepted." if sp else ""})
    return {"kinds": kinds, "instruments": inst, "layers": layers or [],
            "statutory": [i for i in inst if i["layer"] == "statute"], "non_statutory": [i for i in inst if i["layer"] != "statute"]}


def register(bp, page, who_fn, busy, roles) -> None:
    from . import agreements, reads

    @bp.get("/labour/entitlements")
    def entitlements():
        try:
            label = {k["kind"]: k["kind_label"] for k in q("select kind, kind_label from dims.ref_entitlement_kind")}
            layers = [{**r, "kind_label": label.get(r["kind"], r["kind"]), "layer_said": LAYER_SAID.get(r["layer"], r["layer"]),
                       "shown": shown(r), "floor_shown": shown({**r, "value": r["floor_value"]}),
                       "used_shown": shown({**r, "value": r["used_today"]}) if r["used_today"] is not None else ""}
                      for r in q("select * from plan.entitlement_in_force order by entity_code, kind, classification, applies_to")]
            ctx = agreements.context(who_fn(), roles)
            from . import session
            last = session.last if session.last and str(session.last.get("act", "")).startswith("agreement") else None
            return page(_page_text(), title="Entitlements", active="hc_entitlements", **view(layers), **dict(ctx, last=last))
        except Busy as e:
            return busy("Entitlements", e)
