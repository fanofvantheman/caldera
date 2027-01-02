"""The report set (ambiguity #409, #472): the pages a plan is read through, each a row of the build's register (dims.ref_review_page)
— a screen the face already has, read at a cut and a condition or whole, in a review, or in a planning process that has none —
whose contents are the screen's facts as the menu register names them and the measures of its grid, and whose one addition is a
commentary fact, where someone is named to write it, owned and pushed as any fact.

- `pages()` — the register as it stands, each page with its facts (its screen's, less any commentary fact), its measures and its
  copies. Where two screens of one review name the same fact it is the first page's, in the review's order; the later page shows
  it (`shows`) without its being that page's (#472 (d)).
- `groups()` — the reviews, then each process that has pages and no review: what the list of reports and the Fact library read by.
- `refused()` — what the face refuses as it starts (#409 (h)), beside the menu register's own refusals: a screen the menu does
  not have, or one that does not apply the choice of the cut's dimension; a fact of a page not held by the cut; a fact of a page in a review that is neither the page's nor one it rests on, so the numbers are approved
  no later than the words; a commentary fact not decided in light of exactly its page's facts.
- `box(...)` — the commentary on a screen opened at a member with a copy: read by whoever sees the screen; written and pushed by
  whoever prepares the commentary fact there, refused while the page's review is closed. Nothing is shown where there is no copy.
- `POST /review-page/commentary` — the save, which is the commentary fact's push at its owner's place (#377 (d), #409 (g)).

Nothing of a page is edited here (#409 (j)): what a person does, for now, is choose the commentary fact's owner and who fills the
role (Planning roles, the Fact library) and write and push the commentary."""
from __future__ import annotations

import datetime as dt

from chassis import receipts
from chassis.landing import LogLanding
from chassis.warehouse import Busy, q
from flask import redirect, request, url_for

COMMENTARY = LogLanding("plan", "reg_page_commentary", ["act_id", "version_id", "page", "member", "words", "entered_by", "entered_at"])
FACT = "fact:"
CHOICE = {"site": "location", "cost_centre": "cc"}      # the context's choice that picks a member of a cut's dimension, where its key is not the dimension's


def _safe(sql: str, *params) -> list[dict]:
    try:
        return q(sql, *params)
    except Busy:
        raise
    except Exception:                      # noqa: BLE001 — a warehouse not yet built with the review pages
        return []


def screens() -> dict[str, tuple[str, object]]:
    """Each entry of the menu register by its key: where it stands, and the entry."""
    from . import _entries
    return {e.key: (where, e) for where, e in _entries()}


def _uses(screen: str) -> tuple:
    """The choices of the context a screen applies: a tab's own where it says, else its entry's."""
    from . import SHELL
    return SHELL.uses_of(screen)


def pages() -> list[dict]:
    """The pages of the report set, in their reviews' order, each with its screen, its facts, its grid's measures and its copies."""
    rows = _safe("select p.*, r.review_name, c.process_name, coalesce(r.review_name, c.process_name) as group_name, coalesce(p.review, p.process) as group_key "
                 "from dims.ref_review_page p join dims.ref_process c on c.process = p.process left join dims.ref_review r on r.review = p.review "
                 "order by c.ord, r.ord nulls last, p.ord")
    copies: dict[str, list[dict]] = {}
    for c in _safe("select * from dims.review_page_copy order by page, member"):
        copies.setdefault(c["page"], []).append(c)
    by_key = screens()
    measures: dict[str, list[dict]] = {}
    for m in _safe("select grid, grid_page, measure, label from plan.ref_grid_measure order by grid, ord"):
        measures.setdefault(m["grid_page"], []).append(m)
    first: dict[tuple, str] = {}                                  # the page of each review a fact is on: the first that names it
    for p in rows:
        where, e = by_key.get(p["screen"], (None, None))
        p["where"], p["entry"] = where, e
        named = [v[len(FACT):] for v in (getattr(e, "verbs", None) or []) if v.startswith(FACT)]
        p["shows"] = [f for f in named if f != p["commentary_fact"]]
        p["facts"] = [f for f in p["shows"] if first.setdefault((p["group_key"], f), p["page"]) == p["page"]]
        ends = dict.fromkeys(x.endpoint for x in ((e, *getattr(e, "tabs", ())) if e else ()))
        p["measures"] = [m for x in ends for m in measures.get(x, [])]
        p["copies"] = copies.get(p["page"], [])
        try:
            p["href"] = url_for(e.endpoint, **(getattr(e, "args", None) or {})) if e else None
        except Exception:                  # noqa: BLE001 — outside a request: named, not linked
            p["href"] = None
    return rows


