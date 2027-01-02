"""Strategy, under Integrated business planning › Management: the business's strategy, set by the business review (ambiguity
#456 (a)–(d)). Two set-up entries, each a register of acts, none rewritten: the statements (plan/reg_strategy_statement — a
statement added, reworded, withdrawn with why, moved; read as dims.strategy_statement) and market share or margin by channel
and category (plan/reg_strategy_priority — a cell said, a later act on the cell replacing the earlier; read as
dims.strategy_priority). The statements are one table; the priority is channels down and categories across, one value a
cell; the record of acts of both is one table beneath.

Read by everyone; the acts shown to whoever prepares each entry (`strategy_statements`, `strategy_priority`) and asked of
that and of no right of its own. Refused here as the run refuses it (strategy_statement_known, strategy_cell_known): a
statement with no words; an act on a statement not standing; a cell naming a channel, a sub-channel or a category no member
has; a priority other than share, margin or not said.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import datetime as dt

from chassis import receipts
from chassis.landing import LogLanding
from chassis.warehouse import Busy, q
from flask import redirect, request, url_for

from . import reads

STATEMENTS, PRIORITY = "strategy_statements", "strategy_priority"
STATEMENT_ACTS = LogLanding("plan", "reg_strategy_statement", ["act_id", "act", "statement_id", "statement", "position", "reason", "set_by", "set_at"])
PRIORITY_ACTS = LogLanding("plan", "reg_strategy_priority", ["act_id", "channel", "sub_channel", "category_code", "priority", "reason", "set_by", "set_at"])
ACT_SAID = {"add": "added", "reword": "reworded", "withdraw": "withdrawn", "order": "moved", "say": "said"}
VALUES = ("share", "margin", "not said")
MOST = 300

STYLE = """<style>table.strat td.says,table.sacts td.says{min-width:20rem}table.strat th,table.sacts th,table.grid th{white-space:normal;vertical-align:bottom}</style>"""

PAGE = STYLE + """<h1>Strategy<small>the business's · set by {{ preparer or 'nobody yet' }}</small></h1>
<p class="hint">Where the business is going, in its own words, and whether market share or margin is what it protects in each channel and category. An agent reads both with every question and says whether its recommendation follows them or departs from them, and why; nothing is refused by them. The order the statements stand in is the order they are read in, and nothing more. The plan holds no market size: where share is the priority, the sales a shortage would lose are read in net revenue and cases, and share itself is an outcome the plan does not work. Where margin is, they are read in the profit the business steers by. A cell not said is read in profit, and says so. The priority also says who goes short first when supply is cut, through the order of the cut.</p>

<h2 id="statements">Statements<span class="count">{{ statements|length }} statement{{ 's' if statements|length != 1 }}{% if s_version %} · as they stand since {{ s_version }}{% endif %}</span></h2>
<table class="strat"><thead><tr><th class="n">Order</th><th>Statement</th><th>Last worded by</th><th>When</th>{% if may_s %}<th></th>{% endif %}</tr></thead><tbody>
{% for g in statements %}<tr><td class="n">{{ g.ord }}</td><td class="says">{{ g.statement }}</td><td class="small">{{ g.worded_by }}</td><td class="small">{{ g.when }}</td>
{% if may_s %}<td class="acts"><button type="button" class="act" aria-expanded="false" onclick="var t = document.getElementById('s-{{ g.statement_id }}'); t.hidden = !t.hidden; this.setAttribute('aria-expanded', String(!t.hidden))">Change</button></td>{% endif %}</tr>
{% if may_s %}<tr class="sub" id="s-{{ g.statement_id }}" hidden><td colspan="5">
<form class="row" method="post" action="{{ url_for('plan.strategy_act') }}"><input type="hidden" name="entry" value="statement"><input type="hidden" name="act" value="reword"><input type="hidden" name="statement_id" value="{{ g.statement_id }}"><label>Reword <input name="statement" required size="70" maxlength="{{ most }}" value="{{ g.statement }}"></label> <button class="act">Reword</button></form>
<form class="row" method="post" action="{{ url_for('plan.strategy_act') }}"><input type="hidden" name="entry" value="statement"><input type="hidden" name="act" value="order"><input type="hidden" name="statement_id" value="{{ g.statement_id }}"><label>Move to <input name="position" type="number" min="1" max="{{ statements|length }}" value="{{ g.ord }}" style="width:5rem"></label> <button class="act">Move</button></form>
<form class="row" method="post" action="{{ url_for('plan.strategy_act') }}"><input type="hidden" name="entry" value="statement"><input type="hidden" name="act" value="withdraw"><input type="hidden" name="statement_id" value="{{ g.statement_id }}"><label>Why <input name="reason" required size="40"></label> <button class="act">Withdraw</button></form>
</td></tr>{% endif %}
{% else %}<tr><td colspan="5" class="muted">No statement stands.</td></tr>{% endfor %}</tbody></table>
{% if may_s %}<form class="entry" method="post" action="{{ url_for('plan.strategy_act') }}"><input type="hidden" name="entry" value="statement"><input type="hidden" name="act" value="add"><label class="wide">A statement <input name="statement" required maxlength="{{ most }}" placeholder="in the business's own words"></label><label>At <input name="position" type="number" min="1" max="{{ statements|length + 1 }}" value="{{ statements|length + 1 }}" style="width:5rem"></label><button class="act">Add</button></form>{% endif %}

