"""Supplier performance under Materials (ambiguity #301, #305, #330, #335; CH's lines of 2026-12-08 and 2026-12-09, the mocks): read only — one line
a supplier or grower with how its orders and its estimates have held up, and behind the line chosen its orders or last
season's fields, and what that says about its source. It reads the due dates planning has kept for each order (the open
orders, #303 (e)) and the dated estimates on each field (#304 (d)) against what was delivered. It is the evidence a person
reads before trusting a lead time or an estimate; nothing here moves a plan.

  DIFOT              the share of delivered orders that were both on time and in full, each order counted once — the headline
  on time            delivered on or before the date first promised — the first due date planning saw
  days late          delivered less the date first promised, over the late orders
  date moved         the share of orders whose date changed, and how often
  in full            the share of orders delivered not less than ordered, less the tolerance the business declares
  of first estimate  for a grower: delivered over the first estimate of the season, and over the last
  contract take      what a contract's delivered orders came to in the last whole fiscal year the history covers, against
                     that year's minimum and maximum
  lead time run      the median from placed to delivered, in periods, beside the source's declared one

Material and plant are filters, each its own, and the span is chosen: the last twelve months, the last season, the last
three months, counted back from the close of the IBP plan standing. The tolerance and the level expected are the world's
(dims.ref_supplier_standard); a figure under the level is marked. An order clicked shows how its due date moved."""
from __future__ import annotations

import datetime as dt
import statistics

from chassis.warehouse import Busy, q
from flask import request, url_for
from markupsafe import escape

from .figures import LIST_STYLE
from . import reads as _day_of
from .words import dim

PAGE = """<h1 title="How each supplier's orders and each grower's estimates have held up against what was delivered. Read only: it is the evidence for a source's lead time and for how far an estimate can be trusted, and changes nothing.">Supplier performance<small>{{ span }}</small></h1>
<form class="pickers" method="get" action="{{ url_for('plan.supplier_performance') }}">
<label class="field small">{{ dim('material', 'material') }} <select name="material" onchange="this.form.submit()"><option value="">All</option>{% for c, n in materials %}<option value="{{ c }}"{{ ' selected' if c == mat }}>{{ n }}</option>{% endfor %}</select></label>
<label class="field small">{{ dim('site', 'plant') }} <select name="plant" onchange="this.form.submit()"><option value="">All</option>{% for c, n in plants %}<option value="{{ c }}"{{ ' selected' if c == plant }}>{{ n }}</option>{% endfor %}</select></label>
<label class="field small">{{ dim('period', 'period') }} <select name="span" onchange="this.form.submit()">{% for k, n in spans %}<option value="{{ k }}"{{ ' selected' if k == span_key }}>{{ n }}</option>{% endfor %}</select></label>
{% if pick %}<input type="hidden" name="pick" value="{{ pick }}">{% endif %}<noscript><button class="act">Show</button></noscript></form>
<div class="scroll"><table class="bal"><thead><tr><th>Supplier</th><th>Kind</th><th class="n">Orders</th><th class="n">DIFOT</th><th class="n">On time</th><th class="n">Days late</th><th class="n">Date moved</th><th class="n">In full</th><th class="n">Of first estimate</th><th class="n">Contract take</th></tr></thead><tbody>
{% for s in lines %}<tr class="pick{{ ' chosen' if s.name == pick }}"><td><a class="rowpick" href="{{ here(pick=None if s.name == pick else s.name, order=None) }}"><span class="caret">{{ '▾' if s.name == pick else '▸' }}</span>{{ s.name }}</a></td><td class="small">{{ s.kind }}</td>
<td class="n">{{ s.n or '–' }}</td><td class="n{{ ' poor' if s.difot is not none and s.difot < level }}"><b>{{ pc(s.difot) }}</b></td><td class="n{{ ' poor' if s.ontime is not none and s.ontime < level }}">{{ pc(s.ontime) }}</td><td class="n">{{ s.days if s.days is not none else '–' }}</td><td class="n">{{ pc(s.moved) }}</td>
<td class="n{{ ' poor' if s.full is not none and s.full < level }}">{{ pc(s.full) }}</td><td class="n{{ ' poor' if s.est is not none and s.est < level }}">{{ pc(s.est) }}</td><td class="n small{{ ' poor' if s.bad }}">{{ s.take }}</td></tr>
{% else %}<tr><td colspan="10" class="muted">Nothing delivered in this period for these filters.</td></tr>{% endfor %}</tbody></table></div>
<p class="small muted legendline"><b class="poorm">123</b> under the level expected, {{ level|round|int }}%, or outside the contract's limits · DIFOT is the share of orders delivered both on time and in full, each counted once, against the date first promised · in full is delivered not less than ordered{{ (', less ' ~ tol ~ '%') if tol else ', exactly' }} · days late is the average over late orders; date moved the share of orders whose due date changed</p>
<div class="behind">{{ behind|safe }}</div>
""" + LIST_STYLE + """<style>td.poor,b.poorm{font-weight:700;box-shadow:inset 0 -2px 0 var(--ink)}</style>"""


