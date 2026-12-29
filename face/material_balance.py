"""The Material balance under Materials (ambiguity #298, #300, #303; the movement schedule's ruled rows; CH's page layout of
2026-12-08): one key material at one plant of one of the planner's own purchasing plans — the material and the plant two
filters — its balance by period on top, and below it what is behind the row chosen, where the changes are typed and the
balance moves. Nothing typed here reaches an IBP plan until a snapshot is sent from My plan.

The rows, receipts most certain first, then what leaves, then the closing: opening stock, receipts in transit, scheduled
receipts (the ERP's open orders, read), expected intake (a crop), planned purchases under contract and on the open market
(a quantity on a source, in the period it arrives), transfers in and out (one net row), usage in production, taken into
making (what the allocation gives a bill that makes another material of it, #367 (e)), excess perishable stock (what passes its life before usage reaches it), projected closing — for a fresh material, short of
requirement. A figure resting on supply that is not agreed is marked, and the head says how the closing rests on the
grades of certainty (#300). Another plan — one of the person's own, or what stands in the IBP plan this one reads — may be
chosen to compare with: each row then shows its difference beneath it (#287's standard, amount or percent held for the
person in the browser, the same setting as every other table carrying it).

Usage in production is the planned requirement (ambiguity #387): the materials planner's at their plant, filled from the
plan's calculation, adjusted behind the row with a reason and refreshed by choice; the calculation itself is shown beneath it
and beneath the projected closing, *at policy*, for reference.

The calculation is `calc.purchases`, the warehouse's, over the plan's copies (face/purchasing_plan.py)."""
from __future__ import annotations

from chassis import receipts
from chassis.warehouse import Busy, q
from flask import redirect, request, url_for
from markupsafe import Markup, escape

from . import again, bills, plan_acts, purchasing_plan as W
from .figures import LIST_STYLE
from .words import dim

CFACT, MFACT, TFACT, AFACT = "purchases_under_contract", "purchases_open_market", "material_transfers", "supply_allocation"
RFACT = "planned_requirement"
# the fact entered behind a row whose figure the facts' register names on another table (ambiguity #394 (c)); every other row's
# fact is read from the register, where the row's column is a fact's figure on plan.material_stock
ENTERED_BEHIND = {"consumption_quantity": RFACT, "transfer_quantity": TFACT, "sold_quantity": AFACT, "taken_quantity": AFACT}



def own_source(name: str, supplier: str, material: str, plant: str, price: float, lead: int = 1) -> dict:
    """A source the planner expects, held in a plan of their own with its price (#298 (e)) — the row a page or an agent keeps."""
    import re
    code = "OWN-" + re.sub(r"[^A-Z0-9]+", "-", name.upper()).strip("-")[:20]
    return {"contract_code": code, "contract_name": name.strip(), "supplier": supplier, "input_code": material, "plants": plant, "kind": "continuous",
            "price": price, "lead_periods": lead}

def look_again(table: list[dict], version: str | None, plant: str, who: str | None = None) -> bool:
    """Each row's look-again mark (ambiguity #394), for the fact it holds at the plant, as it stands in the main plan given;
    for a plan of one's own (`who`), only on the facts its owner prepares here. Whether any row carries one."""
    from . import reads
    m = again.marks(version)
    if not m:
        return False
    figs = again.row_facts("plan.material_stock")
    got = False
    for t in table:
        f = figs.get(t["key"]) or ENTERED_BEHIND.get(t["key"])
        if not f or (who and not reads.may_enter(who, f, plant)):
            continue
        x = again.at(m, f, plant)
        if x:
            t["again"] = x["mark"]; got = True
    return got


def fact_of(source: dict | None) -> str:
    """The fact a purchase on a source is (ambiguity #372 (b)): the open market's; or under contract — an agreed contract, and a
    source the planner expects that procurement has not taken on."""
    return MFACT if (source or {}).get("kind") == "market" else CFACT


def lead_shut():
    """Whether a period is inside a source's lead time, by the send's own test (ambiguity #399 (f)): the day to place by on or
    before the day the main plan stands at. With no main plan to measure from, the count from the plan's first period."""
    from . import supply_requests as SR
    pos = SR._position(SR.working_scenario())
    cal = SR._periods() if pos else None

    def shut(period: str, lead: int, i: int) -> bool:
        if not pos:
            return i < lead
        by = SR.place_by(period, lead, cal)
        return bool(by) and by <= pos
    return shut

STATE = {"agreed": "agreed", "anticipated": "anticipated", "market": "indicative", "own": "this plan only"}
GRADE_SAYS = {"on_hand": "on hand", "confirmed": "confirmed delivery", "firm": "firm right", "indicative": "indicative", "speculative": "speculative"}


def bands() -> list[tuple[float | None, str]]:
    """The bands stock is read in by days of life left — the world's rows, read here only (ambiguity #336 (e))."""
    try:
        return [(r["upper_days"], r["label"]) for r in q("select upper_days, label from dims.ref_life_band order by ord")] or [(None, "Days of life left")]
    except Exception:            # noqa: BLE001 — a warehouse before the bands
        return [(None, "Days of life left")]

BAL_STYLE = """<style>
table.bal tr.sum td{font-weight:600;border-top:1px solid var(--ink)}td.short,b.shortmark{font-weight:700;box-shadow:inset 0 -2px 0 var(--ink)}
.soft-mark{border-bottom:1px dashed var(--ink)}
tr.sub td{font-size:.72rem;color:var(--muted);background:rgba(0,0,0,.025)}tr.sub td:first-child{padding-left:1.4rem;font-style:italic}
tr.ref td{color:var(--muted);font-size:.8rem}tr.ref td:first-child{padding-left:1.4rem}.adj-mark{border-bottom:2px dotted var(--ink);cursor:help}
td.shut{background:repeating-linear-gradient(135deg,transparent 0 5px,var(--line,#ccc) 5px 6px)}tr.reg td{background:var(--soft);font-weight:600}
.barrow{display:flex;gap:1.2rem;align-items:center;flex-wrap:wrap;margin-top:.9rem}.barrow input,.barrow select{font:inherit;padding:.2rem .4rem}
.cbar{display:flex;flex-wrap:wrap;align-items:center;gap:3px;margin:.3rem 0 .4rem;font-size:.72rem}.cbar .lab{color:var(--muted);letter-spacing:.08em;text-transform:uppercase;font-size:.62rem;margin-right:3px}.cbar a,.cbar b{font-weight:400;padding:1px 7px;border:1px solid var(--rule,#ccc);border-radius:999px;color:var(--muted);cursor:pointer;text-decoration:none}.cbar .on{color:var(--ink);border-color:var(--ink)}.cbar .seg{margin-left:6px;display:inline-flex}.cbar .seg a{border-radius:0}.cbar .seg a:first-child{border-radius:999px 0 0 999px}.cbar .seg a:last-child{border-radius:0 999px 999px 0;margin-left:-1px}
</style>"""

PAGE = """<h1 title="{% filter striptags %}The balance of one key material at one plant in {{ p.name }}, period by period. Each row has one source: the opening is the stock on hand at the close of {{ per(p.actuals_to) }}, then the period before's closing; receipts in transit, scheduled receipts (orders placed with the supplier) and the open orders' dates are the ERP's; expected intake is a crop's; planned purchases are yours — a quantity against the source it comes from, in the period it arrives, priced by the source; usage is the production plan through the bill in use. Click a row to see and change what is behind it.{% endfilter %}">Material balance<small><a href="{{ url_for('plan.purchasing_plans', purchasing=p.id) }}" title="back to My plan, where a plan is opened from">{{ p.name }}</a> · {{ kind_said }} · actuals to {{ per(p.actuals_to) }} · through {{ per(p.through) }}</small></h1>
{% if p.branch_of %}<p class="warn small"><b>A branch</b> of {{ branch_of_name }}, made by the agent — read here, never typed in: adopt a step from it on its question's review, or fork it as a scenario of your own there.</p>{% endif %}
<form class="pickers" method="get" action="{{ url_for('plan.material_purchases') }}">
<label class="field small">{{ dim('material', 'material') }} <select name="material" onchange="this.form.submit()">{% for code, name in materials %}<option value="{{ code }}"{{ ' selected' if code == mat }}>{{ name }}</option>{% endfor %}</select></label>
<label class="field small">{{ dim('site', 'plant') }} <select name="plant" onchange="this.form.submit()">{% for code in p.plants %}<option value="{{ code }}"{{ ' selected' if code == plant }}>{{ plants.get(code, code) }}</option>{% endfor %}</select></label>
<label class="field small">Compared with <select name="against" onchange="this.form.submit()"><option value="">nothing</option>{% for v, l in againsts %}<option value="{{ v }}"{{ ' selected' if v == against }}>{{ l }}</option>{% endfor %}</select></label>
<input type="hidden" name="purchasing" value="{{ p.id }}">{% if row %}<input type="hidden" name="row" value="{{ row }}">{% endif %}<noscript><button class="act">Show</button></noscript>
<span class="small muted">{{ head }}</span></form>
{% if not rows %}<h2>No balance</h2><p class="hint">{{ names.get(mat, mat) }} is not a key material at {{ plants.get(plant, plant) }} in this plan{{ ', or its consumption there has not been received' if mat in held_mats }}.</p>
{% else %}
{% if grades %}<p class="small muted">The closing at {{ per(last) }} rests on: {% for g, x in grades %}<b>{{ q0(x) }}</b> {{ g }}{{ ' · ' if not loop.last }}{% endfor %}.</p>{% endif %}
{% if cmp %}<p class="cbar"><span class="lab">Compared with</span><b class="on fx">{{ cmp_name }}</b>{% if turn %}<span class="lab" style="margin-left:6px">Shown as the balance</span><span class="seg" title="the plan shown as the balance is the one a typed figure changes; the other shows as the difference"><a class="on" aria-current="true">{{ p.name }}</a><a href="{{ turn }}" title="open {{ cmp_name }} with {{ p.name }} compared">{{ cmp_name }}</a></span>{% endif %}<span class="seg"><a data-cpct="0">Amount</a><a data-cpct="1">%</a></span>{% if cmp_says %}<span class="small muted">&nbsp;{{ cmp_says }}</span>{% endif %}</p>{% endif %}
<div class="scroll"><table class="bal"><thead><tr><th></th>{% for x in periods %}<th class="n">{{ per(x) }}</th>{% endfor %}</tr></thead><tbody>
{% for r in table %}<tr class="{{ 'pick' if r.pick }}{{ ' chosen' if r.pick and r.pick == row }}{{ ' sum' if r.sum }}{{ ' ref' if r.ref }}">
<td>{% if r.pick %}<a class="rowpick" href="{{ here(row=None if r.pick == row else r.pick) }}"><span class="caret">{{ '▾' if r.pick == row else '▸' }}</span>{{ r.name }}</a>{% else %}<span class="caret"></span>{{ r.name }}{% endif %}{{ r.again or '' }}<span class="from">{{ r.src }}</span></td>
{% for x in periods %}{% set v = r.v[loop.index0] %}<td class="n{{ ' short' if r.mark and r.mark[loop.index0] }}">{% if r.adj and r.adj[loop.index0] is not none %}<span class="adj-mark" title="adjusted by its owner{{ ': ' ~ r.adj[loop.index0] if r.adj[loop.index0] }}">{{ q0(v) if v else '0' }}</span>{% elif r.soft and r.soft[loop.index0] and v %}<span class="soft-mark" title="rests on supply that is not yet agreed">{{ q0(v) }}</span>{% else %}{{ q0(v) if v else '–' }}{% endif %}</td>{% endfor %}</tr>
{% if cmp and r.c %}<tr class="sub"><td>{{ cmp_short }}</td>{% for x in periods %}{% set a = r.v[loop.index0] %}{% set b = r.c[loop.index0] %}{% if b is none %}<td class="cv none"></td>{% elif (a - b)|abs < 0.5 %}<td class="cv none" title="{{ cmp_name }}: {{ q0(b) }}">·</td>{% else %}<td class="cv" data-amt="{{ '+' if a > b else '−' }}{{ q0((a - b)|abs) }}" data-pct="{{ (('+' if a > b else '−') ~ '%.1f'|format(((a - b) / b * 100)|abs) ~ '%') if b > 0 else '' }}" title="{{ cmp_name }}: {{ q0(b) }}">{{ '+' if a > b else '−' }}{{ q0((a - b)|abs) }}</td>{% endif %}{% endfor %}</tr>{% endif %}
{% endfor %}</tbody></table></div>
<p class="small muted legendline"><span class="soft-mark">123</span> rests on supply that is not yet agreed · <b class="shortmark">123</b> {{ 'short of requirement' if fresh else 'below cover, or short' }} · <span class="adj-mark">123</span> adjusted by its owner · <i>at policy</i>: production as planned through the bill in use, for reference{% if marked_again %} · {{ again_legend }} upstream change: something this depends on was pushed after it was{% if again_in %}, in {{ again_in }}{% endif %} — hover or focus the mark to see what{% endif %}</p>
<div class="behind" id="behind">{{ behind|safe }}</div>
{% endif %}
{% if last_receipt %}<h2>Receipt</h2><table><thead><tr><th>Check</th><th></th><th>Says</th></tr></thead><tbody>
{% for c in last_receipt.checks %}<tr><td>{{ c.check }}</td><td class="{{ 'ok' if c.ok else 'no' }}">{{ '✓' if c.ok else ('!' if c.flag else '✕') }}</td><td>{{ c.says }}</td></tr>{% endfor %}</tbody></table>{% endif %}
""" + LIST_STYLE + BAL_STYLE + """
<script>(function(){ var s = null; try { s = JSON.parse(localStorage.getItem("pg-cmp") || "null"); } catch (e) { s = null; }
s = s && s.show ? s : {show: {since: true, target: true, prior_plan: false, prior_year: false}, pct: false};
function draw(){ document.querySelectorAll("td.cv[data-amt]").forEach(function(td){ td.textContent = s.pct && td.dataset.pct ? td.dataset.pct : td.dataset.amt; });
  document.querySelectorAll("[data-cpct]").forEach(function(a){ a.classList.toggle("on", (a.dataset.cpct === "1") === !!s.pct); }); }
document.addEventListener("click", function(e){ var b = e.target.closest && e.target.closest("[data-cpct]"); if (!b) return; e.preventDefault(); s.pct = b.dataset.cpct === "1";
  try { localStorage.setItem("pg-cmp", JSON.stringify(s)); } catch (x) {} draw(); }); draw(); })();</script>"""

