"""The handovers (DEC-20261118-04 point 1, DEC-20261119-01, as DEC-20270102-02 leaves them): a plan is worked through eight
handovers between owners — demand, demand valuation, inventory, production, materials, cost, Finance's forecast, statements —
in that order. A plan has one number for each figure: whoever takes over reads what was handed over as it stands, and nothing
is copied between. They are not the stages of integrated business planning, which are five, each ended by its review's close
(face/reviews.py); each handover is shown under the stage whose review its fact belongs to, and nobody signs one off
(ambiguity #468). A deployment may compress adjacent handovers into one (a set-up setting on this page).

Whether what is after a handover is **behind** — not yet recalculated since an override or a port before it — follows from the
recalculation setting beside the compression (face/overrides.py): automatic recalculates at once and nothing is behind;
manual leaves what comes after an override behind until someone recalculates, here.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import datetime as dt

from chassis import receipts
from chassis.landing import LogLanding
from chassis.warehouse import Busy, q
from flask import redirect, request, url_for

from . import overrides
from .words import said
from . import reads                  # a stamp shown through reads.shown (ambiguity #451 (e))

SETTING_COLUMNS = ["stage", "kept", "reason", "entered_by", "entered_at"]
SETTINGS = LogLanding("plan", "reg_stage_setting", SETTING_COLUMNS)
SETTING_VERB = "version.name"

PAGE = """<h1>Handovers<small>{{ version|plan }} · eight handovers between owners, in order — one number for each figure: each reads what was handed over as it stands</small></h1>
<p class="hint">Whoever takes over works from what the one before handed over; at the points the model declares, the owner may type over a calculated figure, with a reason, the calculated figure kept beside it. Work done in a sandbox is ported into the plan (<a href="{{ url_for('plan.port') }}">Port</a>), so one person's working moves no one else's. Nobody signs a handover off: a stage ends when its <a href="{{ url_for('plan.reviews') }}">review</a> is closed. A shortfall goes back: whoever handed over changes their plan. Recalculation after an override or a port is <b>{{ mode }}</b>{{ ': everything after it recalculates at once' if mode == 'automatic' else ': what comes after it reads behind until someone recalculates' }}. {{ version|plan }} is {{ plan_state }}.</p>
<table><thead><tr><th>#</th><th>Handover</th><th>Stage</th><th>Its review</th><th>Hands over</th><th>Owner</th><th>One with</th><th>Recalculated</th></tr></thead><tbody>
{% for s in stages %}<tr class="{{ 'off' if s.folded }}"><td>{{ s.ord }}</td><td><b>{{ s.stage_name }}</b></td><td>{{ s.under or '—' }}</td><td class="small">{{ s.review_state or '—' }}</td><td class="small">{{ s.hands_over }}</td><td class="small">{{ s.owners|join(', ') or '—' }}</td><td class="small">{{ s.folded or '' }}</td>
<td class="small">{% if s.recalc == 'behind' %}<span class="state behind">behind</span> <span class="muted">— not yet recalculated since an override before it</span>{% elif s.recalc %}<span class="state">{{ s.recalc }}</span> <span class="muted">— placed, not yet run</span>{% else %}<span class="muted">yes</span>{% endif %}</td></tr>{% endfor %}</tbody></table>
{% if any_behind %}<p>{% if may_run %}<form class="inline" method="post" action="{{ url_for('plan.recalculate') }}"><button class="primary" onclick="this.textContent='Recalculating…'">Recalculate</button></form> {% endif %}<span class="hint">{{ waiting_n }} override{{ 's' if waiting_n != 1 }} placed on {{ version|plan }} and not yet run{% if not may_run %} — recalculated by {{ run_holders }}{% endif %}.</span></p>{% endif %}
<h2 id="setting">Recalculation<span class="count">a set-up setting, for every Plan — after an override or a port, what comes after it recalculates at once, or is marked behind until asked</span></h2>
<p>Recalculation is <b>{{ mode }}</b>{% if recalc.entered_by %} <span class="small muted">— set by {{ recalc.entered_by }}, {{ recalc.entered_at|shown }}: {{ recalc.reason }}</span>{% else %} <span class="small muted">— the default: a monthly cycle has no point recalculating what comes after a figure still being adjusted</span>{% endif %}</p>
{% if may_set %}<form class="entry" method="post" action="{{ url_for('plan.recalc_setting') }}">
<label>recalculation<select name="mode"><option value="automatic" {{ 'selected' if mode == 'manual' }}>automatic — at once, after every override and port</option><option value="manual" {{ 'selected' if mode == 'automatic' }}>manual — what comes after it behind until asked</option></select></label>
<label class="wide">why<input name="reason" required placeholder="a weekly tactical cycle"></label>
<div class="actions"><button class="primary">Set</button><span class="hint">applies to every Plan</span></div></form>{% endif %}
<h2>Handovers kept<span class="count">a set-up setting — adjacent handovers may be compressed into one owner's work, never reordered</span></h2>
<table><thead><tr><th>After</th><th>Handover</th><th>Why</th><th>By</th></tr></thead><tbody>
{% for s in settings if s.ord < 8 %}<tr><td>{{ s.stage_name }}</td><td>{{ 'kept' if s.handover_kept else 'compressed — runs straight through into the next' }}</td><td class="small">{{ s.reason or 'the default: the eight, separate' }}</td><td class="small">{{ s.entered_by or '' }}</td></tr>{% endfor %}</tbody></table>
{% if may_set %}<form class="entry" method="post" action="{{ url_for('plan.stage_setting') }}">
<label>after<select name="stage">{% for s in settings if s.ord < 8 %}<option value="{{ s.stage }}">{{ s.stage_name }}</option>{% endfor %}</select></label>
<label>handover<select name="kept"><option value="false">compress into the next</option><option value="true">keep</option></select></label>
<label class="wide">why<input name="reason" required placeholder="one person now owns both"></label>
<div class="actions"><button class="primary">Set</button><span class="hint">applies to every Plan, after the next run</span></div></form>{% endif %}
{% if last %}<h2>Receipt</h2><table><thead><tr><th>Check</th><th></th><th>Says</th></tr></thead><tbody>
{% for c in last.checks %}<tr><td>{{ c.check }}</td><td class="{{ 'ok' if c.ok else 'no' }}">{{ '✓' if c.ok else ('!' if c.flag else '✕') }}</td><td>{{ c.says }}</td></tr>{% endfor %}</tbody></table>{% endif %}
<style>.state.behind{font-weight:600}.state.open{color:var(--muted)}</style>"""


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    from . import reads

    def version_of() -> str:
        return ctx_fn().get("version") or reads.default_version()

    @bp.get("/stages")
    def stages():
        try:
            who = who_fn(); version = version_of(); v = reads.version(version) or {}
            rows = q("""select s.ord, s.stage, s.stage_name, s.hands_over, s.verb, t.handover_kept, r.stage_name as under, v.state as review_state
                        from dims.ref_stage s left join plan.stage_setting t using (stage) left join dims.ref_review r on r.review = s.review
                        left join plan.review_state v on v.review = s.review and v.version_id = ? order by s.ord""", version)
            recalc = overrides.behind(version) if overrides.mode() == "manual" else {}
            out = []
            for r in rows:                              # a compressed handover runs into the next one kept
                last_ = next((x for x in rows if x["ord"] >= r["ord"] and x["handover_kept"] is not False), r)
                out.append({**r, "owners": reads.holders(r["verb"]), "recalc": recalc.get(r["stage"], ""), "folded": None if last_ is r else last_["stage_name"]})
            setting = (q("select * from plan.recalc_setting") or [{}])[0]
            return page(PAGE, title="Handovers", active="stages", width="none", version=version, stages=out,
                        plan_state=v.get("status", "unknown"), settings=q("select * from plan.stage_setting order by ord"),
                        may_set=roles.may(who, SETTING_VERB), mode=overrides.mode(), recalc=setting,
                        any_behind=any(recalc.values()), waiting_n=sum(overrides.waiting(version).values()),
                        may_run=roles.may(who, overrides.RUN_VERB), run_holders=", ".join(reads.holders(overrides.RUN_VERB)) or "nobody yet",
                        last=session.last, receipt_acts=("stage",))
        except Busy as e:
            return busy("Handovers", e)

    @bp.post("/stages/setting")
    def stage_setting():
        f = request.form; who = who_fn()
        stage, kept, reason = f.get("stage") or "", (f.get("kept") or "") == "true", (f.get("reason") or "").strip()
        ref = (q("select * from dims.ref_stage where stage = ?", stage) or [None])[0]
        may = roles.may(who, SETTING_VERB)
        checks = [
            {"check": "who keeps the setting", "ok": may, "says": f"{who} holds {said(SETTING_VERB)}" if may else f"{who} does not hold {said(SETTING_VERB)}"},
            {"check": "a handover between two owners", "ok": bool(ref) and ref["ord"] < 8, "says": f"after {ref['stage_name']}" if ref else f"{stage or 'nothing'} is not a handover"},
            {"check": "a reason", "ok": bool(reason), "says": reason or "a setting says why"},
        ]
        placed = receipts.judge(checks)
        if placed:
            SETTINGS.place([{"stage": stage, "kept": "true" if kept else "false", "reason": reason, "entered_by": who,
                             "entered_at": dt.datetime.now().isoformat(timespec="seconds")}], who)
        session.last = receipts.write("stage.setting", who, stage, checks, placed)
        session.say("set — after the next run" if placed else "refused: " + "; ".join(x["says"] for x in checks if not x["ok"]), placed)
        return redirect(url_for("plan.stages") + "#setting")
