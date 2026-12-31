"""What an agent is told, under Admin › Roles (ambiguity #440 (e)): the two things an agent answering a question is told, each
with its owner. The business's guide for a response — one table, a row a statement in its order, the acts on it for whoever
prepares the set-up entry *Guide for a response* (dims.ref_fact `ibp_response_guide`), and the record of acts beneath; and the
model's part — the wordings as one table (name, date, what changed) and the text of the one chosen (face/wordings.py).

The guide's acts — a statement added, reworded, withdrawn, moved — go to a register of acts (plan/reg_response_guide) with who
and when, none rewritten; asked of who prepares the entry and of no right of its own. Refused here as the run refuses it
(response_guide_known): a statement with no words; an act on a statement not standing.

Listed to whoever sets up the roles and whoever sets the guide; opened by its second address, unlisted, from My plan's ask line
for anyone who may ask an agent — the same page, the acts shown only to who may make them.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import datetime as dt

from chassis import receipts
from chassis.landing import LogLanding
from chassis.warehouse import Busy, q
from flask import redirect, request, url_for

from . import wordings
from . import reads                  # a stamp shown through reads.shown (ambiguity #451 (e))

FACT = "ibp_response_guide"
PROCESS = "ibp"
ACTS = LogLanding("plan", "reg_response_guide", ["act_id", "act", "process", "statement_id", "statement", "position", "reason", "set_by", "set_at"])
ACT_SAID = {"add": "added", "reword": "reworded", "withdraw": "withdrawn", "order": "moved"}
MOST = 200

STYLE = """<style>table.guide td.says,table.gacts td.says,table.wordings td.says{min-width:20rem}table.guide th,table.gacts th,table.wordings th{white-space:normal;vertical-align:bottom}</style>"""

PAGE = STYLE + """<h1>What an agent is told<small>the business's guide for an option · the model's part, by its wordings</small></h1>
<p class="hint">An agent answering a question is told two things, each with its own owner. <b>The guide for an option</b> is the business's: short statements of which options it prefers, with no weights; the order they stand in is the order they are read in, and nothing more. The agent reads it like any other figure and is told to hold it loosely — to follow it, or to depart from it and say why; nothing is refused by it. {% if may %}You set it.{% else %}It is set by {{ preparer or 'nobody yet' }}.{% endif %} <b>How to answer</b> is the planning model's: how the work goes, the kinds of lever and what a good answer has, the same at any business. It changes only with the build, each change a new wording; a wording is never edited. Every question names the wording it was answered under and the guide as the agent read it.</p>

<h2 id="guide">The guide for an option<span class="count">{{ guide|length }} statement{{ 's' if guide|length != 1 }}{% if version %} · as it stands since {{ version }}{% endif %}</span></h2>
<table class="guide"><thead><tr><th class="n">Order</th><th>Statement</th><th>Last worded by</th><th>When</th>{% if may %}<th></th>{% endif %}</tr></thead><tbody>
{% for g in guide %}<tr><td class="n">{{ g.ord }}</td><td class="says">{{ g.statement }}</td><td class="small">{{ g.worded_by }}</td><td class="small">{{ g.when }}</td>
{% if may %}<td class="acts"><button type="button" class="act" aria-expanded="false" onclick="var t = document.getElementById('g-{{ g.statement_id }}'); t.hidden = !t.hidden; this.setAttribute('aria-expanded', String(!t.hidden))">Change</button></td>{% endif %}</tr>
{% if may %}<tr class="sub" id="g-{{ g.statement_id }}" hidden><td colspan="5">
<form class="row" method="post" action="{{ url_for('plan.agent_told_act') }}"><input type="hidden" name="act" value="reword"><input type="hidden" name="statement_id" value="{{ g.statement_id }}"><label>Reword <input name="statement" required size="60" maxlength="{{ most }}" value="{{ g.statement }}"></label> <button class="act">Reword</button></form>
<form class="row" method="post" action="{{ url_for('plan.agent_told_act') }}"><input type="hidden" name="act" value="order"><input type="hidden" name="statement_id" value="{{ g.statement_id }}"><label>Move to <input name="position" type="number" min="1" max="{{ guide|length }}" value="{{ g.ord }}" style="width:5rem"></label> <button class="act">Move</button></form>
<form class="row" method="post" action="{{ url_for('plan.agent_told_act') }}"><input type="hidden" name="act" value="withdraw"><input type="hidden" name="statement_id" value="{{ g.statement_id }}"><label>Why <input name="reason" required size="40"></label> <button class="act">Withdraw</button></form>
</td></tr>{% endif %}
{% else %}<tr><td colspan="5" class="muted">No statement stands: the agent reads an empty guide.</td></tr>{% endfor %}</tbody></table>
{% if may %}<form class="entry" method="post" action="{{ url_for('plan.agent_told_act') }}"><input type="hidden" name="act" value="add"><label class="wide">A statement <input name="statement" required maxlength="{{ most }}" placeholder="in the business's own words"></label><label>At <input name="position" type="number" min="1" max="{{ guide|length + 1 }}" value="{{ guide|length + 1 }}" style="width:5rem"></label><button class="act">Add</button></form>{% endif %}

