"""Reviews (ambiguity #377, the first slice of the plan's workflow — push and close): what each role owns of each fact stands
in the main plan in a state read from the acts on it, and each stage of the process is ended by its review, closed by an act (ambiguity #468).

  not yet pushed   what stands is what the plan was started with
  published        its owner has pushed it: everyone reads it and works against it
  approved         its review is closed — the close approves every fact of the review as it stands, one never pushed included

A push is recorded as an act on the fact at the owner's place (`pushed`), by the purchasing plan's push (one act a fact and
place) and by every save that enters a declared fact typed in the main plan itself (`saved`). Closing a review is final:
nothing of it is pushed or saved again, at any place (`closed_says`, asked at every such act), until whoever owns the entry
that reopens a review of the process reopens it, whole, with a reason — and with it every review resting on it. Closing is
refused while a review it rests on is open. What a close approved is not yet kept as a record to show again (slice 3); a
reopening loses only the mark, since no figure moves at a close.

Whether an agent may do an act is a setting on the act, read from a register (dims.agent_setting; ambiguity #426 (c)) — as first
set push yes, close, reopen and send no. Whether an act is an agent's is read from who made it (dims.agent; #426 (b)): never
an argument a caller passes.

What a movement puts in doubt (ambiguity #378 (g) to (i), #393) is read in plan.fact_state and shown by the look-again mark
beside the fact's name (face/again.py, ambiguity #394).

A fact held by no plan — one register across every plan, the freight rates and the sources of supply among them (ambiguity
#386 (e)) — is no one plan's: its act carries no plan, and its save is refused while its review is closed in any plan still
open, saying which. A closed plan is fact and no longer reads it.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import datetime as dt

from chassis import receipts
from chassis.landing import LogLanding
from chassis.warehouse import Busy, q
from flask import redirect, request, url_for

from markupsafe import Markup

from .one_table import BAR, pick
from . import reads                  # a stamp shown through reads.shown (ambiguity #451 (e))

FACT_ACT_COLUMNS = ["act_id", "version_id", "fact", "place", "act", "reason", "entered_by", "entered_at", "by_agent", "process"]
FACT_ACTS = LogLanding("plan", "reg_fact_act", FACT_ACT_COLUMNS)
REVIEW_ACT_COLUMNS = ["act_id", "version_id", "review", "act", "reason", "entered_by", "entered_at", "by_agent"]
REVIEW_ACTS = LogLanding("plan", "reg_review_act", REVIEW_ACT_COLUMNS)
def is_agent(who: str) -> bool:
    """Whether the principal is an agent: the register of agents lists it (#426 (a)), and nothing else tells them apart."""
    return bool(_safe("select 1 as x from dims.agent where principal = ?", who or ""))


def agent_may(act: str) -> bool:
    """Whether an agent may do the act: the setting on it (dims.agent_setting; #426 (c)). An act with no setting: no."""
    return bool((_safe("select may from dims.agent_setting where act = ?", act) or [{}])[0].get("may"))


def agent_named(who: str) -> str:
    """Who made a thing, said as an agent's where it is one (#426 (b))."""
    return f"{who} (an agent)" if who and is_agent(who) else (who or "")
STATE_SAID = {"not yet pushed": "not yet pushed", "published": "published", "approved": "approved"}


def _safe(sql: str, *params) -> list[dict]:
    try:
        return q(sql, *params)
    except Busy:
        raise
    except Exception:                      # noqa: BLE001 — a warehouse not yet built with the workflow's tables
        return []


def review_of(fact: str) -> dict:
    return (_safe("select f.review, r.review_name, r.process from dims.ref_fact f join dims.ref_review r using (review) where f.fact = ?", fact) or [{}])[0]


def no_plan(fact: str) -> bool:
    """Whether the fact is held by no plan — one register across every plan (#386 (e))."""
    return bool((_safe("select no_plan from dims.ref_fact where fact = ?", fact) or [{}])[0].get("no_plan"))


def own_process(fact: str) -> str:
    return (_safe("select process from dims.ref_fact where fact = ?", fact) or [{}])[0].get("process") or ""


def closed_says(version: str, fact: str, process: str | None = None) -> str | None:
    """Why nothing more of the fact is taken in this plan — its review is closed — or None. A fact held by no plan is shut
    while its review is closed in any plan still open, whichever plan is in context (#386 (e)). In a process other than the
    fact's own (#424 (c)) the review asked is the one the fact answers to there, in this plan alone."""
    if process and process != own_process(fact):
        r = (_safe("""select s.review_name, s.closed_by, s.closed_at from plan.review_state s
                      where s.version_id = ? and s.state = 'closed'
                        and s.review in (select review from plan.fact_state where version_id = ? and fact = ? and process = ?)""",
                   version, version, fact, process) or [None])[0]
        if not r:
            return None
        return (f"the {r['review_name'][0].lower() + r['review_name'][1:]} is closed in this plan — by {r['closed_by']}, "
                f"{reads.shown(r['closed_at'])}; nothing in it changes until it is reopened")
    if no_plan(fact):
        shut = _safe("""select s.version_id, s.review_name, s.closed_by, s.closed_at from plan.review_state s join dims.ref_fact f on f.review = s.review
                        join dims.ctl_version v on v.version_id = s.version_id
                        where f.fact = ? and s.state = 'closed' and v.status = 'open' order by s.closed_at, s.version_id""", fact)
        if not shut:
            return None
        codes = reads.plan_codes()
        each = "; ".join(f"the {r['review_name'][0].lower() + r['review_name'][1:]} of {(codes.get(r['version_id']) or (r['version_id'],))[0]} — closed by {r['closed_by']}, "
                         f"{reads.shown(r['closed_at'])}" for r in shut)
        return f"this is one register across every plan, and its review is closed in a plan still open: {each}; nothing in it changes until that is reopened"
    r = (_safe("""select s.review_name, s.closed_by, s.closed_at from plan.review_state s join dims.ref_fact f on f.review = s.review
                  where s.version_id = ? and f.fact = ? and s.state = 'closed'""", version, fact) or [None])[0]
    if not r:
        return None
    return (f"the {r['review_name'][0].lower() + r['review_name'][1:]} is closed in this plan — by {r['closed_by']}, "
            f"{reads.shown(r['closed_at'])}; nothing in it changes until it is reopened")


def check_open(version: str, facts: str | tuple[str, ...], process: str | None = None) -> dict:
    """The receipt's check that the review of each fact entered is open — in the process the act is made in, where given."""
    facts = (facts,) if isinstance(facts, str) else facts
    if process and not _safe("select 1 as x from dims.ref_review where process = ?", process):
        return {"check": "its review is open", "ok": True, "says": "this process has no review: it is open until the plan is closed"}      # #468 (f)
    said = next((x for x in (closed_says(version, f, process) for f in facts) if x), None)
    return {"check": "its review is open", "ok": not said, "says": said or "open"}


def pushed(version: str, fact: str, place: str, who: str, reason: str = "", stamp: str | None = None, process: str | None = None) -> None:
    """A push recorded: what the role owns of the fact, at its place, put into the main plan. A fact held by no plan is pushed
    into none: its act carries no plan, and is read in every plan (#386 (e)) — in its own process; in another it is that
    process's plan's, and the act carries the plan and the process (#424 (c))."""
    by_agent = is_agent(who)                 # read from who acts, never passed (#426 (b))
    if by_agent and not agent_may("push"):
        raise ValueError("an agent may not push")
    other = bool(process) and process != own_process(fact)
    if no_plan(fact) and not other:
        version = ""
    now = dt.datetime.now()
    FACT_ACTS.place([{"act_id": f"PSH-{stamp or now.strftime('%Y%m%d-%H%M%S-%f')}-{fact}-{place or 'all'}" + (f"-{process}" if other else ""), "version_id": version,
                      "fact": fact, "place": place or "", "act": "push", "reason": reason, "entered_by": who, "entered_at": now.isoformat(timespec="seconds"),
                      "by_agent": "true" if by_agent else "false", "process": process if other else ""}], who)


def plan_of(version: str | None, process: str) -> str | None:
    """The plan of the process a version is an issue of (dims.ref_process_plan, by the version's kind); None where none is."""
    if not version:
        return None
    r = _safe("""select p.plan from dims.ref_process_plan p join dims.ctl_version v on v.version_kind = p.version_kind
                 where v.version_id = ? and p.process = ?""", version, process)
    return r[0]["plan"] if r else None


def _for_plan(plan: str | None) -> tuple[str, list]:
    """Which assignments answer (ambiguity #429 (c)): in a plan, those held for it and those held for every plan; a check that
    names no plan, only those held for every plan — so a caller that leaves the plan out refuses and does not admit."""
    return ("(a.plan is null or a.plan = ?)", [plan]) if plan else ("a.plan is null", [])


def owner_places(who: str, fact: str, process: str, version: str | None = None) -> list[str] | None:
    """Where the person owns the fact in a planning process, through the live roles they are assigned (dims.fact_owner; #424
    (d), (g)): None — nowhere; else each role's member, '' for a role of the whole of it. In a version, an assignment held
    for another of the process's plans does not answer (#429 (c))."""
    cond, args = _for_plan(plan_of(version, process))
    rows = _safe(f"""select coalesce(r.site, r.customer, r.cost_centre, '') as place from dims.fact_owner o
                    join dims.planning_role r on r.type_code = o.type_code and r.live
                    join dims.planning_assignment a on a.role_no = r.role_no and a.live and {cond}
                    where o.fact = ? and o.process = ? and a.person = ?""", *args, fact, process, who)
    return sorted({r["place"] for r in rows}) if rows else None


def owner_named(fact: str, process: str, place: str = "", version: str | None = None) -> str:
    """Who owns the fact in a process, in words: the role type and the people holding its roles — at the place, where given;
    in a version, those whose assignment answers in its plan."""
    plan = plan_of(version, process)
    cond = "(a.plan is null or a.plan = ?)" if plan else "true"
    rows = _safe(f"""select o.type_name, string_agg(distinct a.person, ', ' order by a.person) as people from dims.fact_owner o
                    left join dims.planning_role r on r.type_code = o.type_code and r.live and (? = '' or coalesce(r.site, r.customer, r.cost_centre, '') in ('', ?))
                    left join dims.planning_assignment a on a.role_no = r.role_no and a.live and {cond}
                    where o.fact = ? and o.process = ? group by 1""", place or "", place or "", *([plan] if plan else []), fact, process)
    if not rows:
        return "nobody yet — set under Admin → Planning roles"
    return f"the {rows[0]['type_name'][0].lower() + rows[0]['type_name'][1:]}" + (f" ({rows[0]['people']})" if rows[0]["people"] else "")


def owns_check(who: str, fact: str, process: str, place: str = "", what: str = "", version: str | None = None) -> dict:
    """The receipt's check that the person owns the fact in the process — at the place given, where one is (#424 (d), (g)); in
    the version's plan, where one is given (#429 (c))."""
    places = owner_places(who, fact, process, version) or []
    ok = ("" in places) or (place in places) if place else bool(places)
    name = (_safe("select fact_name from dims.ref_fact where fact = ?", fact) or [{}])[0].get("fact_name") or fact
    at = f" at {place}" if place else ""
    plan = plan_of(version, process)
    pn = (_safe("select plan_name from dims.ref_process_plan where plan = ?", plan) or [{}])[0].get("plan_name") if plan else None
    inn = f" in the {pn.lower()}" if pn else ""
    return {"check": "who owns it", "ok": ok,
            "says": f"{who} owns {what or name}{at}{inn}" if ok else f"{what or name}{at}{inn} is owned by {owner_named(fact, process, place, version)}"}


def place_of(who: str, fact: str, member: str | None = None) -> str:
    """The place of the role through which a person enters a fact: empty for a role of the whole of it; the member given where
    one of their roles holds it; else their one role's member."""
    rows = _safe("select site, customer, cost_centre from dims.planning_authority where person = ? and fact = ? and level = 'prepare' and plan is null", who, fact)
    members = [r["site"] or r["customer"] or r["cost_centre"] for r in rows]
    if not rows or any(m is None for m in members):
        return ""
    if member and member in members:
        return member
    return members[0] if len(set(members)) == 1 else ""


def saved(who: str, version: str, fact: str, member: str | None = None, reason: str = "") -> None:
    """A fact typed in the main plan is published as it is saved (#377 (d)): the save is its push, recorded as one."""
    pushed(version, fact, place_of(who, fact, member), who, reason or "saved in the plan")


PAGE = """<h1>Reviews<small>{{ version|plan }} · {{ process_name }} · what each owner has pushed, and each review closed</small></h1>
<p class="hint">Each fact stands in the plan as its owner last pushed it, at the grain of ownership — all of what a role owns of it goes together. <b>Published</b>: pushed, read and worked against by everyone. <b>Approved</b>: its review is closed, which approves everything in it as it stands, pushed or not. A closed review is final — nothing in it is pushed or saved again — until it is reopened, whole. A fact worked from others has no acts of its own and shows the lowest state of what it is worked from. A register that is one across every plan is pushed into none: it reads published in each plan named before its last push, and approved where that plan's review is closed — and while it is closed in any open plan, it is not saved.</p>
{{ cut_card }}
{% if chosen %}<div class="card" id="act"><b>{{ chosen.review_name }}</b> — {% if chosen.state == 'closed' %}<span class="state">closed</span> {{ when(chosen.closed_at) }} by {{ chosen.closed_by }}{% else %}open{% if chosen.reopened_at %} · reopened {{ when(chosen.reopened_at) }} by {{ chosen.reopened_by }} — “{{ chosen.reopened_why }}”{% endif %}{% endif %} · {{ chosen.n_pushed }} of {{ chosen.n_acted }} pushed in this plan{% if chosen.rests_name %} · rests on the {{ chosen.rests_name|lower }}, {{ chosen.rests_state }}{% endif %}
{% if is_open and chosen.state == 'open' and may_close %} <a class="button act" href="{{ url_for('plan.reviews', review=chosen.review, confirm='close', via=via) }}#act">Close…</a>{% endif %}
{% if is_open and chosen.state == 'closed' and may_reopen %} <a class="button act" href="{{ url_for('plan.reviews', review=chosen.review, confirm='reopen', via=via) }}#act">Reopen…</a>{% endif %}
{% if confirm == 'close' %}<form class="entry" method="post" action="{{ url_for('plan.review_act') }}" style="margin-top:.8rem"><input type="hidden" name="review" value="{{ chosen.review }}"><input type="hidden" name="act" value="close"><input type="hidden" name="via" value="{{ via }}">
<p>Closing approves all {{ chosen.n_rows }} of the review's rows as they stand{% if never %} — <b>{{ never|length }} of them never pushed by their owner</b>: {{ never|join('; ') }}{% else %}, every one of them pushed{% endif %}. Nothing in it can then be pushed or saved until the review is reopened.</p>
<div class="actions"><button class="primary">Close the {{ chosen.review_name|lower }}</button><a href="{{ url_for('plan.reviews', review=chosen.review, via=via) }}">not now</a></div></form>{% endif %}
{% if confirm == 'reopen' %}<form class="entry" method="post" action="{{ url_for('plan.review_act') }}" style="margin-top:.8rem"><input type="hidden" name="review" value="{{ chosen.review }}"><input type="hidden" name="act" value="reopen"><input type="hidden" name="via" value="{{ via }}">
<p>Reopening takes the approval off everything in the {{ chosen.review_name|lower }}{% if falls %} and in every closed review resting on it — <b>{{ falls|join(', ') }}</b>, reopened with it{% endif %}; their facts read published, or not yet pushed, again. No figure moves.</p>
<label class="wide">why<input name="reason" required placeholder="a promotion counted twice"></label>
<div class="actions"><button class="primary">Reopen</button><a href="{{ url_for('plan.reviews', review=chosen.review, via=via) }}">not now</a></div></form>{% endif %}
</div>{% endif %}
<p class="hint">{% for r in reviews %}{{ r.stage_name }}, ended by the {{ r.review_name[0]|lower }}{{ r.review_name[1:] }}: <b>{{ r.state }}</b>{{ ' · ' if not loop.last }}{% endfor %}. Closing and reopening a review: {{ closers or 'nobody yet' }} and {{ reopeners or 'nobody yet' }} — set under Admin → Planning roles.</p>
""" + BAR + """
<table><thead><tr><th>Review</th><th>Fact</th><th>Owned by</th><th>Place</th><th>State</th><th>Last pushed</th><th class="n">Pushes</th></tr></thead><tbody>
{% for r in rows %}<tr><td class="small">{{ r.review_name }}</td><td><a href="{{ url_for('plan.fact_library_fact', fact=r.fact) }}">{{ r.fact_name }}</a>{{ r.again or '' }}{% if r.worked == 'calculated' %}<div class="small muted">worked from others</div>{% elif r.no_plan %}<div class="small muted">one register across every plan</div>{% endif %}</td>
<td class="small">{{ r.owner or '' }}</td><td class="small">{{ r.place_name }}</td><td><span class="state {{ r.state|replace(' ', '-') }}">{{ r.state }}</span></td>
<td class="small">{% if r.pushed_at %}{{ when(r.pushed_at) }} by {{ agent_named(r.pushed_by) }}{% else %}<span class="muted">—</span>{% endif %}</td><td class="n">{{ r.pushes or '' }}</td></tr>
{% else %}<tr><td colspan="7" class="muted">nothing to show — the plan has not been run with its reviews yet</td></tr>{% endfor %}</tbody></table>
<p class="hint">{{ again_legend }} <b>Upstream change</b>: something this depends on was pushed after it was last pushed here — hover or focus the mark to see what, and when. The figure stands and nothing is worked again; its owner pushing it again, changed or not, takes the mark away.</p>
{% if last %}<h2>Receipt</h2><table><thead><tr><th>Check</th><th></th><th>Says</th></tr></thead><tbody>
{% for c in last.checks %}<tr><td>{{ c.check }}</td><td class="{{ 'ok' if c.ok else 'no' }}">{{ '✓' if c.ok else ('!' if c.flag else '✕') }}</td><td>{{ c.says }}</td></tr>{% endfor %}</tbody></table>{% endif %}
{{ moved_html }}
<style>.state.approved{font-weight:600}.state.not-yet-pushed{color:var(--muted)}</style>"""


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    from . import cuts, overrides, reads

    def version_of() -> str:
        return ctx_fn().get("version") or reads.default_version()

    def process_of(via: str | None) -> str:
        """The process whose reviews the page shows: integrated business planning's, the one with reviews (ambiguity #468 (f))."""
        return "ibp"

    def when(x) -> str:
        return reads.shown(x)

    def chain(version: str, process: str) -> list[dict]:
        return _safe("""select s.*, r.stage_name from plan.review_state s join dims.ref_review r on r.review = s.review
                        where s.version_id = ? and s.process = ? order by s.ord""", version, process)

    @bp.get("/reviews")
    def reviews():
        try:
            who = who_fn(); version = version_of(); v = reads.version(version) or {}
            via = request.args.get("via") or ""
            process = process_of(via)
            proc = (_safe("select * from dims.ref_process where process = ?", process) or [{}])[0]
            revs = chain(version, process)
            facts = _safe("""select s.*, r.review_name, t.type_name, coalesce(f.no_plan, false) as no_plan from plan.fact_state s join dims.ref_review r on r.review = s.review
                             left join dims.planning_role_type t on t.type_code = s.type_code left join dims.ref_fact f on f.fact = s.fact
                             where s.version_id = ? and r.process = ? order by r.ord, s.fact, s.place""", version, process)
            nodes = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
            from . import again
            m = again.marks(version)
            rows = [{**r, "again": (m.get((r["fact"], r["place"] or "")) or {}).get("mark"), "owner": r["role_name"] or (r["type_name"] if r["worked"] == "pushed" else None) or ("nobody yet" if r["worked"] == "pushed" else ""),
                     "place_name": nodes.get(r["place"], r["place"]) if r["place"] else "the whole"} for r in facts]
            for r in rows:                                   # its filter: the rows that carry the upstream change mark, or do not
                r["upstream"] = "carries it" if r["again"] else "does not"
            for x in revs:
                mine = [r for r in rows if r["review"] == x["review"]]
                acted = [r for r in mine if r["worked"] == "pushed"]
                x.update(n_rows=len(mine), n_acted=len(acted), n_pushed=sum(1 for r in acted if r["pushed_at"]),
                         rests_name=next((y["review_name"] for y in revs if y["review"] == x["rests_on"]), None),
                         rests_state=next((y["state"] for y in revs if y["review"] == x["rests_on"]), None))
            want = request.args.get("review") or request.args.get("f_review_name")
            chosen = next((x for x in revs if want in (x["review"], x["review_name"])), None) or next((x for x in revs if x["state"] == "open"), revs[-1] if revs else None)
            confirm = request.args.get("confirm") if chosen else None
            never = [f"{r['fact_name']}{' at ' + r['place_name'] if r['place'] else ''}" for r in rows
                     if chosen and r["review"] == chosen["review"] and r["worked"] == "pushed" and not r["pushed_at"]]
            falls = [y["review_name"] for y in _resting(revs, chosen["review"]) if y["state"] == "closed"] if chosen else []
            kept = pick(rows, [("review_name", "review"), ("fact_name", "fact"), ("place_name", "place"), ("state", "state"), ("upstream", "upstream change")], request.args)
            cut, moved, moved_rows, moved_filters = None, None, [], []          # the cut, on the IBP plan's Reviews (#442 (b), (h))
            if process == "ibp":
                cut = cuts.banner(version)
                moved = cuts.moved_since(version)
                moved_filters = [{"key": k, "label": lab, "on": request.args.get(k) or "", "options": sorted({r[col] for r in moved["rows"]})}
                                 for k, lab, col in (("m_fact", "Fact", "fact_name"), ("m_place", "Place", "place_name"), ("m_moved", "What moved", "moved"))]
                moved_rows = [r for r in moved["rows"] if all(not f["on"] or r[c] == f["on"] for f, c in zip(moved_filters, ("fact_name", "place_name", "moved")))]
            from flask import render_template_string
            cut_card = Markup(render_template_string(cuts.CARD, cut=cut, may_cut=bool(reads.prepares(who, cuts.FACT)) and v.get("status") == "open",
                                              cut_back=url_for("plan.reviews", via=via or None) + "#cut", cwhen=cuts.when, mine_lines=[])) if cut else ""
            moved_html = Markup(render_template_string(cuts.MOVED, moved=moved, moved_rows=moved_rows, moved_filters=moved_filters, cwhen=cuts.when,
                                                keep_args=[(k, v_) for k, v_ in request.args.items() if not k.startswith("m_")])) if moved else ""
            return page(PAGE, title="Reviews", cut_card=cut_card, moved_html=moved_html, active="reviews", width="none", version=version, via=via,
                        process_name=proc.get("process_name", ""), reviews=revs, chosen=chosen, confirm=confirm, never=never, falls=falls,
                        is_open=v.get("status") == "open", may_close=bool(reads.prepares(who, proc.get("close_fact") or "")),
                        may_reopen=bool(reads.prepares(who, proc.get("reopen_fact") or "")),
                        closers=(reads.fact_preparer(proc.get("close_fact") or "") or {}).get("type_name"),
                        reopeners=(reads.fact_preparer(proc.get("reopen_fact") or "") or {}).get("type_name"),
                        last=session.last, when=when, agent_named=agent_named, again_legend=again.mark("something this depends on was pushed after it was"), **kept)
        except Busy as e:
            return busy("Reviews", e)

    @bp.post("/reviews/act")
    def review_act():
        f = request.form; who = who_fn(); version = version_of(); v = reads.version(version) or {}
        via = f.get("via") or ""
        process = process_of(via)
        proc = (_safe("select * from dims.ref_process where process = ?", process) or [{}])[0]
        revs = chain(version, process)
        act, reason = f.get("act") or "", (f.get("reason") or "").strip()
        r = next((x for x in revs if x["review"] == f.get("review")), None)
        holds = proc.get("close_fact" if act == "close" else "reopen_fact") or ""
        may = bool(holds) and bool(reads.prepares(who, holds))
        by = (reads.fact_preparer(holds) or {}).get("type_name") or "nobody yet"
        base = next((x for x in revs if r and x["review"] == r["rests_on"]), None)
        falls = [y for y in _resting(revs, r["review"]) if y["state"] == "closed"] if r else []
        checks = [
            {"check": "a review", "ok": bool(r), "says": r["review_name"] if r else f"{f.get('review') or 'nothing'} is not a review of {proc.get('process_name', 'the process')}"},
            {"check": "the act", "ok": act in ("close", "reopen") and (act != "reopen" or bool(reason)),
             "says": {"close": "close — approves everything in it as it stands; final until reopened",
                      "reopen": f"reopen — {reason}" if reason else "a reopening says why"}.get(act, "close or reopen")},
            {"check": "who may", "ok": may, "says": f"{who} owns {holds.replace('_', ' ')}" if may else f"done by {by} — set under Admin → Planning roles"},
            *([{"check": "an agent may", "ok": agent_may(act), "says": f"an agent may {'' if agent_may(act) else 'not '}{act} a review"}] if is_agent(who) else []),
            {"check": "the plan is open", "ok": v.get("status") == "open", "says": f"{version} is {v.get('status', 'unknown')}"},
            {"check": "where it stands", "ok": bool(r) and r["state"] == ("open" if act == "close" else "closed"),
             "says": f"it is {r['state']}" if r else "—"},
            *([{"check": "what it rests on", "ok": not base or base["state"] == "closed",
                "says": f"the {base['review_name'].lower()} is {base['state']}" + (" — it is closed first" if base["state"] != "closed" else "") if base else "it rests on no other review"}]
              if act == "close" else []),
            *([{"check": "reopened with it", "ok": True, "flag": bool(falls), "says": ", ".join(y["review_name"] for y in falls) or "no closed review rests on it"}]
              if act == "reopen" else []),
        ]
        placed = receipts.judge(checks)
        if placed:
            now = dt.datetime.now(); stamp = now.strftime("%Y%m%d-%H%M%S-%f"); at = now.isoformat(timespec="seconds")
            todo = [r] + (falls if act == "reopen" else [])
            REVIEW_ACTS.place([{"act_id": f"REV-{stamp}-{x['review']}", "version_id": version, "review": x["review"], "act": act,
                                "reason": reason if x is r else f"{reason} — with the {r['review_name'].lower()}" if act == "reopen" else reason,
                                "entered_by": who, "entered_at": at, "by_agent": "true" if is_agent(who) else "false"} for x in todo], who)
        session.last = receipts.write(f"review.{act or 'act'}", who, f"{version}:{f.get('review')}", checks, placed)
        if placed and overrides._RUN.get("run") and not overrides._RUN["run"](who, ""):
            return redirect(url_for("plan.run"))
        session.say((f"{r['review_name']} {'closed — everything in it approved' if act == 'close' else 'reopened'}"
                     + (f", and with it {', '.join(y['review_name'] for y in falls)}" if act == "reopen" and falls else "")) if placed
                    else "refused: " + "; ".join(x["says"] for x in checks if not x["ok"]), placed)
        return redirect(url_for("plan.reviews", review=f.get("review"), via=via or None))


def _resting(revs: list[dict], review: str) -> list[dict]:
    """Every review resting on one, followed down."""
    out, todo = [], [review]
    while todo:
        cur = todo.pop()
        for y in revs:
            if y["rests_on"] == cur and y not in out:
                out.append(y); todo.append(y["review"])
    return out
