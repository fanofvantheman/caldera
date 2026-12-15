"""Transfers between plants, logistics' side (ambiguity #288, #292): every transfer of a purchasing plan, one row each,
read — the transfer itself is the central materials planner's, typed on the Material balance — and beside each its
freight, which is logistics' own figure: one amount a transfer, kept with the plan beside its transfers, carried with
them when the plan is sent into an IBP plan and booked there, once published, to 6510 Freight between plants in the
logistics cost centre (plan.transfer_freight → the opex schedule). The lanes between the plants are read against what
is planned on them, period by period: over capacity is said, never refused. A transfer still arrives in the period it
leaves. Receiving reads nothing new.

Logistics reads the plans that hold transfers, whoever keeps them, one at a time (#292). Whoever prepares the fact
`transfer_freight` keeps the freight here; everyone else who opens the page reads it.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

from chassis import receipts
from chassis.warehouse import Busy, q
from flask import redirect, request, url_for

from . import purchasing_plan

FACT = "transfer_freight"
TONNES = {"t": 1.0, "kg": 0.001}                  # a lane's capacity is read only for materials kept by weight (#292)

# the receipt of the last act, under the act (as the register pages carry it)
RECEIPT_UNDER = """{% if last %}<h2 style="margin-top:1.2rem">Receipt</h2><table><thead><tr><th>Check</th><th></th><th>Says</th></tr></thead><tbody>
{% for c in last.checks %}<tr><td>{{ c.check }}</td><td class="{{ 'ok' if c.ok else 'no' }}">{{ '✓' if c.ok else ('!' if c.flag else '✕') }}</td><td>{{ c.says }}</td></tr>{% endfor %}</tbody></table>{% endif %}"""

PAGE = """<h1 title="{% if may %}You keep the freight on transfers between plants: one amount a transfer, the whole of it. It goes into the IBP plan with the transfers when the plan is pushed, and is booked there once published, as freight between plants in Logistics.{% else %}You read the freight on transfers between plants; it is kept by {{ owner.type_name or 'nobody yet' }}.{% endif %}">Transfers</h1>
{% if not may %}<p class="hint">Freight is kept by {{ owner.type_name or 'nobody yet' }} — ask them for a change. The transfers themselves are typed on the Material balance.</p>{% endif %}
{% if not plans %}<p class="muted">No purchasing plan holds a transfer between plants yet. A transfer is typed on the Material balance of a purchasing plan.</p>{% else %}
<form class="inline" method="get" action="{{ url_for('plan.transfers') }}"><label class="field">purchasing plan<select name="plan" onchange="this.form.submit()">{% for x in plans %}<option value="{{ x.id }}"{{ ' selected' if x.id == p.id }}>{{ x.name }} · {{ x.owner }}</option>{% endfor %}</select></label></form>
<div class="make"><div>
<form class="card lead" method="post" action="{{ url_for('plan.transfer_freight_save') }}"><input type="hidden" name="plan" value="{{ p.id }}"><h2>Freight on each transfer<span class="count">{{ rows|length }} transfer{{ '' if rows|length == 1 else 's' }} · {{ money(total) }} kept</span></h2>
<div class="scroll"><table><thead><tr><th>Material</th><th>From</th><th>To</th><th>Period</th><th class="n">Quantity</th><th class="n" title="The whole amount for the transfer, in dollars. Leave it empty for none.">Freight, $</th><th class="n">a unit</th><th>Kept by</th></tr></thead><tbody>
{% for r in rows %}<tr{% if not r.in_balance %} class="retired" title="Not in the plan's balance: both plants must hold the material and have their consumption received"{% endif %}><td>{{ r.name }}</td><td>{{ r.from_name }}</td><td>{{ r.to_name }}</td><td>{{ r.period }}</td><td class="n">{{ q0(r.quantity) }} {{ r.uom }}</td>
<td class="n">{% if may %}<input class="cell" name="f|{{ r.key }}" value="{{ '' if r.freight is none else ('%g' % r.freight) }}" inputmode="decimal" size="9" placeholder="none">{% else %}{{ '' if r.freight is none else money(r.freight) }}{% endif %}</td>
<td class="n small muted">{{ '' if not r.freight or not r.quantity else ('$%.2f' % (r.freight / r.quantity)) }}</td><td class="small muted">{{ r.kept_by or '' }}</td></tr>{% endfor %}
</tbody></table></div>
{% if may %}<div class="actions"><button class="primary">Keep</button><span class="hint">by {{ who }}, with the plan — sent into an IBP plan with its transfers</span></div>{% endif %}</form>
""" + "{RECEIPT}" + """</div><div class="stands quiet">
<h2 title="A declared assumption: what each lane can carry in a period. No loads or carriers are planned here.">Lanes between the plants<span class="count">{{ lanes|length }} · tonnes a period</span></h2>
{% if lanes %}<div class="scroll"><table><thead><tr><th>Lane</th>{% for x in periods %}<th class="n">{{ x }}</th>{% endfor %}</tr></thead><tbody>
{% for l in lanes %}<tr><td title="{{ l.note }}">{{ l.from_name }} to {{ l.to_name }} · {{ l.mode }} · {{ q0(l.capacity_tonnes) }} t</td>{% for x in periods %}{% set t = l.by.get(x) %}<td class="n{{ ' over' if t and t > l.capacity_tonnes }}"{% if t and t > l.capacity_tonnes %} title="over the lane's {{ q0(l.capacity_tonnes) }} t by {{ q0(t - l.capacity_tonnes) }} t"{% endif %}>{{ q0(t) if t else '' }}{% if t and t > l.capacity_tonnes %} <span class="state">over</span>{% endif %}</td>{% endfor %}</tr>{% endfor %}
</tbody></table></div>{% else %}<p class="muted">No lane between the plants is declared.</p>{% endif %}
{% if uncounted %}<p class="hint">Not counted against a lane, kept in a unit that is not a weight: {{ uncounted|join(', ') }}.</p>{% endif %}
<p class="hint">A transfer arrives in the period it leaves. Its value does not change by moving; freight is a cost of the period, booked as freight between plants in Logistics.</p>
</div></div>{% endif %}"""


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    from . import reads
    body = PAGE.replace("{RECEIPT}", RECEIPT_UNDER)

    def chosen(pid: str | None) -> tuple[list[dict], dict | None]:
        plans = purchasing_plan.with_transfers()
        return plans, next((x for x in plans if x["id"] == pid), plans[0] if plans else None)

    @bp.get("/transfers")
    def transfers():
        try:
            who = who_fn()
            plans, p = chosen(request.args.get("plan"))
            names = {r["material_code"]: r for r in q("select material_code, material_name, base_uom from dims.dim_input_material")}
            plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
            try:
                lanes = q("select * from dims.ref_plant_lane order by from_plant, to_plant")
            except Exception:                         # the lanes' model not yet built in this warehouse
                lanes = []
            rows, by_lane, uncounted, periods = [], {}, set(), []
            if p:
                fr = purchasing_plan.freight(p["id"])
                for t in purchasing_plan.transfers(p["id"]):
                    k = purchasing_plan.transfer_key(t); nm = names.get(t["input_code"]) or {}; u = nm.get("base_uom") or ""
                    f = fr.get(k) or {}
                    rows.append({**t, "key": "~".join(k), "name": nm.get("material_name") or t["input_code"], "uom": u,
                                 "from_name": plants.get(t["from_plant"], t["from_plant"]), "to_name": plants.get(t["to_plant"], t["to_plant"]),
                                 "freight": f.get("amount"), "kept_by": f.get("entered_by"), "in_balance": purchasing_plan.applies(p, t)})
                    if u in TONNES:
                        lane = by_lane.setdefault((t["from_plant"], t["to_plant"]), {})
                        lane[t["period"]] = lane.get(t["period"], 0.0) + (t["quantity"] or 0.0) * TONNES[u]
                    else:
                        uncounted.add(nm.get("material_name") or t["input_code"])
                periods = sorted({r["period"] for r in rows})
            shown = [{**l, "from_name": plants.get(l["from_plant"], l["from_plant"]), "to_name": plants.get(l["to_plant"], l["to_plant"]),
                      "by": by_lane.get((l["from_plant"], l["to_plant"]), {})} for l in lanes]
            return page(body, title="Transfers", active="transfers", plans=plans, p=p, rows=rows, lanes=shown, periods=periods,
                        uncounted=sorted(uncounted), total=sum(r["freight"] or 0 for r in rows if r["freight"]), may=bool(reads.prepares(who, FACT)),
                        owner=reads.fact_preparer(FACT) or {}, last=session.last,
                        q0=lambda x: "" if x is None else f"{x:,.0f}", money=lambda x: f"${x:,.0f}")
        except Busy as e:
            return busy("Transfers", e)

    @bp.post("/transfers/freight")
    def transfer_freight_save():
        """Logistics keeps the freight on the plan's transfers: every amount in the table, in one act."""
        f = request.form; who = who_fn()
        try:
            plans, p = chosen(f.get("plan"))
            may = bool(reads.prepares(who, FACT))
            owner = reads.fact_preparer(FACT) or {}
        except Busy as e:
            return busy("Transfers", e)
        keys = {purchasing_plan.transfer_key(t) for t in purchasing_plan.transfers(p["id"])} if p and p["id"] == f.get("plan") else set()
        was = purchasing_plan.freight(p["id"]) if keys else {}
        amounts, bad = {}, []
        for name, raw in f.items():
            if not name.startswith("f|"):
                continue
            k = tuple(name[2:].split("~"))
            if k not in keys:
                continue
            raw = (raw or "").replace(",", "").replace("$", "").strip()
            try:
                x = float(raw) if raw else None
            except ValueError:
                bad.append(f"{k[0]} {k[1]} to {k[2]} in {k[3]}: not a number"); continue
            if x is not None and x < 0:
                bad.append(f"{k[0]} {k[1]} to {k[2]} in {k[3]}: below zero"); continue
            if x != (was.get(k) or {}).get("amount"):
                amounts[k] = x
        checks = [{"check": "who keeps freight", "ok": may, "says": f"{who} prepares freight on transfers" if may else f"kept by {owner.get('type_name') or 'nobody yet'} — set under Admin → Planning roles"},
                  {"check": "the plan", "ok": bool(keys), "says": p["name"] if keys else "no purchasing plan with these transfers"},
                  {"check": "amounts", "ok": not bad, "says": "; ".join(bad) if bad else f"{len(amounts)} changed" if amounts else "nothing changed"}]
        placed = receipts.judge(checks) and bool(amounts)
        if placed:
            purchasing_plan.set_freight(p["id"], amounts, who)
        session.last = receipts.write("transfers.freight", who, p["id"] if p else "", checks, placed)
        session.say(f"freight kept on {len(amounts)} transfer{'' if len(amounts) == 1 else 's'} — it goes with the plan's next push" if placed
                    else "freight not kept: " + "; ".join(c["says"] for c in checks if not c["ok"]) if not receipts.judge(checks) else "nothing changed", placed)
        return redirect(url_for("plan.transfers", plan=p["id"] if p else None))
