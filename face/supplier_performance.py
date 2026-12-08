"""Supplier performance under Materials (ambiguity #301, #305; CH's lines of 2026-12-08 and the mock): read only — one line
a supplier or grower with how its orders and its estimates have held up, and behind the line chosen its orders or last
season's fields, and what that says about its source. It reads the due dates planning has kept for each order (the open
orders, #303 (e)) and the dated estimates on each field (#304 (d)) against what was delivered. It is the evidence a person
reads before trusting a lead time or an estimate; nothing here moves a plan.

  on time            delivered on or before the date first promised — the first due date planning saw
  days late          delivered less the date first promised, over the late orders
  date moved         the share of orders whose date changed, and how often
  in full            delivered over ordered
  of first estimate  for a grower: delivered over the first estimate of the season, and over the last
  contract take      what a contract's delivered orders came to in the last whole fiscal year the history covers, against
                     that year's minimum and maximum
  lead time run      the median from placed to delivered, in periods, beside the source's declared one

Material, plant and season are three filters, each its own."""
from __future__ import annotations

import datetime as dt
import statistics

from chassis.warehouse import Busy, q
from flask import request, url_for
from markupsafe import escape

PAGE = """<h1 title="How each supplier's orders and each grower's estimates have held up against what was delivered, over the history held. Read only: it is the evidence for a source's lead time and for how far an estimate can be trusted, and changes nothing.">Supplier performance<small>{{ span }}</small></h1>
<form class="pickers" method="get" action="{{ url_for('plan.supplier_performance') }}">
<label class="field small">Material <select name="material" onchange="this.form.submit()"><option value="">All</option>{% for c, n in materials %}<option value="{{ c }}"{{ ' selected' if c == mat }}>{{ n }}</option>{% endfor %}</select></label>
<label class="field small">Plant <select name="plant" onchange="this.form.submit()"><option value="">All</option>{% for c, n in plants %}<option value="{{ c }}"{{ ' selected' if c == plant }}>{{ n }}</option>{% endfor %}</select></label>
<label class="field small">Season <select name="season" onchange="this.form.submit()"><option value="">All held</option>{% for y in seasons %}<option value="{{ y }}"{{ ' selected' if y|string == season }}>FY{{ y }}</option>{% endfor %}</select></label>
{% if pick %}<input type="hidden" name="pick" value="{{ pick }}">{% endif %}<noscript><button class="act">Show</button></noscript></form>
<div class="scroll"><table class="bal"><thead><tr><th>Supplier</th><th>Kind</th><th class="n">Orders</th><th class="n">On time</th><th class="n">Days late</th><th class="n">Date moved</th><th class="n">In full</th><th class="n">Of first estimate</th><th>Contract take</th></tr></thead><tbody>
{% for s in lines %}<tr class="pick{{ ' chosen' if s.name == pick }}"><td><a class="rowpick" href="{{ here(pick=None if s.name == pick else s.name) }}"><span class="caret">{{ '▾' if s.name == pick else '▸' }}</span>{{ s.name }}</a></td><td class="small">{{ s.kind }}</td>
<td class="n">{{ s.n or '–' }}</td><td class="n{{ ' poor' if s.ontime is not none and s.ontime < 90 }}">{{ pc(s.ontime) }}</td><td class="n">{{ s.days if s.days is not none else '–' }}</td><td class="n">{{ pc(s.moved) }}</td>
<td class="n{{ ' poor' if s.full is not none and s.full < 90 }}">{{ pc(s.full) }}</td><td class="n{{ ' poor' if s.est is not none and s.est < 90 }}">{{ pc(s.est) }}</td><td class="small{{ ' poor' if s.bad }}">{{ s.take }}</td></tr>
{% else %}<tr><td colspan="9" class="muted">Nothing delivered in the history held for these filters.</td></tr>{% endfor %}</tbody></table></div>
<p class="small muted legendline"><b class="poorm">90%</b> under 90% · on time is against the date first promised, the one the ERP no longer keeps</p>
<div class="behind">{{ behind|safe }}</div>
<style>.pickers{display:flex;gap:1.2rem;align-items:end;flex-wrap:wrap;margin:0 0 1rem}.pickers select{font:inherit;padding:.25rem .5rem}
table.bal{width:100%}table.bal td.n,table.bal th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}table.bal tr.chosen td{background:var(--soft)}
table.bal tr.chosen td:first-child{box-shadow:inset 3px 0 0 var(--ink)}.caret{display:inline-block;width:1rem;color:var(--muted)}a.rowpick{color:inherit;text-decoration:none}
td.poor,b.poorm{font-weight:700;box-shadow:inset 0 -2px 0 var(--ink)}.behind{border:1px solid var(--ink);border-radius:var(--radius-s,.4rem);padding:1rem 1.2rem 1.1rem;margin-top:1.1rem;background:var(--panel)}
.behind h2{margin:0 0 .2rem}.behind .hint{margin:.1rem 0 .8rem}</style>"""