def groups(rows: list[dict] | None = None) -> dict[str, str]:
    """What the set is read by: every review, and each process that has pages and no review (#472 (i))."""
    out = {r["review"]: r["review_name"] for r in _safe("select review, review_name from dims.ref_review order by process, ord")}
    return {**out, **{p["group_key"]: p["group_name"] for p in (pages() if rows is None else rows) if not p["review"]}}


def refused() -> list[str]:
    """What the face refuses as it starts (#409 (h)), said; empty where every page holds."""
    rows = pages()
    if not rows:
        return []
    held = {}
    for d in _safe("select fact, dimension, level from dims.ref_fact_dimension"):
        held.setdefault(d["fact"], set()).add((d["dimension"], d["level"]))
    review_of = {f["fact"]: f["review"] for f in _safe("select fact, review from dims.ref_fact")}
    rests = {r["review"]: r["rests_on"] for r in _safe("select review, rests_on from dims.ref_review")}
    light = {}
    for r in _safe("select fact, other_fact from dims.ref_fact_relation where relation = 'uses' and way = 'decided_in_light_of'"):
        light.setdefault(r["fact"], set()).add(r["other_fact"])
    from . import conform
    steps = conform._steps()
    bad = []
    for p in rows:
        name = p["page_label"]
        if not p["entry"]:
            bad.append(f"{name} names the screen {p['screen']}, which the menu does not have")
            continue
        if p["cut_dimension"] and not {CHOICE.get(p["cut_dimension"], p["cut_dimension"])} & set(_uses(p["screen"])):
            bad.append(f"{name}: its screen {p['where']} does not apply the choice of {p['cut_dimension'].replace('_', ' ')}")
        under = set()
        r = p["review"]
        while r:
            under.add(r); r = rests.get(r)
        for f in p["facts"]:
            cut = (p["cut_dimension"], p["cut_level"])      # held at the cut, or at a level read up to it (ambiguity #417)
            if p["cut_dimension"] and not any(lv == cut or conform.path(lv, cut, steps) is not None for lv in held.get(f, set())):
                bad.append(f"{name}: {f} is not held by {p['cut_dimension'].replace('_', ' ')} at {p['cut_level']}, nor by a level that totals to it")
            if p["review"] and review_of.get(f) not in under:
                bad.append(f"{name}: {f} is of the {review_of.get(f) or 'no'} review, neither the page's nor one it rests on")
        if p["commentary_fact"] and light.get(p["commentary_fact"], set()) != set(p["shows"]):
            bad.append(f"{name}: its commentary fact is not decided in light of exactly the facts its page shows")
    return bad


def page_at(screen: str, member: str | None) -> tuple[dict, dict] | None:
    """The page on this screen with a copy at this member, and the copy; None where there is none."""
    if not member:
        return None
    for p in pages():
        if p["screen"] == screen and p["commentary_fact"]:
            c = next((c for c in p["copies"] if c["member"] == member), None)
            if c:
                return p, c
    return None


def may_write(who: str, p: dict, c: dict) -> bool:
    """Whether the person prepares the page's commentary fact at the copy: through the role that produces it."""
    return bool(_safe("select 1 from dims.planning_authority where person = ? and fact = ? and level = 'prepare' and role_no = ? and plan is null",
                      who, p["commentary_fact"], c["role_no"])) if c.get("role_no") else False


BOX = """{% if rp %}<div class="card rp-box" id="commentary"><b title="A review page is this screen at one {{ rp.p.cut_level }}{% if rp.p.condition_fact %} where {{ rp.condition }}{% endif %}, in the {{ rp.p.review_name|lower }}. Its commentary is written here and pushed as any fact.">{{ rp.p.page_label }}</b>
<span class="small muted">· {{ rp.c.member_name }} · {{ rp.p.review_name }} · written by {{ rp.c.role_name or 'nobody yet' }}</span>
{% if rp.may and not rp.shut %}<form method="post" action="{{ url_for('plan.review_page_commentary') }}" style="margin-top:.5rem"><input type="hidden" name="page" value="{{ rp.p.page }}"><input type="hidden" name="member" value="{{ rp.c.member }}"><input type="hidden" name="back" value="{{ rp.back }}">
<textarea name="words" rows="3" style="width:100%">{{ rp.words or '' }}</textarea><div class="actions"><button class="primary">Save and push</button> <span class="small muted">the save is its push{% if rp.at %} · last by {{ rp.by }}, {{ rp.at|shown }}{% endif %}</span></div></form>
{% elif rp.words %}<p style="margin:.5rem 0 0">{{ rp.words }}</p><p class="small muted">{{ rp.by }}, {{ rp.at|shown }}{% if rp.shut %} · {{ rp.shut }}{% endif %}</p>
{% else %}<p class="small muted" style="margin:.5rem 0 0">No commentary yet{% if rp.shut %} · {{ rp.shut }}{% endif %}.</p>{% endif %}</div>{% endif %}"""


