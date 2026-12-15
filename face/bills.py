"""Bills in use (ambiguity #289, #293): which approved bill of materials a product is made on at a plant, period by period.

- **In a purchasing plan** (the Material balance, under the table): whoever prepares the fact `bills_in_use` holds an
  approved alternate in use for products at a plant from one period to another. The plan works its own requirement
  through it at once — the IBP plan's calculation (`calc.bills`) over the plan's copies — so the balance moves as it is
  held; nothing is committed. A snapshot carries the bills in use, and the IBP plan works its requirement, balances and
  cost from them.
- **Bills in use**, under Supply: the IBP plan's, read only — each bill in use at the plants the person's roles cover,
  with its cases, the line hours it adds, and the store its alternate materials take against the store's positions.
  Something to review; nothing waits on it.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

from chassis import receipts
from chassis.warehouse import Busy, q
from flask import redirect, render_template_string, request, url_for

from calc import bills as B

from . import purchasing_plan

FACT = "bills_in_use"


def per(x: str | None) -> str:
    return (x or "").replace("P", " P", 1)


def _ready() -> bool:
    """Whether the warehouse holds the bills (its first run with them done)."""
    return bool(q("select 1 from information_schema.tables where table_name = 'bill_in_use' limit 1"))


def _summary(rows: list[dict]) -> list[dict]:
    """Effects a row a period, summed for each product, plant and bill: the periods it runs, cases, line hours, hours added."""
    out: dict = {}
    for r in rows:
        k = (r["plant_code"], r["material_code"], r["bill_code"])
        s = out.setdefault(k, {"plant_code": k[0], "material_code": k[1], "bill_code": k[2], "bill_name": r.get("bill_name") or k[2], "periods": [],
                               "cases": 0.0, "line_hours": 0.0, "added_hours": 0.0, "line_code": r.get("line_code")})
        s["periods"].append(r["period"])
        s["cases"] += float(r.get("cases") or 0); s["line_hours"] += float(r.get("line_hours") or 0); s["added_hours"] += float(r.get("added_hours") or 0)
    for s in out.values():
        s["periods"].sort()
    return sorted(out.values(), key=lambda s: (s["plant_code"], s["material_code"], s["periods"][0] if s["periods"] else ""))


PANEL = """<h2 id="bills">Bills in use<span class="count">{{ held|length }} in this plan · a snapshot carries them</span></h2>
{% if not ready %}<p class="hint">This plan's copies were taken before the bills could be read. Refresh it from My plans to choose an approved alternate bill here.</p>
{% else %}{% if may and choices %}<form class="card lead form-row" method="post" action="{{ url_for('plan.bill_hold') }}"><input type="hidden" name="back" value="{{ back }}#bills">
<label class="grow">products<select name="product" multiple size="{{ [choices|length, 6]|min }}" required>{% for c in choices %}<option value="{{ c.value }}">{{ c.label }}</option>{% endfor %}</select></label>
<label>from<select name="from">{% for x in periods %}<option value="{{ x }}">{{ per(x) }}</option>{% endfor %}</select></label>
<label>to<select name="to">{% for x in periods %}<option value="{{ x }}"{{ ' selected' if loop.last }}>{{ per(x) }}</option>{% endfor %}</select></label>
<label class="grow">note<input name="reason" placeholder="why"></label>
<button class="primary">Use this bill</button></form>
<p class="hint">Only bills Quality has approved for the product at the plant are offered. The products are made on the bill chosen in the periods chosen; this plan's requirement and balance move at once, and nothing in an IBP plan until you send a snapshot. The hours a bill adds are counted with the product's hours on its line.</p>
{% elif not may %}<p class="hint">Bills in use are chosen by {{ owner.type_name or 'nobody yet' }}{{ ' — at a plant your roles do not cover' if scope else '' }}.</p>
{% elif not choices %}<p class="hint">No product at the plants this plan buys for has an approved alternate bill.</p>{% endif %}
{% if held %}<table><thead><tr><th>Product</th><th>Plant</th><th>Periods</th><th>Bill</th><th class="n">Cases</th><th class="n">Line hours</th><th class="n">Hours added</th><th>Note</th><th>By</th><th></th></tr></thead><tbody>
{% for b in held %}<tr><td>{{ b.name }}</td><td>{{ plants.get(b.plant_code, b.plant_code) }}</td><td>{{ per(b.from_period) }} – {{ per(b.to_period) }}</td><td>{{ b.bill_name }}</td>
<td class="n">{{ q0(b.cases) }}</td><td class="n">{{ q0(b.line_hours) }}</td><td class="n">{{ q0(b.added_hours) }}{% if b.line_hours %} <span class="small muted">+{{ '%.0f' % (100 * b.added_hours / b.line_hours) }}%</span>{% endif %}</td>
<td class="small">{{ b.reason }}</td><td class="small">{{ b.entered_by }}</td>
<td class="acts">{% if b.mine %}<form class="inline" method="post" action="{{ url_for('plan.bill_drop') }}"><input type="hidden" name="back" value="{{ back }}#bills"><input type="hidden" name="bill" value="{{ b.material_code }}|{{ b.plant_code }}|{{ b.from_period }}|{{ b.to_period }}"><button class="act">Remove</button></form>{% endif %}</td></tr>{% endfor %}</tbody></table>
{% else %}<p class="hint">Every product is made on its primary bill in this plan.</p>{% endif %}{% endif %}"""


def panel(p: dict, who: str, plant: str | None = None) -> str:
    """The bills in use of a purchasing plan, with the act of holding one, as a piece of the Material balance page — behind
    its usage row, at the plant the page shows (`plant`): the plant is the page's filter, never part of the product picker
    (CH, 2026-12-08: each dimension its own filter)."""
    from . import reads
    st = purchasing_plan.structures(p, "dims.ref_bill")
    ready = bool(st) and all(purchasing_plan.worked(p, purchasing_plan._plans_dir() / p["id"] / "copies" / c) for c in p["reads"]["consumption"].values() if c)
    scope = reads.prepares(who, FACT)
    covers = lambda pl: bool(scope) and ("ALL" in scope or pl in scope)
    names = {r["material_code"]: r["material_name"] for r in q("select material_code, material_name from dims.dim_material")}
    plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
    alts = [a for a in (purchasing_plan.alternates(p) if ready else []) if plant is None or a["plant_code"] == plant]
    choices = [{"value": f"{a['parent_material']}~{a['plant_code']}~{a['bill_code']}",
                "label": f"{names.get(a['parent_material'], a['parent_material'])} · " + (f"{plants.get(a['plant_code'], a['plant_code'])} · " if plant is None else "") + a["bill_name"]}
               for a in sorted(alts, key=lambda a: (a["bill_name"], a["plant_code"], names.get(a["parent_material"], ""))) if covers(a["plant_code"])]
    bill_name = {(a["plant_code"], a["parent_material"], a["bill_code"]): a["bill_name"] for a in alts}
    eff = {(s["plant_code"], s["material_code"], s["bill_code"], s["periods"][0], s["periods"][-1]): s for s in _summary(purchasing_plan.effects(p))} if ready else {}
    held = []
    for b in purchasing_plan.bills(p["id"]):
        s = next((v for (pl, m, bc, a, z), v in eff.items() if (pl, m, bc) == (b["plant_code"], b["material_code"], b["bill_code"])
                  and b["from_period"] <= a and z <= b["to_period"]), {})
        held.append({**b, "name": names.get(b["material_code"], b["material_code"]), "bill_name": bill_name.get((b["plant_code"], b["material_code"], b["bill_code"]), b["bill_code"]),
                     "cases": s.get("cases"), "line_hours": s.get("line_hours"), "added_hours": s.get("added_hours") or 0.0, "mine": covers(b["plant_code"])})
    return render_template_string(PANEL, ready=ready, may=any(covers(pl) for pl in p["plants"]), choices=choices, held=held,
                                  periods=purchasing_plan.periods(p)["plan"], owner=reads.fact_preparer(FACT) or {}, scope=scope, plants=plants,
                                  back=request.full_path.rstrip("?"), per=per, q0=lambda x: "" if x is None else f"{x:,.0f}")


PAGE = """<h1 title="The bills of materials the Plan's products are made on, where an approved alternate is in use in place of the primary bill. They come into the Plan with purchasing's snapshot; the requirement, the balances and the cost of a case are worked from them.">Bills in use<small>{{ version|plan }}{{ ' · ' ~ where if where }}</small></h1>
{% if not ready %}<p class="muted">The bills are not in this warehouse yet — they arrive with its next full run.</p>
{% elif not rows %}<p class="muted">Every product is made on its primary bill in {{ version|plan }}{{ ' at ' ~ where if where }}.</p>
{% else %}<div class="make"><div>
<div class="card lead"><h2>Alternate bills in use<span class="count">{{ rows|length }}</span></h2>
<div class="scroll"><table><thead><tr><th>Product</th><th>Plant</th><th>Periods</th><th>Bill</th><th>Line</th><th class="n">Cases</th><th class="n">Line hours</th><th class="n">Hours added</th></tr></thead><tbody>
{% for r in rows %}<tr><td>{{ r.name }}</td><td>{{ plants.get(r.plant_code, r.plant_code) }}</td><td>{{ per(r.periods[0]) }} – {{ per(r.periods[-1]) }}</td><td>{{ r.bill_name }}</td><td class="small">{{ lines.get(r.line_code, r.line_code or '') }}</td>
<td class="n">{{ q0(r.cases) }}</td><td class="n">{{ q0(r.line_hours) }}</td><td class="n">{{ q0(r.added_hours) }}{% if r.line_hours %} <span class="small muted">+{{ '%.0f' % (100 * r.added_hours / r.line_hours) }}%</span>{% endif %}</td></tr>{% endfor %}
</tbody></table></div>
<p class="hint">Chosen by {{ owner.type_name or 'nobody yet' }} in a purchasing plan and sent with it. The hours a bill adds are counted with the product's hours on its line.</p></div>
</div><div class="stands quiet">
<h2 title="Pallet positions at each period's peak in the stores the alternate materials are kept in, against the store's own positions.">Stores the alternates take<span class="count">peak / own positions</span></h2>
{% if stores %}<div class="scroll"><table><thead><tr><th>Store</th>{% for x in store_periods %}<th class="n">{{ per(x) }}</th>{% endfor %}</tr></thead><tbody>
{% for s in stores %}<tr><td>{{ plants.get(s.node, s.node) }} · {{ s.cls }}{% if s.own %} · {{ q0(s.own) }}{% endif %}</td>{% for x in store_periods %}{% set v = s.by.get(x) %}<td class="n{{ ' over' if v is not none and s.own and v > s.own }}">{{ q0(v) if v else '' }}</td>{% endfor %}</tr>{% endfor %}
</tbody></table></div>{% else %}<p class="muted">The alternate materials take no declared store.</p>{% endif %}
</div></div>{% endif %}"""


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    from . import reads

    @bp.get("/supply/bills")
    def bills_in_use():
        try:
            c = ctx_fn(); who = who_fn()
            version = c.get("version") or reads.default_version()
            plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
            ready = _ready()
            rows, stores, store_periods, mine = [], [], [], set()
            if ready:
                sites = q("select distinct site from dims.planning_authority where person = ? and fact = ?", who, FACT)
                mine = set() if not sites or any(s["site"] is None for s in sites) else {s["site"] for s in sites}
                names = {r["material_code"]: r["material_name"] for r in q("select material_code, material_name from dims.dim_material")}
                eff = [r for r in q(f"select * from ({B.effects_sql(lambda t: t)}) where version_id = ?", version) if not mine or r["plant_code"] in mine]
                rows = [{**s, "name": names.get(s["material_code"], s["material_code"])} for s in _summary(eff)]
                used = q("""select distinct b.plant_code, a.storage_class from dims.ref_bom b join dims.ref_storage_attribute a on a.item_kind = 'input' and a.item_code = b.component_material
                            join dims.ref_bill h on h.plant_code = b.plant_code and h.parent_material = b.parent_material and h.bill_code = b.bill_code and not h.is_primary""")
                want = {(u["plant_code"], u["storage_class"]) for u in used if u["plant_code"] in {r["plant_code"] for r in rows}}
                by: dict = {}
                for s in q("select node_code, storage_class, period, peak_pallets, own_pallets from plan.storage_load where version_id = ? order by period", version):
                    if (s["node_code"], s["storage_class"]) in want:
                        x = by.setdefault((s["node_code"], s["storage_class"]), {"node": s["node_code"], "cls": s["storage_class"], "own": s["own_pallets"], "by": {}})
                        x["by"][s["period"]] = s["peak_pallets"]
                stores = list(by.values())
                store_periods = sorted({p for s in stores for p in s["by"]})
            lines = {r["line_code"]: r["line_name"] for r in q("select line_code, line_name from dims.dim_line")}
            return page(PAGE, title="Bills in use", active="bills", version=version, rows=rows, stores=stores, store_periods=store_periods, ready=ready,
                        plants=plants, lines=lines, where=", ".join(plants.get(x, x) for x in sorted(mine)), owner=reads.fact_preparer(FACT) or {},
                        per=per, q0=lambda x: "" if x is None else f"{x:,.0f}")
        except Busy as e:
            return busy("Bills in use", e)

    def _plan(who: str) -> dict | None:
        p = purchasing_plan.plan(ctx_fn().get("purchasing"))
        return p if p and p["owner"] == who else None

    def _back(anchor: str) -> str:
        b = request.form.get("back") or ""
        return b if b.startswith("/") and not b.startswith("//") else url_for("plan.material_purchases") + anchor

    @bp.post("/purchasing/balance/bill")
    def bill_hold():
        """Approved alternates held in use in the planner's own plan, for products at a plant from one period to another."""
        f = request.form; who = who_fn()
        try:
            p = _plan(who)
            scope = reads.prepares(who, FACT)
            owner = reads.fact_preparer(FACT) or {}
        except Busy as e:
            return busy("Material balance", e)
        alts = {(a["parent_material"], a["plant_code"], a["bill_code"]) for a in purchasing_plan.alternates(p)} if p else set()
        picked = [tuple(x.split("~")) for x in f.getlist("product") if x.count("~") == 2]
        start, end = f.get("from") or "", f.get("to") or ""
        ps = purchasing_plan.periods(p)["plan"] if p else []
        bad = [f"{m} at {pl} on {bc}: not an approved alternate of the product at the plant in this plan's bills" for m, pl, bc in picked if (m, pl, bc) not in alts]
        away = sorted({pl for _, pl, _ in picked if not (scope and ("ALL" in scope or pl in scope))})
        checks = [{"check": "who chooses the bill in use", "ok": bool(scope) and not away,
                   "says": (f"{who} prepares bills in use" if scope else f"chosen by {owner.get('type_name') or 'nobody yet'} — set under Admin → Planning roles")
                           + (f"; not at {', '.join(away)}" if away else "")},
                  {"check": "a plan of yours", "ok": bool(p), "says": p["name"] if p else "no plan of yours is chosen"},
                  {"check": "products on an approved alternate", "ok": bool(picked) and not bad, "says": "; ".join(bad) if bad else f"{len(picked)} product{'s' if len(picked) != 1 else ''}" if picked else "no product chosen"},
                  {"check": "periods of the plan", "ok": start in ps and end in ps and start <= end, "says": f"{per(start)} to {per(end)}" if start in ps and end in ps and start <= end else "a from and a to among the plan's periods, in order"},
                  {"check": "one bill a product and plant", "ok": len({(m, pl) for m, pl, _ in picked}) == len(picked), "says": "each product once" if len({(m, pl) for m, pl, _ in picked}) == len(picked) else "a product chosen on two bills at once"}]
        placed = receipts.judge(checks)
        if placed:
            for (pl, bc), group in _by_bill(picked).items():
                purchasing_plan.hold_bill(p["id"], group, pl, start, end, bc, (f.get("reason") or "").strip(), who)
        session.last = receipts.write("bill.hold", who, f"{len(picked)} products", checks, placed)
        session.say(f"{len(picked)} product{'s' if len(picked) != 1 else ''} on the bill chosen, {per(start)} to {per(end)}, in {p['name']} — the balance has moved; push it from My plans to put it into the main plan"
                    if placed else "refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), placed)
        return redirect(_back("#bills"))

    @bp.post("/purchasing/balance/bill/drop")
    def bill_drop():
        who = who_fn()
        try:
            p = _plan(who)
            scope = reads.prepares(who, FACT)
        except Busy as e:
            return busy("Material balance", e)
        k = tuple((request.form.get("bill") or "").split("|"))
        if p and len(k) == 4 and scope and ("ALL" in scope or k[1] in scope):
            purchasing_plan.drop_bill(p["id"], k)
            session.say(f"back on the primary bill in {p['name']} — the balance has moved", True)
        return redirect(_back("#bills"))


def _by_bill(picked: list[tuple[str, str, str]]) -> dict[tuple[str, str], list[str]]:
    out: dict = {}
    for m, pl, bc in picked:
        out.setdefault((pl, bc), []).append(m)
    return out
