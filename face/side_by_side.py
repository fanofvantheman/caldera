"""Side by side (ambiguity #290 (d), #294): the person's own purchasing plans read together, one column a plan, for one
plant — each the answer to the same question worked another way (bought elsewhere, brought from the other plant, made on
another bill, or left alone). Nothing is typed here; each plan is changed on its own Material balance.

Rows: each key material at the plant (a stored form is a material of its own, so the forms read down the rows) — its
requirement, crop and contracted receipts, bought, transferred, still short at the deepest point, the value consumed;
then the plan's whole: the line hours its bills in use add, the key materials' value consumed a case made, the peak
positions taken in each store class, and the freight on its transfers.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import csv

from chassis.warehouse import Busy, q
from flask import request

from . import purchasing_plan as PP

LINES = [("requirement", "required"), ("contracted_quantity", "crop and contracted"), ("additional_quantity", "bought"),
         ("transfer_quantity", "transferred in, net"), ("short", "still short, at the deepest"), ("consumption_value", "value consumed, $")]

PAGE = """<h1 title="Your purchasing plans read together for one plant, one column a plan. Nothing is typed here: change a plan on its Material balance.">Side by side<small>{{ plants.get(plant, plant) }} · your purchasing plans</small></h1>
<form class="form-row" method="get" action="{{ url_for('plan.purchasing_side_by_side') }}">
<label>plant<select name="plant" onchange="this.form.submit()">{% for pl in all_plants %}<option value="{{ pl }}"{{ ' selected' if pl == plant }}>{{ plants.get(pl, pl) }}</option>{% endfor %}</select></label>
<label class="grow">plans<select name="plan" multiple size="{{ [mine|length, 5]|min or 1 }}">{% for x in mine %}<option value="{{ x.id }}"{{ ' selected' if x.id in chosen_ids }}>{{ x.name }} · made {{ x.made_at[:10] }}{{ ' from ' ~ x.made_from if x.made_from }}</option>{% endfor %}</select></label>
<button class="act">Read these</button></form>
{% if not cols %}<p class="muted">You have no purchasing plan buying for {{ plants.get(plant, plant) }}. Make one on My plans — one for each answer you want to compare, each started from the same plan.</p>
{% else %}<div class="scroll"><table class="side"><thead><tr><th></th>{% for c in cols %}<th class="n"><a href="{{ url_for('plan.material_purchases', purchasing=c.id) }}">{{ c.name }}</a></th>{% endfor %}</tr></thead><tbody>
{% for m in materials %}<tr class="grp"><td colspan="{{ cols|length + 1 }}"><b>{{ m.name }}</b> <span class="small muted">{{ m.uom }}</span></td></tr>
{% for key, label in lines %}<tr><td class="lab">{{ label }}</td>{% for c in cols %}{% set v = c.mat.get(m.code, {}).get(key) %}<td class="n{{ ' over' if key == 'short' and v }}">{{ fmt(v) }}</td>{% endfor %}</tr>{% endfor %}{% endfor %}
<tr class="grp"><td colspan="{{ cols|length + 1 }}"><b>The plan as a whole</b></td></tr>
<tr><td class="lab">bills in use</td>{% for c in cols %}<td class="n small">{{ c.bills or '—' }}</td>{% endfor %}</tr>
<tr><td class="lab">line hours added by its bills</td>{% for c in cols %}<td class="n">{{ fmt(c.added_hours) }}</td>{% endfor %}</tr>
<tr><td class="lab" title="The key materials' value consumed over the plan's periods ÷ the cases made at the plant: the material side of a case only">key materials a case made, $</td>{% for c in cols %}<td class="n">{{ '' if c.per_case is none else '%.2f' % c.per_case }}</td>{% endfor %}</tr>
{% for cls in classes %}<tr><td class="lab">{{ cls }} store, peak positions</td>{% for c in cols %}{% set v = c.store.get(cls) %}<td class="n{{ ' over' if v and own.get(cls) and v > own[cls] }}">{{ fmt(v) }}{% if own.get(cls) %} <span class="small muted">/ {{ fmt(own[cls]) }}</span>{% endif %}</td>{% endfor %}</tr>{% endfor %}
<tr><td class="lab">freight on its transfers, $</td>{% for c in cols %}<td class="n">{{ fmt(c.freight) }}</td>{% endfor %}</tr>
</tbody></table></div>
<p class="hint">Each column is one of your plans over the copies it holds, as its Material balance shows it. A stored form of a material is its own row. Still short is the deepest closing below zero over the plan's periods.</p>{% endif %}
<style>table.side td.lab{padding-left:1.2rem;color:var(--muted)}table.side tr.grp td{padding-top:.7rem;border-bottom:1px solid var(--line)}table.side td.over{font-weight:600}</style>"""


def _cases(p: dict, plant: str) -> float | None:
    """The cases made at the plant over the plan's periods, from its consumption copy (None where the copy holds no production)."""
    cid = p["reads"]["consumption"].get(plant)
    f = PP._plans_dir() / p["id"] / "copies" / (cid or "-") / "plan.production_requirement.csv"
    if not cid or not f.exists():
        return None
    ps = set(PP.periods(p)["plan"])
    with f.open(newline="", encoding="utf-8") as fh:
        return sum(float(r["quantity"] or 0) for r in csv.DictReader(fh) if r["period"] in ps)