def standing(version: str, page: str, member: str) -> dict:
    """The words standing at a copy, read from the register's files as its model reads them, so a save shows at once."""
    from .planning_roles import _latest
    r = next((x for x in _latest(COMMENTARY, ("version_id", "page", "member")) if x.get("version_id") == version and x.get("page") == page
              and x.get("member") == member), None)
    return r if r and (r.get("words") or "").strip() else {}


def box(screen: str, member: str | None, version: str, who: str, back: str) -> dict | None:
    """What the screen shows of a review page at this member: the page, the copy, the words standing, and whether the person
    may write them. None where the screen has no copy here."""
    from . import reviews
    got = page_at(screen, member)
    if not got:
        return None
    p, c = got
    w = standing(version, p["page"], member)
    cond = f"{(_safe('select fact_name from dims.ref_fact where fact = ?', p['condition_fact']) or [{}])[0].get('fact_name', p['condition_fact'])} is {p['condition_value']}" if p["condition_fact"] else ""
    return {"p": p, "c": c, "words": w.get("words"), "by": w.get("entered_by"), "at": w.get("entered_at") or "", "condition": cond,
            "may": may_write(who, p, c), "shut": reviews.closed_says(version, p["commentary_fact"]), "back": back}


def register(bp, who_fn, ctx_fn, busy, session) -> None:
    from . import reads, reviews

    @bp.post("/review-page/commentary")
    def review_page_commentary():
        """The commentary on a review page at a copy, saved — which is its push at the owner's place (#409 (f), (g))."""
        f = request.form; who = who_fn(); version = ctx_fn().get("version") or reads.default_version()
        page, member, words = f.get("page") or "", f.get("member") or "", (f.get("words") or "").strip()
        back = f.get("back") or url_for("plan.demand")
        if not back.startswith("/"):
            back = url_for("plan.demand")
        try:
            p = next((x for x in pages() if x["page"] == page), None)
            c = next((x for x in (p or {}).get("copies", []) if x["member"] == member), None)
            v = reads.version(version) or {}
            checks = [{"check": "a review page with a copy here", "ok": bool(p and c),
                       "says": f"{p['page_label']} at {c['member_name']}" if p and c else f"{page or 'no page'} has no copy at {member or 'no member'}"},
                      {"check": "who writes it", "ok": bool(p and c) and may_write(who, p, c),
                       "says": f"{who} prepares {p['commentary_fact'].replace('_', ' ')} at {c['member_name']}" if p and c and may_write(who, p, c)
                       else f"written by {(c or {}).get('role_name') or 'nobody yet'}"},
                      {"check": "plan open", "ok": v.get("status") == "open", "says": f"into {version}" if v.get("status") == "open" else f"{version} is not open"},
                      reviews.check_open(version, p["commentary_fact"]) if p else {"check": "its review is open", "ok": False, "says": "no page"},
                      {"check": "words changed", "ok": bool(p and c) and words != (standing(version, page, member).get("words") or "").strip(),
                       "says": "a change from what stands" if words else "taken away"}]
        except Busy as e:
            return busy("Review page", e)
        placed = receipts.judge(checks)
        if placed:
            now = dt.datetime.now()
            COMMENTARY.place([{"act_id": f"RPC-{now.strftime('%Y%m%d-%H%M%S-%f')}-{page}-{member}", "version_id": version, "page": page, "member": member,
                               "words": words, "entered_by": who, "entered_at": now.isoformat(timespec="seconds")}], who)
            reviews.saved(who, version, p["commentary_fact"], c.get("place") or None, f"{p['page_label']} at {c['member_name']}")
        session.last = receipts.write("review_page.commentary", who, f"{page}:{member}", checks, placed)
        session.say(f"{p['page_label']} at {c['member_name']}: saved and pushed" if placed
                    else "not saved: " + "; ".join(x["says"] for x in checks if not x["ok"]), placed)
        return redirect(back + "#commentary")
