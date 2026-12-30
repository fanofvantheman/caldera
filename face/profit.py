"""Profit steered by, under Financial planning › Set-up (ambiguity #425 (g)): the business's definitions of profit and the one it
steers by. One table, a statement line a row, its section a column with a filter, a column for each definition marking the lines
it takes in, the one steered by marked in its heading; the acts in one list beneath, with who, when and why.

A definition is the statement lines it takes in and nothing more: its figure is those lines, each by its normal balance. Declaring
a definition, changing its lines and naming the one steered by are acts on the set-up entry *Profit steered by*
(dims.ref_fact `profit_steered_by`), asked of who prepares the entry (#297, #324) and of no right of its own; each recorded in
a register of acts (plan/reg_profit_definition) with who and when, and a reason wherever the profit steered by changes — its
lines, or another named in its place. Refused here as the run refuses it (profit_definition_known, profit_steered_not_coarse):
no line; a line the plan does not hold; a name another definition has; naming one that is not declared, or one too coarse for an
amount a gap is figured in (#425 (d)).

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import datetime as dt
import re

from chassis import receipts
from chassis.landing import LogLanding
from chassis.warehouse import Busy, q
from flask import redirect, request, url_for
from . import reads                  # a stamp shown through reads.shown (ambiguity #451 (e))

FACT = "profit_steered_by"
ACTS = LogLanding("plan", "reg_profit_definition", ["act_id", "act", "definition", "definition_name", "statement_lines", "reason", "set_by", "set_at"])

STYLE = """<style>table.pf th{white-space:normal;vertical-align:bottom}table.pf td.says{min-width:20rem}table.pf td.mark{text-align:center}
table.pf th.def{min-width:7rem}table.pf th.def small{display:block;font-weight:normal;color:var(--muted)}table.acts td.says{min-width:20rem}
select.lines{min-width:22rem;min-height:12rem}</style>"""

PAGE = STYLE + """<h1>Profit steered by<small>the business's definitions of profit · the one it steers by</small></h1>
<p class="hint">A definition of profit is the statement lines it takes in: its figure is those lines, each by its normal balance — a credit line added, a debit line taken off. Nothing more can be said of one: no weight, no part of a line, no definition written from another. The <b>profit steered by</b> is what every gap is judged in first, what a lost sale or a write-off is valued in, and what their limits are read in; naming another re-values them and rewrites nothing. It stands for the business, not a plan: every open plan reads what stands, and a plan closed reads what it was closed with. {% if may %}You prepare it.{% else %}It is prepared by {{ preparer or 'nobody yet' }}.{% endif %}</p>
<form class="toolbar" method="get"><input type="hidden" name="via" value="finplan"><label>Section<select name="section" onchange="this.form.submit()"><option value="">all</option>{% for k, n in sections %}<option value="{{ k }}" {{ 'selected' if k == section }}>{{ n }}</option>{% endfor %}</select></label>
<label>Normal balance<select name="balance" onchange="this.form.submit()"><option value="">both</option>{% for k in ('credit', 'debit') %}<option value="{{ k }}" {{ 'selected' if k == balance }}>{{ k }}</option>{% endfor %}</select></label><span class="small muted">{{ rows|length }} of {{ total }} lines</span></form>
<table class="pf"><thead><tr><th>Statement line</th><th>Section</th><th>Normal balance</th><th>Meaning</th>
{% for d in defs %}<th class="def" title="{{ d.lines|length }} lines{% if d.coarse %} — too coarse for {{ d.coarse|join(', ') }}: it takes in some of the lines that amount is held over, and not all{% endif %}">{{ d.name }}{% if d.steered %}<small>steered by</small>{% endif %}{% if d.coarse %}<small>too coarse for {{ d.coarse|join(', ') }}</small>{% endif %}</th>{% endfor %}</tr></thead><tbody>
{% for r in rows %}<tr><td>{{ r.line_name }}</td><td class="small">{{ r.section_name }}</td><td class="small">{{ r.normal_balance }}</td><td class="small says">{{ r.says or '' }}</td>
{% for d in defs %}<td class="mark">{{ '✓' if r.statement_line in d.lines else '' }}</td>{% endfor %}</tr>
{% else %}<tr><td colspan="{{ 4 + defs|length }}" class="muted">no lines</td></tr>{% endfor %}</tbody></table>
{% if not defs %}<p class="hint">No definition is declared yet: the gaps are read in working capital alone until one is, and named steered by.</p>{% endif %}
{% if may %}<div class="card" id="act"><h2>Declare a definition, or change one</h2>
<form class="entry" method="post" action="{{ url_for('plan.profit_act') }}"><input type="hidden" name="act" value="declare">
<label>Definition<select name="definition"><option value="">a new one</option>{% for d in defs %}<option value="{{ d.definition }}">{{ d.name }}</option>{% endfor %}</select></label>
<label>Name<input name="definition_name" placeholder="Contribution margin"></label>
<label class="wide">Lines it takes in<select class="lines" name="lines" multiple>{% for r in all_rows %}<option value="{{ r.statement_line }}">{{ r.section_name }} — {{ r.line_name }}</option>{% endfor %}</select></label>
<label class="wide">Why<input name="reason" placeholder="asked wherever the profit steered by changes"></label>
<div class="actions"><button class="primary">Declare</button><span class="hint">changing a definition declares it again, whole: its name and every line it takes in</span></div></form>
{% if defs %}<h2>Name the profit steered by</h2>
<form class="entry" method="post" action="{{ url_for('plan.profit_act') }}"><input type="hidden" name="act" value="steer">
<label>Definition<select name="definition">{% for d in defs %}<option value="{{ d.definition }}" {{ 'selected' if d.steered }}>{{ d.name }}</option>{% endfor %}</select></label>
<label class="wide">Why<input name="reason" required placeholder="the board now reads the business at operating profit"></label>
<div class="actions"><button class="primary">Name it</button></div></form>{% endif %}</div>{% endif %}
<h2>What has been done to it</h2>
<table class="acts"><thead><tr><th>When</th><th>Who</th><th>Act</th><th>Definition</th><th class="n">Lines</th><th>Why</th></tr></thead><tbody>
{% for a in acts %}<tr><td class="small">{{ a.when }}</td><td class="small">{{ a.set_by }}</td><td class="small">{{ a.act_said }}</td><td>{{ a.name }}</td><td class="n">{{ a.n_lines or '' }}</td><td class="small says">{{ a.reason }}</td></tr>
{% else %}<tr><td colspan="6" class="muted">nothing yet</td></tr>{% endfor %}</tbody></table>
{% if last %}<h2>Receipt</h2><table><thead><tr><th>Check</th><th></th><th>Says</th></tr></thead><tbody>
{% for c in last.checks %}<tr><td>{{ c.check }}</td><td class="{{ 'ok' if c.ok else 'no' }}">{{ '✓' if c.ok else '✕' }}</td><td>{{ c.says }}</td></tr>{% endfor %}</tbody></table>{% endif %}"""


def _lines() -> list[dict]:
    return q("""select s.statement_line, s.line_name, s.normal_balance, s.says, s.pnl_line, p.line_name as section_name, s.ord
                from dims.ref_statement_line s left join dims.ref_pnl_line p using (pnl_line) order by s.ord""")


def standing() -> dict:
    """The definitions as the register stands — read from the acts, so an act shows at once: {definition: {name, lines, steered}}."""
    acts = _acts()
    defs: dict = {}
    for a in acts:
        if a["act"] == "declare":
            defs[a["definition"]] = {"definition": a["definition"], "name": a["definition_name"],
                                     "lines": {x for x in (a["statement_lines"] or "").split(";") if x}, "steered": False}
    steer = next((a["definition"] for a in reversed(acts) if a["act"] == "steer"), None)
    if steer in defs:
        defs[steer]["steered"] = True
    return defs


def _acts() -> list[dict]:
    try:
        return q("""select act_id::text act_id, act::text act, definition::text definition, coalesce(definition_name::text, '') definition_name,
                           coalesce(statement_lines::text, '') statement_lines, coalesce(reason::text, '') reason, set_by::text set_by, set_at::text set_at
                    from bronze.reg_profit_definition order by set_at, source_file, file_row_number""")
    except Busy:
        raise
    except Exception:                      # noqa: BLE001 — a warehouse not yet built with the register
        return []


def _coarse(lines: set[str]) -> list[str]:
    """The amounts a gap is figured in that a set of lines cuts: some of their lines taken in, not all (#425 (d))."""
    parts: dict = {}
    for r in q("select amount, part, part_name, statement_line from dims.ref_gap_amount"):
        parts.setdefault((r["amount"], r["part"]), {"name": r["part_name"], "lines": set()})["lines"].add(r["statement_line"])
    return [p["name"] for p in parts.values() if (p["lines"] & lines) and not p["lines"] <= lines]


def register(bp, page, who_fn, busy, session, run_plan, scoped: dict) -> None:
    from . import reads
    scoped["profit"] = {"what": "definitions of profit", "says": "run completed — every gap is read in the definitions as they now stand"}

    @bp.get("/profit")
    def profit():
        try:
            who = who_fn()
            every = _lines()
            defs = standing()
            for d in defs.values():
                d["coarse"] = _coarse(d["lines"])
            section, balance = request.args.get("section") or "", request.args.get("balance") or ""
            rows = [r for r in every if (not section or r["pnl_line"] == section) and (not balance or r["normal_balance"] == balance)]
            names = {d["definition"]: d["name"] for d in defs.values()}
            acts = [{**a, "when": reads.shown(a["set_at"]), "name": names.get(a["definition"], a["definition_name"] or a["definition"]),
                     "n_lines": len([x for x in a["statement_lines"].split(";") if x]) if a["act"] == "declare" else None,
                     "act_said": "declared" if a["act"] == "declare" else "named the profit steered by"} for a in reversed(_acts())]
            ordered = sorted(defs.values(), key=lambda d: (not d["steered"], d["name"]))
            return page(PAGE, title="Profit steered by", active="fp_profit", width="none", rows=rows, all_rows=every, total=len(every),
                        sections=list(dict.fromkeys((r["pnl_line"], r["section_name"]) for r in every)), section=section, balance=balance,
                        defs=ordered, acts=acts, may=bool(reads.prepares(who, FACT)), preparer=(reads.fact_preparer(FACT) or {}).get("type_name"),
                        last=session.last)
        except Busy as e:
            return busy("Profit steered by", e)

    @bp.post("/profit/act")
    def profit_act():
        f = request.form; who = who_fn()
        act = f.get("act") or ""
        defs = standing()
        known = {r["statement_line"] for r in _lines()}
        reason = (f.get("reason") or "").strip()
        may = bool(reads.prepares(who, FACT))
        checks = [{"check": "who prepares it", "ok": may, "says": f"{who} prepares the profit steered by" if may
                   else f"it is prepared by {(reads.fact_preparer(FACT) or {}).get('type_name') or 'nobody yet'} — set under Admin → Planning roles"}]
        row = None
        if act == "declare":
            key = f.get("definition") or ""
            name = (f.get("definition_name") or "").strip() or (defs.get(key) or {}).get("name", "")
            lines = [x for x in f.getlist("lines") if x]
            new = key not in defs
            if new:
                key = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
            steered = (defs.get(key) or {}).get("steered", False)
            checks += [
                {"check": "a name", "ok": bool(name) and bool(key), "says": name or "a definition has a name of the business's own"},
                {"check": "a name of its own", "ok": not any(d["name"].lower() == name.lower() and k != key for k, d in defs.items()),
                 "says": "no other definition has it" if not any(d["name"].lower() == name.lower() and k != key for k, d in defs.items()) else f"another definition is called {name}"},
                {"check": "lines it takes in", "ok": bool(lines), "says": f"{len(lines)} line{'s' if len(lines) != 1 else ''}" if lines else "a definition takes in at least one line"},
                {"check": "lines the plan holds", "ok": set(lines) <= known, "says": "every one" if set(lines) <= known else ", ".join(sorted(set(lines) - known)) + " — not a line of the statement"},
                {"check": "why, where the profit steered by changes", "ok": bool(reason) or not steered,
                 "says": reason or ("its lines are the profit steered by's: say why they change" if steered else "not asked: not the profit steered by")},
            ]
            if steered and lines:
                cut = _coarse(set(lines))
                checks.append({"check": "fine enough to steer by", "ok": not cut, "says": "every amount a gap is figured in is counted whole or left out" if not cut
                               else f"too coarse for {', '.join(cut)} — the plan holds that as one figure over lines it takes in only some of"})
            row = {"act": "declare", "definition": key, "definition_name": name, "statement_lines": ";".join(lines), "reason": reason}
        elif act == "steer":
            key = f.get("definition") or ""
            d = defs.get(key)
            cut = _coarse(d["lines"]) if d else []
            checks += [
                {"check": "a definition declared", "ok": bool(d), "says": d["name"] if d else f"{key or 'nothing'} is not declared"},
                {"check": "fine enough to steer by", "ok": bool(d) and not cut, "says": "every amount a gap is figured in is counted whole or left out" if d and not cut
                 else f"too coarse for {', '.join(cut)}" if cut else "—"},
                {"check": "why", "ok": bool(reason), "says": reason or "naming the profit steered by says why"},
            ]
            row = {"act": "steer", "definition": key, "definition_name": "", "statement_lines": "", "reason": reason}
        else:
            checks.append({"check": "the act", "ok": False, "says": "declare a definition, or name the one steered by"})
        placed = receipts.judge(checks)
        now = dt.datetime.now()
        act_id = f"PD-{now.strftime('%Y%m%d-%H%M%S-%f')}"
        if placed and row:
            ACTS.place([{**row, "act_id": act_id, "set_by": who, "set_at": now.isoformat(timespec="seconds")}], who)
        session.last = receipts.write(f"profit.{act or 'act'}", who, act_id, checks, placed)
        if not placed:
            session.say("refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), False)
            return redirect(url_for("plan.profit", via="finplan"))
        if run_plan(who, "profit"):
            return redirect(url_for("plan.profit", via="finplan"))
        return redirect(url_for("plan.run"))