<h2 id="priority">Market share or margin<span class="count">by channel and category · {{ said }} cell{{ 's' if said != 1 }} said{% if p_version %} · as it stands since {{ p_version }}{% endif %}</span></h2>
<p class="hint">A cell covers the sales of its channel's accounts — or, where a sub-channel is named, of that sub-channel's — in its category. Where both a channel's cell and its sub-channel's are said, the sub-channel's is read.</p>
<table class="grid"><thead><tr><th>Channel</th><th>Sub-channel</th>{% for c in categories %}<th>{{ c.category_name }}</th>{% endfor %}</tr></thead><tbody>
{% for r in rows %}<tr><td>{{ r.channel }}</td><td>{{ r.sub_channel or 'every' }}</td>{% for c in categories %}{% set v = r.cells.get(c.category_code) %}<td class="{{ '' if v else 'muted small' }}">{{ v or 'not said' }}</td>{% endfor %}</tr>
{% else %}<tr><td colspan="{{ categories|length + 2 }}" class="muted">No cell is said.</td></tr>{% endfor %}</tbody></table>
{% if may_p %}<form class="entry" method="post" action="{{ url_for('plan.strategy_act') }}"><input type="hidden" name="entry" value="priority"><input type="hidden" name="act" value="say">
<label>Channel <select name="channel" required>{% for ch in channels %}<option>{{ ch }}</option>{% endfor %}</select></label>
<label>Sub-channel <select name="sub_channel"><option value="">every</option>{% for s in sub_channels %}<option value="{{ s.sub_channel }}">{{ s.sub_channel }} ({{ s.channel }})</option>{% endfor %}</select></label>
<label>Category <select name="category_code" required>{% for c in categories %}<option value="{{ c.category_code }}">{{ c.category_name }}</option>{% endfor %}</select></label>
<label>Priority <select name="priority" required>{% for v in values %}<option>{{ v }}</option>{% endfor %}</select></label>
<button class="act">Say</button></form>{% endif %}

