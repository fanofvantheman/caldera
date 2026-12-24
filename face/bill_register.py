"""Bills of materials (ambiguity #389, #392): what each product is made of at each plant — the bills the ERP holds and the bills
planning holds before the ERP does, one list.

- **One table** of bills: plant, the material made (a product, or a material made from another — that bill read as the
  ERP's, its primary; ambiguity #411 (d)), code, name, whether it is the product's primary, where it lives (in the ERP, or not
  yet), the source's approval as it stands, and who wrote it. Plant, product and where it lives each have a filter.
- A component made at the plant opens its own bill, so a product is read down to what is bought.
- **Write a bill**, for whoever prepares the fact `bills_of_materials`: a new bill under a code of its own — never one a bill of
  the product at the plant holds or has held (#392 (c)) — with its lines. Primary only where the product has no bill at the
  plant yet (#392 (f)).
- **Save lines** of a bill not yet in the ERP: its lines placed whole with the act, the latest standing. A bill the ERP holds is
  never edited here; a changed recipe is a new bill.
- **Match**: a bill not yet in the ERP set against the ERP's bills that may be it — same product and plant, arrived, not
  already matched, primary for primary — line by line in one table, the tie a column and a filter; matched, the ERP's stands
  and a bill in use naming planning's reads the ERP's (#392 (e)). **Not this one** is remembered.

The page reads the registers' files as their models read them (`planning_roles._latest`), so an act shows at once; the plan's
figures follow at the next run. Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import datetime as dt

from chassis import receipts
from chassis.landing import LogLanding
from chassis.warehouse import Busy, q
from flask import redirect, request, url_for

from .contracts import PROVISIONAL
from .figures import LIST_STYLE
from .planning_roles import _latest

FACT = "bills_of_materials"
HEADS = LogLanding("plan", "reg_bill", ["act_id", "plant_code", "parent_material", "bill_code", "bill_name", "is_primary", "approved", "approved_by", "approved_on",
                                       "added_hours_per_k", "status", "reason", "set_by", "set_on"])
LINES = LogLanding("plan", "reg_bill_line", ["act_id", "plant_code", "parent_material", "bill_code", "component_material", "quantity_per_case", "uom", "yield_pct"])
WHERE = {"erp": "in the ERP", "anticipated": "not yet in the ERP", "matched": "matched to the ERP's"}
TIES = {"same": "the same", "differs": "differs", "planning": "only in planning's", "erp": "only in the ERP's"}
BLANK_LINES = 3


def _num(x):
    try:
        return float(str(x).replace(",", "")) if x not in (None, "") else None
    except ValueError:
        return "bad"


def _key(b: dict) -> str:
    return f"{b['plant_code']}|{b['parent_material']}|{b['bill_code']}"


def on_file() -> tuple[list[dict], dict[str, list[dict]], list[dict]]:
    """The bills as they stand: the ERP's as the last run read them, and planning's from the register's files — each with its
    lines; and the register of matches (kind `bill`)."""
    erp = q("select plant_code, parent_material, bill_code, bill_name, primary_in_erp, approved, approved_by, approved_on, arrived_on from dims.ref_bill where state = 'erp'")
    lines: dict[str, list[dict]] = {}
    for r in q("select plant_code, parent_material, bill_code, component_material, quantity_per_case, uom, yield_pct from dims.ref_bom b "
               "where exists (select 1 from dims.ref_bill h where h.state = 'erp' and h.plant_code = b.plant_code and h.parent_material = b.parent_material and h.bill_code = b.bill_code)"):
        lines.setdefault(_key(r), []).append(r)
    held = {_key(b) for b in erp}
    prov = [r for r in _latest(PROVISIONAL, ("kind", "provisional_id", "successor_id", "plan_id")) if r.get("kind") == "bill"]
    matched = {r["provisional_id"]: r["successor_id"] for r in prov if r.get("state") == "succeeded" and r.get("successor_id")}
    mine = [b for b in _latest(HEADS, ("plant_code", "parent_material", "bill_code")) if (b.get("status") or "live") == "live" and _key(b) not in held]
    acts = {b["act_id"]: _key(b) for b in mine}
    for r in _latest(LINES, ("act_id", "component_material")):
        if r["act_id"] in acts:
            lines.setdefault(acts[r["act_id"]], []).append({**r, "quantity_per_case": _num(r.get("quantity_per_case")), "yield_pct": _num(r.get("yield_pct"))})
    first = {(b["plant_code"], b["parent_material"]) for b in mine if b.get("is_primary") == "Y" and _key(b) not in matched}
    bills = [{**b, "where": "erp", "primary": bool(b["primary_in_erp"]) and (b["plant_code"], b["parent_material"]) not in first, "approved": bool(b["approved"]),
              "by": "", "on": str(b.get("arrived_on") or "")} for b in erp]
    bills += [{**b, "where": "matched" if _key(b) in matched else "anticipated", "successor": matched.get(_key(b)), "primary": b.get("is_primary") == "Y",
               "approved": b.get("approved") == "Y", "by": b.get("set_by") or "", "on": (b.get("set_on") or "")[:10]} for b in mine]
    for b in bills:
        b["key"] = _key(b)
        b["lines"] = sorted(lines.get(b["key"], []), key=lambda r: r["component_material"])
    return bills, lines, prov


def candidates(b: dict, bills: list[dict], prov: list[dict]) -> list[dict]:
    """The ERP's bills that may be a bill planning holds (#392 (d)): same product and plant, arrived, not already matched to
    another, primary for primary, not said not to be it."""
    taken = {r["successor_id"] for r in prov if r.get("state") == "succeeded" and r.get("successor_id")}
    declined = {r["successor_id"] for r in prov if r["provisional_id"] == b["key"] and r.get("state") == "declined"}
    erp_primary = {x["key"]: bool(x.get("primary_in_erp")) for x in bills if x["where"] == "erp"}
    return [x for x in bills if x["where"] == "erp" and x["plant_code"] == b["plant_code"] and x["parent_material"] == b["parent_material"]
            and x["key"] not in taken and x["key"] not in declined and erp_primary[x["key"]] == b["primary"]]


def reading(b: dict) -> list[str]:
    """Where a bill is put in use, said before it is taken out (as a source is, #334 (h)): each open plan whose bills in use
    name it, with its periods, and each plan of one's own whose choices name it."""
    from . import purchasing_plan as W
    from . import reads
    out = []
    try:
        rows = [r for r in q("select version_id, min(period) a, max(period) z from plan.bill_in_use where plant_code = ? and material_code = ? and bill_code = ? "
                             "group by 1 order by 1", b["plant_code"], b["parent_material"], b["bill_code"])
                if (reads.version(r["version_id"]) or {}).get("status") == "open"]
    except Busy:
        raise
    except Exception:                                 # noqa: BLE001 — a warehouse before bills in use stood by plan
        rows = []
    names = reads.plan_codes()
    out += [f"{names.get(r['version_id'], (r['version_id'], r['version_id']))[1]}, {r['a']}–{r['z']}" for r in rows]
    for p in W.all_plans():
        if any(x["plant_code"] == b["plant_code"] and x["material_code"] == b["parent_material"] and x["bill_code"] == b["bill_code"] for x in W.bills(p["id"])):
            out.append(f"{p['name']}, a plan of {p['owner']}'s")
    return out


def compare(b: dict, others: list[dict]) -> list[dict]:
    """Planning's lines against each ERP bill's, component by component: one row a pair and component, its tie said."""
    out = []
    mine = {r["component_material"]: r for r in b["lines"]}
    for o in others:
        theirs = {r["component_material"]: r for r in o["lines"]}
        for c in sorted(set(mine) | set(theirs)):
            a, e = mine.get(c), theirs.get(c)
            qa, qe = (a or {}).get("quantity_per_case"), (e or {}).get("quantity_per_case")
            tie = "planning" if e is None else "erp" if a is None else "same" if abs(float(qa or 0) - float(qe or 0)) < 1e-12 else "differs"
            out.append({"erp_bill": o["bill_code"], "erp_name": o["bill_name"], "component": c, "uom": (a or e).get("uom") or "", "planning": qa, "erp": qe,
                        "difference": (float(qe or 0) - float(qa or 0)) if a and e else None, "tie": tie})
    return out


PAGE = """<h1 title="What each material made is made of at each plant — a product, or a material made from another: the bills the ERP holds, and the bills planning holds before the ERP does. A changed recipe is a new bill under a code of its own.">Bills of materials<small>what each material made is made of, at each plant</small></h1>
<form class="pickers" method="get" action="{{ url_for('plan.bills_of_materials') }}">
{% for key, label, opts in filters %}<label class="field small">{{ label }} <select name="{{ key }}" onchange="this.form.submit()"><option value="">All</option>{% for v, l in opts %}<option value="{{ v }}"{{ ' selected' if v == chosen[key] }}>{{ l }}</option>{% endfor %}</select></label>{% endfor %}
<noscript><button class="act">Show</button></noscript>
{% if may %}<a class="act" href="{{ here(bill='new') }}#behind">Write a bill</a>{% endif %}
{% for b in todo %}<a class="act" href="{{ here(bill=b.key) }}#behind">Match {{ b.bill_code }} of {{ b.product }}</a>{% endfor %}</form>
{% if not may %}<p class="small muted">Bills are written by {{ owner.type_name or 'nobody yet' }}; you can read them here.</p>{% endif %}
<div class="scroll"><table class="bal"><thead><tr><th>{{ dim('site', 'plant') }}</th><th title="A product, or a material made from another at the plant.">Material made</th><th>{{ dim('bill', 'bill') }}</th><th>Name</th><th>Primary</th><th>Where it is</th><th>Approved</th><th>Written by</th><th class="n">Lines</th></tr></thead><tbody>
{% for b in list %}<tr class="pick{{ ' chosen' if b.key == pick }}"><td>{{ plants.get(b.plant_code, b.plant_code) }}</td>
<td><a class="rowpick" href="{{ here(bill=None if b.key == pick else b.key) }}#behind"><span class="caret">{{ '▾' if b.key == pick else '▸' }}</span>{{ b.product }}</a></td>
<td>{{ b.bill_code }}</td><td>{{ b.bill_name }}</td><td>{{ 'primary' if b.primary else ('<span class="small muted">the ERP’s primary; planning’s stands until matched</span>'|safe if b.primary_in_erp else '') }}</td>
<td><span class="pill {{ 'firm' if b.where == 'erp' else 'dash' }}">{{ where[b.where] }}</span>{% if b.where == 'matched' %} <span class="small">{{ b.successor.split('|')[2] }}</span>{% endif %}</td>
<td class="small">{{ 'yes' if b.approved else 'not yet' }}</td><td class="small">{{ b.by }}{{ (' · ' ~ b.on) if b.by and b.on }}</td><td class="n">{{ b.lines|length }}</td></tr>
{% else %}<tr><td colspan="9" class="muted">No bill matches the filters.</td></tr>{% endfor %}</tbody></table></div>
<p class="small muted legendline">A bill not yet in the ERP counts in every plan as any other. Approval is the source's word, shown; it stops nothing. Any bill but the primary may be put in use on <a href="{{ url_for('plan.bills_in_use') }}">Bills in use</a>.</p>
<div class="behind" id="behind">
{% if pick == 'new' and may %}<h2>A new bill</h2><p class="hint">Kept here, not yet in the ERP, and counted by every plan whose bills in use name it. Its code is its own: one a bill of the product at the plant holds or has held is refused.</p>
<form method="post" action="{{ url_for('plan.bill_save') }}"><input type="hidden" name="back" value="{{ here(bill=None) }}"><input type="hidden" name="new" value="1">
<div class="attrs"><div><label>{{ dim('site', 'plant') }}</label><select name="plant_code">{% for code, nm in plant_opts %}<option value="{{ code }}"{{ ' selected' if code == chosen.plant }}>{{ nm }}</option>{% endfor %}</select></div>
<div><label>Product</label><select name="parent_material">{% for code, nm in product_opts %}<option value="{{ code }}"{{ ' selected' if code == chosen.product }}>{{ nm }}</option>{% endfor %}</select></div>
<div><label>Code</label><input name="bill_code" required placeholder="its own, never reused"></div><div><label>Name</label><input name="bill_name" required></div>
<div><label>Line hours it adds, a thousand cases</label><input name="added_hours_per_k" value="0"></div><div><label>Why</label><input name="reason"></div></div>
{% set rows = [] %}{% include_lines %}
<button class="act">Write the bill</button></form>
{% elif sel %}<h2>Behind: {{ sel.product }} at {{ plants.get(sel.plant_code, sel.plant_code) }} — {{ sel.bill_name }}<span class="count">{{ sel.bill_code }} · {{ where[sel.where] }}</span></h2>
<p class="hint">{% if sel.where == 'erp' %}Held by the ERP and read only here. A changed recipe is a new bill under a code of its own.{% elif sel.where == 'anticipated' %}Written by {{ sel.by }} and not yet in the ERP. Its lines can be changed until it is matched to the ERP's bill.{% else %}Matched to the ERP's bill {{ sel.successor.split('|')[2] }}: the ERP's stands, and a bill in use naming this one reads the ERP's.{% endif %}</p>
{% if sel.where == 'anticipated' and may %}{% if cands %}<form class="notice" method="post" action="{{ url_for('plan.bill_match') }}"><input type="hidden" name="back" value="{{ here(bill=None) }}"><input type="hidden" name="key" value="{{ sel.key }}">
{% for c in cands %}<p><b>The ERP's bill {{ c.bill_code }} may be this one:</b> {{ c.bill_name }}{{ ', arrived ' ~ c.on if c.on }} — {{ c.same }} of {{ c.of }} lines the same.
<button class="act" name="match" value="{{ c.key }}">Match: this is that bill</button> <button class="act" name="decline" value="{{ c.key }}">Not this one</button></p>{% endfor %}
<span class="small muted">Matched, the ERP's lines count from the next run: where they differ, plans that run on this bill move by the difference.</span></form>
{% else %}<p class="small muted">No bill the ERP holds looks like this one yet.</p>{% endif %}{% endif %}
{% if sel.where == 'anticipated' and may %}<form class="notice" method="post" action="{{ url_for('plan.bill_withdraw') }}"><input type="hidden" name="back" value="{{ here(bill=None) }}"><input type="hidden" name="key" value="{{ sel.key }}">
<button class="act" onclick="return confirm({{ sel.out_says|tojson }})">Take it out</button> <span class="small muted">{{ sel.out_says }}</span></form>{% endif %}
{% if pairs %}<h3>Line by line{{ ' — the matched pair' if sel.where == 'matched' else '' }}</h3>
<form class="pickers" method="get" action="{{ url_for('plan.bills_of_materials') }}">{% for k, v in keep.items() %}<input type="hidden" name="{{ k }}" value="{{ v }}">{% endfor %}
<label class="field small">Tie <select name="tie" onchange="this.form.submit()"><option value="">All</option>{% for k, v in ties.items() %}<option value="{{ k }}"{{ ' selected' if k == chosen.tie }}>{{ v }}</option>{% endfor %}</select></label><noscript><button class="act">Show</button></noscript></form>
<table class="bal"><thead><tr><th>ERP's bill</th><th>Component</th><th>Unit</th><th class="n">Planning's, a case</th><th class="n">ERP's, a case</th><th class="n">Difference</th><th>Tie</th></tr></thead><tbody>
{% for r in pairs %}<tr><td>{{ r.erp_bill }}</td><td>{{ names.get(r.component, r.component) }}</td><td class="small">{{ r.uom }}</td><td class="n">{{ fmt(r.planning) }}</td><td class="n">{{ fmt(r.erp) }}</td><td class="n">{{ fmt(r.difference) if r.difference else '' }}</td><td class="small">{{ ties[r.tie] }}</td></tr>
{% else %}<tr><td colspan="7" class="muted">No line matches the filter.</td></tr>{% endfor %}</tbody></table>{% endif %}
<h3>Lines</h3>
{% if sel.where == 'anticipated' and may %}<form method="post" action="{{ url_for('plan.bill_save') }}"><input type="hidden" name="back" value="{{ here() }}"><input type="hidden" name="key" value="{{ sel.key }}">
{% set rows = sel.lines %}{% include_lines %}<button class="act">Save lines</button><span class="small muted"> The lines are placed whole; a component left out is taken off.</span></form>
{% else %}<table class="bal"><thead><tr><th title="A component made at the plant opens its own bill: follow it down to what is bought.">Component</th><th>Unit</th><th class="n" title="What a unit of the material made takes: a case of a product.">A unit made</th><th class="n">Yield %</th></tr></thead><tbody>
{% for r in sel.lines %}<tr><td>{% set own = made_here.get((sel.plant_code, r.component_material)) %}{% if own %}<a href="{{ here(bill=own) }}#behind">{{ names.get(r.component_material, r.component_material) }}</a> <span class="small muted">made here</span>{% else %}{{ names.get(r.component_material, r.component_material) }}{% endif %}</td><td class="small">{{ r.uom }}</td><td class="n">{{ fmt(r.quantity_per_case) }}</td><td class="n">{{ fmt(r.yield_pct) if r.yield_pct is not none else '' }}</td></tr>
{% else %}<tr><td colspan="4" class="muted">No lines.</td></tr>{% endfor %}</tbody></table>{% endif %}
{% else %}<h2>What needs attention</h2><p class="hint">Nothing is selected. Click a bill to see its lines{{ ", change a bill not yet in the ERP, or match it to the ERP's" if may }}.</p>
{% if todo %}<ul class="todo">{% for t in todo %}<li>{{ t.product }} at {{ plants.get(t.plant_code, t.plant_code) }}: {{ t.bill_code }} is not yet in the ERP, and the ERP's bill {{ t.cands|join(', ') }} may be it.</li>{% endfor %}</ul>{% else %}<p class="small muted">Nothing waits here.</p>{% endif %}{% endif %}
</div>
{% if last %}<h2>Receipt</h2><table><thead><tr><th>Check</th><th></th><th>Says</th></tr></thead><tbody>
{% for c in last.checks %}<tr><td>{{ c.check }}</td><td class="{{ 'ok' if c.ok else 'no' }}">{{ '✓' if c.ok else '✕' }}</td><td>{{ c.says }}</td></tr>{% endfor %}</tbody></table>{% endif %}
"""
LINE_FORM = """<table class="bal"><thead><tr><th>Component</th><th class="n">A case</th><th class="n">Yield %</th></tr></thead><tbody>
{% for i in range(rows|length + blank) %}{% set r = rows[i] if i < rows|length else {} %}<tr><td><select name="comp_{{ i }}"><option value="">—</option>{% for m in inputs %}<option value="{{ m.material_code }}"{{ ' selected' if m.material_code == r.component_material }}>{{ m.material_name }} ({{ m.base_uom }})</option>{% endfor %}</select></td>
<td class="n"><input name="qty_{{ i }}" size="10" value="{{ r.quantity_per_case if r.quantity_per_case is not none else '' }}"></td><td class="n"><input name="yield_{{ i }}" size="5" value="{{ r.yield_pct if r.yield_pct is not none else '' }}"></td></tr>{% endfor %}</tbody></table>"""
PAGE = PAGE.replace("{% include_lines %}", LINE_FORM)


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    from . import conform, reads, reviews

    def keeper(who: str, plant: str | None = None) -> tuple[bool, dict, dict]:
        chk = reads.entering(who, FACT, plant)
        return chk["ok"], reads.fact_preparer(FACT) or {}, chk

    def fmt(x):
        if x in (None, "") or isinstance(x, str):
            return x or ""
        return f"{x:,.6g}"

    @bp.get("/supply/bill-register")
    def bills_of_materials():
        a = request.args; who = who_fn()
        try:
            bills, _, prov = on_file()
            names = {r["material_code"]: r["material_name"] for r in q("select material_code, material_name from dims.dim_material")}
            inputs = q("select material_code, material_name, base_uom from dims.dim_input_material where material_type <> 'utility' order by material_name")
            names.update({m["material_code"]: m["material_name"] for m in inputs})
            plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
            made = q("select distinct material_code, plant_code from dims.ref_route")
            making = q("select bill_code, bill_name, plant_code, input_code, output_code, yield_pct from dims.ref_making_bill")
            may, owner, _ = keeper(who)
        except Busy as e:
            return busy("Bills of materials", e)
        # the bills that make one material from another, read as the ERP's, each its material's primary (ambiguity #411 (d)): one
        # table of every bill, so a component made at the plant opens its own bill and a product reads down to what is bought
        uom = {m["material_code"]: m["base_uom"] for m in inputs}
        for m in making:
            b = {"plant_code": m["plant_code"], "parent_material": m["output_code"], "bill_code": m["bill_code"], "bill_name": m["bill_name"],
                 "primary_in_erp": True, "approved": True, "arrived_on": None, "where": "erp", "primary": True, "by": "", "on": "", "making": True,
                 "lines": [{"component_material": m["input_code"], "quantity_per_case": 100.0 / m["yield_pct"] if m["yield_pct"] else None,
                            "uom": uom.get(m["input_code"], ""), "yield_pct": m["yield_pct"]}]}
            b["key"] = _key(b)
            bills.append(b)
        made_here = {}
        for b in sorted(bills, key=lambda b: not b["primary"]):
            made_here.setdefault((b["plant_code"], b["parent_material"]), b["key"])
        for b in bills:
            b["product"] = names.get(b["parent_material"], b["parent_material"])
        chosen = {k: a.get(k) or "" for k in ("plant", "product", "where", "tie")}
        pick = a.get("bill") or ""
        filters = [("plant", "Plant", sorted({(b["plant_code"], plants.get(b["plant_code"], b["plant_code"])) for b in bills}, key=lambda x: x[1])),
                   ("product", "Material made", sorted({(b["parent_material"], b["product"]) for b in bills}, key=lambda x: x[1])),
                   ("where", "Where it is", list(WHERE.items()))]
        shown = [b for b in bills if (not chosen["plant"] or b["plant_code"] == chosen["plant"]) and (not chosen["product"] or b["parent_material"] == chosen["product"])
                 and (not chosen["where"] or b["where"] == chosen["where"])]
        shown.sort(key=lambda b: (plants.get(b["plant_code"], b["plant_code"]), b["product"], not b["primary"], b["bill_code"]))
        todo = []
        for b in bills:
            if b["where"] == "anticipated":
                c = candidates(b, bills, prov)
                if c:
                    todo.append({**b, "cands": [x["bill_code"] for x in c]})
        sel = next((b for b in bills if b["key"] == pick), None)
        cands, pairs = [], []
        if sel and sel["where"] == "anticipated":
            cands = candidates(sel, bills, prov)
            pairs = compare(sel, cands)
            for c in cands:
                rows = [r for r in pairs if r["erp_bill"] == c["bill_code"]]
                c["same"], c["of"] = sum(r["tie"] == "same" for r in rows), len(rows)
        if sel and sel["where"] == "anticipated":
            on = reading(sel)
            alone = sel["primary"] and not [b for b in bills if b["plant_code"] == sel["plant_code"] and b["parent_material"] == sel["parent_material"]
                                            and b["key"] != sel["key"] and b["where"] != "matched"]
            sel["out_says"] = (f"{sel['bill_code']} is the product's only bill at the plant: write or match another before taking it out." if alone else
                               (f"Taking {sel['bill_code']} out: " + ("; ".join(on) + " put it in use, and from the next run read the product's primary there instead." if on
                                                                     else "no plan puts it in use.")
                                + (" The ERP's primary stands for the product from then." if sel["primary"] else "")))
        if sel and sel["where"] == "matched":
            pairs = compare(sel, [b for b in bills if b["key"] == sel["successor"]])
        if chosen["tie"]:
            pairs = [r for r in pairs if r["tie"] == chosen["tie"]]
        here = lambda **kw: url_for("plan.bills_of_materials", **{k: v for k, v in {**{k: v for k, v in chosen.items() if k != "tie"}, "bill": pick, **kw}.items() if v})
        keep = {k: v for k, v in {**chosen, "bill": pick}.items() if v and k != "tie"}
        plant_opts = sorted({(m["plant_code"], plants.get(m["plant_code"], m["plant_code"])) for m in made}, key=lambda x: x[1])
        product_opts = sorted({(m["material_code"], names.get(m["material_code"], m["material_code"])) for m in made}, key=lambda x: x[1])
        return page(PAGE + LIST_STYLE, title="Bills of materials", active="bills_of_materials", width="none", list=shown, filters=filters, chosen=chosen, pick=pick, sel=sel,
                    cands=cands, pairs=pairs, ties=TIES, where=WHERE, plants=plants, names=names, inputs=inputs, may=may, owner=owner, todo=todo, here=here,
                    keep=keep, fmt=fmt, blank=BLANK_LINES, plant_opts=plant_opts, product_opts=product_opts, made_here=made_here, last=session.last)

    def _lines_from(f, inputs: dict) -> tuple[list[dict], list[str]]:
        out, bad = [], []
        i = 0
        while f"comp_{i}" in f:
            c, qty, y = (f.get(f"comp_{i}") or "").strip(), _num(f.get(f"qty_{i}")), _num(f.get(f"yield_{i}"))
            i += 1
            if not c and qty is None:
                continue
            if c not in inputs:
                bad.append(f"line {i}: no component chosen")
            elif not isinstance(qty, float) or qty <= 0:
                bad.append(f"{inputs[c]['material_name']}: a quantity a case above zero")
            elif y == "bad" or (isinstance(y, float) and not 0 < y <= 100):
                bad.append(f"{inputs[c]['material_name']}: a yield between 0 and 100, or none")
            elif any(o["component_material"] == c for o in out):
                bad.append(f"{inputs[c]['material_name']}: on two lines")
            else:
                out.append({"component_material": c, "quantity_per_case": qty, "uom": inputs[c]["base_uom"] or "", "yield_pct": "" if y is None else y})
        return out, bad

    @bp.post("/supply/bill-register/save")
    def bill_save():
        """A new bill under a code of its own with its lines, or the lines of a bill not yet in the ERP saved: one act, the
        header and its lines placed together, the latest standing (#392 (a), (c), (f))."""
        f = request.form; who = who_fn(); back = f.get("back") or url_for("plan.bills_of_materials")
        try:
            bills, _, prov = on_file()
            inputs = {m["material_code"]: m for m in q("select material_code, material_name, base_uom from dims.dim_input_material where material_type <> 'utility'")}
            made = {(m["material_code"], m["plant_code"]) for m in q("select distinct material_code, plant_code from dims.ref_route")}
        except Busy as e:
            return busy("Bills of materials", e)
        at = dt.datetime.now().isoformat(timespec="seconds")
        main = reads.default_version()                  # one register across every plan: its save is a push into none (#386 (e))
        lines, bad = _lines_from(f, inputs)
        if f.get("new"):
            pl, m, code = (f.get("plant_code") or "").strip(), (f.get("parent_material") or "").strip(), (f.get("bill_code") or "").strip().upper()
            ever = {_key(b) for b in _latest(HEADS, ("plant_code", "parent_material", "bill_code"))} | {b["key"] for b in bills}
            same = [b for b in bills if b["plant_code"] == pl and b["parent_material"] == m and b["where"] != "matched"]
            hours = _num(f.get("added_hours_per_k"))
            head = {"plant_code": pl, "parent_material": m, "bill_code": code, "bill_name": (f.get("bill_name") or "").strip(), "is_primary": "" if same else "Y",
                    "approved": "", "approved_by": "", "approved_on": "", "added_hours_per_k": hours if isinstance(hours, float) else 0.0, "status": "live",
                    "reason": (f.get("reason") or "").strip(), "set_by": who, "set_on": at}
            checks = [keeper(who, pl)[2],
                      {"check": "a product made at the plant", "ok": (m, pl) in made, "says": f"{m} is made at {pl}" if (m, pl) in made else f"{m or 'no product'} is not made at {pl or 'no plant'}"},
                      {"check": "a code of its own", "ok": bool(code) and f"{pl}|{m}|{code}" not in ever,
                       "says": f"{code}, new for the product at the plant" if code and f"{pl}|{m}|{code}" not in ever else
                       (f"{code} is held by a bill of the product at the plant — a changed recipe is a new bill under a new code" if code else "a code")},
                      {"check": "named", "ok": bool(head["bill_name"]), "says": head["bill_name"] or "a name"},
                      {"check": "hours it adds", "ok": isinstance(hours, float) and hours >= 0 or hours is None, "says": "a number of hours, zero or more" if hours == "bad" or (isinstance(hours, float) and hours < 0) else "as given"},
                      {"check": "its lines", "ok": bool(lines) and not bad, "says": "; ".join(bad) if bad else (f"{len(lines)} line{'s' if len(lines) != 1 else ''}" if lines else "at least one line")},
                      reviews.check_open(main, FACT), conform.check_entry(FACT),
                      {"check": "primary", "ok": True, "says": "the product's primary at the plant — it has no other bill there" if head["is_primary"] else "another bill of the product, which may be put in use"}]
        else:
            key = (f.get("key") or "").strip()
            b = next((x for x in bills if x["key"] == key), None)
            checks = [keeper(who, b["plant_code"] if b else None)[2],
                      {"check": "a bill not yet in the ERP", "ok": bool(b) and b["where"] == "anticipated",
                       "says": f"{b['bill_code']} is not yet in the ERP" if b and b["where"] == "anticipated" else
                       (f"{b['bill_code']} is {WHERE[b['where']]} — a changed recipe is a new bill under a new code" if b else f"{key or 'no bill'} is not on file")},
                      reviews.check_open(main, FACT), conform.check_entry(FACT),
                      {"check": "its lines", "ok": bool(lines) and not bad, "says": "; ".join(bad) if bad else (f"{len(lines)} line{'s' if len(lines) != 1 else ''}" if lines else "at least one line")}]
            head = {k: (b or {}).get(k, "") for k in HEADS.columns} | {"approved": "Y" if (b or {}).get("approved") else "", "is_primary": "Y" if (b or {}).get("primary") else "",
                                                                       "status": "live", "reason": "lines saved", "set_by": who, "set_on": at}
        placed = receipts.judge(checks)
        if placed:
            act = "BIL-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            HEADS.place([{**head, "act_id": act}], who)
            LINES.place([{"act_id": act, "plant_code": head["plant_code"], "parent_material": head["parent_material"], "bill_code": head["bill_code"], **r} for r in lines], who)
            reviews.saved(who, main, FACT, head["plant_code"], reason=f"{head['bill_code']} of {head['parent_material']} {'written' if f.get('new') else 'saved'}")
        session.last = receipts.write("bill.save", who, f"{head['plant_code']}|{head['parent_material']}|{head['bill_code']}", checks, placed)
        session.say((f"{head['bill_code']} written — not yet in the ERP; plans count it from the next run" if f.get("new") else f"{head['bill_code']}: lines saved — plans count them from the next run")
                    if placed else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), placed)
        return redirect(back)

    @bp.post("/supply/bill-register/withdraw")
    def bill_withdraw():
        """A bill planning holds taken out, when its recipe is dropped (as a source is, #329 (g), #334 (h)): one act — its header
        placed again as withdrawn, and a row of the provisional register, kind `bill`, saying what read it. From the next run
        no plan reads it; a bill in use naming it falls back to the product's primary. Only a bill not yet in the ERP and never
        matched; never the product's only bill at the plant."""
        f = request.form; who = who_fn(); back = f.get("back") or url_for("plan.bills_of_materials")
        try:
            bills, _, prov = on_file()
            key = (f.get("key") or "").strip()
            b = next((x for x in bills if x["key"] == key), None)
            on = reading(b) if b else []
        except Busy as e:
            return busy("Bills of materials", e)
        main = reads.default_version()
        others = [x for x in bills if b and x["plant_code"] == b["plant_code"] and x["parent_material"] == b["parent_material"] and x["key"] != key and x["where"] != "matched"]
        checks = [keeper(who, b["plant_code"] if b else None)[2],
                  {"check": "a bill not yet in the ERP", "ok": bool(b) and b["where"] == "anticipated",
                   "says": f"{b['bill_code']} is not yet in the ERP and was never matched" if b and b["where"] == "anticipated" else
                   (f"{b['bill_code']} is {WHERE[b['where']]} — only a bill planning holds can be taken out" if b else f"{key or 'no bill'} is not on file")},
                  {"check": "not the product's only bill", "ok": bool(b) and (not b["primary"] or bool(others)),
                   "says": ("another bill of the product stands at the plant: " + ", ".join(x["bill_code"] for x in others)) if others else
                           "the product's only bill at the plant — write or match another first" if b and b["primary"] else "not its primary"},
                  reviews.check_open(main, FACT), conform.check_entry(FACT),
                  {"check": "what read it", "ok": True, "flag": bool(on), "says": ("no longer read in " + "; ".join(on)) if on else "no plan puts it in use"}]
        placed = receipts.judge(checks)
        if placed:
            at = dt.datetime.now().isoformat(timespec="seconds")
            head = {k: b.get(k, "") for k in HEADS.columns} | {"approved": "Y" if b.get("approved") else "", "is_primary": "Y" if b.get("primary") else "",
                                                               "status": "withdrawn", "reason": "taken out", "set_by": who, "set_on": at,
                                                               "act_id": "BIL-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")}
            HEADS.place([head], who)
            PROVISIONAL.place([{"kind": "bill", "provisional_id": key, "successor_id": "", "share": "", "state": "taken out", "plan_id": "",
                                "reason": "; ".join(on) or "put in use nowhere", "set_by": who, "set_on": at}], who)
            reviews.saved(who, main, FACT, b["plant_code"], reason=f"{b['bill_code']} of {b['parent_material']} taken out")
        session.last = receipts.write("bill.withdraw", who, key, checks, placed)
        session.say((f"{b['bill_code']} taken out — " + (("no longer read in " + "; ".join(on)) if on else "no plan put it in use") + "; the figures follow at the next run")
                    if placed else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), placed)
        return redirect(back)

    @bp.post("/supply/bill-register/match")
    def bill_match():
        """A bill planning holds matched to the ERP's bill, or a proposal turned down (#392 (d)): one act on the register of
        provisional records, kind `bill` — one successor, the whole of it."""
        f = request.form; who = who_fn(); back = f.get("back") or url_for("plan.bills_of_materials")
        try:
            bills, _, prov = on_file()
        except Busy as e:
            return busy("Bills of materials", e)
        key = (f.get("key") or "").strip()
        b = next((x for x in bills if x["key"] == key), None)
        other = (f.get("match") or f.get("decline") or "").strip()
        cands = {c["key"]: c for c in candidates(b, bills, prov)} if b and b["where"] == "anticipated" else {}
        main = reads.default_version()
        checks = [keeper(who, b["plant_code"] if b else None)[2],
                  {"check": "a bill not yet in the ERP", "ok": bool(b) and b["where"] == "anticipated", "says": f"{b['bill_code']} is not yet in the ERP" if b and b["where"] == "anticipated" else f"{key or 'no bill'} is not a bill waiting to be matched"},
                  {"check": "the ERP's bill it may be", "ok": other in cands, "says": f"{other.split('|')[-1]}: same product and plant, in the ERP, not matched to another" if other in cands
                   else f"{other.split('|')[-1] or 'no bill'} is not one of the ERP's bills that may be it — the same product at the plant, not matched to another, primary for primary, and not said not to be it"},
                  *([reviews.check_open(main, FACT), conform.check_entry(FACT)] if f.get("match") else [])]
        placed = receipts.judge(checks)
        at = dt.datetime.now().isoformat(timespec="seconds")
        if placed:
            state = "succeeded" if f.get("match") else "declined"
            PROVISIONAL.place([{"kind": "bill", "provisional_id": key, "successor_id": other, "share": 1.0 if f.get("match") else "", "state": state, "plan_id": "",
                                "reason": f"the ERP's bill {other.split('|')[-1]}" if f.get("match") else "not this one", "set_by": who, "set_on": at}], who)
            if f.get("match"):
                reviews.saved(who, main, FACT, b["plant_code"], reason=f"{b['bill_code']} of {b['parent_material']} matched to the ERP's {other.split('|')[-1]}")
        code = other.split("|")[-1]
        session.last = receipts.write("bill.match" if f.get("match") else "bill.decline", who, key, checks, placed)
        session.say((f"{b['bill_code']} matched to the ERP's {code} — the ERP's lines count from the next run" if f.get("match") else f"{code} is not {b['bill_code']} — it will not be offered again")
                    if placed else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), placed)
        return redirect(back)