def _d(x) -> dt.date | None:
    try:
        return x if isinstance(x, dt.date) else dt.date.fromisoformat(str(x)[:10])
    except ValueError:
        return None


def _pc(x) -> str:
    return "–" if x is None else f"{x:.0f}%"


def _q0(x) -> str:
    return "–" if x is None else f"{x:,.0f}"


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:

    def read(mat: str, plant: str, season: str):
        cal = q("select period, fiscal_year, period_start, period_end from dims.dim_period order by period")
        fy_of = lambda d: next((c["fiscal_year"] for c in cal if d and c["period_start"] <= d <= c["period_end"]), None)
        rows = q("select * from dims.ref_open_order order by order_no, line_no, seen_on")
        orders: dict = {}
        for r in rows:
            orders.setdefault((r["order_no"], r["line_no"]), []).append(r)
        names = {r["material_code"]: r["material_name"] for r in q("select material_code, material_name from dims.dim_input_material")}
        nodes = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
        src = {r["contract_code"]: r for r in q("select * from dims.supply_contract")}
        done = []
        for k, h in orders.items():
            last = h[-1]
            if not last.get("delivered_on"):
                continue
            first = _d(h[0]["due_date"]); got = _d(last["delivered_on"]); placed = _d(last.get("ordered_on"))
            done.append({"order_no": k[0], "supplier": last.get("supplier") or "", "source_code": last.get("source_code"), "input_code": last["input_code"],
                         "plant_code": last["plant_code"], "first": first, "delivered_on": got, "late": max(0, (got - first).days) if got and first else 0,
                         "moved": len(h) - 1, "ordered": float(last["quantity"] or 0.0), "delivered": float(last.get("delivered_quantity") or 0.0),
                         "placed": placed, "fy": fy_of(got)})
        fields = q("select * from dims.contract_element")
        est = q("select * from plan.supply_estimate order by element_code, recorded_on, entered_at")
        intake = q("select * from dims.ref_crop_intake")
        seasons = sorted({o["fy"] for o in done if o["fy"]} | {r["fiscal_year"] for r in intake})
        keep = lambda i, pl, fy: (not mat or i == mat) and (not plant or pl == plant) and (not season or str(fy) == season)
        lines: dict = {}
        for o in done:
            if keep(o["input_code"], o["plant_code"], o["fy"]):
                lines.setdefault(o["supplier"], {"name": o["supplier"], "kind": "Supplier", "o": [], "f": []})["o"].append(o)
        by_el = {f["element_code"]: f for f in fields}
        for r in intake:
            f = by_el.get(r["element_code"])
            if not f or not keep(f["input_code"], f["plant_code"], r["fiscal_year"]):
                continue
            # the season's estimates: those recorded in the fiscal year its intake falls in (#305 (b))
            season_est = [e for e in est if e["element_code"] == r["element_code"] and fy_of(_d(e["recorded_on"])) == r["fiscal_year"]]
            lines.setdefault(f.get("supplier") or f["contract_code"], {"name": f.get("supplier") or f["contract_code"], "kind": "Grower", "o": [], "f": []})["f"].append(
                {**f, "fy": r["fiscal_year"], "delivered": float(r["delivered_quantity"] or 0.0),
                 "first_est": float(season_est[0]["quantity"]) if season_est else None, "last_est": float(season_est[-1]["quantity"]) if season_est else None})
        out = []
        for s in lines.values():
            o, f = s["o"], s["f"]
            late = [x for x in o if x["late"] > 0]
            m = {**s, "n": len(o), "ontime": 100.0 * (len(o) - len(late)) / len(o) if o else None, "days": round(sum(x["late"] for x in late) / len(late)) if late else None,
                 "moved": 100.0 * sum(1 for x in o if x["moved"]) / len(o) if o else None,
                 "full": 100.0 * sum(x["delivered"] for x in o) / sum(x["ordered"] for x in o) if o and sum(x["ordered"] for x in o) else None,
                 "est": 100.0 * sum(x["delivered"] for x in f) / sum(x["first_est"] for x in f if x["first_est"]) if f and any(x["first_est"] for x in f) else None,
                 "take": "–", "bad": False, "sources": {}}
            for code in sorted({x["source_code"] for x in o if x["source_code"]}):
                c = src.get(code) or {}
                mine = [x for x in o if x["source_code"] == code]
                fys = sorted({x["fy"] for x in mine if x["fy"]})
                whole = [y for y in fys if sum(1 for cc in cal if cc["fiscal_year"] == y and cc["period_end"] <= max(x["delivered_on"] for x in mine)) >= 12]
                run = [x for x in mine if x["placed"] and x["delivered_on"]]
                lead_run = statistics.median([(x["delivered_on"] - x["placed"]).days / 28.0 for x in run]) if run else None
                take, bad = "no whole year held", False
                if whole and c.get("minimum_quantity") is not None:
                    y = whole[-1]; t = sum(x["delivered"] for x in mine if x["fy"] == y)
                    lo, hi = float(c.get("minimum_quantity") or 0), float(c.get("maximum_quantity") or 0)
                    take = f"FY{y}: {_q0(t)} — " + (f"{_q0(lo - t)} under the minimum" if t < lo else f"{_q0(t - hi)} over the maximum" if hi and t > hi else "within its limits")
                    bad = t < lo or bool(hi and t > hi)
                m["sources"][code] = {"name": c.get("contract_name") or code, "lead": c.get("lead_periods"), "lead_run": lead_run, "take": take, "min": c.get("minimum_quantity"), "max": c.get("maximum_quantity")}
                m["take"], m["bad"] = take, bad
            if f:
                ct = sum(float(x["contracted_quantity"] or 0) for x in f)
                m["take"] = f"{100 * sum(x['delivered'] for x in f) / ct:.0f}% of contract" if ct else "–"
                m["bad"] = bool(ct) and sum(x["delivered"] for x in f) < 0.9 * ct
            out.append(m)
        span_d = [x["delivered_on"] for x in done]
        span = (f"orders delivered {min(span_d):%d %b %Y} to {max(span_d):%d %b %Y}" if span_d else "no orders delivered held") + \
               (f" · last season's fields, FY{max(r['fiscal_year'] for r in intake)}" if intake else "")
        mats = sorted({(x["input_code"], names.get(x["input_code"], x["input_code"])) for x in done} | {(f["input_code"], names.get(f["input_code"], f["input_code"])) for f in fields}, key=lambda x: x[1])
        pls = sorted({(x["plant_code"], nodes.get(x["plant_code"], x["plant_code"])) for x in done} | {(f["plant_code"], nodes.get(f["plant_code"], f["plant_code"])) for f in fields}, key=lambda x: x[1])
        return sorted(out, key=lambda m: (m["kind"] != "Supplier", m["name"])), span, mats, pls, seasons, names, nodes

    def behind(m: dict | None, names: dict, nodes: dict) -> str:
        if not m:
            return '<h2>Nothing selected</h2><p class="hint">Click a supplier or a grower to see what its figures are made of.</p>'
        h = f'<h2>Behind: {escape(m["name"])}<span class="count">{escape(m["kind"].lower())}</span></h2>'
        if m["o"]:
            body = "".join(f"<tr><td>{escape(x['order_no'])}</td><td>{escape(names.get(x['input_code'], x['input_code']))}</td><td>{escape(nodes.get(x['plant_code'], x['plant_code']))}</td>"
                           f"<td>{x['first']:%d %b %Y}</td><td>{x['delivered_on']:%d %b %Y}</td><td class='n{' poor' if x['late'] else ''}'>{x['late'] or '–'}</td><td class='n'>{x['moved'] or '–'}</td>"
                           f"<td class='n'>{_q0(x['ordered'])}</td><td class='n{' poor' if x['delivered'] < 0.9 * x['ordered'] else ''}'>{_q0(x['delivered'])}</td></tr>"
                           for x in sorted(m["o"], key=lambda x: x["first"]))
            h += ('<p class="hint">Every order delivered in the history held. The date first promised is the first one planning saw; the ERP keeps only the last.</p>'
                  '<div class="scroll"><table class="bal"><thead><tr><th>Order</th><th>Material</th><th>Plant</th><th>First promised</th><th>Delivered</th><th class="n">Days late</th>'
                  f'<th class="n">Times the date moved</th><th class="n">Ordered</th><th class="n">Delivered</th></tr></thead><tbody>{body}</tbody></table></div>')
            for code, s in m["sources"].items():
                said = (f"its orders ran {s['lead_run']:.1f} periods from placed to delivered" if s["lead_run"] is not None else "no order says when it was placed")
                h += (f'<h3>What it means for {escape(s["name"])}</h3><p class="small">Lead time stated as {escape(str(s["lead"] or "none"))} period{"s" if str(s["lead"]) != "1" else ""}; {said}. '
                      + (f"{100 - m['ontime']:.0f}% of orders arrived after the date first promised, by {m['days']} days on average. " if m["ontime"] is not None and m["ontime"] < 100 and m["days"] is not None
                         else "Every order arrived when first promised. ")
                      + f"Take: {escape(s['take'])}. A lead time or a grade of certainty is still what the source says; this is the evidence for it.</p>")
        if m["f"]:
            body = "".join(f"<tr><td>{escape(x.get('element_name') or x['element_code'])}</td><td>{escape(nodes.get(x['plant_code'], x['plant_code']))}</td><td class='n'>{_q0(x['contracted_quantity'])}</td>"
                           f"<td class='n'>{_q0(x['first_est'])}</td><td class='n'>{_q0(x['last_est'])}</td><td class='n'>{_q0(x['delivered'])}</td>"
                           f"<td class='n{' poor' if x['first_est'] and x['delivered'] < 0.9 * x['first_est'] else ''}'>{_pc(100 * x['delivered'] / x['first_est'] if x['first_est'] else None)}</td>"
                           f"<td class='n{' poor' if x['last_est'] and x['delivered'] < 0.9 * x['last_est'] else ''}'>{_pc(100 * x['delivered'] / x['last_est'] if x['last_est'] else None)}</td></tr>" for x in m["f"])
            short_unrevised = any(x["first_est"] and x["last_est"] and abs(x["last_est"] - x["first_est"]) < 1e-6 and x["delivered"] < 0.9 * x["first_est"] for x in m["f"])
            h += ('<p class="hint">Last season, field by field: what was contracted, what was first and last estimated, and what arrived.</p>'
                  '<div class="scroll"><table class="bal"><thead><tr><th>Field</th><th>Delivering to</th><th class="n">Contract</th><th class="n">First estimate</th><th class="n">Last estimate</th>'
                  f'<th class="n">Delivered</th><th class="n">Of first estimate</th><th class="n">Of last estimate</th></tr></thead><tbody>{body}</tbody></table></div>'
                  '<h3>What it means for this season</h3><p class="small">'
                  + ("Last season's delivery fell well short of an estimate that was never revised. This season's estimate deserves a second look."
                     if short_unrevised else "Last season's estimates held up, or were revised as the season showed itself.")
                  + f' The estimates are kept behind expected intake on the <a href="{url_for("plan.material_purchases")}">Material balance</a>.</p>')
        return h

    @bp.get("/purchasing/suppliers")
    def supplier_performance():
        try:
            mat, plant, season, pick = (request.args.get(k) or "" for k in ("material", "plant", "season", "pick"))
            lines, span, mats, pls, seasons, names, nodes = read(mat, plant, season)
            chosen = next((m for m in lines if m["name"] == pick), None)
            pick = chosen["name"] if chosen else ""

            def here(**kw):
                a = {"material": mat or None, "plant": plant or None, "season": season or None, "pick": pick or None, **kw}
                return url_for("plan.supplier_performance", **{k: v for k, v in a.items() if v})
            return page(PAGE, title="Supplier performance", active="suppliers", width="none", lines=lines, span=span, materials=mats, plants=pls, seasons=seasons,
                        mat=mat, plant=plant, season=season, pick=pick, here=here, pc=_pc, behind=behind(chosen, names, nodes))
        except Busy as e:
            return busy("Supplier performance", e)