<h2 id="acts">What was done to it<span class="count">{{ acts|length }} act{{ 's' if acts|length != 1 }} · the newest first · none rewritten</span></h2>
<form class="row filters" method="get" action="#acts"><label>Entry <select name="entry" onchange="this.form.submit()"><option value="">every entry</option>{% for e in entries %}<option{{ ' selected' if e == entry }}>{{ e }}</option>{% endfor %}</select></label></form>
<table class="sacts"><thead><tr><th>When</th><th>Who</th><th>Entry</th><th>Act</th><th>Statement</th><th>Channel</th><th>Sub-channel</th><th>Category</th><th>Priority</th><th class="n">At</th><th>Why</th></tr></thead><tbody>
{% for a in acts %}<tr><td class="small">{{ a.when }}</td><td class="small">{{ a.set_by }}</td><td class="small">{{ a.entry }}</td><td class="small">{{ a.said }}</td><td class="says">{{ a.statement }}</td><td class="small">{{ a.channel }}</td><td class="small">{{ a.sub_channel_shown }}</td><td class="small">{{ a.category }}</td><td class="small">{{ a.priority }}</td><td class="n">{{ a.position or '' }}</td><td class="small says">{{ a.reason }}</td></tr>
{% else %}<tr><td colspan="11" class="muted">nothing yet</td></tr>{% endfor %}</tbody></table>"""


def _q(sql: str, *a) -> list[dict]:
    try:
        return q(sql, *a)
    except Busy:
        raise
    except Exception:                      # noqa: BLE001 — a warehouse not yet built with the registers
        return []


def statements() -> list[dict]:
    return _q("select statement_id, statement, ord, worded_by, worded_at, version_at from dims.strategy_statement order by ord")


def priority() -> list[dict]:
    return _q("select channel, sub_channel, category_code, priority, set_by, set_at, version_at from dims.strategy_priority order by channel, sub_channel, category_code")


def categories() -> list[dict]:
    return _q("select category_code, any_value(category_name) category_name from dims.dim_material where category_code is not null group by 1 order by 2")


def channels() -> tuple[list[str], list[dict]]:
    rows = _q("select distinct channel, sub_channel from dims.dim_account where channel is not null order by 1, 2")
    return sorted({r["channel"] for r in rows}), [r for r in rows if r.get("sub_channel")]




def _version(rows: list[dict]) -> str:
    return reads.shown(rows[0]["version_at"]) if rows else ""


def version() -> str:
    """The strategy's version, as a question names it: the later of its two registers' last acts."""
    vs = [r[0]["version_at"] for r in (statements(), priority()) if r and r[0].get("version_at")]
    return reads.shown(max(vs)) if vs else ""


def _acts() -> list[dict]:
    s = _q("""select 'statements' entry, act_id::text act_id, act::text act, statement_id::text statement_id, coalesce(statement::text, '') as "statement",
                     position::integer as position, coalesce(reason::text, '') reason, set_by::text set_by, set_at::text set_at, '' channel, '' sub_channel,
                     '' category_code, '' priority, source_file, file_row_number from bronze.reg_strategy_statement""")
    p = _q("""select 'priority' entry, act_id::text act_id, 'say' act, '' statement_id, '' as "statement", null::integer as position, coalesce(reason::text, '') reason,
                     set_by::text set_by, set_at::text set_at, coalesce(channel::text, '') channel, coalesce(sub_channel::text, '') sub_channel,
                     coalesce(category_code::text, '') category_code, coalesce(priority::text, '') priority, source_file, file_row_number from bronze.reg_strategy_priority""")
    return sorted(s + p, key=lambda a: (a["set_at"] or "", a["source_file"] or "", a["file_row_number"] or 0))


def register(bp, page, who_fn, busy, session, run_plan, scoped: dict) -> None:
    scoped["strategy"] = {"what": "the strategy", "says": "run completed — the strategy as it now stands is read by the cut and by an agent"}

    @bp.get("/strategy")
    def strategy():
        try:
            who = who_fn()
            sts = [{**g, "when": reads.shown(g["worded_at"])} for g in statements()]
            cells = priority()
            cats = categories()
            name = {c["category_code"]: c["category_name"] for c in cats}
            rows: dict[tuple, dict] = {}
            for c in cells:
                rows.setdefault((c["channel"], c["sub_channel"] or ""), {"channel": c["channel"], "sub_channel": c["sub_channel"] or "", "cells": {}})["cells"][c["category_code"]] = c["priority"]
            text, acts = {}, []
            for a in _acts():
                if a["statement"]:
                    text[a["statement_id"]] = a["statement"]
                acts.append({**a, "when": reads.shown(a["set_at"]), "said": ACT_SAID.get(a["act"], a["act"]),
                             "statement": a["statement"] or text.get(a["statement_id"], ""),
                             "sub_channel_shown": ("every" if a["entry"] == "priority" and not a["sub_channel"] else a["sub_channel"]),
                             "category": name.get(a["category_code"], a["category_code"])})
            entry = request.args.get("entry") or ""
            if entry:
                acts = [a for a in acts if a["entry"] == entry]
            chs, subs = channels()
            prep = (reads.fact_preparer(STATEMENTS) or {}).get("type_name")
            return page(PAGE, title="Strategy", active="strategy", width="none", statements=sts, s_version=_version(statements()),
                        rows=sorted(rows.values(), key=lambda r: (r["channel"], r["sub_channel"])), categories=cats, said=len(cells),
                        p_version=_version(cells), acts=list(reversed(acts)), entries=["statements", "priority"], entry=entry,
                        channels=chs, sub_channels=subs, values=VALUES, most=MOST, preparer=prep,
                        may_s=bool(reads.prepares(who, STATEMENTS)), may_p=bool(reads.prepares(who, PRIORITY)), last=session.last)
        except Busy as e:
            return busy("Strategy", e)

    @bp.post("/strategy/act")
    def strategy_act():
        f = request.form; who = who_fn()
        entry, act = f.get("entry") or "", f.get("act") or ""
        now = dt.datetime.now()
        reason = " ".join((f.get("reason") or "").split())
        fact = PRIORITY if entry == "priority" else STATEMENTS
        may = bool(reads.prepares(who, fact))
        checks = [{"check": "who sets it", "ok": may, "says": f"{who} prepares the {'priority by channel and category' if entry == 'priority' else 'strategy statements'}" if may
                   else f"it is prepared by {(reads.fact_preparer(fact) or {}).get('type_name') or 'nobody yet'} — set under Admin → Planning roles"}]
        if entry == "priority":
            ch, sc = (f.get("channel") or "").strip().lower(), (f.get("sub_channel") or "").strip().lower()
            cat, val = (f.get("category_code") or "").strip(), (f.get("priority") or "").strip().lower()
            chs, subs = channels()
            cats = {c["category_code"]: c["category_name"] for c in categories()}
            checks.append({"check": "a channel", "ok": ch in chs, "says": ch if ch in chs else f"{ch or 'nothing'} is no account's channel"})
            okc = not sc or any(s["channel"] == ch and s["sub_channel"] == sc for s in subs)
            checks.append({"check": "a sub-channel of it", "ok": okc, "says": (sc or "every sub-channel") if okc else f"no account of {ch} trades in {sc}"})
            checks.append({"check": "a category", "ok": cat in cats, "says": cats.get(cat, f"{cat or 'nothing'} is no product's category")})
            checks.append({"check": "share or margin", "ok": val in VALUES, "says": val if val in VALUES else "share, margin or not said"})
            act_id = f"SP-{now.strftime('%Y%m%d-%H%M%S-%f')}"
            placed = receipts.judge(checks)
            if placed:
                PRIORITY_ACTS.place([{"act_id": act_id, "channel": ch, "sub_channel": sc, "category_code": cat, "priority": val, "reason": reason,
                                      "set_by": who, "set_at": now.isoformat(timespec="seconds")}], who)
        else:
            standing = {g["statement_id"]: g for g in statements()}
            sid = f.get("statement_id") or ""
            words = " ".join((f.get("statement") or "").split())
            try:
                pos = int(f.get("position") or 0)
            except ValueError:
                pos = 0
            if act in ("add", "reword"):
                checks.append({"check": "words", "ok": bool(words) and len(words) <= MOST, "says": words if words and len(words) <= MOST else f"a statement in plain words, at most {MOST} characters"})
            if act in ("reword", "withdraw", "order"):
                checks.append({"check": "a statement standing", "ok": sid in standing, "says": standing[sid]["statement"] if sid in standing else f"{sid or 'nothing'} is not a statement of the strategy"})
            if act in ("add", "order"):
                top = len(standing) + (1 if act == "add" else 0)
                checks.append({"check": "a place in the order", "ok": 1 <= pos <= top, "says": f"at {pos}" if 1 <= pos <= top else f"a place from 1 to {top}"})
            if act == "withdraw":
                checks.append({"check": "why", "ok": bool(reason), "says": reason or "withdrawing a statement says why"})
            if act not in ("add", "reword", "withdraw", "order"):
                checks.append({"check": "the act", "ok": False, "says": "add, reword, move or withdraw a statement"})
            act_id = f"SS-{now.strftime('%Y%m%d-%H%M%S-%f')}"
            if act == "add":
                sid = f"S-{now.strftime('%Y%m%d%H%M%S%f')}"
            placed = receipts.judge(checks)
            if placed:
                STATEMENT_ACTS.place([{"act_id": act_id, "act": act, "statement_id": sid, "statement": words if act in ("add", "reword") else "",
                                       "position": pos if act in ("add", "order") else None, "reason": reason, "set_by": who,
                                       "set_at": now.isoformat(timespec="seconds")}], who)
        session.last = receipts.write(f"strategy.{entry or 'act'}", who, act_id, checks, placed)
        if not placed:
            session.say("refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), False)
            return redirect(url_for("plan.strategy"))
        if run_plan(who, "strategy"):
            return redirect(url_for("plan.strategy"))
        return redirect(url_for("plan.run"))