def column(p: dict, plant: str, per_pallet: dict[str, tuple[str, float]]) -> dict:
    """One plan, read for one plant."""
    rows = [r for r in PP.balance(p) if r["plant_code"] == plant]
    mat: dict = {}
    store_by: dict = {}
    for r in rows:
        m = mat.setdefault(r["input_code"], {k: 0.0 for k, _ in LINES} | {"low": 0.0})
        for k in ("requirement", "contracted_quantity", "additional_quantity", "transfer_quantity", "consumption_value"):
            m[k] += float(r.get(k) or 0)
        m["low"] = min(m["low"], float(r.get("closing_quantity") or 0))
        cls, upp = per_pallet.get(r["input_code"], (None, None))
        if cls and upp:
            x = store_by.setdefault(cls, {})
            x[r["period"]] = x.get(r["period"], 0.0) + (float(r.get("opening_quantity") or 0) + float(r.get("transit_quantity") or 0)
                                                        + float(r.get("purchase_quantity") or 0) + float(r.get("transfer_in_quantity") or 0)) / upp
    for m in mat.values():
        m["short"] = -m.pop("low") if m["low"] < -1e-9 else None
    eff = [e for e in PP.effects(p) if e["plant_code"] == plant]
    held = [b for b in PP.bills(p["id"]) if b["plant_code"] == plant]
    fr = PP.freight(p["id"])
    cases = _cases(p, plant)
    value = sum(m["consumption_value"] for m in mat.values())
    return {"id": p["id"], "name": p["name"], "mat": mat, "store": {c: max(v.values()) for c, v in store_by.items() if v},
            "added_hours": sum(float(e.get("added_hours") or 0) for e in eff), "bills": f"{len(held)} held" if held else "",
            "per_case": value / cases if cases else None,
            "freight": sum(float(f.get("amount") or 0) for k, f in fr.items() if plant in (k[1], k[2]))}


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:

    @bp.get("/purchasing/side-by-side")
    def purchasing_side_by_side():
        try:
            who = who_fn()
            plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
            all_plants = PP.key_plants()
            plant = request.args.get("plant") if request.args.get("plant") in all_plants else (all_plants[-1] if all_plants else "")
            mine = [p for p in PP.plans(who) if plant in p["plants"]]
            ids = request.args.getlist("plan")
            chosen = [p for p in mine if p["id"] in ids] or mine[:6]
            per_pallet = {r["item_code"]: (r["storage_class"], float(r["units_per_pallet"] or 0)) for r in
                          q("select item_code, storage_class, units_per_pallet from dims.ref_storage_attribute where item_kind = 'input'")}
            own: dict = {}
            for r in q("select storage_class, pallets from dims.ref_storage_capacity where node_code = ? and tier = 'own'", plant):
                own[r["storage_class"]] = float(r["pallets"] or 0)
            cols = [column(p, plant, per_pallet) for p in chosen]
            names = {r["material_code"]: r for r in q("select material_code, material_name, base_uom from dims.dim_input_material")}
            codes = sorted({k for c in cols for k, m in c["mat"].items() if any(abs(m.get(x) or 0) > 1e-9 for x, _ in LINES)},
                           key=lambda k: (names.get(k, {}).get("material_name") or k))
            materials = [{"code": k, "name": (names.get(k) or {}).get("material_name") or k, "uom": (names.get(k) or {}).get("base_uom") or ""} for k in codes]
            classes = sorted({cls for c in cols for cls in c["store"]})
            return page(PAGE, title="Side by side", active="side_by_side", plant=plant, plants=plants, all_plants=all_plants, mine=mine,
                        chosen_ids=[p["id"] for p in chosen], cols=cols, materials=materials, lines=LINES, classes=classes, own=own,
                        fmt=lambda x: "" if x is None or abs(x) < 0.5 else f"{x:,.0f}")
        except Busy as e:
            return busy("Side by side", e)