# what stands in an IBP plan, read only (ambiguity #339): for someone who keeps no material plan, and for anyone the graph
# sends with the IBP plan presenting. The same rows as a plan's own, from the plan's last run; nothing behind a row, nothing typed
IBP_PAGE = """<h1 title="The balance of one key material at one plant as it stands in the main plan {{ name }} at its last run. Read only: a balance of your own, with what is behind each row and where purchases are typed, is kept in a material plan of yours.">Material balance<small>the main plan {{ name }} · at its last run · read only</small></h1>
<form class="pickers" method="get" action="{{ url_for('plan.main_balance') }}"><input type="hidden" name="version" value="{{ version }}">
<label class="field small">{{ dim('material', 'material') }} <select name="material" onchange="this.form.submit()">{% for code, nm in materials %}<option value="{{ code }}"{{ ' selected' if code == mat }}>{{ nm }}</option>{% endfor %}</select></label>
<label class="field small">{{ dim('site', 'plant') }} <select name="plant" onchange="this.form.submit()">{% for code in plant_codes %}<option value="{{ code }}"{{ ' selected' if code == plant }}>{{ plants.get(code, code) }}</option>{% endfor %}</select></label>
<noscript><button class="act">Show</button></noscript><span class="small muted">{{ head }}</span></form>
<p class="small muted">{{ whose }} · <a href="{{ url_for('plan.purchasing_plans') }}">My plan</a></p>
{% if marked %}<p class="hint"><b>Part of usage in production here is drawn through a bill not yet in the ERP</b>: {% for m in marked %}{{ m.product }} on its bill {{ m.bill_name }} ({{ q0(m.quantity) }} over the plan){{ ', ' if not loop.last }}{% endfor %} It counts as any other until the ERP holds the bill — <a href="{{ url_for('plan.bills_of_materials', plant=plant) }}">Bills of materials</a>.</p>{% endif %}
{% if not rows %}<h2>No balance</h2><p class="hint">{{ names.get(mat, mat) }} is not a key material at {{ plants.get(plant, plant) }} in this plan.</p>
{% else %}
<div class="scroll"><table class="bal"><thead><tr><th></th>{% for x in periods %}<th class="n">{{ per(x) }}</th>{% endfor %}</tr></thead><tbody>
{% for r in table %}<tr class="{{ ' sum' if r.sum }}{{ ' ref' if r.ref }}"><td><span class="caret"></span>{{ r.name }}{{ r.again or '' }}<span class="from">{{ r.src }}</span></td>
{% for x in periods %}{% set v = r.v[loop.index0] %}<td class="n{{ ' short' if r.mark and r.mark[loop.index0] }}">{% if r.adj and r.adj[loop.index0] is not none %}<span class="adj-mark" title="adjusted by its owner{{ ': ' ~ r.adj[loop.index0] if r.adj[loop.index0] }}">{{ q0(v) if v else '0' }}</span>{% elif r.soft and r.soft[loop.index0] and v %}<span class="soft-mark" title="rests on supply that is not yet agreed">{{ q0(v) }}</span>{% else %}{{ q0(v) if v else '–' }}{% endif %}</td>{% endfor %}</tr>
{% endfor %}</tbody></table></div>
<p class="small muted legendline"><span class="soft-mark">123</span> rests on supply that is not yet agreed · <b class="shortmark">123</b> {{ 'short of requirement' if fresh else 'below cover, or short' }} · <span class="adj-mark">123</span> adjusted by its owner · <i>at policy</i>: production as planned through the bill in use, for reference{% if marked_again %} · {{ again_legend }} upstream change: something this depends on was pushed after it was{% if again_in %}, in {{ again_in }}{% endif %} — hover or focus the mark to see what{% endif %}</p>
{% endif %}""" + LIST_STYLE + BAL_STYLE


def per(x: str | None) -> str:
    return (x or "").replace("P", " P", 1)


def q0(x) -> str:
    return "" if x is None else f"{x:,.0f}".replace("-", "−")


def _f(x) -> float:
    try:
        return float(x) if x not in (None, "") else 0.0
    except (TypeError, ValueError):
        return 0.0


def _pill(state: str) -> str:
    return f'<span class="pill {"firm" if state == "agreed" else "dash"}">{escape(STATE.get(state, state))}</span>'


def _thead(lead: list[str], periods: list[str]) -> str:
    return "<thead><tr>" + "".join(f"<th>{escape(h)}</th>" for h in lead) + "".join(f'<th class="n">{per(x)}</th>' for x in periods) + "</tr></thead>"


def _cells(vals) -> str:
    return "".join(f'<td class="n">{q0(v) if v else "–"}</td>' for v in vals)