<h2 id="acts">What was done to it<span class="count">{{ acts|length }} act{{ 's' if acts|length != 1 }} · the newest first · none rewritten</span></h2>
<table class="gacts"><thead><tr><th>When</th><th>Who</th><th>Act</th><th>Statement</th><th class="n">At</th><th>Why</th></tr></thead><tbody>
{% for a in acts %}<tr><td class="small">{{ a.when }}</td><td class="small">{{ a.set_by }}</td><td class="small">{{ a.said }}</td><td class="says">{{ a.statement }}</td><td class="n">{{ a.position or '' }}</td><td class="small says">{{ a.reason }}</td></tr>
{% else %}<tr><td colspan="6" class="muted">nothing yet</td></tr>{% endfor %}</tbody></table>

<h2 id="wordings">How to answer<span class="count">the planning model's · {{ wordings|length }} wording{{ 's' if wordings|length != 1 }} · the last in force</span></h2>
<table class="wordings"><thead><tr><th>Wording</th><th>Dated</th><th>What changed</th><th>In force</th><th></th></tr></thead><tbody>
{% for w in wordings %}<tr><td>{{ w.name }}</td><td class="small">{{ w.dated }}</td><td class="says">{{ w.changed }}</td><td class="small">{{ 'in force' if loop.last else '' }}</td><td class="acts">{% if w.name != chosen.name %}<a class="button act" href="{{ url_for(endpoint, wording=w.name) }}#text">Show</a>{% else %}<span class="small muted">shown below</span>{% endif %}</td></tr>{% endfor %}</tbody></table>
<h3 id="text">{{ chosen.name }}<span class="small muted" style="font-weight:400"> — the text as sent, its blanks filled at each question with the agent's limits and the kinds of lever</span></h3>
<pre class="small" style="white-space:pre-wrap;max-height:32rem;overflow:auto">{{ chosen.text }}</pre>"""


def standing() -> list[dict]:
    try:
        return q("""select statement_id, statement, ord, worded_by, worded_at, version_at from dims.response_guide where process = ? order by ord""", PROCESS)
    except Busy:
        raise
    except Exception:                      # noqa: BLE001 — a warehouse not yet built with the register
        return []


def _acts() -> list[dict]:
    try:
        return q("""select act_id::text act_id, act::text act, statement_id::text statement_id, coalesce(statement::text, '') as "statement",
                           position::integer as position, coalesce(reason::text, '') reason, set_by::text set_by, set_at::text set_at
                    from bronze.reg_response_guide where process = ? order by set_at, source_file, file_row_number""", PROCESS)
    except Busy:
        raise
    except Exception:                      # noqa: BLE001
        return []


def version() -> str:
    """The guide's version: when its last act was made."""
    g = standing()
    return reads.shown(g[0]["version_at"]) if g else ""