def _d(x) -> dt.date | None:
    try:
        return x if isinstance(x, dt.date) else dt.date.fromisoformat(str(x)[:10])
    except ValueError:
        return None


def _pc(x) -> str:
    return "–" if x is None else f"{x:.0f}%"


def _q0(x) -> str:
    return "–" if x is None else f"{x:,.0f}"


SPANS = [("12m", "Last 12 months"), ("season", "Last season"), ("3m", "Last 3 months")]
MONTHS = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), start=1)}


def _said(o: dict) -> str:
    return "yes" if o["ontime"] and o["infull"] else "late and short" if not o["ontime"] and not o["infull"] else "late" if not o["ontime"] else "short"


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    from . import reads

    def standard() -> tuple[float, float]:
        """In full's tolerance and the level expected, in percent — the world's (#335 (a))."""
        st = {r["setting"]: float(r["value"]) for r in q("select setting, value from dims.ref_supplier_standard")}
        return st.get("in_full_tolerance_pct", 0.0), st.get("expected_level_pct", 0.0)

    def read(mat: str, plant: str, span_key: str):
        tol, level = standard()
        cal = q("select period, fiscal_year, period_start, period_end from dims.dim_period order by period")
        fy_of = lambda d: next((c["fiscal_year"] for c in cal if d and c["period_start"] <= d <= c["period_end"]), None)
        # the close a span counts back from: the last day of the period the IBP plan standing was closed at (#335 (b))
        v = reads.version(reads.default_version()) or {}
        close = next((_d(c["period_end"]) for c in cal if c["period"] == v.get("from_period")), None) or _day_of.the_day()
        close_fy = fy_of(close)
        if span_key == "season":
            lo_d = next(_d(c["period_start"]) for c in cal if c["fiscal_year"] == close_fy - 1)
            hi_d = max(_d(c["period_end"]) for c in cal if c["fiscal_year"] == close_fy - 1)
            span = f"the last season, FY{close_fy - 1}"
        else:
            days = 91 if span_key == "3m" else 365
            lo_d, hi_d = close - dt.timedelta(days=days - 1), close
            span = f"the last {'3' if span_key == '3m' else '12'} months, to {close:%d %B %Y}"
        inside = lambda d: d is not None and lo_d <= d <= hi_d
        rows = q("select * from dims.ref_open_order order by order_no, line_no, seen_on")
        orders: dict = {}
        for r in rows:
            orders.setdefault((r["order_no"], r["line_no"]), []).append(r)
        names = {r["material_code"]: r["material_name"] for r in q("select material_code, material_name from dims.dim_input_material")}
        window = {r["material_code"]: r["campaign_window"] for r in q("select material_code, campaign_window from dims.dim_input_material")}
        nodes = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
        src = {r["contract_code"]: r for r in q("select * from dims.supply_contract")}
        done = []
        for k, h in orders.items():
            last = h[-1]
            if not last.get("delivered_on"):
                continue
            first = _d(h[0]["due_date"]); got = _d(last["delivered_on"]); placed = _d(last.get("ordered_on"))
            ordered, delivered = float(last["quantity"] or 0.0), float(last.get("delivered_quantity") or 0.0)
            o = {"order_no": k[0], "supplier": last.get("supplier") or "", "source_code": last.get("source_code"), "input_code": last["input_code"],
                 "plant_code": last["plant_code"], "first": first, "delivered_on": got, "late": max(0, (got - first).days) if got and first else 0,
                 "moved": sum(1 for a, b in zip(h, h[1:]) if a["due_date"] != b["due_date"]), "ordered": ordered, "delivered": delivered,
                 "placed": placed, "fy": fy_of(got), "history": h,
                 "ontime": bool(got and first and got <= first), "infull": delivered >= ordered * (1.0 - tol / 100.0) - 1e-9}
            o["said"] = _said(o)
            done.append(o)

        def season_date(material: str, fy: int) -> dt.date | None:
            """A grower's intake by fiscal year, dated at the middle of its season's last month that year (#335 (c))."""
            w = (window.get(material) or "").split("-")
            m = MONTHS.get(w[-1][:3]) if w and w[-1] else None
            return dt.date(fy - 1 if m >= 7 else fy, m, 15) if m else None
        fields = q("select * from dims.contract_element")
        est = q("select * from plan.supply_estimate order by element_code, recorded_on, entered_at")
        intake = q("select * from dims.ref_crop_intake")
        keep = lambda i, pl: (not mat or i == mat) and (not plant or pl == plant)
        lines: dict = {}
        for o in done:
            if keep(o["input_code"], o["plant_code"]) and inside(o["delivered_on"]):
                lines.setdefault(o["supplier"], {"name": o["supplier"], "kind": "Supplier", "o": [], "f": []})["o"].append(o)
        by_el = {f["element_code"]: f for f in fields}
        for r in intake:
            f = by_el.get(r["element_code"])
            if not f or not keep(f["input_code"], f["plant_code"]) or not inside(season_date(f["input_code"], int(r["fiscal_year"]))):
                continue
            # the season's estimates: those recorded in the fiscal year its intake falls in (#305 (b))
            season_est = [e for e in est if e["element_code"] == r["element_code"] and fy_of(_d(e["recorded_on"])) == r["fiscal_year"]]
            lines.setdefault(f.get("supplier") or f["contract_code"], {"name": f.get("supplier") or f["contract_code"], "kind": "Grower", "o": [], "f": []})["f"].append(
                {**f, "fy": r["fiscal_year"], "delivered": float(r["delivered_quantity"] or 0.0),
                 "first_est": float(season_est[0]["quantity"]) if season_est else None, "last_est": float(season_est[-1]["quantity"]) if season_est else None})
        out = []
        for s in lines.values():
            o, f = s["o"], s["f"]
            late = [x for x in o if not x["ontime"]]
            m = {**s, "n": len(o), "difot": 100.0 * sum(1 for x in o if x["ontime"] and x["infull"]) / len(o) if o else None,
                 "ontime": 100.0 * (len(o) - len(late)) / len(o) if o else None, "days": round(sum(x["late"] for x in late) / len(late)) if late else None,
                 "moved": 100.0 * sum(1 for x in o if x["moved"]) / len(o) if o else None,
                 "full": 100.0 * sum(1 for x in o if x["infull"]) / len(o) if o else None,
                 "est": 100.0 * sum(x["delivered"] for x in f) / sum(x["first_est"] for x in f if x["first_est"]) if f and any(x["first_est"] for x in f) else None,
                 "take": "–", "bad": False, "sources": {}}
            for code in sorted({x["source_code"] for x in o if x["source_code"]}):
                c = src.get(code) or {}
                mine = [x for x in done if x["source_code"] == code]          # the take reads the whole cycle, whatever the span
                fys = sorted({x["fy"] for x in mine if x["fy"]})
                whole = [y for y in fys if sum(1 for cc in cal if cc["fiscal_year"] == y and cc["period_end"] <= max(x["delivered_on"] for x in mine)) >= 12]
                run = [x for x in mine if x["placed"] and x["delivered_on"]]
                lead_run = statistics.median([(x["delivered_on"] - x["placed"]).days / 28.0 for x in run]) if run else None
                take, bad = "no whole year held", False
                if whole and c.get("minimum_quantity") is not None:
                    y = whole[-1]; t = sum(x["delivered"] for x in mine if x["fy"] == y)
                    lo, hi = float(c.get("minimum_quantity") or 0), float(c.get("maximum_quantity") or 0)
                    take = f"FY{y}: " + (f"{_q0(lo - t)} under the minimum" if t < lo else f"{_q0(t - hi)} over the maximum" if hi and t > hi else "within limits")
                    bad = t < lo or bool(hi and t > hi)
                m["sources"][code] = {"name": c.get("contract_name") or code, "lead": c.get("lead_periods"), "lead_run": lead_run, "take": take, "min": c.get("minimum_quantity"), "max": c.get("maximum_quantity")}
                m["take"], m["bad"] = take, bad
            if f:
                ct = sum(float(x["contracted_quantity"] or 0) for x in f)
                m["take"] = f"{100 * sum(x['delivered'] for x in f) / ct:.0f}% of contract" if ct else "–"
                m["bad"] = bool(ct) and sum(x["delivered"] for x in f) < level / 100.0 * ct
            out.append(m)
        mats = sorted({(x["input_code"], names.get(x["input_code"], x["input_code"])) for x in done} | {(f["input_code"], names.get(f["input_code"], f["input_code"])) for f in fields}, key=lambda x: x[1])
        pls = sorted({(x["plant_code"], nodes.get(x["plant_code"], x["plant_code"])) for x in done} | {(f["plant_code"], nodes.get(f["plant_code"], f["plant_code"])) for f in fields}, key=lambda x: x[1])
        return sorted(out, key=lambda m: (m["kind"] != "Supplier", m["name"])), span, mats, pls, names, nodes, tol, level

    def moves(o: dict) -> str:
        """How an order's due date moved (#330 (f), #335 (d)): each due date planning saw and the day it saw it, each move with
        its notice, then the delivery against the date first promised and the quantity against ordered."""
        rows, prev = [], None
        for r in o["history"]:
            due, seen = _d(r["due_date"]), _d(r["seen_on"])
            if prev is None:
                said = "first promised; DIFOT is measured against this date"
            elif due == prev:
                continue
            else:
                notice = (prev - seen).days if seen and prev else None
                said = f"moved from {prev:%d %b}, " + (f"told {notice} days before it was due" if notice is not None and notice > 0 else
                                                        f"told {-notice} days after it was due" if notice is not None and notice < 0 else "told on the day it was due")
            rows.append(f"<tr><td>{due:%d %b %Y}</td><td>{seen:%d %b %Y}</td><td>{escape(said)}</td></tr>")
            prev = due
        late = o["late"]
        rows.append(f"<tr><td><b>{o['delivered_on']:%d %b %Y}</b></td><td></td><td><b>delivered</b>, " + (f"{late} days after the date first promised" if late else "on or before the date first promised")
                    + f"; {_q0(o['delivered'])} of {_q0(o['ordered'])} ordered — {escape(o['said'])}</td></tr>")
        return (f"<h3>Order {escape(o['order_no'])}: how the due date moved</h3><table class='bal'><thead><tr><th>Due date</th><th>Seen by planning on</th><th>What happened</th></tr></thead>"
                f"<tbody>{''.join(rows)}</tbody></table>")

    def behind(m: dict | None, names: dict, nodes: dict, order: str, here) -> str:
        if not m:
            return '<h2>Nothing selected</h2><p class="hint">Click a supplier or a grower to see what its figures are made of.</p>'
        h = f'<h2>Behind: {escape(m["name"])}<span class="count">{escape(m["kind"].lower())}</span></h2>'
        if m["o"]:
            body = "".join(f"<tr class='pick{' chosen' if x['order_no'] == order else ''}'><td><a class='rowpick' href='{escape(here(order=None if x['order_no'] == order else x['order_no']))}'><span class='caret'>{'▾' if x['order_no'] == order else '▸'}</span>{escape(x['order_no'])}</a></td>"
                           f"<td>{escape(names.get(x['input_code'], x['input_code']))}</td><td>{escape(nodes.get(x['plant_code'], x['plant_code']))}</td>"
                           f"<td>{x['first']:%d %b %Y}</td><td>{x['delivered_on']:%d %b %Y}</td><td class='n{' poor' if x['late'] else ''}'>{x['late'] or '–'}</td><td class='n'>{x['moved'] or '–'}</td>"
                           f"<td class='n'>{_q0(x['ordered'])}</td><td class='n{' poor' if not x['infull'] else ''}'>{_q0(x['delivered'])}</td><td>{escape(x['said'])}</td></tr>"
                           for x in sorted(m["o"], key=lambda x: x["first"]))
            h += ('<p class="hint">Every order delivered in the period. The date first promised is the first one planning saw; the ERP keeps only the last. Click an order to see how its due date moved.</p>'
                  f'<div class="scroll"><table class="bal"><thead><tr><th>Order</th><th>{escape(dim("material", "material"))}</th><th>{escape(dim("site", "plant"))}</th><th>First promised</th><th>Delivered</th><th class="n">Days late</th>'
                  f'<th class="n">Times the date moved</th><th class="n">Ordered</th><th class="n">Delivered</th><th>Counted</th></tr></thead><tbody>{body}</tbody></table></div>')
            o = next((x for x in m["o"] if x["order_no"] == order), None)
            if o:
                h += moves(o)
            for code, s in m["sources"].items():
                said = (f"its orders ran {s['lead_run']:.1f} periods from placed to delivered" if s["lead_run"] is not None else "no order says when it was placed")
                h += (f'<h3>What it means for {escape(s["name"])}</h3><p class="small">Lead time stated as {escape(str(s["lead"] or "none"))} period{"s" if str(s["lead"]) != "1" else ""}; {said}. '
                      + (f"{100 - m['ontime']:.0f}% of orders arrived after the date first promised, by {m['days']} days on average. " if m["ontime"] is not None and m["ontime"] < 100 and m["days"] is not None
                         else "Every order arrived when first promised. ")
                      + f"Take: {escape(s['take'])}. A lead time or a grade of certainty is still what the source says; this is the evidence for it. "
                      + f'<a href="{url_for("plan.purchasing_contracts", source=code)}">Open in Sources of supply</a></p>')
        if m["f"]:
            body = "".join(f"<tr><td>{escape(x.get('element_name') or x['element_code'])}</td><td>{escape(nodes.get(x['plant_code'], x['plant_code']))}</td><td class='n'>{_q0(x['contracted_quantity'])}</td>"
                           f"<td class='n'>{_q0(x['first_est'])}</td><td class='n'>{_q0(x['last_est'])}</td><td class='n'>{_q0(x['delivered'])}</td>"
                           f"<td class='n{' poor' if x['first_est'] and x['delivered'] < 0.9 * x['first_est'] else ''}'>{_pc(100 * x['delivered'] / x['first_est'] if x['first_est'] else None)}</td>"
                           f"<td class='n{' poor' if x['last_est'] and x['delivered'] < 0.9 * x['last_est'] else ''}'>{_pc(100 * x['delivered'] / x['last_est'] if x['last_est'] else None)}</td></tr>" for x in m["f"])
            short_unrevised = any(x["first_est"] and x["last_est"] and abs(x["last_est"] - x["first_est"]) < 1e-6 and x["delivered"] < 0.9 * x["first_est"] for x in m["f"])
            h += ('<p class="hint">A grower has no orders and carries no DIFOT: its measure is what arrived against what was estimated, field by field.</p>'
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
            mat, plant, span_key, pick, order = (request.args.get(k) or "" for k in ("material", "plant", "span", "pick", "order"))
            span_key = span_key if span_key in dict(SPANS) else "12m"
            lines, span, mats, pls, names, nodes, tol, level = read(mat, plant, span_key)
            chosen = next((m for m in lines if m["name"] == pick), None)
            pick = chosen["name"] if chosen else ""

            def here(**kw):
                a = {"material": mat or None, "plant": plant or None, "span": span_key if span_key != "12m" else None, "pick": pick or None, "order": order or None, **kw}
                return url_for("plan.supplier_performance", **{k: v for k, v in a.items() if v})
            # the level and the tolerance as the world declares them, figures only: never written into the page
            return page(PAGE, title="Supplier performance", active="suppliers", width="none", lines=lines, span=span, materials=mats, plants=pls, spans=SPANS,
                        span_key=span_key, mat=mat, plant=plant, pick=pick, here=here, pc=_pc, level=level, tol=f"{tol:g}" if tol else "",
                        behind=behind(chosen, names, nodes, order, here))
        except Busy as e:
            return busy("Supplier performance", e)