def table_of(rows: list[dict], fresh: bool, life, made_here: bool = False, takes_here: bool = False, adj: list | None = None) -> list[dict]:
    """The rows of one material's balance at one plant as the Material balance shows them, in order: each its name, where it
    comes from and its value a period — the page draws them, and an agent's reading of the balance returns them."""
    g = lambda k, sign=1: [sign * _f(r.get(k)) for r in rows]
    t = [{"key": "opening_quantity", "name": "Opening stock", "src": "fresh: nothing carries over" if fresh else "ERP, then the closing before", "v": g("opening_quantity"), "pick": None if fresh else "life"},
         {"key": "transit_quantity", "name": "Receipts in transit", "src": "ERP", "v": g("transit_quantity")},
         {"key": "scheduled_quantity", "name": "Scheduled receipts", "src": "ERP", "v": g("scheduled_quantity"), "pick": "orders"}]
    if any(_f(r.get("intake_quantity")) for r in rows):
        t.append({"key": "intake_quantity", "name": "Expected intake", "src": "estimated", "v": g("intake_quantity"), "pick": "intake", "soft": [True] * len(rows)})
    t += [{"key": "planned_contract_quantity", "name": "Planned purchases, under contract", "src": "typed", "v": g("planned_contract_quantity"), "pick": "sources",
           "soft": [bool(r.get("contract_soft")) for r in rows]},
          {"key": "planned_market_quantity", "name": "Planned purchases, open market", "src": "typed", "v": g("planned_market_quantity"), "pick": "sources",
           "soft": [bool(r.get("market_soft")) for r in rows]},
          {"key": "transfer_quantity", "name": "Transfers in and out", "src": "typed", "v": g("transfer_quantity"), "pick": "transfers"}]
    if made_here or any(_f(r.get("made_quantity")) for r in rows):       # an intermediate: what the allocation makes of another material (#308 (d))
        t.insert(3, {"key": "made_quantity", "name": "Receipts from own production", "src": "calculated", "v": g("made_quantity"), "pick": "made", "soft": [True] * len(rows)})
    t.append({"key": "consumption_quantity", "name": "Usage in production", "src": "planned", "v": g("consumption_quantity", -1), "pick": "usage", "sign": -1, "adj": adj})
    t.append({"key": "policy_requirement", "name": "Usage at policy", "src": "production through the bill in use", "v": g("policy_requirement", -1), "sign": -1, "ref": True})
    if made_here or any(_f(r.get("sold_quantity")) for r in rows):
        t.append({"key": "sold_quantity", "name": "Sales", "src": "typed", "v": g("sold_quantity", -1), "pick": "sales", "sign": -1})
    if takes_here or any(_f(r.get("taken_quantity")) for r in rows):     # what the allocation gives a making bill: leaves as a sale does (#367 (e))
        t.append({"key": "taken_quantity", "name": "Taken into making", "src": "typed", "v": g("taken_quantity", -1), "pick": "excess", "sign": -1})
    if life is not None:
        t.append({"key": "excess_quantity", "name": "Excess perishable stock", "src": "calculated", "v": g("excess_quantity", -1), "pick": "excess", "sign": -1})
    t.append({"key": "closing_quantity", "name": "Short of requirement" if fresh else "Projected closing", "src": "calculated", "v": g("closing_quantity"), "sum": True,
              "mark": [bool(r.get("short") or r.get("below_cover")) for r in rows], "pick": "short" if any(r.get("short") for r in rows) else None})
    t.append({"key": "policy_closing_quantity", "name": "Short of requirement at policy" if fresh else "Projected closing at policy", "src": "worked from usage at policy",
              "v": g("policy_closing_quantity"), "ref": True})
    return t


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    from . import reads

    def chosen(p: dict, mats: list[tuple[str, str]]) -> tuple[str, str]:
        mat = request.args.get("material") or (mats[0][0] if mats else "")
        plant = request.args.get("plant") or (p["plants"][0] if p["plants"] else "")
        return mat, plant

    def compared(p: dict, mat: str, plant: str, against: str, n: int, periods: list[str]) -> tuple[dict | None, str, str]:
        """The other plan's rows for the material at the plant, by period, and its name: another of the person's own plans,
        or what stands in the IBP plan this plan's consumption at the plant is copied from (its balance at the last run)."""
        if against.startswith("plan:"):
            o = W.plan(against[5:])
            if not o or not (o["owner"] == p["owner"] or W.may_open(who_fn(), o)):
                return None, "", ""
            rows = [r for r in W.balance(o) if r["input_code"] == mat and r["plant_code"] == plant]
            return {r["period"]: r for r in rows}, o["name"], ""
        if against.startswith("point:"):                 # a point of the plan's own History (#444 (j)): the plan as it stood there
            pt = next((x for x in W.points_of(p) if x[0] == against), None)
            if not pt:
                return None, "", ""
            base = W.plan(p["branch_of"]) if pt[0] == "point:asked" else p
            o = W.as_at(base, pt[2]) if base else None
            if not o:
                return None, "", ""
            rows = [r for r in W.balance(o) if r["input_code"] == mat and r["plant_code"] == plant]
            return {r["period"]: r for r in rows}, pt[1], ""
        if against == "stands":
            c = W.reads_of(p)["consumption"].get(plant)
            if not c:
                return None, "", ""
            try:
                rows = q("select * from plan.material_stock where version_id = ? and input_code = ? and plant_code = ?", c["source"], mat, plant)
            except Busy:
                raise
            name = reads.plan_codes().get(c["source"], (c["source"], c["source"]))[1]
            return {r["period"]: r for r in rows}, f"as it stands in {name}", "at the last run; rows the warehouse does not yet split are blank until its rebuild"
        return None, "", ""

    def behind(row: str, p: dict, rows: list[dict], mat: str, plant: str, who: str, unit: str, names: dict, plants: dict, periods: list[str], life) -> str:
        may_of = {f_: reads.may_enter(who, f_, plant) for f_ in (CFACT, MFACT)}      # a cell opens to whoever prepares its source's fact here (#372 (g))
        may_q = any(may_of.values())
        back = request.full_path.rstrip("?")
        hidden = (f'<input type="hidden" name="back" value="{escape(back)}"><input type="hidden" name="material" value="{escape(mat)}">'
                  f'<input type="hidden" name="plant" value="{escape(plant)}">')
        if row == "sources":
            srcs = rows[0].get("sources") or []
            season = set(rows[0].get("season") or [])
            late = lead_shut()
            body = []
            for s_ in srcs:
                code = s_["contract_code"]
                lead = int(_f(s_.get("lead_periods")))
                cells, first_price = [], None
                for i, r in enumerate(rows):
                    l = next((x for x in r.get("sources") or [] if x["contract_code"] == code), {})
                    first_price = first_price if first_price is not None else l.get("price")
                    off = bool(season and r["period"] not in season)
                    shut = off or late(r["period"], lead, i)
                    why = "Out of season: nothing can be bought" if off else f"Inside the lead time of {lead} period{'s' if lead != 1 else ''}: too late to order"
                    if shut and l.get("typed") and not off:          # a figure typed before the period came inside the lead time (#399 (e))
                        held = ("not carried into the main plan beyond what has been asked for" if fact_of(s_) == MFACT else "carried into the main plan as it stands")
                        tip = f"{why} — {held}; empty it to clear it"
                        if may_of[fact_of(s_)]:
                            val = q0(l.get("quantity")).replace("−", "-").replace(",", "")
                            cells.append(f'<td class="n shut"><input class="cell" name="q|{escape(code)}|{r["period"]}" value="{val}" title="{escape(tip)}" inputmode="decimal"></td>')
                        else:
                            cells.append(f'<td class="n shut" title="{escape(tip)}">{q0(l.get("quantity"))}</td>')
                    elif shut:
                        cells.append(f'<td class="n shut" title="{why}"></td>')
                    elif may_of[fact_of(s_)]:
                        val = q0(l.get("quantity")) if l.get("typed") else ""
                        ph = q0(l.get("default")) if l.get("default") else ""
                        order_by = per(periods[i - lead]) if lead and i - lead >= 0 else per(p["actuals_to"]) if lead else ""
                        tip = (f"order by {order_by} · " if lead else "") + ("the contract's call-off stands unless you type" if ph else "")
                        cells.append(f'<td class="n"><input class="cell" name="q|{escape(code)}|{r["period"]}" value="{val.replace("−", "-").replace(",", "")}" placeholder="{ph}" title="{escape(tip)}" inputmode="decimal"></td>')
                    else:
                        cells.append(f'<td class="n">{q0(l.get("quantity")) if l.get("quantity") else "–"}</td>')
                band = " · ".join(x for x in [f"at least {q0(_f(s_.get('minimum_quantity')))}" if s_.get("minimum_quantity") not in (None, "") else "",
                                              f"at most {q0(_f(s_.get('maximum_quantity')))} a year" if s_.get("maximum_quantity") not in (None, "") else "",
                                              f"{q0(_f(s_.get('period_limit')))} a period" if s_.get("period_limit") not in (None, "") else ""] if x)
                total = sum(_f(next((x for x in r.get("sources") or [] if x["contract_code"] == code), {}).get("quantity")) for r in rows)
                ls_ = [next((x for x in r.get("sources") or [] if x["contract_code"] == code), {}) for r in rows]
                opt, over = sum(_f(x.get("optional")) for x in ls_), sum(_f(x.get("over")) for x in ls_)
                out_ = [per(r["period"]) for r, x in zip(rows, ls_) if x.get("outside")]
                pos = (band + " · " if band else "") + f"{q0(total)} planned here" + (f" · {q0(opt)} of it optional volume" if opt > 0.5 else "") \
                    + (f" · {q0(over)} over the maximum" if over > 0.5 else "") + (f" · outside the right in {', '.join(out_)}" if out_ else "")
                name = (s_.get("contract_name") or code) + (f" — {s_['supplier']}" if s_.get("supplier") else "")
                price = f"{first_price:,.2f}" if first_price is not None else "in force"
                body.append(f'<tr><td>{escape(name)}{" <span class=\"pill dash\">price changed here</span>" if s_.get("price_changed") else ""}</td><td>{_pill(s_["state"])}</td>'
                            f'<td class="n">{price}</td><td class="attr small">{lead} period{"s" if lead != 1 else ""}</td><td class="small muted">{escape(pos)}</td>{"".join(cells)}</tr>')
            tot = [_f(r.get("planned_contract_quantity")) + _f(r.get("planned_market_quantity")) for r in rows]
            own = W.own_sources(p["id"])
            options = "".join(f'<option value="{escape(x["contract_code"])}">{escape(x.get("contract_name") or x["contract_code"])}</option>' for x in srcs if x["state"] != "own" and may_of[fact_of(x)])
            owners = " · ".join(f"{lab} is typed by {(reads.fact_preparer(f_).get('type_name') or 'nobody yet').lower()}" for f_, lab in ((CFACT, "Under contract"), (MFACT, "the open market")))
            rest = W.resting(p["id"])
            may_q = any(may_of[fact_of(x)] for x in srcs)      # a source here whose cells are theirs to type
            form_open = f'<form method="post" action="{url_for("plan.balance_plan")}">{hidden}' if may_q else ""
            return (f'<h2>Behind: planned purchases<span class="count">{len(srcs)} source{"s" if len(srcs) != 1 else ""} for this material at this plant</span></h2>'
                    f'<p class="hint">Type a quantity against the source it is bought from, in the period it is to arrive; its price, lead time and limits are the source\'s, kept by procurement. '
                    f'An agreed contract\'s call-off stands in a cell you leave empty (shown faint); type 0 to take it out. A period inside a source\'s lead time is too late to order and is hatched; a figure typed there before it closed shows in the hatching and can be emptied, and on the open market the push carries it only up to what has been asked for'
                    + (f'; outside the season ({escape(season_says(rows))}) nothing can be bought from any source, the open market included.' if season else ".") + f" {escape(owners)}.</p>"
                    + form_open + f'<div class="scroll"><table class="bal">{_thead(["Source", "", unit_price(unit), "Lead time", "Position"], periods)}<tbody>{"".join(body)}'
                    f'<tr class="sum"><td colspan="5">Total — the two planned purchase rows</td>{_cells(tot)}</tr></tbody></table></div>'
                    + (f'<div class="barrow"><button class="act">Save in this plan</button><span class="small muted">nothing in the main plan changes until you push from My plan</span></div></form>' if may_q else "")
                    + (f'<form class="barrow" method="post" action="{url_for("plan.balance_source")}">{hidden}<b class="small">Add a source I expect</b>'
                       f'<input name="name" placeholder="name" size="22" required><input name="supplier" placeholder="supplier" size="16"><input name="price" placeholder="price" size="7" inputmode="decimal" required>'
                       f'<input name="lead" placeholder="lead, periods" size="5" inputmode="numeric"><button class="act">Add</button>'
                       f'<span class="small muted">held in your plan; it cannot be pushed into the main plan until procurement takes it on</span></form>' if may_of[CFACT] else "")
                    + (f'<form class="barrow" method="post" action="{url_for("plan.balance_source")}">{hidden}<b class="small">Change a price in my plan</b>'
                       f'<select name="code">{options}</select>'
                       f'<input name="price" placeholder="price" size="7" inputmode="decimal" required><button class="act">Change</button></form>' if options else "")
                    + (("<p class='small'><b>This plan rests on what procurement does not hold</b> — it cannot be pushed until the register matches: " + escape("; ".join(rest)) + "</p>") if rest else "")
                    + ("".join(f'<form class="barrow" method="post" action="{url_for("plan.balance_source")}">{hidden}<input type="hidden" name="drop" value="{escape(o["contract_code"])}">'
                               f'<span class="small">{escape(o.get("contract_name") or o["contract_code"])}{" at " + escape(o["price"]) if o.get("price") else ""} — yours</span><button class="act">Take it out</button></form>'
                               for o in own if o.get("input_code") == mat) if may_of[CFACT] else "")
                    + f'<div class="barrow"><a href="{url_for("plan.purchasing_contracts")}">Open in Sources of supply</a></div>')
        if row == "orders":
            hist: dict = {}
            for o in W.structures(p, "dims.ref_open_order"):
                hist.setdefault((o["order_no"], o["line_no"]), []).append(o)
            seen = {}
            for r in rows:
                for o in r.get("orders") or []:
                    seen[(o["order_no"], o["line_no"])] = o
            body = []
            for k, o in sorted(seen.items()):
                trail = sorted(hist.get(k, [o]), key=lambda x: str(x["seen_on"]))
                moved = len(trail) - 1
                says = (f"<b>moved {'once' if moved == 1 else str(moved) + ' times'}</b> · " + " → ".join(f"{escape(str(x['due_date'])[:10])} <span class='muted'>{escape(str(x['seen_on'])[:10])}</span>" for x in trail)
                        if moved else f"<span class='muted'>as first promised, {escape(str(trail[0]['seen_on'])[:10])}</span>")
                held_src = {x["contract_code"] for x in rows[0].get("sources") or []} if rows else set()
                if o.get("delivered") in (True, "True", "true"):
                    says += f" · <b>delivered {escape(str(o.get('delivered_on'))[:10])}</b>, counted in the period it arrived"
                if o.get("source_code") and o["source_code"] not in held_src:
                    says += " · <b>at the price in force</b>: its contract is not one this plan holds"
                vals = [_f(o["quantity"]) if r["period"] == o["period"] else 0 for r in rows]
                body.append(f"<tr><td>{escape(o['order_no'])}</td><td>{escape(o.get('supplier') or '')}</td><td class='attr'>{escape(str(o['due_date'])[:10])}</td><td class='small'>{says}</td>{_cells(vals)}</tr>")
            return (f'<h2>Behind: scheduled receipts<span class="count">{len(seen)} order{"s" if len(seen) != 1 else ""} placed with suppliers</span></h2>'
                    '<p class="hint">Placed with the supplier and not received when the plan opened. Read from the ERP; nothing is typed here. Whoever plans with them at the plant pulls them on My plan when they choose, and pushes them with the planned purchases they bear on; everyone else reads them from the main plan. The ERP holds only the date as it stands, so planning keeps each date it has seen — the grey date is the day it was seen.</p>'
                    + (f'<table class="bal">{_thead(["Order", "Supplier", "Due", "How the date has moved"], periods)}<tbody>{"".join(body)}'
                       f'<tr class="sum"><td colspan="4">Total — the row above</td>{_cells([_f(r.get("scheduled_quantity")) for r in rows])}</tr></tbody></table>' if body else '<p class="muted">No open order for this material here.</p>'))
        if row == "intake":
            fields = rows[0].get("fields") or []
            if not fields:
                return ('<h2>Behind: expected intake</h2><p class="hint">The crop at the supply now expected against its contract, spread over its window.</p>'
                        f'<table class="bal">{_thead(["", ""], periods)}<tbody><tr><td>Expected intake</td><td class="small muted">indicative</td>{_cells([_f(r.get("intake_quantity")) for r in rows])}</tr></tbody></table>')
            lab = {r["term"]: r["label"] for r in W.structures(p, "dims.ref_label")}
            one, many = lab.get("element", "element"), lab.get("elements", "elements")
            hist: dict = {}
            for e in W.structures(p, "plan.supply_estimate"):
                hist.setdefault(e["element_code"], []).append(e)
            per_el = {f_["element_code"]: [next((x for x in r.get("fields") or [] if x["element_code"] == f_["element_code"]), {}).get("quantity", 0.0) for r in rows] for f_ in fields}
            pct = lambda f_: (100.0 * f_["estimate"] / f_["contracted_quantity"]) if _f(f_.get("contracted_quantity")) else 0.0
            def trail(f_) -> str:
                h = sorted(hist.get(f_["element_code"], []), key=lambda x: (str(x["recorded_on"]), str(x["entered_at"])))
                if h:                                         # this season's: recorded within ten months of the estimate standing (#305 (b))
                    import datetime as _dt
                    end = _dt.date.fromisoformat(str(h[-1]["recorded_on"])[:10])
                    h = [x for x in h if (end - _dt.date.fromisoformat(str(x["recorded_on"])[:10])).days <= 300]
                c_ = _f(f_.get("contracted_quantity")) or 1.0
                t = " → ".join(f"{100 * _f(x['quantity']) / c_:.0f} <span class='muted'>{escape(str(x['recorded_on'])[:10])}</span>" for x in h)
                return t + (f" → <b>{pct(f_):.0f}</b> <span class='pill dash'>yours</span>" if f_.get("mine") else "")
            regions = sorted({f_.get("region") or "" for f_ in fields})
            body = []
            for rg in regions:
                fs = [f_ for f_ in fields if (f_.get("region") or "") == rg]
                same = len({round(pct(f_), 3) for f_ in fs}) == 1
                body.append(f'<tr class="reg"><td colspan="3">{escape(rg or "no region")}<span class="from">{len(fs)} {escape(one if len(fs) == 1 else many)}</span></td>'
                            f'<td class="n">{q0(sum(_f(f_["area"]) for f_ in fs))}</td>'
                            f'<td class="n"><input class="cell" name="r|{escape(rg)}" value="{("%.0f" % pct(fs[0])) if same else ""}" placeholder="mixed" inputmode="decimal"></td><td></td><td></td>'
                            f'{_cells([sum(per_el[f_["element_code"]][i] for f_ in fs) for i in range(len(rows))])}</tr>')
                for f_ in fs:
                    body.append(f'<tr><td>{escape(f_.get("supplier") or f_["contract_code"])}</td><td>{escape(f_.get("element_name") or f_["element_code"])}</td>'
                                f'<td class="small">{escape(f_.get("variety_name") or "")}</td><td class="n">{q0(_f(f_["area"]))}</td>'
                                f'<td class="n"><input class="cell" name="e|{escape(f_["element_code"])}" value="{pct(f_):.0f}" inputmode="decimal"></td>'
                                f'<td class="n"><input class="cell" style="width:3rem" name="s|{escape(f_["element_code"])}" value="{f_.get("shift") or 0}" inputmode="numeric" title="periods earlier (below zero) or later than the variety\'s window"></td>'
                                f'<td class="small">{trail(f_)}</td>{_cells(per_el[f_["element_code"]])}</tr>')
            prep = reads.fact_preparer(W.ESTIMATE_FACT) or {}
            return (f'<h2>Behind: expected intake<span class="count">{len(fields)} {escape(many)} delivering to this plant</span></h2>'
                    f'<p class="hint">The estimate on each {escape(one)} is kept by {escape(prep.get("type_name") or "nobody yet")}: the share of what it was contracted to yield now expected, and how many periods its intake runs earlier or later than its variety\'s window. '
                    f'Type on a {escape(one)}, or on a region\'s line to set every {escape(one)} in it. A change made here is held in your plan; a snapshot records it only if you keep the estimates, and otherwise says whose they are.</p>'
                    f'<form method="post" action="{url_for("plan.balance_estimate")}">{hidden}'
                    f'<div class="scroll"><table class="bal">{_thead(["Grower", one.capitalize(), "Variety", "ha", "Now expected, % of contract", "Shift", "How it has moved"], periods)}<tbody>{"".join(body)}'
                    f'<tr class="sum"><td colspan="7">Total — the row above</td>{_cells([_f(r.get("intake_quantity")) for r in rows])}</tr></tbody></table></div>'
                    '<div class="barrow"><button class="act">Save in this plan</button><span class="small muted">empty a field\'s figure to read the estimate standing again</span></div></form>')
        if row == "transfers":
            hold = W.holds(p).get(mat, [])
            other = [x for x in hold if x != plant]
            scope = reads.prepares(who, TFACT)
            ok = len(other) == 1 and bool(scope) and ("ALL" in scope or {plant, other[0]} <= scope) and W.applies(p, {"input_code": mat, "from_plant": other[0], "to_plant": plant})
            vals = [_f(r.get("transfer_quantity")) for r in rows]
            if ok:
                cells = "".join(f'<td class="n"><input class="cell" name="t|{r["period"]}" value="{(q0(v).replace("−", "-").replace(",", "")) if v else ""}" inputmode="decimal"></td>' for r, v in zip(rows, vals))
                return (f'<h2>Behind: transfers<span class="count">with {escape(plants.get(other[0], other[0]))}</span></h2>'
                        '<p class="hint">Type this plant\'s net in a period: above zero comes in from the other plant, below zero goes out to it; the other plant\'s balance moves with it. A transfer leaves and arrives in the same period.</p>'
                        f'<form method="post" action="{url_for("plan.balance_transfer")}">{hidden}<input type="hidden" name="other" value="{escape(other[0])}">'
                        f'<table class="bal">{_thead(["Net with " + plants.get(other[0], other[0])], periods)}<tbody><tr><td></td>{cells}</tr></tbody></table>'
                        f'<div class="barrow"><button class="act">Save in this plan</button><a href="{url_for("plan.transfers")}">Freight and the lane, on Transfers</a></div></form>')
            why = ("no other plant of this plan holds it" if not other else "more than one other plant holds it") if len(other) != 1 else \
                  "transfers are typed by someone whose roles prepare them at both plants" if not (scope and ("ALL" in scope or {plant, other[0]} <= scope)) else "both plants' consumption must be received"
            return (f'<h2>Behind: transfers</h2><p class="hint">Read only here: {escape(why)}.</p>'
                    f'<table class="bal">{_thead([""], periods)}<tbody><tr><td>Net</td>{_cells(vals)}</tr></tbody></table>')
        if row == "usage":
            by = usage_by_product(p, mat, plant)
            names_m = {r["material_code"]: r["material_name"] for r in q("select material_code, material_name from dims.dim_material")}
            bills_names = {(b["plant_code"], b["parent_material"], b["bill_code"]): b["bill_name"] for b in W.structures(p, "dims.ref_bill")}
            marks = bills.not_in_erp()                    # a bill planning holds before the ERP does: the mark follows it down (#392 (g))
            body = "".join(f"<tr><td>{escape(names_m.get(m, m))}</td><td class='small'>{escape(bills_names.get((plant, m, b), b))}"
                           + ("<div><b>not yet in the ERP</b></div>" if (plant, m, b) in marks else "") + f"</td>{_cells([v.get(r['period'], 0.0) for r in rows])}</tr>"
                           for (m, b), v in sorted(by.items(), key=lambda kv: -sum(kv[1].values())))
            n_marked = sum(1 for (m, b), v in by.items() if (plant, m, b) in marks and sum(v.values()) > 0)
            return (f'<h2>Behind: usage in production<span class="count">{len({m for m, _ in by})} products consume this material here</span></h2>'
                    + requirement_panel(p, rows, mat, plant, who, unit, periods, hidden)
                    + '<p class="hint">Usage at policy is worked from the production plan through the bill each product is on, nothing typed. Another bill of a product may be put in use for chosen periods, below: it moves usage at policy at once, and the planned amount only when it is refreshed.</p>'
                    + (f'<table class="bal">{_thead(["Product", "Bill in use"], periods)}<tbody>{body}<tr class="sum"><td colspan="2">Total — usage at policy</td>{_cells([_f(r.get("policy_requirement")) for r in rows])}</tr></tbody></table>'
                       + (f'<p class="hint"><b>Part of this usage is drawn through a bill not yet in the ERP</b> — {n_marked} product{"s" if n_marked != 1 else ""} above. It counts as any other until the ERP holds the bill.</p>' if n_marked else "")
                       if body else "<p class='muted'>The split by product needs this plan's copies to hold production and the bills; take a new copy on My plan.</p>")
                    + bills.panel(p, who, plant))
        if row == "life":                                # stock by days of life left (#336)
            bs = bands()
            by = [[0.0] * len(rows) for _ in bs]
            for i, r in enumerate(rows):
                for left, qty in r.get("layers") or []:
                    k = next((j for j, (hi, _) in enumerate(bs) if hi is None or left < float(hi)), len(bs) - 1)
                    by[k][i] += qty
            opening = W.structures(p, "dims.ref_stock_layer")
            first = [x for x in opening if x.get("input_code") == mat and x.get("plant_code") == plant]
            o0 = _f(rows[0].get("opening_quantity")) if rows else 0.0
            said = " · ".join(f"{q0(o0 * _f(x.get('share')))} {unit} with {int(_f(x.get('days_left')))} days left" for x in first) if first else \
                (f"{q0(o0)} {unit} at full life" if life is not None else f"{q0(o0)} {unit}, which keeps without end")
            body = "".join(f"<tr><td>{escape(lab)}</td>{_cells(by[j])}</tr>" for j, (_, lab) in enumerate(bs))
            ran = "".join((f'<td class="n short">{q0(_f(r.get("excess_quantity")))}</td>' if _f(r.get("excess_quantity")) else '<td class="n">–</td>') for r in rows)
            link = url_for("plan.material_purchases", material=mat, plant=plant, row="excess")
            return (f'<h2>Behind: stock by days of life left<span class="count">{(str(life) + " days of life when new") if life is not None else "keeps without end"}</span></h2>'
                    f'<p class="hint">Opening stock as read from the ERP: {escape(said)}. Each receipt in the plan adds a layer at full life; usage takes the stock with the least life left first. No lot is followed.</p>'
                    f'<table class="bal">{_thead(["Days of life left at the end of the period"], periods)}<tbody>'
                    + (f'<tr><td>Ran out of life in the period</td>{ran}</tr>' if life is not None else '') + body
                    + f'<tr class="sum"><td>Stock at the end of the period</td>{_cells([sum(b[i] for b in by) for i in range(len(rows))])}</tr></tbody></table>'
                    + (f'<p class="small"><a href="{escape(link)}">What is done with stock that runs out of life: the excess perishable stock row</a></p>' if life is not None else ''))
        if row in ("excess", "short", "made", "sales"):
            return allocation_panel(row, p, rows, mat, plant, who, unit, names, periods, hidden)
        # nothing chosen: what needs attention
        items = []
        low = [per(r["period"]) for r in rows if r.get("short") or r.get("below_cover")]
        items.append(f"<li><b>{'Short' if any(r.get('short') for r in rows) else 'Below cover'} in {', '.join(low)}.</b></li>" if low else "<li>Supply meets requirement in every period.</li>")
        ex = sum(_f(r.get("excess_quantity")) for r in rows)
        if ex > 0.5:
            items.append(f"<li><b>{q0(ex)} {escape(unit)} of excess perishable stock</b> to be dealt with.</li>")
        for s_ in rows[0].get("sources") or []:
            if s_["state"] != "agreed":
                tot = sum(_f(next((x for x in r.get("sources") or [] if x["contract_code"] == s_["contract_code"]), {}).get("quantity")) for r in rows)
                if tot > 0.5:
                    items.append(f"<li><b>{q0(tot)} {escape(unit)} rests on {escape(s_.get('contract_name') or s_['contract_code'])}</b>, which is {escape(STATE.get(s_['state'], s_['state']))}.</li>")
        hist: dict = {}
        for o in W.structures(p, "dims.ref_open_order"):
            if o["input_code"] == mat and o["plant_code"] == plant:
                hist.setdefault(o["order_no"], []).append(o)
        for no, tr in sorted(hist.items()):
            if len(tr) > 1:
                tr = sorted(tr, key=lambda x: str(x["seen_on"]))
                items.append(f"<li><b>Order {escape(no)} has moved to {escape(str(tr[-1]['due_date'])[:10])}</b>, first promised {escape(str(tr[0]['due_date'])[:10])}.</li>")
        return ('<h2>What needs attention</h2><p class="hint">Nothing is selected. Click a row of the balance to see and change what is behind it.</p>'
                f'<ul class="todo">{"".join(items)}</ul>')

    def requirement_panel(p: dict, rows: list[dict], mat: str, plant: str, who: str, unit: str, periods: list[str], hidden: str) -> str:
        """The planned requirement behind usage (ambiguity #387 (d)): the planned amount a period, typed over by whoever prepares it
        at the plant, with a reason; and the refresh, at the plant, the whole fact — which lists the adjustments it would
        overwrite and asks once whether to keep them."""
        keeps = W.keeps_requirement(p, plant)
        owner = (reads.fact_preparer(RFACT).get("type_name") or "nobody yet").lower()
        if not keeps:
            return (f'<p class="hint">The planned amount here is the main plan\'s, as its consumption copy holds it: it is held by the {escape(owner)} at this plant, '
                    'who adjusts and pushes it. Pull the consumption on My plan to take it again.</p>')
        may = reads.may_enter(who, RFACT, plant)
        mine = {(r["input_code"], r["period"]): r for r in W.planned(p["id"]) if r["plant_code"] == plant}
        cells = []
        for r in rows:
            c = mine.get((mat, r["period"])) or {}
            is_adj = str(c.get("adjusted") or "").lower() == "true"
            val = q0(_f(c.get("quantity"))).replace(",", "").replace("−", "-") if is_adj else ""
            ph = q0(_f(r.get("policy_requirement"))).replace(",", "")
            cells.append(f'<td class="n"><input class="cell" name="u|{r["period"]}" value="{val}" placeholder="{ph}" inputmode="decimal" title="{escape(c.get("reason") or "")}"></td>'
                         if may else f'<td class="n">{q0(_f(r.get("consumption_quantity")))}</td>')
        why = sorted({c.get("reason") or "" for c in mine.values() if str(c.get("adjusted") or "").lower() == "true" and c["input_code"] == mat} - {""})
        adj = W.adjusted(p["id"], plant)
        names = {r["material_code"]: r.get("material_name") or r["material_code"] for r in W.structures(p, "dims.dim_input_material")}
        listed = "".join(f"<tr><td>{escape(names.get(a['input_code'], a['input_code']))}</td><td>{per(a['period'])}</td><td class='n'>{q0(_f(a['quantity']))}</td>"
                         f"<td class='n'>{q0(_f(a.get('calculated')))}</td><td class='small'>{escape(a.get('reason') or '')}</td></tr>" for a in adj)
        refresh = (f'<form class="barrow" method="post" action="{url_for("plan.balance_requirement_refresh")}">{hidden}'
                   + (f'<div style="flex-basis:100%"><b class="small">Refresh the planned requirement at this plant</b> — takes the plant\'s production again and sets every '
                      f'material and period to usage at policy as it then stands. You have adjusted {len(adj)} cell{"s" if len(adj) != 1 else ""} here:</div>'
                      f'<table class="bal"><thead><tr><th>{escape(dim('material', 'material'))}</th><th>{escape(dim('period', 'period'))}</th><th class="n">Planned</th><th class="n">At policy when filled</th><th>Reason</th></tr></thead><tbody>{listed}</tbody></table>'
                      '<button class="act" name="keep" value="1">Refresh, keeping my adjustments</button><button class="act" name="keep" value="0">Refresh, overwriting them</button>'
                      if adj else '<b class="small">Refresh the planned requirement at this plant</b><button class="act" name="keep" value="0">Refresh</button>'
                      '<span class="small muted">takes the plant\'s production again and sets the planned amount to usage at policy as it then stands</span>')
                   + '</form>') if may else ""
        return (f'<h3>Planned requirement</h3><p class="hint">Usage in production is the planned amount, held by the {escape(owner)} at this plant: it was filled from usage at policy '
                'and stands still while production moves, until it is refreshed. Type a figure to adjust a period, with a reason; empty it to take usage at policy as last filled. '
                'Nothing in the main plan changes until you push from My plan.' + (f' Adjusted here: {escape("; ".join(why))}.' if why else "") + '</p>'
                + (f'<form method="post" action="{url_for("plan.balance_requirement")}">{hidden}' if may else "")
                + f'<div class="scroll"><table class="bal">{_thead(["Planned amount"], periods)}<tbody><tr><td></td>{"".join(cells)}</tr>'
                f'<tr class="ref"><td>Usage at policy</td>{_cells([_f(r.get("policy_requirement")) for r in rows])}</tr></tbody></table></div>'
                + (f'<div class="barrow"><label class="small">Reason <input name="reason" size="40" placeholder="why the planned amount differs"></label>'
                   '<button class="act">Save in this plan</button></div></form>' if may else "")
                + refresh)

    def season_says(rows: list[dict]) -> str:
        s_ = rows[0].get("season") or []
        return f"{per(s_[0])} to {per(s_[-1])} in this plan" if s_ else ""

    def unit_price(unit: str) -> str:
        return f"$ a {unit}" if unit else "Price"

    NOT_SENT = ("<p class='small'><b>Pushed as a piece of its own</b>, by whoever prepares the allocation of supply. What it makes and sells "
                "moves the balances; what it packs or shares is a term of production at the plant, here and in the main plan alike: a pack is "
                "made in its period and held as finished stock, so the weeks after it ask the plant for less; a share takes the plant's "
                "proposal's place and the weeks after ask again. A figure the plant typed stands over both.</p>")

    def allocation_panel(row: str, p: dict, rows: list[dict], mat: str, plant: str, who: str, unit: str, names: dict, periods: list[str], hidden: str) -> str:
        """The allocation of supply behind its rows (#302, #307, #308): the excess — what this material is made into, packed as,
        sold, or written off; the shortage — what each product that takes it gets; an intermediate's own production and its
        sales. Typed by anyone in their own plan; pushed by whoever prepares it (#302 (e))."""
        al = [a for a in W.allocation(p["id"]) if a["plant_code"] == plant]
        mk = W.structures(p, "dims.ref_making_bill")
        mnames = {r["material_code"]: r.get("material_name") or r["material_code"] for r in q("select material_code, material_name from dims.dim_material")}
        val = lambda kind, use, per_: next((_f(a["quantity"]) for a in al if a["use_kind"] == kind and a["use"] == use and a["period"] == per_ and a["input_code"] == mat), 0.0)
        def inputs(kind, use, shut=None):
            return "".join((f'<td class="n shut"></td>' if shut and shut[i] else
                            f'<td class="n"><input class="cell" name="a|{kind}|{escape(use)}|{r["period"]}" value="{(q0(val(kind, use, r["period"])).replace(",", "")) if val(kind, use, r["period"]) else ""}" inputmode="decimal"></td>')
                           for i, r in enumerate(rows))
        form = f'<form method="post" action="{url_for("plan.balance_allocate")}">{hidden}<input type="hidden" name="row" value="{row}">'
        save = '<div class="barrow"><button class="act">Save in this plan</button></div></form>'
        by = usage_by_product(p, mat, plant)
        products = sorted({m for m, _ in by}, key=lambda m: mnames.get(m, m))
        if row == "excess":
            left = [_f(r.get("excess_quantity")) for r in rows]                # what is left after every use: written off
            ex = [_f(r.get("excess_before_making", r.get("excess_quantity"))) for r in rows]   # before making takes its share (#367 (e))
            makes = [b for b in mk if b["input_code"] == mat and b["plant_code"] == plant]
            body = "".join(f'<tr><td>Make {escape(names.get(b["output_code"], b["output_code"]))}</td><td class="small muted">{escape(b["bill_name"])}, yield {_f(b["yield_pct"]):.0f}%; arrives on that material\'s balance</td>{inputs("make", b["bill_code"])}</tr>' for b in makes)
            made = W.production(p).get(plant) or {}
            packed = {a["use"] for a in al if a["use_kind"] == "pack" and a["input_code"] == mat}
            body += "".join(f'<tr><td>Pack more {escape(mnames.get(m, m))}</td><td class="small muted">beyond the demand plan: its production rises, and every material it takes</td>{inputs("pack", m)}</tr>'
                            + (f'<tr><td></td><td class="small muted">its finished stock at the plant, period end — what the pack holds ahead of demand</td>'
                               f'{_cells([(made.get((m, r["period"])) or {}).get("finished_stock") or 0.0 for r in rows])}</tr>' if m in packed else "")
                            for m in products)
            body += f'<tr><td>Sell</td><td class="small muted">at an indicative price; leaves the balance as a sale</td>{inputs("sell", mat)}</tr>'
            body += f'<tr><td>Write off</td><td class="small muted">calculated: whatever is left, at cost: the excess perishable stock row</td>{_cells(left)}</tr>'
            return (f'<h2>Behind: excess perishable stock — the allocation of supply<span class="count">{q0(sum(ex))} {escape(unit)} more than production uses in time</span></h2>'
                    '<p class="hint">Supply beyond what production uses before its life runs out. Say what is done with it, in the period it arises: one line for each bill that makes something of it, '
                    'one for each product it can be packed into beyond demand, a sale; what is left is written off. Each takes it out of this row: what is made of it leaves as its own row, taken into making, at its cost.</p>'
                    + NOT_SENT + form + f'<div class="scroll"><table class="bal">{_thead(["Use", ""], periods)}<tbody>{body}'
                    f'<tr class="sum"><td colspan="2">Excess before making</td>{_cells(ex)}</tr></tbody></table></div>' + save)
        if row == "short":
            avail = [_f(r.get("consumption_quantity")) + min(0.0, _f(r.get("closing_quantity"))) for r in rows]
            body = "".join(f'<tr><td>{escape(mnames.get(m, m))}</td><td class="small muted">demand takes {q0(sum(v for (mm, _), d in by.items() if mm == m for v in d.values()))} {escape(unit)} over the plan</td>'
                           f'{_cells([sum(d.get(r["period"], 0.0) for (mm, _), d in by.items() if mm == m) for r in rows])}</tr>'
                           f'<tr><td></td><td class="small">gets</td>{inputs("share", m)}</tr>' for m in products)
            return (f'<h2>Behind: short of requirement — the allocation of supply<span class="count">{len(products)} product{"s" if len(products) != 1 else ""} take this material here</span></h2>'
                    '<p class="hint">Where supply is less than production asks for, say what each product gets, in this material; its production in the period is set to what that makes. '
                    'The shares may not add to more than there is. Until they are entered, the shortage stands and nothing is cut.</p>' + NOT_SENT + form
                    + f'<div class="scroll"><table class="bal">{_thead(["Product", ""], periods)}<tbody>{body}'
                    f'<tr class="sum"><td colspan="2">There is, to share</td>{_cells(avail)}</tr></tbody></table></div>' + save)
        if row == "made":
            bills_ = [b for b in mk if b["output_code"] == mat and b["plant_code"] == plant]
            body = ""
            for b in bills_:
                fresh_q = [next((_f(a["quantity"]) for a in W.allocation(p["id"]) if a["plant_code"] == plant and a["use_kind"] == "make" and a["use"] == b["bill_code"] and a["period"] == r["period"]), 0.0) for r in rows]
                body += (f'<tr><td>{escape(b["bill_name"])}</td><td>{escape(names.get(b["input_code"], b["input_code"]))} in</td><td class="small muted">given this use on its balance</td>{_cells(fresh_q)}</tr>'
                         f'<tr><td></td><td>{escape(names.get(mat, mat))} out</td><td class="small muted">yield {_f(b["yield_pct"]):.0f}% · cost of making: its cost basis ÷ yield + {_f(b.get("conversion_cost")):,.0f}</td>{_cells([x * _f(b["yield_pct"]) / 100 for x in fresh_q])}</tr>')
            return (f'<h2>Behind: receipts from own production<span class="count">{len(bills_)} bill{"s" if len(bills_) != 1 else ""} make this material here</span></h2>'
                    '<p class="hint">Made from another material, in the period that material is given this use on its own balance; nothing is typed here. Valued at its cost of making, so a product made through it carries that cost.</p>'
                    + NOT_SENT + f'<table class="bal">{_thead(["Bill", "", ""], periods)}<tbody>{body}<tr class="sum"><td colspan="3">Total — the row above</td>{_cells([_f(r.get("made_quantity")) for r in rows])}</tr></tbody></table>'
                    + "".join(f'<div class="barrow"><a href="{url_for("plan.material_purchases", material=b["input_code"], plant=plant, row="excess")}">Change it on the {escape(names.get(b["input_code"], b["input_code"]))} balance</a></div>' for b in bills_))
        return (f'<h2>Behind: sales</h2><p class="hint">This material sold, in the period, at an indicative price; it leaves the balance at its cost. No revenue is carried.</p>'
                + NOT_SENT + form + f'<table class="bal">{_thead(["", ""], periods)}<tbody><tr><td>Sell</td><td class="small muted">quantity</td>{inputs("sell", mat)}</tr></tbody></table>' + save)

    def per_case(p: dict, mat: str, plant: str) -> dict:
        """What a case of each product draws of the material in each period, through its bill in use in the plan."""
        import duckdb
        from calc import bills as B
        meta = W.copy_meta(p, p["reads"]["consumption"].get(plant))
        if not meta or not W.worked(p, W._plans_dir() / p["id"] / "copies" / meta["copy"]):
            return {}
        con = duckdb.connect()
        try:
            T0 = W._tables(p, plant, meta, con)
            base = (W._plans_dir() / p["id"] / "copies" / meta["copy"] / "plan.production_requirement.csv").as_posix().replace("'", "''")
            T = lambda t: f"read_csv_auto('{base}', header=true)" if t == "plan.production_requirement" else T0(t)   # before the allocation
            sql = (f"select u.material_code, u.period, sum(u.quantity) / nullif(max(c.quantity), 0) from ({B.usage_sql(T)}) u "
                   f"join {T('plan.production_requirement')} c on c.material_code = u.material_code and c.period = u.period and c.plant_code = u.plant_code "
                   f"where u.input_code = ? group by 1, 2")
            return {(m, per_): float(x) for m, per_, x in con.execute(sql, [mat]).fetchall() if x}
        except Exception:                  # noqa: BLE001
            return {}
        finally:
            con.close()

    def usage_by_product(p: dict, mat: str, plant: str) -> dict:
        """Usage of the material at the plant by product and bill, in the plan — `calc.bills.usage_sql` over its copies."""
        import duckdb
        from calc import bills as B
        meta = W.copy_meta(p, p["reads"]["consumption"].get(plant))
        if not meta or not W.worked(p, W._plans_dir() / p["id"] / "copies" / meta["copy"]):
            return {}
        con = duckdb.connect()
        try:
            T = W._tables(p, plant, meta, con)
            out: dict = {}
            for m, b, per_, x in con.execute(f"select material_code, bill_code, period, sum(quantity) from ({B.usage_sql(T)}) u where input_code = ? group by 1, 2, 3", [mat]).fetchall():
                out.setdefault((m, b), {})[per_] = float(x or 0.0)
            return out
        except Exception:                  # noqa: BLE001 — a copy that cannot be worked this way shows no split
            return {}
        finally:
            con.close()

    def ibp_view(version: str | None, who: str, active: str = "main_balance") -> str:
        """What stands in an IBP plan, read only (ambiguity #339): its balance at the last run, material and plant two filters."""
        version = version or reads.default_version()
        name = reads.plan_codes().get(version, (version, version))[1] if version else "none"
        stock = q("select * from plan.material_stock where version_id = ? order by period", version) if version else []
        info = {r["material_code"]: r for r in q("select * from dims.dim_input_material")}
        names = {k: r.get("material_name") or k for k, r in info.items()}
        mats = sorted({(r["input_code"], names.get(r["input_code"], r["input_code"])) for r in stock}, key=lambda x: x[1])
        plant_codes = sorted({r["plant_code"] for r in stock})
        mat = request.args.get("material") or (mats[0][0] if mats else "")
        plant = request.args.get("plant") or next((r["plant_code"] for r in stock if r["input_code"] == mat), plant_codes[0] if plant_codes else "")
        plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
        rows = [r for r in stock if r["input_code"] == mat and r["plant_code"] == plant]
        life = (info.get(mat) or {}).get("life_days")
        life = int(_f(life)) if life not in (None, "") else None
        fresh = life == 0
        k = next(iter(q("select * from dims.ref_key_material where input_code = ? and plant_code = ?", mat, plant)), {})
        cover = _f(k.get("cover_periods"))
        unit = (info.get(mat) or {}).get("base_uom") or ""
        head = " · ".join(x for x in [unit, "fresh, used in the period it arrives" if fresh else (f"cover {cover:g} period{'s' if cover != 1 else ''}" if cover else ""),
                                      f"{life} days of life when new" if life and not fresh else ("keeps without end" if life is None and rows else "")] if x)
        whose = "You are looking at the main plan, not a material plan of yours" if W.plans(who) else "You keep no material plan reading it"
        try:
            pushed = {r["period"]: r for r in q("select period, adjusted, reason from plan.planned_requirement where version_id = ? and input_code = ? and plant_code = ?",
                                                version, mat, plant)}
        except Exception:            # noqa: BLE001 — a warehouse before the planned requirement
            pushed = {}
        adj = [((pushed[r["period"]].get("reason") or "") if (pushed.get(r["period"]) or {}).get("adjusted") else None) for r in rows]
        try:
            marked = bills.marked_usage(version, mat, plant)          # usage drawn through a bill not yet in the ERP (#392 (g))
        except Busy:
            raise
        except Exception:                # noqa: BLE001 — a warehouse from before the bills said where they live
            marked = []
        table = table_of(rows, fresh, life, adj=adj) if rows else []
        marked_again = look_again(table, version, plant)
        return page(IBP_PAGE, marked=marked, marked_again=marked_again, again_legend=again.mark("something this depends on was pushed after it was"), again_in=None, title="Material balance", active=active, width="none", version=version, name=name, materials=mats, plant_codes=plant_codes,
                    mat=mat, plant=plant, plants=plants, names=names, rows=rows, periods=[r["period"] for r in rows], table=table,
                    head=head, whose=whose, fresh=fresh, per=per, q0=q0)

    def view():
        c = ctx_fn(); who = who_fn()
        p = W.plan(c.get("purchasing"))
        if request.args.get("ibp") or not W.may_open(who, p):      # what stands in the IBP plan, read only (#339)
            return ibp_view(request.args.get("ibp") or c.get("version"), who, "main_balance" if request.args.get("ibp") else "purchases")
        names = {r["material_code"]: r.get("material_name") or r["material_code"] for r in W.structures(p, "dims.dim_input_material")}
        info = {r["material_code"]: r for r in W.structures(p, "dims.dim_input_material")}
        keys = {(k["input_code"], k["plant_code"]): k for k in W.structures(p, "dims.ref_key_material")}
        held = sorted({i for i, pl in keys if pl in p["plants"]}, key=lambda i: names.get(i, i))
        mats = [(i, names.get(i, i)) for i in held]
        mat, plant = chosen(p, mats)
        plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
        everything = W.balance(p)
        rows = sorted([r for r in everything if r["input_code"] == mat and r["plant_code"] == plant], key=lambda r: r["period"])
        periods = [r["period"] for r in rows]
        k = keys.get((mat, plant)) or {}
        unit = (info.get(mat) or {}).get("base_uom") or ""
        life = rows[0].get("life") if rows else None
        life = int(_f(life)) if life not in (None, "") else None
        fresh = life == 0
        cover = _f(k.get("cover_periods"))
        head = " · ".join(x for x in [unit, "fresh, used in the period it arrives" if fresh else (f"cover {cover:g} period{'s' if cover != 1 else ''}" if cover else ""),
                                      f"in season {season_says(rows)}" if rows and rows[0].get("season") else "", f"{life} days of life when new" if life and not fresh else ("keeps without end" if life is None and rows else "")] if x)
        row = request.args.get("row") or ""
        against = request.args.get("against") or ""
        # a plan's branches are offered as plans are (#430 (b)); a branch is compared with the plan it was asked on and its siblings
        root = p.get("branch_of") or p["id"]
        againsts = [(f"plan:{o['id']}", o["name"]) for o in W.plans(who) if o["id"] != p["id"]] + \
                   [(f"plan:{b['id']}", f"{b['name']} — a branch") for b in W.branches_of(root) if b["id"] != p["id"]] + [("stands", "What stands in the main plan this plan reads")] + \
                   [(k, l) for k, l, _ in W.points_of(p)]
        made_here = any(b["output_code"] == mat and b["plant_code"] == plant for b in W.structures(p, "dims.ref_making_bill"))
        takes_here = any(b["input_code"] == mat and b["plant_code"] == plant for b in W.structures(p, "dims.ref_making_bill"))
        mine_req = {r["period"]: r for r in W.planned(p["id"]) if r["plant_code"] == plant and r["input_code"] == mat} if W.keeps_requirement(p, plant) else {}
        adj = [(mine_req[x].get("reason") or "") if str((mine_req.get(x) or {}).get("adjusted") or "").lower() == "true" else None for x in periods]
        table = table_of(rows, fresh, life, made_here, takes_here, adj) if rows else []
        main = again.main_of(p)                                 # its marks, as the main plan it would be pushed into stands (#394 (e))
        marked_again = look_again(table, main, plant, who)
        if against.startswith("plan:") and against not in dict(againsts):   # reached by turning a comparison round from a plan this one does not list
            o = W.plan(against[5:])
            if o and (o["owner"] == p["owner"] or W.may_open(who, o)):
                againsts.append((against, o["name"]))
        cmp, cmp_name, cmp_says = (compared(p, mat, plant, against, len(rows), periods) if against and rows else (None, "", ""))
        # the comparison turned round in one move: the other plan opened as the balance, this one compared with it
        turn = url_for("plan.material_purchases", purchasing=against[5:], material=mat, plant=plant, against=f"plan:{p['id']}") \
            if cmp is not None and against.startswith("plan:") else ""
        if cmp is not None:
            for t in table:
                sign = t.get("sign", 1)
                t["c"] = [(sign * _f(cmp[x].get(t["key"])) if x in cmp and (t["key"] in cmp[x]) else None) for x in periods]
        grades = []
        if rows:
            lr = rows[-1]
            grades = [(GRADE_SAYS[g], _f(lr.get(f"closing_{g}"))) for g in ("on_hand", "confirmed", "firm", "indicative", "speculative") if _f(lr.get(f"closing_{g}")) > 0.5]

        def here(**kw):
            a = {"material": mat, "plant": plant, "against": against or None, "row": row or None, **kw}
            return url_for("plan.material_purchases", **{x: v for x, v in a.items() if v}) + ("#behind" if kw.get("row") else "")
        kind = W.kind_of(p)                                      # which it is, beside its name (#431 (j))
        return page(PAGE, title="Material balance", active="purchases", width="none", p=p, marked_again=marked_again,
                    kind_said={W.MY_PLAN: "My plan", W.SCENARIO: "a scenario of yours", W.BRANCH: "a branch"}[kind],
                    branch_of_name=(W.plan(p["branch_of"]) or {}).get("name", "a plan") if p.get("branch_of") else "",
                    again_legend=again.mark("something this depends on was pushed after it was"),
                    again_in=reads.plan_codes().get(main, (main, main))[1] if main else None, materials=mats, mat=mat, plant=plant, plants=plants, names=names, held_mats=held,
                    rows=rows, periods=periods, table=table, row=row, behind=behind(row, p, rows, mat, plant, who, unit, names, plants, periods, life) if rows else "",
                    head=head, fresh=fresh, grades=grades, last=rows[-1]["period"] if rows else None, cmp=cmp is not None, cmp_name=cmp_name, cmp_says=cmp_says,
                    cmp_short=("vs " + cmp_name) if cmp_name else "", turn=turn, against=against, againsts=againsts, per=per, q0=q0, here=here,
                    last_receipt=session.last if isinstance(session.last, dict) and session.last.get("act") in ("balance.plan", "balance.source", "balance.transfer", "balance.estimate", "balance.allocate", "balance.requirement") else None)

    @bp.get("/purchasing/balance")
    def material_purchases():
        try:
            return view()
        except Busy as e:
            return busy("Material balance", e)

    @bp.get("/supply/balance")
    def main_balance():
        """The main plan's balance from the main plan's own menu, read only, whether or not the person keeps a plan."""
        try:
            return ibp_view(ctx_fn().get("version"), who_fn())
        except Busy as e:
            return busy("Material balance", e)

    def _mine(who: str) -> dict | None:
        p = W.plan(ctx_fn().get("purchasing"))
        return p if W.may_open(who, p) else None

    def _back() -> str:
        b = request.form.get("back") or url_for("plan.material_purchases")
        return b if b.startswith("/") and not b.startswith("//") else url_for("plan.material_purchases")

    @bp.post("/purchasing/balance/plan")
    def balance_plan():
        """Planned purchases typed behind their rows: a quantity on a source in the period it arrives (#298 (b)); emptied, the
        cell is taken away and a contract's call-off stands again. Refused in a closed period — out of season, or inside
        the source's lead time — and where the person does not prepare the quantities at the plant."""
        f = request.form; who = who_fn(); p = _mine(who)
        mat, plant = f.get("material") or "", f.get("plant") or ""
        bad, cells, asked = [], {}, set()
        if p:
            rows = {r["period"]: r for r in W.balance(p) if r["input_code"] == mat and r["plant_code"] == plant}
            order = sorted(rows)
            late = lead_shut()
            have = {(r.get("source_code") or "", r["period"]): r for r in W.typed(p["id"]) if r["input_code"] == mat and r["plant_code"] == plant}
            for name, raw in f.items():
                tag, _, rest = name.partition("|")
                if tag != "q":
                    continue
                code, _, period = rest.rpartition("|")
                r = rows.get(period)
                l = next((x for x in (r or {}).get("sources") or [] if x["contract_code"] == code), None)
                raw = raw.strip().replace(",", "").replace("−", "-")
                was = have.get((code, period))
                if raw == "" and not was:
                    continue
                if r is None or l is None:
                    bad.append(f"{code} in {per(period)}: not a source of this material at this plant"); continue
                asked.add(fact_of(l))
                if not reads.may_enter(who, fact_of(l), plant):          # a cell of the other owner's: the form shows it as a figure (#372 (g))
                    bad.append(f"{l.get('contract_name') or code} in {per(period)}: typed by whoever prepares {'the open market' if fact_of(l) == MFACT else 'purchases under contract'} at this plant"); continue
                lead = int(_f(l.get("lead_periods")))
                if not l.get("closed") and late(period, lead, order.index(period)):   # inside the lead time: a figure there may be emptied (#399 (e))
                    if raw == "" and was:
                        cells[(mat, plant, code, period)] = None; continue
                    try:
                        same = bool(was) and abs(_f(was.get("quantity")) - float(raw)) <= 0.5   # the figure shown, as the cell rounds it, posted back
                    except ValueError:
                        same = False
                    if raw and not same:
                        bad.append(f"{l.get('contract_name') or code} in {per(period)}: inside its lead time of {lead} period{'s' if lead != 1 else ''} — a figure there may be emptied, not typed")
                    continue
                if l.get("closed"):
                    if raw:
                        bad.append(f"{l.get('contract_name') or code} in {per(period)}: " + ("out of season — nothing can be bought" if l.get("closed") else f"inside its lead time of {lead} period{'s' if lead != 1 else ''}"))
                    continue
                if raw == "":
                    cells[(mat, plant, code, period)] = None; continue
                try:
                    x = float(raw)
                except ValueError:
                    bad.append(f"{raw!r} for {code} in {per(period)}"); continue
                if x < 0:
                    bad.append(f"{code} in {per(period)}: a quantity not below zero"); continue
                if was and abs(_f(was.get("quantity")) - x) < 1e-9:
                    continue
                cells[(mat, plant, code, period)] = x
        checks, kept = plan_acts.keep_purchases(who, p, plant, tuple(sorted(asked)) or (CFACT, MFACT), cells, bad)     # one checked act (#426 (d))
        session.last = receipts.write("balance.plan", who, f"{len(cells)} cells", checks, kept)
        session.say(f"{len(cells)} planned purchase{'s' if len(cells) != 1 else ''} kept in {p['name']} — push from My plan to put them into the main plan" if kept
                    else "refused: " + "; ".join(x["says"] for x in checks if not x["ok"]), kept)
        return redirect(_back())

    @bp.post("/purchasing/balance/requirement")
    def balance_requirement():
        """The planned requirement adjusted behind usage (#387 (d)): a figure typed a period, kept as typed, with a reason; a
        figure emptied takes usage at policy as last filled. Only whoever prepares the planned requirement at the plant."""
        f = request.form; who = who_fn(); p = _mine(who)
        mat, plant = f.get("material") or "", f.get("plant") or ""
        reason = (f.get("reason") or "").strip()
        cells, bad = {}, []
        if p and W.keeps_requirement(p, plant):
            have = {r["period"]: r for r in W.planned(p["id"]) if r["plant_code"] == plant and r["input_code"] == mat}
            for name, raw in f.items():
                tag, _, period = name.partition("|")
                if tag != "u" or period not in have:
                    continue
                raw = raw.strip().replace(",", "").replace("−", "-")
                was = have[period]
                is_adj = str(was.get("adjusted") or "").lower() == "true"
                if raw == "":
                    if is_adj:
                        cells[(mat, plant, period)] = None
                    continue
                try:
                    x = float(raw)
                except ValueError:
                    bad.append(f"{raw!r} in {per(period)}"); continue
                if x < 0:
                    bad.append(f"{per(period)}: a quantity not below zero"); continue
                if is_adj and abs(_f(was.get("quantity")) - x) < 1e-9 and (was.get("reason") or "") == reason:
                    continue
                cells[(mat, plant, period)] = x
        if any(v is not None for v in cells.values()) and not reason:
            bad.append("an adjustment carries a reason")
        checks = [reads.entering(who, RFACT, plant),
                  {"check": "a plan of yours", "ok": bool(p), "says": p["name"] if p else "no plan of yours is chosen"},
                  {"check": "the planned requirement", "ok": bool(cells) and not bad,
                   "says": "; ".join(bad) if bad else (f"{len(cells)} period{'s' if len(cells) != 1 else ''}" if cells else "nothing typed differs from what was shown")}]
        kept = receipts.judge(checks)
        if kept:
            W.adjust(p["id"], cells, reason, who)
        session.last = receipts.write("balance.requirement", who, f"{len(cells)} periods", checks, kept)
        session.say(f"the planned requirement kept in {p['name']} — push from My plan to put it into the main plan" if kept
                    else "refused: " + "; ".join(x["says"] for x in checks if not x["ok"]), kept)
        return redirect(_back())

    @bp.post("/purchasing/balance/requirement/refresh")
    def balance_requirement_refresh():
        """A refresh of the planned requirement at a plant, the whole fact (#387 (d)): what was adjusted kept or overwritten, as
        the owner chose on the list shown."""
        f = request.form; who = who_fn(); p = _mine(who)
        plant = f.get("plant") or ""
        ok, says = False, ""
        if p and reads.may_enter(who, RFACT, plant):
            try:
                got = W.refresh_requirement(p["id"], plant, who, keep=f.get("keep") == "1")
                ok = True
                says = (f"{got['moved']} cell{'s' if got['moved'] != 1 else ''} moved to usage at policy"
                        + (f"; {got['kept']} adjustment{'s' if got['kept'] != 1 else ''} kept" if got["kept"] else "")
                        + (f"; {got['overwritten']} adjustment{'s' if got['overwritten'] != 1 else ''} overwritten" if got["overwritten"] else ""))
            except ValueError as e:
                says = str(e)
        else:
            says = "not a plan of yours, or you do not prepare the planned requirement at this plant"
        checks = [{"check": "the planned requirement refreshed", "ok": ok, "says": says}]
        session.last = receipts.write("balance.requirement", who, says, checks, ok)
        session.say(says if ok else "refused: " + says, ok)
        return redirect(_back())

    @bp.post("/purchasing/balance/source")
    def balance_source():
        """A source of the plan's own (#298 (e)): one the planner expects, or a price changed on one of the register's; or one
        taken out again. Held in the plan; it cannot be sent until procurement holds the same."""
        f = request.form; who = who_fn(); p = _mine(who)
        mat, plant = f.get("material") or "", f.get("plant") or ""
        ok, says = False, ""
        fct = CFACT                                    # a source expected, and one of the plan's own taken out: under contract's (#372 (g))
        if p and f.get("code") and not f.get("drop"):  # a price changed: the fact of the source it is changed on
            fct = fact_of(next((x for r in W.balance(p) if r["input_code"] == mat and r["plant_code"] == plant
                                for x in r.get("sources") or [] if x["contract_code"] == f["code"]), None))
        if p and reads.may_enter(who, fct, plant):
            try:
                if f.get("drop"):
                    W.drop_source(p["id"], f["drop"]); ok, says = True, "taken out of your plan"
                elif f.get("code"):
                    pr = float((f.get("price") or "").replace(",", ""))
                    if pr <= 0:
                        raise ValueError
                    W.keep_source(p["id"], {"contract_code": f["code"], "price": pr, "input_code": mat}, who); ok, says = True, f"price {pr:,.2f} held in your plan"
                elif f.get("name"):
                    pr = float((f.get("price") or "").replace(",", ""))
                    if pr <= 0:
                        raise ValueError
                    _, ok = plan_acts.keep_source(who, p, plant, fct, own_source(f["name"], (f.get("supplier") or "").strip(), mat, plant, pr,
                                                                                 int(_f(f.get("lead"))) if f.get("lead") else 1))      # one checked act (#426 (d))
                    says = f"{f['name'].strip()} held in your plan as a source you expect"
            except (ValueError, KeyError):
                says = "a price above zero"
        else:
            says = "not a plan of yours, or you do not prepare purchases at this plant"
        checks = [{"check": "a source in your plan", "ok": ok, "says": says}]
        session.last = receipts.write("balance.source", who, says, checks, ok)
        session.say(says if ok else "refused: " + says, ok)
        return redirect(_back())

    @bp.post("/purchasing/balance/transfer")
    def balance_transfer():
        """Transfers typed behind their row: this plant's net with the one other plant, a period at a time (#281)."""
        f = request.form; who = who_fn(); p = _mine(who)
        mat, plant, other = f.get("material") or "", f.get("plant") or "", f.get("other") or ""
        scope = reads.prepares(who, TFACT)
        ok_both = bool(scope) and ("ALL" in scope or {plant, other} <= scope)      # what the form reads; the act asks it again (#426 (d))
        moved, bad = {}, []
        if p and ok_both and W.applies(p, {"input_code": mat, "from_plant": other, "to_plant": plant}):
            now = {r["period"]: r for r in W.balance(p) if r["input_code"] == mat and r["plant_code"] == plant}
            for name, raw in f.items():
                tag, _, period = name.partition("|")
                if tag != "t" or period not in now:
                    continue
                raw = raw.strip().replace(",", "").replace("−", "-")
                try:
                    x = float(raw) if raw else 0.0
                except ValueError:
                    bad.append(f"{raw!r} in {per(period)}"); continue
                if abs(x - _f(now[period].get("transfer_quantity"))) > 1e-9:
                    moved[(mat, plant, other, period)] = x
        checks, kept = plan_acts.set_transfers(who, p, mat, plant, other, moved, bad)
        session.last = receipts.write("balance.transfer", who, f"{len(moved)} transfers", checks, kept)
        session.say(f"transfers kept in {p['name']} — both plants' balances move" if kept else "refused: " + "; ".join(x["says"] for x in checks if not x["ok"]), kept)
        return redirect(_back())


    @bp.post("/purchasing/balance/estimate")
    def balance_estimate():
        """Expected intake changed in one place, the element's line (#299 (g)): a percentage of what it was contracted to yield
        and a shift in periods, or a region's line setting every element in it. Held in the person's own plan; anyone may try
        it there, and the snapshot records it only where its sender prepares the fact (#304 (g))."""
        f = request.form; who = who_fn(); p = _mine(who)
        mat, plant = f.get("material") or "", f.get("plant") or ""
        cells, bad = {}, []
        if p:
            rows = [r for r in W.balance(p) if r["input_code"] == mat and r["plant_code"] == plant]
            fields = {x["element_code"]: x for x in (rows[0].get("fields") if rows else []) or []}
            own = W.own_estimates(p["id"])
            def num(raw):
                raw = (raw or "").strip().replace(",", "").replace("%", "")
                return None if raw == "" else float(raw)
            try:
                for rg in {x.get("region") or "" for x in fields.values()}:
                    v = num(f.get(f"r|{rg}"))
                    fs = [x for x in fields.values() if (x.get("region") or "") == rg]
                    if v is not None and not (len({round(100 * x["estimate"] / (x["contracted_quantity"] or 1), 3) for x in fs}) == 1 and abs(100 * fs[0]["estimate"] / (fs[0]["contracted_quantity"] or 1) - v) < 1e-6):
                        for x in fs:
                            cells[x["element_code"]] = {"quantity": _f(x["contracted_quantity"]) * v / 100, "shift_periods": x.get("shift") or 0}
                for e, x in fields.items():
                    v, sh = num(f.get(f"e|{e}")), num(f.get(f"s|{e}"))
                    now_pct = 100 * x["estimate"] / (x["contracted_quantity"] or 1)
                    if e in cells:
                        if sh is not None and int(sh) != (x.get("shift") or 0):
                            cells[e]["shift_periods"] = int(sh)
                        continue
                    if v is None:
                        if e in own:
                            cells[e] = None
                        continue
                    if v < 0 or (sh is not None and abs(sh) > 6):
                        bad.append(f"{x.get('element_name') or e}: a percentage not below zero, a shift of at most six periods"); continue
                    if abs(v - now_pct) > 1e-6 or (sh is not None and int(sh) != (x.get("shift") or 0)):
                        cells[e] = {"quantity": _f(x["contracted_quantity"]) * v / 100, "shift_periods": int(sh or 0)}
            except ValueError:
                bad.append("a number")
        checks = [{"check": "a plan of yours", "ok": bool(p), "says": p["name"] if p else "no plan of yours is chosen"},
                  {"check": "an estimate typed", "ok": bool(cells) and not bad, "says": "; ".join(bad) if bad else (f"{len(cells)} estimate{'s' if len(cells) != 1 else ''}" if cells else "nothing differs")}]
        kept = receipts.judge(checks)
        if kept:
            W.set_estimates(p["id"], cells, who)
        session.last = receipts.write("balance.estimate", who, f"{len(cells)} estimates", checks, kept)
        session.say(f"{len(cells)} estimate{'s' if len(cells) != 1 else ''} held in {p['name']}" if kept else "refused: " + "; ".join(x["says"] for x in checks if not x["ok"]), kept)
        return redirect(_back())


    @bp.post("/purchasing/balance/allocate")
    def balance_allocate():
        """The allocation of supply typed behind its rows (#302, #307, #308): each figure the whole quantity of the material for
        that use in that period. Making may not exceed the excess; shares may not exceed what there is. Held in the plan."""
        f = request.form; who = who_fn(); p = _mine(who)
        mat, plant = f.get("material") or "", f.get("plant") or ""
        cells, bad = {}, []
        if p:
            rows = {r["period"]: r for r in W.balance(p) if r["input_code"] == mat and r["plant_code"] == plant}
            have = {(a["use_kind"], a["use"], a["period"]): _f(a["quantity"]) for a in W.allocation(p["id"]) if a["plant_code"] == plant and a["input_code"] == mat}
            pc = per_case(p, mat, plant)
            make_by, share_by = {}, {}
            for name, raw in f.items():
                parts = name.split("|")
                if len(parts) != 4 or parts[0] != "a":
                    continue
                _, kind, use, period = parts
                raw = raw.strip().replace(",", "")
                if period not in rows or kind not in ("make", "pack", "share", "sell"):
                    continue
                try:
                    x = float(raw) if raw else 0.0
                except ValueError:
                    bad.append(f"{raw!r} in {per(period)}"); continue
                if x < 0:
                    bad.append(f"{use} in {per(period)}: not below zero"); continue
                if kind == "make":
                    make_by[period] = make_by.get(period, 0.0) + x
                if kind == "share":
                    share_by[period] = share_by.get(period, 0.0) + x
                if raw == "" and (kind, use, period) not in have:
                    continue                                  # left empty: no use given (a share of 0 is typed as 0)
                if (kind, use, period) in have and raw != "" and abs(x - have[(kind, use, period)]) < 1e-9:
                    continue
                if raw == "":
                    cells[(mat, plant, period, kind, use)] = None
                    continue
                cases = None
                if kind in ("pack", "share") and x:
                    k_ = pc.get((use, period))
                    if not k_:
                        bad.append(f"{use} in {per(period)}: no production of it to work cases from in this plan's copy"); continue
                    cases = x / k_
                elif kind == "share":
                    cases = 0.0
                cells[(mat, plant, period, kind, use)] = (x, cases)
            for period, x in make_by.items():
                ex = _f(rows[period].get("excess_before_making", rows[period].get("excess_quantity")))     # the excess before making (#367 (e))
                if x > ex + 1e-6:
                    bad.append(f"{per(period)}: {x:,.0f} made of {ex:,.0f} in excess")
            for period, x in share_by.items():
                there = _f(rows[period].get("consumption_quantity")) + min(0.0, _f(rows[period].get("closing_quantity")))
                was = sum(v for (k_, _, pr_), v in have.items() if k_ == "share" and pr_ == period)
                if x > max(there, was) + 1e-6:
                    bad.append(f"{per(period)}: shares of {x:,.0f} where there is {there:,.0f}")
        checks = [reads.entering(who, AFACT, plant),
                  {"check": "a plan of yours", "ok": bool(p), "says": p["name"] if p else "no plan of yours is chosen"},
                  {"check": "the allocation of supply", "ok": bool(cells) and not bad, "says": "; ".join(bad) if bad else (f"{len(cells)} figure{'s' if len(cells) != 1 else ''} — in this plan; the main plan reads it once it is pushed" if cells else "nothing differs")}]
        kept = receipts.judge(checks)
        if kept:
            W.set_allocation(p["id"], cells, who)
        session.last = receipts.write("balance.allocate", who, f"{len(cells)} figures", checks, kept)
        session.say(f"the allocation kept in {p['name']} — this plan only" if kept else "refused: " + "; ".join(x["says"] for x in checks if not x["ok"]), kept)
        return redirect(_back())
