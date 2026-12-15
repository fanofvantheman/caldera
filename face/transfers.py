"""Transfers between plants, logistics' side (ambiguity #288, #292, #375): every transfer of a purchasing plan, one row each,
read — the transfer itself is the central materials planner's, typed on the Material balance — and beside each its
freight: worked, the pallets moved × the lane's rate in force (`calc.freight`), and an amount logistics may type over it
for one load, which stands; an emptied cell goes back to the worked amount. The typed amount is kept with the plan beside
its transfers, carried with them when the plan is sent into an IBP plan; there the run works the freight again and the
typed amount stands over it, booked, once published, to 6510 Freight between plants in the logistics cost centre
(plan.transfer_freight → the opex schedule). The lanes between the plants are read against what is planned on them,
period by period: over capacity is said, never refused; each lane's rate is dated, and changed in the table of lanes by
whoever prepares the fact `freight_rates`. A transfer still arrives in the period it leaves. Receiving reads nothing new.

Logistics reads the plans that hold transfers, whoever keeps them, one at a time (#292). Whoever prepares the fact
`transfer_freight` keeps the freight here; everyone else who opens the page reads it.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

from chassis import receipts
from chassis.warehouse import Busy, q
from flask import redirect, request, url_for

from . import purchasing_plan

FACT = "transfer_freight"
RATES = "freight_rates"                           # the rate on each lane (ambiguity #375 (a))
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
<div class="scroll"><table><thead><tr><th>Material</th><th>From</th><th>To</th><th>Period</th><th class="n">Quantity</th><th class="n" title="Whole pallets moved: the quantity over what of the material goes to a pallet position, rounded up.">Pallets</th><th class="n" title="The pallets moved × the lane's rate in force in the period.">Worked, $</th><th class="n" title="An amount for the whole transfer, typed over the worked one — a quote for one load. Leave it empty and the worked amount stands.">Typed, $</th><th>Stands</th><th class="n">a unit</th><th>Kept by</th></tr></thead><tbody>
{% for r in rows %}<tr{% if not r.in_balance %} class="retired" title="Not in the plan's balance: both plants must hold the material and have their consumption received"{% endif %}><td>{{ r.name }}</td><td>{{ r.from_name }}</td><td>{{ r.to_name }}</td><td>{{ r.period }}</td><td class="n">{{ q0(r.quantity) }} {{ r.uom }}</td>
<td class="n">{{ '' if r.pallets is none else q0(r.pallets) }}</td><td class="n{{ ' muted' if r.stands == 'typed' }}">{{ '' if r.worked is none else money(r.worked) }}</td>
<td class="n">{% if may %}<input class="cell" name="f|{{ r.key }}" value="{{ '' if r.typed is none else ('%g' % r.typed) }}" inputmode="decimal" size="9" placeholder="{{ 'worked' if r.worked is not none else 'none' }}">{% else %}{{ '' if r.typed is none else money(r.typed) }}{% endif %}</td>
<td class="small">{{ {'typed': 'typed', 'worked': 'worked'}.get(r.stands, 'none — no rate on the lane') }}</td>
<td class="n small muted">{{ '' if not r.freight or not r.quantity else ('$%.2f' % (r.freight / r.quantity)) }}</td><td class="small muted">{{ r.kept_by or '' }}</td></tr>{% endfor %}
</tbody></table></div>
{% if may %}<div class="actions"><button class="primary">Keep</button><span class="hint">by {{ who }}, with the plan — sent into an IBP plan with its transfers; an emptied cell goes back to the worked amount</span></div>{% endif %}</form>
""" + "{RECEIPT}" + """</div><div class="stands quiet">
<form method="post" action="{{ url_for('plan.transfer_rates_save') }}"><input type="hidden" name="plan" value="{{ p.id }}">
<h2 title="A declared assumption: what each lane can carry in a period, and its freight rate, dated. No loads or carriers are planned here.">Lanes between the plants<span class="count">{{ lanes|length }} · tonnes a period</span></h2>
{% if lanes %}<div class="scroll"><table><thead><tr><th>Lane</th><th class="n" title="The rate in force at the plan's first transfer period, and the period it runs from.">$ a pallet</th>{% if may_rate %}<th title="A new rate, from a period: it stands from then until a later one.">New rate · from</th>{% endif %}{% for x in periods %}<th class="n">{{ x }}</th>{% endfor %}</tr></thead><tbody>
{% for l in lanes %}<tr><td title="{{ l.note }}">{{ l.from_name }} to {{ l.to_name }} · {{ l.mode }} · {{ q0(l.capacity_tonnes) }} t</td>
<td class="n" title="{% for r in l.rates %}${{ '%g' % r.rate_per_pallet }} from {{ r.rate_from }}{{ '; ' if not loop.last }}{% endfor %}">{% if l.rate %}${{ '%g' % l.rate.rate_per_pallet }} <span class="small muted">from {{ l.rate.rate_from }}</span>{% else %}<span class="muted">none</span>{% endif %}</td>
{% if may_rate %}<td class="small"><input class="cell" name="r|{{ l.from_plant }}~{{ l.to_plant }}" inputmode="decimal" size="6" placeholder="$"> <input class="cell" name="p|{{ l.from_plant }}~{{ l.to_plant }}" size="7" placeholder="{{ periods[0] if periods else 'period' }}"></td>{% endif %}
{% for x in periods %}{% set t = l.by.get(x) %}<td class="n{{ ' over' if t and t > l.capacity_tonnes }}"{% if t and t > l.capacity_tonnes %} title="over the lane's {{ q0(l.capacity_tonnes) }} t by {{ q0(t - l.capacity_tonnes) }} t"{% endif %}>{{ q0(t) if t else '' }}{% if t and t > l.capacity_tonnes %} <span class="state">over</span>{% endif %}</td>{% endfor %}</tr>{% endfor %}
</tbody></table></div>{% if may_rate %}<div class="actions"><button>Set the rates</button><span class="hint">by {{ who }} — in the plan after the next run</span></div>{% endif %}{% else %}<p class="muted">No lane between the plants is declared.</p>{% endif %}</form>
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
                for k, t in purchasing_plan.freight_worked(p["id"]).items():
                    nm = names.get(t["input_code"]) or {}; u = nm.get("base_uom") or ""
                    rows.append({**t, "key": "~".join(k), "name": nm.get("material_name") or t["input_code"], "uom": u,
                                 "from_name": plants.get(t["from_plant"], t["from_plant"]), "to_name": plants.get(t["to_plant"], t["to_plant"]),
                                 "freight": t["amount"], "kept_by": t["entered_by"] if t["stands"] == "typed" else None, "in_balance": purchasing_plan.applies(p, t)})
                    if u in TONNES:
                        lane = by_lane.setdefault((t["from_plant"], t["to_plant"]), {})
                        lane[t["period"]] = lane.get(t["period"], 0.0) + (t["quantity"] or 0.0) * TONNES[u]
                    else:
                        uncounted.add(nm.get("material_name") or t["input_code"])
                periods = sorted({r["period"] for r in rows})
            try:
                rates = q("select * from dims.reg_freight_rate order by rate_from")
            except Exception:                         # the rates' register not yet built in this warehouse
                rates = []
            first = periods[0] if periods else "9999"
            shown = []
            for l in lanes:
                mine = [r for r in rates if r["from_plant"] == l["from_plant"] and r["to_plant"] == l["to_plant"]]
                now = [r for r in mine if r["rate_from"] <= first]
                shown.append({**l, "from_name": plants.get(l["from_plant"], l["from_plant"]), "to_name": plants.get(l["to_plant"], l["to_plant"]),
                              "by": by_lane.get((l["from_plant"], l["to_plant"]), {}), "rates": mine, "rate": now[-1] if now else (mine[0] if mine else None)})
            return page(body, title="Transfers", active="transfers", plans=plans, p=p, rows=rows, lanes=shown, periods=periods,
                        uncounted=sorted(uncounted), total=sum(r["freight"] or 0 for r in rows if r["freight"]), may=bool(reads.prepares(who, FACT)), may_rate=bool(reads.prepares(who, RATES)),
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

    @bp.post("/transfers/rates")
    def transfer_rates_save():
        """The freight rate on a lane between the plants, from a period (ambiguity #375 (c)): placed in the landing by whoever
        prepares `freight_rates`, one act for every lane changed, in the plan after the next run."""
        import datetime as dt
        f = request.form; who = who_fn()
        try:
            may = bool(reads.prepares(who, RATES))
            owner = reads.fact_preparer(RATES) or {}
            lanes = {(l["from_plant"], l["to_plant"]) for l in q("select from_plant, to_plant from dims.ref_plant_lane")}
            known = {r["period"] for r in q("select period from dims.dim_period")}
        except Busy as e:
            return busy("Transfers", e)
        rows, bad = [], []
        for name, raw in f.items():
            if not name.startswith("r|") or not (raw or "").strip():
                continue
            lane = tuple(name[2:].split("~"))
            at = (f.get("p|" + name[2:]) or "").strip().upper()
            raw = raw.replace(",", "").replace("$", "").strip()
            try:
                x = float(raw)
            except ValueError:
                bad.append(f"{' to '.join(lane)}: not a number"); continue
            if lane not in lanes:
                bad.append(f"{' to '.join(lane)}: not a lane between the plants"); continue
            if x < 0:
                bad.append(f"{' to '.join(lane)}: below zero"); continue
            if at not in known:
                bad.append(f"{' to '.join(lane)}: from {at or 'no period'} — not a period"); continue
            rows.append({"from_plant": lane[0], "to_plant": lane[1], "rate_from": at, "rate_per_pallet": x, "set_by": who,
                         "set_on": dt.datetime.now().isoformat(timespec="seconds")})
        checks = [{"check": "who sets the rates", "ok": may, "says": f"{who} prepares freight rates between plants" if may else f"kept by {owner.get('type_name') or 'nobody yet'} — set under Admin → Planning roles"},
                  {"check": "rates", "ok": not bad and bool(rows), "says": "; ".join(bad) if bad else f"{len(rows)} set" if rows else "no rate typed"}]
        placed = receipts.judge(checks)
        if placed:
            purchasing_plan.FREIGHT_RATES.place(rows, who)
        session.last = receipts.write("transfers.rates", who, ", ".join(f"{r['from_plant']}-{r['to_plant']}" for r in rows), checks, placed)
        session.say(f"rate set on {len(rows)} lane{'' if len(rows) == 1 else 's'} — in the plan after the next run" if placed
                    else "rates not set: " + "; ".join(c["says"] for c in checks if not c["ok"]), placed)
        return redirect(url_for("plan.transfers", plan=f.get("plan") or None))