def register(bp, page, who_fn, busy, session, run_plan, scoped: dict) -> None:
    from . import reads
    scoped["guide"] = {"what": "the guide for an option", "says": "run completed — an agent reads the guide as it now stands"}

    def show(endpoint: str):
        try:
            who = who_fn()
            guide = [{**g, "when": reads.shown(g["worded_at"])} for g in standing()]
            text = {g["statement_id"]: g["statement"] for g in guide}
            acts = []
            for a in _acts():
                text.setdefault(a["statement_id"], a["statement"])
                if a["statement"]:
                    text[a["statement_id"]] = a["statement"]
                acts.append({**a, "when": reads.shown(a["set_at"]), "said": ACT_SAID.get(a["act"], a["act"]),
                             "statement": a["statement"] or text.get(a["statement_id"], a["statement_id"])})
            chosen = wordings.of(request.args.get("wording")) or wordings.in_force()
            return page(PAGE, title="What an agent is told", active="agent_told", width="none", guide=guide, acts=list(reversed(acts)), version=version(),
                        may=bool(reads.prepares(who, FACT)), preparer=(reads.fact_preparer(FACT) or {}).get("type_name"), most=MOST,
                        wordings=wordings.WORDINGS, chosen=chosen, endpoint=endpoint, last=session.last)
        except Busy as e:
            return busy("What an agent is told", e)

    @bp.get("/agent/told")
    def agent_told():
        return show("plan.agent_told")

    @bp.get("/purchasing/agent/told")
    def agent_told_read():
        """The same page by an address the menu does not list, linked from My plan's ask line for anyone who may ask."""
        return show("plan.agent_told_read")

    @bp.post("/agent/told/act")
    def agent_told_act():
        f = request.form; who = who_fn()
        act = f.get("act") or ""
        guide = standing()
        ids = {g["statement_id"]: g for g in guide}
        sid = f.get("statement_id") or ""
        words = " ".join((f.get("statement") or "").split())
        reason = " ".join((f.get("reason") or "").split())
        try:
            pos = int(f.get("position") or 0)
        except ValueError:
            pos = 0
        may = bool(reads.prepares(who, FACT))
        checks = [{"check": "who sets it", "ok": may, "says": f"{who} prepares the guide for an option" if may
                   else f"it is prepared by {(reads.fact_preparer(FACT) or {}).get('type_name') or 'nobody yet'} — set under Admin → Planning roles"}]
        if act in ("add", "reword"):
            checks.append({"check": "words", "ok": bool(words) and len(words) <= MOST, "says": words if words and len(words) <= MOST else f"a statement in plain words, at most {MOST} characters"})
        if act in ("reword", "withdraw", "order"):
            checks.append({"check": "a statement standing", "ok": sid in ids, "says": ids[sid]["statement"] if sid in ids else f"{sid or 'nothing'} is not a statement of the guide"})
        if act in ("add", "order"):
            top = len(guide) + (1 if act == "add" else 0)
            checks.append({"check": "a place in the order", "ok": 1 <= pos <= top, "says": f"at {pos}" if 1 <= pos <= top else f"a place from 1 to {top}"})
        if act == "withdraw":
            checks.append({"check": "why", "ok": bool(reason), "says": reason or "withdrawing a statement says why"})
        if act not in ACT_SAID:
            checks.append({"check": "the act", "ok": False, "says": "add, reword, move or withdraw a statement"})
        now = dt.datetime.now()
        act_id = f"RG-{now.strftime('%Y%m%d-%H%M%S-%f')}"
        if act == "add":
            sid = f"G-{now.strftime('%Y%m%d%H%M%S%f')}"
        placed = receipts.judge(checks)
        if placed:
            ACTS.place([{"act_id": act_id, "act": act, "process": PROCESS, "statement_id": sid, "statement": words if act in ("add", "reword") else "",
                         "position": pos if act in ("add", "order") else None, "reason": reason, "set_by": who, "set_at": now.isoformat(timespec="seconds")}], who)
        session.last = receipts.write(f"guide.{act or 'act'}", who, act_id, checks, placed)
        if not placed:
            session.say("refused: " + "; ".join(c["says"] for c in checks if not c["ok"]), False)
            return redirect(url_for("plan.agent_told"))
        if run_plan(who, "guide"):
            return redirect(url_for("plan.agent_told"))
        return redirect(url_for("plan.run"))
