"""The cut (ambiguity #442): a moment called on an IBP plan, announced where every holder sees it, and taken by hand at its
moment through each holder's own checked push — one basis at one moment, the one numbered main version of the plan.

  the right      the set-up entry `ibp_cut` of integrated business planning, prepared by whoever is given it; an agent may not
                 take a cut (the agent setting, as for a close: `cut`, no setting being no)
  announced      an act in a register of the plan's (plan/reg_cut, read by plan.cut): the moment, a note, who and when; one cut
                 stands announced on a plan at a time, moved or withdrawn by a further act, each kept. Said on every My plan
                 reading that IBP plan and on Reviews
  due            from its moment, until someone holding the right takes it or withdraws it. Nothing runs on a clock; a page
                 that is only read writes nothing. Before the moment the taking is refused, saying when
  what it takes  from each My plan among the materials plans reading that IBP plan, or still standing on an earlier one it
                 has rolled from (#473 (g)) — one a role — the pieces its holder's push would carry (`purchasing_plan.held_by`), through the same checked push
                 (`purchasing_plan.send`), entered by whoever took the cut and naming it. Nothing from a scenario or a branch.
                 Where two people's plans hold one fact at one place, the cut takes neither and says so. A role with no plan,
                 and every fact typed in the main plan, stands as it is, published already
  refused        what a check refuses is not taken: what stood there stands, and the cut says whose, which fact and place, and
                 why. A plan unchanged since its last push is listed as unchanged. A cut takes what holds and is not undone by
                 a refusal; one interrupted reads so and is taken again under its own number, taking only what has changed
  recorded       each piece taken is a push on its fact and place, its state published; on the holder's side it joins their
                 pushes as taken at the cut, so *changed since pushed* counts from it. It settles no question
  numbered       the cut is the one numbered main version: numbered in order on its plan and named by its moment; kept with it
                 is each materials piece as it stood when taken (shared/cuts/<plan>/<number>/), so the next cut is read
                 against it. A push between cuts makes no numbered version
  what moved     since the last cut, one table on Reviews: a row a fact and place — its owner, how many times it was pushed
                 since and last when and by whom, or that it was taken at the cut; for the materials facts, how many rows
                 differ from the piece kept at the last cut. For a fact typed in the main plan the pushes are all that is
                 counted: no copy of the main plan is kept at a cut

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import datetime as dt
import json
import shutil

from chassis import receipts
from chassis.landing import LogLanding
from chassis.warehouse import Busy, q
from flask import redirect, request, url_for

from . import purchasing_plan as W

FACT = "ibp_cut"
ACTS = LogLanding("plan", "reg_cut", ["act_id", "act", "version_id", "moment", "note", "reason", "cut_no", "entered_by", "entered_at"])
ACT_SAID = {"announce": "announced", "move": "moved", "withdraw": "withdrawn", "take": "taken"}
TAKEN, REFUSED, UNCHANGED, TWO = "taken", "refused", "unchanged", "held by two"


def _now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def when(x) -> str:
    from . import reads
    return reads.shown(x)


def acts(version: str) -> list[dict]:
    try:
        return q("""select act_id, act, version_id, moment, coalesce(note, '') as note, coalesce(reason, '') as reason, cut_no, entered_by, entered_at
                    from plan.cut where version_id = ? order by entered_at, act_id""", version)
    except Busy:
        raise
    except Exception:                      # noqa: BLE001 — a warehouse not yet built with the register
        return []


def announced(version: str) -> dict | None:
    """The cut standing announced on the plan, read from its acts: an announcement, moved by a later act, gone once withdrawn
    or taken. `due` where its moment has come — read, never acted on."""
    cur = None
    for a in acts(version):
        if a["act"] == "announce":
            cur = {"act_id": a["act_id"], "moment": a["moment"], "note": a["note"], "called_by": a["entered_by"], "called_at": a["entered_at"], "moved": []}
        elif a["act"] == "move" and cur:
            cur["moved"].append({"from": cur["moment"], "by": a["entered_by"], "at": a["entered_at"], "why": a["reason"]})
            cur["moment"] = a["moment"]
            cur["note"] = a["note"] or cur["note"]
        elif a["act"] in ("withdraw", "take"):
            cur = None
    if cur:
        cur["due"] = _now() >= str(cur["moment"])
    return cur


def _dir(version: str):
    return W._data() / "shared" / "cuts" / version


def cuts(version: str) -> list[dict]:
    """The cuts taken on a plan, the first first — and one interrupted, which reads so (`ended_at` empty)."""
    d = _dir(version)
    return sorted([json.loads(f.read_text(encoding="utf-8")) for f in d.glob("cut-*.json")], key=lambda c: c["no"]) if d.is_dir() else []


def last_cut(version: str) -> dict | None:
    done = [c for c in cuts(version) if c.get("ended_at")]
    return done[-1] if done else None


def _write(c: dict) -> None:
    d = _dir(c["version"])
    d.mkdir(parents=True, exist_ok=True)
    (d / f"cut-{c['no']:03d}.json").write_text(json.dumps(c, indent=1), encoding="utf-8")


def holders(version: str) -> list[dict]:
    """Each role whose My plan reads the IBP plan, with the pieces its push carries — the facts the role owns at the places it
    owns them (#445 (h)): one plan a role. `who` is the role's code — a cut's line names the role and its plan; a plan of no
    role (its keeper holds none) is taken as its keeper's, as before."""
    from . import levers, reviews
    out, seen = [], set()
    for p in [x for x in W.all_plans() if not x.get("branch_of")]:
        if p["id"] in seen or reviews.is_agent(p["owner"]) or not W.is_my_plan(p) or (levers.source(p) != version and (W.rolled_to(p) or {}).get("version_id") != version):
            continue                                        # one still on an earlier plan is taken as it stands (#473 (g))
        seen.add(p["id"])
        role = W.role_of(p)[0]
        out.append({"who": role or p["owner"], "role": role, "role_name": W.role_name(role) if role else p["owner"], "plan": p,
                    "keeper": p["owner"], "pieces": W.role_pieces(role) if role else W.held_by(p["owner"])})
    return sorted(out, key=lambda h: h["who"])


def _unchanged(who: str, p: dict, version: str) -> bool:
    """Unchanged since its last push into this plan: that push is the side's last, and the plan's files are as they were when
    it was made (a push made before pushes kept a digest reads changed)."""
    mine = [x for x in W.pushes(p["id"]) if x.get("version") == version]
    if not mine or ((W.against(p["id"]) or {}).get("plan") != p["id"]):
        return False
    return bool(mine[-1].get("digest")) and mine[-1]["digest"] == W.digest(p["id"])


def _said(k: tuple[str, str]) -> str:
    return f"{W.PIECE_SAID.get(k[0], k[0])}{' at ' + k[1] if k[1] else ''}"


def take(version: str, taker: str) -> dict:
    """The cut taken: each holder's push made for them, piece by piece where the whole is refused; recorded as it goes, so
    a cut interrupted is taken again under its number."""
    ann = announced(version)
    open_ = [c for c in cuts(version) if not c.get("ended_at")]
    c = open_[0] if open_ else {"no": (max([x["no"] for x in cuts(version)], default=0) + 1), "version": version}
    c.update(moment=ann["moment"], note=ann["note"], called_by=ann["called_by"], announce_act=ann["act_id"], taken_by=taker,
             began_at=c.get("began_at") or _now(), ended_at=None, lines=[], again=bool(open_))
    _write(c)
    hs = holders(version)
    claim: dict = {}
    for h in hs:
        for k in h["pieces"]:
            claim.setdefault(k, []).append(h["who"])
    two = {k for k, w in claim.items() if len(w) > 1}
    note = f"taken at the cut {c['no']}"
    for h in hs:
        who, p = h["who"], h["plan"]
        base = {"holder": who, "holder_name": h["role_name"], "plan": p["id"], "plan_name": p["name"]}
        late = W.rolled_to(p)                              # the plan is not moved: it still reads behind (#473 (g))
        stood = f"; the plan stood on {W.plan_name(W.stands_on(p))}: what it held in a period now the record was not taken" if late else ""
        if late:
            base["stood_on"] = W.stands_on(p)
        mine = [k for k in h["pieces"] if k not in two]
        c["lines"] += [{**base, "fact": k[0], "place": k[1], "outcome": TWO, "says": f"{_said(k)} is held by {' and '.join(claim[k])}: taken from neither"}
                       for k in h["pieces"] if k in two]
        if _unchanged(who, p, version):
            c["lines"].append({**base, "fact": "", "place": "", "outcome": UNCHANGED, "says": "unchanged since the last push: what it pushed stands"})
        elif mine:
            checks, placed, _ = W.send(version, W.typed(p["id"]), p["name"], h["keeper"], p, note=note, pick=mine, by=taker, at_cut=c["no"])
            if placed:
                c["lines"] += [{**base, "fact": k[0], "place": k[1], "outcome": TAKEN, "says": "taken as it stood" + stood} for k in sorted(mine)]
            else:                                          # piece by piece: what holds is taken, what a check refuses is said
                groups: dict = {}
                for k in mine:
                    groups.setdefault(k[1], []).append(k)
                for place, ks in sorted(groups.items()):
                    checks, placed, _ = W.send(version, W.typed(p["id"]), p["name"], h["keeper"], p, note=note, pick=ks, by=taker, at_cut=c["no"])
                    why = "; ".join(x["says"] for x in checks if not x["ok"])
                    c["lines"] += [{**base, "fact": k[0], "place": k[1], "outcome": TAKEN if placed else REFUSED, "says": ("taken as it stood" if placed else why) + stood}
                                   for k in sorted(ks)]
        else:
            c["lines"].append({**base, "fact": "", "place": "", "outcome": UNCHANGED, "says": "nothing of the plan is its holder's to push"})
        _write(c)
    keep = _dir(version) / f"{c['no']:03d}"                 # each materials piece as it stood when taken: the next cut reads against it
    if keep.exists():
        shutil.rmtree(keep)
    src = W._pieces_dir(version)
    if src.is_dir():
        shutil.copytree(src, keep)
    c["ended_at"] = _now()
    _write(c)
    ACTS.place([{"act_id": f"CUT-{dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')}", "act": "take", "version_id": version, "moment": c["moment"], "note": c["note"],
                 "reason": "", "cut_no": c["no"], "entered_by": taker, "entered_at": c["ended_at"]}], taker)
    return c


def _kept(version: str, no: int) -> dict:
    d = _dir(version) / f"{no:03d}"
    return {(x["fact"], x.get("place") or ""): x for x in (json.loads(f.read_text()) for f in sorted(d.glob("*.json")))} if d.is_dir() else {}


def _rows(piece: dict | None) -> set[str]:
    if not piece:
        return set()
    return {json.dumps({k: v for k, v in r.items() if k not in ("entered_by", "entered_at")}, sort_keys=True, default=str)
            for w in W.PIECE_LISTS for r in piece.get(w) or []}


def moved_since(version: str) -> dict:
    """What moved since the last cut: a row a fact and place of the process's own, read from the pushes recorded on it and,
    for the materials facts, from the pieces kept at the last cut."""
    from . import reviews
    last = last_cut(version)
    since = (last or {}).get("ended_at") or ""
    facts = reviews._safe("""select s.fact, s.fact_name, s.place, s.role_name, t.type_name from plan.fact_state s left join dims.planning_role_type t using (type_code)
                             left join dims.ref_review r on r.review = s.review where s.version_id = ? and r.process = 'ibp' and s.worked = 'pushed'
                             order by s.fact, s.place""", version)
    pushes = reviews._safe("""select fact, coalesce(place, '') as place, reason, entered_by, entered_at from plan.fact_act
                              where act = 'push' and (version_id = ? or coalesce(version_id, '') = '') order by entered_at""", version)
    nodes = {r["node_code"]: r["node_name"] for r in reviews._safe("select node_code, node_name from dims.dim_node")}
    kept = _kept(version, last["no"]) if last else {}
    now = {(x["fact"], x.get("place") or ""): x for x in W.pieces(version)}
    at_cut = {(x["fact"], x["place"]) for x in (last or {}).get("lines") or [] if x["outcome"] == TAKEN}
    out = []
    for f in facts:
        k = (f["fact"], f["place"] or "")
        mine = [x for x in pushes if (x["fact"], x["place"]) == k and x["entered_at"] > since]
        lastp = mine[-1] if mine else None
        diff = len(_rows(now.get(k)) ^ _rows(kept.get(k))) if last and f["fact"] in W.PIECE_FACTS else None
        out.append({"fact": f["fact"], "fact_name": f["fact_name"], "place": k[1], "place_name": nodes.get(k[1], k[1]) if k[1] else "the whole",
                    "owner": f["role_name"] or f["type_name"] or "nobody yet", "n": len(mine), "last_at": (lastp or {}).get("entered_at"),
                    "last_by": (lastp or {}).get("entered_by"), "at_cut": not mine and k in at_cut, "diff": diff,
                    "moved": "moved" if mine or diff else "did not move"})
    return {"rows": out, "last": last}


def banner(version: str | None) -> dict:
    """What a page says of the cut on a plan: the one announced, and the last taken."""
    if not version:
        return {}
    cs = cuts(version)
    return {"version": version, "announced": announced(version), "last": last_cut(version), "interrupted": next((c for c in cs if not c.get("ended_at")), None)}


def register(bp, page, who_fn, busy, session, run_plan, scoped: dict) -> None:
    from . import reads, reviews
    scoped["cut"] = {"what": "the cut", "says": "run completed — the plan reads the cut as it now stands"}

    @bp.post("/cut/act")
    def cut_act():
        f = request.form; who = who_fn()
        version = f.get("version") or ""
        act = f.get("act") or ""
        back = f.get("back") or url_for("plan.reviews")
        v = reads.version(version) or {}
        ann = announced(version)
        moment = (f.get("moment") or "").strip().replace(" ", "T")
        note = " ".join((f.get("note") or "").split())
        reason = " ".join((f.get("reason") or "").split())
        may = bool(reads.prepares(who, FACT))
        checks = [{"check": "who may", "ok": may, "says": f"{who} calls the cut" if may
                   else f"it is called by {(reads.fact_preparer(FACT) or {}).get('type_name') or 'nobody yet'} — set under Admin → Planning roles"},
                  {"check": "the IBP plan is open", "ok": v.get("status") == "open" and v.get("version_kind") != "actual",
                   "says": f"{version} is {v.get('status', 'unknown')}"}]
        if reviews.is_agent(who):
            checks.append({"check": "an agent may", "ok": reviews.agent_may("cut"), "says": f"an agent may {'' if reviews.agent_may('cut') else 'not '}take a cut"})
        if act in ("announce", "move"):
            try:
                ok = bool(moment) and bool(dt.datetime.fromisoformat(moment))
            except ValueError:
                ok = False
            checks.append({"check": "a moment", "ok": ok, "says": when(moment) if ok else "a day and an hour the plan is taken at"})
        if act == "announce":
            checks.append({"check": "none standing", "ok": not ann, "says": "no cut stands announced" if not ann else f"a cut stands announced for {when(ann['moment'])} — move it or withdraw it"})
        if act in ("move", "withdraw", "take"):
            checks.append({"check": "a cut announced", "ok": bool(ann), "says": f"announced for {when(ann['moment'])} by {ann['called_by']}" if ann else "no cut stands announced"})
        if act in ("move", "withdraw"):
            checks.append({"check": "why", "ok": bool(reason), "says": reason or f"{'moving' if act == 'move' else 'withdrawing'} a cut says why"})
        if act == "take":
            checks.append({"check": "its moment has come", "ok": bool(ann) and ann["due"], "says": (f"due since {when(ann['moment'])}" if ann["due"]
                           else f"not before {when(ann['moment'])}") if ann else "—"})
        if act not in ACT_SAID:
            checks.append({"check": "the act", "ok": False, "says": "announce, move, withdraw or take a cut"})
        placed = receipts.judge(checks)
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        if placed and act == "take":
            c = take(version, who)
            n = {o: sum(1 for x in c["lines"] if x["outcome"] == o) for o in (TAKEN, REFUSED, UNCHANGED, TWO)}
            checks += [{"check": f"{x.get('holder_name') or x['holder']} — {_said((x['fact'], x['place'])) if x['fact'] else x['plan_name']}", "ok": True,
                        "flag": x["outcome"] in (REFUSED, TWO), "says": f"{x['outcome']}: {x['says']}"} for x in c["lines"]]
            session.last = receipts.write("cut.take", who, f"{version}: cut {c['no']}", checks, True)
            session.say(f"cut {c['no']} taken — {n[TAKEN]} piece{'s' if n[TAKEN] != 1 else ''} taken, {n[REFUSED]} refused, {n[UNCHANGED]} plan{'s' if n[UNCHANGED] != 1 else ''} unchanged"
                        + (f", {n[TWO]} held by two and taken from neither" if n[TWO] else ""), True)
        else:
            if placed:
                ACTS.place([{"act_id": f"CUT-{stamp}", "act": act, "version_id": version, "moment": moment if act in ("announce", "move") else (ann or {}).get("moment", ""),
                             "note": note, "reason": reason, "cut_no": "", "entered_by": who, "entered_at": _now()}], who)
            session.last = receipts.write(f"cut.{act or 'act'}", who, version, checks, placed)
            if not placed:
                session.say("refused: " + "; ".join(x["says"] for x in checks if not x["ok"]), False)
                return redirect(back)
        if run_plan(who, "cut"):
            return redirect(back)
        return redirect(url_for("plan.run"))


# what a page says of the cut — on Reviews with the acts for whoever calls it, and on My plan for every holder (#442 (b), (c))
CARD = """{% if cut and (cut.announced or cut.last or cut.interrupted or may_cut) %}<div class="card" id="cut" style="margin-bottom:1.2rem"><h3>The cut<span class="small muted" style="font-weight:400"> — {{ cut.version|plan }}: one basis at one moment, every holder's plan taken as it stands then</span></h3>
{% if cut.announced %}<p>{% if cut.announced.due %}<b>Due</b> since {{ cwhen(cut.announced.moment) }}{% else %}Announced for <b>{{ cwhen(cut.announced.moment) }}</b>{% endif %} — called by {{ cut.announced.called_by }} {{ cwhen(cut.announced.called_at) }}{% if cut.announced.moved %}, moved {{ cut.announced.moved|length }} time{{ 's' if cut.announced.moved|length != 1 }}, last by {{ cut.announced.moved[-1].by }}: “{{ cut.announced.moved[-1].why }}”{% endif %}{% if cut.announced.note %} · “{{ cut.announced.note }}”{% endif %}. At its moment each My plan reading this plan is pushed as it stands then, through its holder's own checks; {% if cut.announced.due %}it is taken by whoever calls the cut.{% else %}it is not taken before then.{% endif %}</p>{% endif %}
{% if cut.interrupted %}<p><b>Cut {{ cut.interrupted.no }} was interrupted</b> after {{ cut.interrupted.lines|length }} line{{ 's' if cut.interrupted.lines|length != 1 }}: what it took stands; taken again under its number, it takes only what has changed.</p>{% endif %}
{% if cut.last %}<p class="small">Last cut: <b>{{ cut.last.no }}</b>, the cut of {{ cwhen(cut.last.moment) }}, taken {{ cwhen(cut.last.ended_at) }} by {{ cut.last.taken_by }} — {% for o in ('taken', 'refused', 'unchanged', 'held by two') %}{% set n = cut.last.lines|selectattr('outcome', 'equalto', o)|list|length %}{% if n %}{{ n }} {{ o }}{{ ' · ' }}{% endif %}{% endfor %}{% if mine_lines %}your plan: {% for x in mine_lines %}{% if loop.first and x.stood_on %}stood on {{ x.stood_on|planfull }}, and what it held in a period now the record was not taken — {% endif %}{{ x.outcome }}{% if x.fact %} ({{ x.fact|replace('_', ' ') }}{{ ' at ' ~ x.place if x.place }}){% endif %}{% if x.outcome in ('refused', 'held by two') %} — {{ x.says }}{% endif %}{{ '; ' if not loop.last }}{% endfor %}{% endif %}</p>{% endif %}
{% if may_cut %}{% if not cut.announced %}<form class="row" method="post" action="{{ url_for('plan.cut_act') }}"><input type="hidden" name="act" value="announce"><input type="hidden" name="version" value="{{ cut.version }}"><input type="hidden" name="back" value="{{ cut_back }}"><label>Announce a cut at <input type="datetime-local" name="moment" required></label> <label>Note <input name="note" size="32" placeholder="for the S&amp;OP meeting"></label> <button class="act">Announce</button></form>
{% else %}<form class="row" method="post" action="{{ url_for('plan.cut_act') }}"><input type="hidden" name="act" value="take"><input type="hidden" name="version" value="{{ cut.version }}"><input type="hidden" name="back" value="{{ cut_back }}"><button class="act"{% if not cut.announced.due %} title="refused before {{ cwhen(cut.announced.moment) }}"{% endif %}>Take the cut</button></form>
<form class="row" method="post" action="{{ url_for('plan.cut_act') }}"><input type="hidden" name="act" value="move"><input type="hidden" name="version" value="{{ cut.version }}"><input type="hidden" name="back" value="{{ cut_back }}"><label>Move it to <input type="datetime-local" name="moment" required></label> <label>Why <input name="reason" required size="28"></label> <button class="act">Move</button></form>
<form class="row" method="post" action="{{ url_for('plan.cut_act') }}"><input type="hidden" name="act" value="withdraw"><input type="hidden" name="version" value="{{ cut.version }}"><input type="hidden" name="back" value="{{ cut_back }}"><label>Why <input name="reason" required size="28"></label> <button class="act">Withdraw</button></form>{% endif %}{% endif %}
</div>{% endif %}"""

MOVED = """{% if moved %}<h2 id="moved">What moved since the last cut<span class="count">{% if moved.last %}since cut {{ moved.last.no }}, the cut of {{ cwhen(moved.last.moment) }}{% else %}no cut taken yet — every push counted{% endif %} · a row a fact and place</span></h2>
<form class="toolbar" method="get" action="{{ url_for('plan.reviews') }}#moved">{% for k, v in keep_args %}<input type="hidden" name="{{ k }}" value="{{ v }}">{% endfor %}{% for f in moved_filters %}<label>{{ f.label }}<select name="{{ f.key }}" onchange="this.form.submit()"><option value="">all</option>{% for o in f.options %}<option value="{{ o }}" {{ 'selected' if f.on == o }}>{{ o }}</option>{% endfor %}</select></label>{% endfor %}<span class="small muted">{{ moved_rows|length }} of {{ moved.rows|length }}</span></form>
<table class="moved"><thead><tr><th>Fact</th><th>Place</th><th>Owned by</th><th>What moved</th><th class="n">Pushes since</th><th>Last pushed</th><th>By</th><th>Taken at the cut</th><th class="n">Rows unlike the piece kept</th></tr></thead><tbody>
{% for r in moved_rows %}<tr><td>{{ r.fact_name }}</td><td class="small">{{ r.place_name }}</td><td class="small">{{ r.owner }}</td><td class="small">{{ r.moved }}</td><td class="n">{{ r.n or '' }}</td><td class="small">{{ cwhen(r.last_at) }}</td><td class="small">{{ r.last_by or '' }}</td><td class="small">{{ 'yes' if r.at_cut else '' }}</td><td class="n">{{ r.diff if r.diff is not none else '' }}</td></tr>
{% else %}<tr><td colspan="9" class="muted">nothing to show</td></tr>{% endfor %}</tbody></table>
<p class="hint">A push counted since the last cut is one made after it was taken. <b>Taken at the cut</b>: not pushed since, and what stands is what the cut took. Rows unlike the piece kept is counted for the materials facts alone, against each piece as the last cut took it; a fact typed in the main plan is counted by its pushes, since no copy of the main plan is kept at a cut.</p>{% endif %}"""
