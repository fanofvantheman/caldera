"""The demonstration's page (ambiguity #452): what the showing in force assumes, what its story has on offer, the story's
figures, and the showings set aside — with the two acts that move whole showings, *Start the showing* and *Bring back*.

A showing starts from the world as built and nothing typed: the folders written after the world is built are set aside
whole under `data/showings/<when>/` (`ingest/showing.py`), then the day is placed, the arrivals the story marks as waiting,
the story's plans made by the act the New plan form uses, who the face acts as set, and the face's own run takes it in.
*Bring back* sets the showing in force aside in its turn and puts the chosen one back. Nothing here deletes a showing.

The page is the presenter's, whoever is at the face; no role of the business holds it. It exists only where stories are
supplied beside the build. Opening it writes nothing."""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
from pathlib import Path

from chassis import CONFIG
from chassis.warehouse import Busy, q
from flask import redirect, request, url_for
from ingest import scope as run_scope
from ingest import showing

from . import reads

STYLE = """<style>table.showing td.says,table.offer td.says,table.figs td.says{min-width:18rem}table.showing th,table.offer th,table.figs th,table.aside th{white-space:normal;vertical-align:bottom}</style>"""

PAGE = STYLE + """<h1>Demonstration<small>{{ in_force.story_name }} · {{ in_force.day_said }} · opens as {{ in_force.opens_as }}</small></h1>
<p class="hint">A showing starts from the world as built and nothing typed. Starting one sets aside everything done since the last start — plans, questions, pushes, every act — whole, to be brought back; then it places the day, the arrivals the story has waiting, the plans the story opens with, and runs the plan.</p>

<h2 id="assumes">What this showing assumes<span class="count">{{ rows|length }} assumptions{% if rec %} · started {{ rec.started_at|shown }} by {{ rec.started_by }}{% else %} · no showing started yet: read from the story the face was given{% endif %}</span></h2>
<form method="post" action="{{ url_for('plan.demonstration_start') }}">
<table class="showing"><thead><tr><th>Assumption</th><th>In force</th><th>The story declares</th><th>The next showing starts with</th></tr></thead><tbody>
<tr><td>The story</td><td>{{ in_force.story_name }}</td><td>{{ nxt.story_name }}</td>
<td><select name="story" onchange="location.search = '?story=' + encodeURIComponent(this.value)">{% for s in stories %}<option value="{{ s.file }}" {{ 'selected' if s.file == nxt.story }}>{{ s.name }}</option>{% endfor %}</select></td></tr>
<tr><td>The day it is</td><td>{{ in_force.day_said }}<div class="small muted">declared by {{ in_force.day_by }}</div></td><td>{{ nxt.declared_day or ('none — the world’s, ' ~ world_day) }}</td>
<td><input type="date" name="day" value="{{ nxt.day }}" required></td></tr>
<tr><td>Opens as</td><td>{{ in_force.opens_as }}</td><td>{{ nxt.declared_opens or 'none — whoever was last chosen' }}</td>
<td><select name="opens_as">{% for p in people %}<option value="{{ p }}" {{ 'selected' if p == nxt.opens_as }}>{{ p }}</option>{% endfor %}</select></td></tr>
<tr><td>What answers a question</td><td>{{ in_force.answers_said }}</td><td>{{ nxt.declared_answers_said }}</td>
<td>{% if answer_options %}<select name="answers">{% for o in answer_options %}<option value="{{ o.value }}" {{ 'selected' if o.value == nxt.answers }}>{{ o.label }}</option>{% endfor %}</select>{% else %}<span class="muted">no agent in this story</span><input type="hidden" name="answers" value="script">{% endif %}</td></tr>
</tbody></table>
<p class="small">Starting sets aside {{ now_holds.plans }} plan{{ 's' if now_holds.plans != 1 }}, {{ now_holds.questions }} question{{ 's' if now_holds.questions != 1 }}, {{ now_holds.pushes }} push{{ 'es' if now_holds.pushes != 1 }} and {{ now_holds.acts }} act{{ 's' if now_holds.acts != 1 }} placed in the landing, kept whole below to be brought back. {{ takes_in }}{% if nxt.plans %} The story opens with {{ nxt.plans|length }} plan{{ 's' if nxt.plans|length != 1 }}: {{ nxt.plans|join('; ') }}.{% endif %}</p>
{% if answering %}<p class="hint">Refused while a question is being answered: {{ answering|join(', ') }}.</p>{% else %}<div class="actions"><button class="primary" onclick="this.textContent='Starting — running the plan…'">Start the showing</button></div>{% endif %}
</form>

<h2 id="offer">What the story has on offer{% set n_arr = offer|selectattr('key')|list|length %}<span class="count">{{ n_arr }} arrival{{ 's' if n_arr != 1 }}{% if offer|length > n_arr %} · the gap its agent's script answers{% endif %} · {{ in_force.story_name }}</span></h2>
<table class="offer"><thead><tr><th>Arrival</th><th>From</th><th>Waits at the start</th><th>Applied in this showing</th><th></th></tr></thead><tbody>
{% for a in offer %}<tr><td class="says">{{ a.label }}</td><td class="small">{{ a.from }}</td><td class="small">{{ 'waiting' if a.waiting else '' }}</td><td class="small">{{ a.applied|shown if a.applied else '' }}</td>
<td class="acts">{% if a.key %}<form method="post" action="{{ url_for('plan.demonstration_arrive') }}"><input type="hidden" name="key" value="{{ a.key }}"><button class="act">Apply</button></form>{% endif %}</td></tr>
{% else %}<tr><td colspan="5" class="muted">The story has nothing arriving.</td></tr>{% endfor %}</tbody></table>

<h2 id="figures">The story’s figures<span class="count">{{ figs|length }} figure{{ 's' if figs|length != 1 }} · {{ figures_word }} · as the file has them, read only</span></h2>
<table class="figs"><thead><tr><th>Part</th><th>Of</th><th>Step</th><th>Figure</th><th>Value</th></tr></thead><tbody>
{% for f in figs %}<tr><td class="small">{{ f.part }}</td><td class="says">{{ f.of }}</td><td class="n">{{ f.step or '' }}</td><td class="small">{{ f.field }}</td><td>{{ f.value }}</td></tr>
{% else %}<tr><td colspan="5" class="muted">The story holds no figures.</td></tr>{% endfor %}</tbody></table>

<h2 id="aside">Showings set aside<span class="count">{{ aside|length }} · none deleted</span></h2>
<table class="aside"><thead><tr><th>Set aside</th><th>Story</th><th>Day</th><th class="n">Plans</th><th class="n">Questions</th><th class="n">Pushes</th><th class="n">Acts</th><th></th></tr></thead><tbody>
{% for s in aside %}<tr><td class="small">{{ s.when|shown }}</td><td>{{ s.story }}</td><td class="small">{{ s.day }}</td><td class="n">{{ s.counts.plans }}</td><td class="n">{{ s.counts.questions }}</td><td class="n">{{ s.counts.pushes }}</td><td class="n">{{ s.counts.acts }}</td>
<td class="acts">{% if not answering %}<form method="post" action="{{ url_for('plan.demonstration_bring_back') }}"><input type="hidden" name="id" value="{{ s.id }}"><button class="act" onclick="this.textContent='Bringing back…'">Bring back</button></form>{% endif %}</td></tr>
{% else %}<tr><td colspan="8" class="muted">None yet: the first start sets aside everything typed until then, as one row.</td></tr>{% endfor %}</tbody></table>"""

FIRST = "before the first showing"


def supplied() -> bool:
    """Whether stories are supplied beside the build — where they are not, there is no demonstration."""
    return bool(showing.stories(CONFIG.root))


def _fmt_day(x) -> str:
    try:
        d = x if isinstance(x, dt.date) else dt.date.fromisoformat(str(x))
    except ValueError:
        return str(x or "")
    return f"{d:%A} {d.day} {d:%B %Y}"


def _day_row() -> dict:
    try:
        r = q("select day, declared_by from dims.the_day")
    except Exception:                    # noqa: BLE001 — a warehouse before the register of the day
        r = []
    return r[0] if r else {}


def _agent_row(principal: str) -> dict | None:
    from . import agent
    return next((r for r in agent.agents() if r["principal"] == principal), None)


def _answer_options(st: dict) -> list[dict]:
    a = st.get("agent") if isinstance(st.get("agent"), dict) else None
    if not a or not a.get("principal"):
        return []
    out = []
    if a.get("responses"):
        out.append({"value": "script", "label": "the story's script"})
    row = _agent_row(str(a["principal"]))
    if row and row.get("model"):
        from . import agent
        c = agent.ceiling_of(row)
        cost = f" — a question may cost up to {c['cost']:,.2f} {c['currency']}".rstrip() if c["cost"] else ""
        out.append({"value": "model", "label": f"the model {row['model']}{cost}"})
    return out


def _declared_answers(st: dict) -> str:
    a = st.get("agent") if isinstance(st.get("agent"), dict) else None
    if not a:
        return "none — the story has no agent"
    return "script" if str(a.get("answer") or "").strip().lower() == "script" or not _agent_row(str(a.get("principal"))) else "model"


def _answers_said(v: str, st: dict) -> str:
    if not isinstance(st.get("agent"), dict):
        return "none — the story has no agent"
    if v == "script":
        return "the story's script"
    row = _agent_row(str(st["agent"].get("principal"))) or {}
    return f"the model {row.get('model')}" if row.get("model") else "the story's script"


def _figures(st: dict) -> list[dict]:
    """Every figure the story file holds, as the file has them: each arrival's change, each step of its script."""
    out = []

    def put(part, of, step, d):
        for k, v in d.items():
            if isinstance(v, dict):
                for k2, v2 in v.items():
                    out.append({"part": part, "of": of, "step": step, "field": f"{k} {k2}", "value": v2})
            elif isinstance(v, list):
                out.append({"part": part, "of": of, "step": step, "field": k, "value": ", ".join(str(x) for x in v)})
            else:
                out.append({"part": part, "of": of, "step": step, "field": k, "value": v})
    for a in st.get("arrivals") or []:
        if isinstance(a, dict) and isinstance(a.get("change"), dict):
            put("arrival", str(a.get("label") or a.get("key")), None, a["change"])
    ag = st.get("agent") if isinstance(st.get("agent"), dict) else {}
    for r in ag.get("responses") or []:
        for i, s in enumerate((r or {}).get("steps") or [], start=1):
            if isinstance(s, dict):
                put("the agent's script", str(r.get("name")), i, s)
    return out


def _script_gaps(st: dict) -> list[dict]:
    """The gaps the story's agent script answers, each a row of what the story has on offer — asked from on My plans, not applied here."""
    from .agent import SAYS
    ag = st.get("agent") if isinstance(st.get("agent"), dict) else {}
    gs = [g for g in ag.get("gaps") or [] if isinstance(g, dict)]
    if not gs or not ag.get("responses"):
        return []
    try:
        names = {r["material_code"]: r["material_name"] for r in q("select material_code, material_name from dims.dim_input_material")}
        plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
    except Busy:
        names, plants = {}, {}
    return [{"key": None, "label": f"A question asked from {names.get(str(g.get('material')), g.get('material'))} at {plants.get(str(g.get('plant')), g.get('plant'))}, "
                                   f"{SAYS.get(str(g.get('kind')), g.get('kind'))} — the one the agent's script answers; asked on My plan",
             "from": str(ag.get("name") or ag.get("principal") or ""), "waiting": False, "applied": None} for g in gs]


def _plans_said(st: dict) -> list[str]:
    return [f"{p.get('name')} — kept by {p.get('kept_by')}" for p in (st.get("plans") or []) if isinstance(p, dict) and p.get("name")]


def _answering() -> list[str]:
    """The questions being answered now: a start or a bring-back waits for them."""
    from . import agent, questions
    out = []
    d = questions._dir()
    for f in sorted(d.glob("*.json")) if d.is_dir() else []:
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if r.get("answering") and agent.RUNS.running(r.get("asked_by")) == r.get("id"):
            out.append(f"{r.get('asked_by')}'s, on {r.get('plan_name')}")
    return out


def _day_file(day: str) -> str:
    return f"showing-{day}.csv"


def _takes_in(day: str) -> str:
    """What the run of a start takes in, said: everything, or the registers whose landing the start changes."""
    root = CONFIG.root
    if run_scope.regenerated(root, root / "data" / "caldera.duckdb"):
        return "The run takes in everything: the world was built again since the warehouse."
    try:
        holds = run_scope.held(q)
    except Busy:
        return ""
    n = 0
    for sub, group in run_scope.GROUPS:
        for name in group:
            if name not in run_scope.READ_BY:
                continue
            there = {_day_file(day)} if name == "reg_the_day" else set()
            if there != (holds.get(name, set()) - {f"{name}.csv"}):
                n += 1
    if not n:
        return "The run has nothing new to take in."
    day_moves = holds.get("reg_the_day", set()) - {"reg_the_day.csv"} != {_day_file(day)}
    return (f"The run takes in {n} register{'s' if n != 1 else ''} the start changes, and works again what reads {'them' if n != 1 else 'it'}"
            + (" — most of the plan, as the day is placed afresh." if day_moves else "."))


def _write_json(f: Path, d: dict) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1, default=str), encoding="utf-8")
    os.replace(tmp, f)


def _in_force(who: str | None) -> dict:
    """What the showing in force assumes: its record, else read by rule."""
    root = CONFIG.root
    rec = showing.record(root)
    st = showing.story(root)
    row = _day_row()
    try:
        day = reads.the_day()
    except Exception:                    # noqa: BLE001
        day = row.get("day")
    story = rec["story"] if rec else showing.story_given(root)
    answers = rec.get("answers") if rec else _declared_answers(st)
    return {"story": story, "story_name": str(st.get("name") or Path(story).stem), "day": str(day or ""), "day_said": _fmt_day(day),
            "day_by": {"world": "the world", "story": "the story", "showing": "the showing"}.get(str(row.get("declared_by") or "world"), str(row.get("declared_by"))),
            "opens_as": (rec or {}).get("opens_as") or who or "", "answers": answers, "answers_said": _answers_said(answers, st)}


def _set_aside(who: str, why: str) -> str:
    """The six folders and the record in force moved whole under data/showings/<when>/, with a record of their own. Returns
    the id it is kept under."""
    root = CONFIG.root
    data = showing.data(root)
    now = dt.datetime.now()
    sid = now.strftime("%Y%m%d-%H%M%S")
    dest = data / showing.ASIDE / sid
    k = 1
    while dest.exists():
        k += 1
        dest = data / showing.ASIDE / f"{sid}-{k}"
    dest.mkdir(parents=True)
    rec = showing.record(root)
    held = showing.counts(data)
    for name in showing.SIX:
        src = data / name
        if src.exists():
            os.replace(src, dest / name)
    if rec is None:
        try:
            day = str(reads.the_day())
        except Exception:                # noqa: BLE001
            day = showing.world_day(root)
        rec = {"story": showing.story_given(root), "day": day, "first": True, "name": FIRST}
    (data / showing.RECORD).unlink(missing_ok=True)
    _write_json(dest / showing.RECORD, {**rec, "set_aside_at": now.isoformat(timespec="seconds"), "set_aside_by": who, "why": why, "counts": held})
    for name in showing.SIX:
        (data / name).mkdir(exist_ok=True)
    return dest.name


def _place_day(day: str, declared_by: str) -> None:
    f = showing.data(CONFIG.root) / "landing" / "plan" / "reg_the_day" / _day_file(day)
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "declared_by", "set_by", "set_on"])
        w.writerow([day, declared_by, "", ""])


def _hold_closed() -> list[str]:
    """The plans the world brings closed, written again as the start's run left them — as the run does after it works
    anything, here also where the run found nothing to work (a start after a showing that only planned)."""
    import duckdb
    from calc.held import hold_closed
    con = duckdb.connect(str(CONFIG.db), read_only=True)
    try:
        return hold_closed(lambda sql: con.execute(sql).fetchall(), con.execute, root=str(showing.data(CONFIG.root) / "held"))
    finally:
        con.close()


def register(bp, page, who_fn, busy, session, roles, run_plan) -> None:

    @bp.get("/demonstration")
    def demonstration():
        if not supplied():
            return page("<h1>Demonstration</h1><p class='lede'>No story is supplied beside the build.</p>", title="Demonstration", active="demonstration")
        try:
            who = who_fn()
            root = CONFIG.root
            rec = showing.record(root)
            cur = _in_force(who)
            stories = showing.stories(root)
            nf = request.args.get("story") or cur["story"]
            if nf not in {s["file"] for s in stories}:
                nf = cur["story"]
            nst = showing.story(root, nf)
            world = showing.world_day(root)
            nxt = {"story": nf, "story_name": str(nst.get("name") or Path(nf).stem), "declared_day": _fmt_day(nst["day"]) if nst.get("day") else "",
                   "day": str(nst.get("day") or world), "declared_opens": str(nst.get("opens_as") or ""), "opens_as": str(nst.get("opens_as") or who or ""),
                   "answers": _declared_answers(nst), "declared_answers_said": _answers_said(_declared_answers(nst), nst), "plans": _plans_said(nst)}
            st = showing.story(root)
            applied = (rec or {}).get("applied") or {}
            offer = [{"key": str(a["key"]), "label": str(a.get("label") or a["key"]), "from": str(a.get("from") or ""), "waiting": bool(a.get("waiting")),
                      "applied": applied.get(str(a["key"]))} for a in (st.get("arrivals") or []) if isinstance(a, dict) and a.get("key")]
            offer += _script_gaps(st)                     # the gap the agent's script answers: a question from another is refused (ambiguity #455 (h))
            aside = [{"id": s["id"], "when": s["record"].get("set_aside_at") or s["id"],
                      "story": FIRST if s["record"].get("first") else str(showing.story(root, s["record"]["story"]).get("name") or s["record"].get("story")) if s["record"].get("story") else "",
                      "day": _fmt_day(s["record"].get("day")) if s["record"].get("day") else "", "counts": s["counts"]} for s in showing.aside(root)]
            return page(PAGE, title="Demonstration", active="demonstration", width="none", rec=rec, in_force=cur, nxt=nxt, stories=stories, world_day=_fmt_day(world),
                        people=roles.principals(), answer_options=_answer_options(nst), rows=range(4), now_holds=showing.counts(showing.data(root)),
                        takes_in=_takes_in(nxt["day"]), answering=_answering(), offer=offer, figs=_figures(st),
                        figures_word={"placeholder": "placeholders, until the story is rehearsed", "rehearsed": "rehearsed"}.get(str(st.get("figures") or ""), str(st.get("figures") or "not said")),
                        aside=aside)
        except Busy as e:
            return busy("Demonstration", e)

    @bp.post("/demonstration/start")
    def demonstration_start():
        who = who_fn(); f = request.form
        root = CONFIG.root
        story_file = f.get("story") or ""
        day = (f.get("day") or "").strip()
        opens_as = f.get("opens_as") or ""
        answers = "model" if f.get("answers") == "model" else "script"
        why = []
        if story_file not in {s["file"] for s in showing.stories(root)}:
            why.append("no such story beside the build")
        try:
            dt.date.fromisoformat(day)
        except ValueError:
            why.append("the day is a date")
        if opens_as not in set(roles.principals()):
            why.append(f"{opens_as or 'nobody'} is not a person of the face")
        if _answering():
            why.append("a question is being answered — wait for it, or stop it")
        if why:
            session.say("refused: " + "; ".join(why), False)
            return redirect(url_for("plan.demonstration"))
        st = showing.story(root, story_file)
        declared = "story" if st.get("day") and str(st["day"]) == day else "world" if not st.get("day") and day == showing.world_day(root) else "showing"
        kept = _set_aside(who, "a showing started")
        rec = {"story": story_file, "day": day, "declared_by": declared, "opens_as": opens_as, "answers": answers,
               "started_at": dt.datetime.now().isoformat(timespec="seconds"), "started_by": who, "applied": {}}
        _write_json(showing.data(root) / showing.RECORD, rec)
        _place_day(day, declared)
        from . import graph
        waiting = [a for a in (st.get("arrivals") or []) if isinstance(a, dict) and a.get("waiting") and isinstance(a.get("change"), dict)]
        placed = [a for a in waiting if a["change"].get("kind") in ("estimate", "order")]          # placed in the landing: the run takes them in
        for a in placed:
            graph.apply_arrival(str(a["key"]))
        session.become(opens_as)
        ok = run_plan(who)
        made = []
        if ok:
            _hold_closed()
            for a in waiting:
                if a not in placed:
                    graph.apply_arrival(str(a["key"]))
            from . import plan_acts
            from . import purchasing_plan as W
            srcs = [v for v in W.sources() if v["status"] == "open"]
            for p in st.get("plans") or []:
                if not isinstance(p, dict) or not p.get("name") or not p.get("kept_by"):
                    continue
                covers = str(p.get("covers") or "ALL")
                plants = W.key_plants() if covers == "ALL" else [covers]
                checks, done, mp = plan_acts.start(str(p["kept_by"]), str(p["kept_by"]), str(p["name"]), str(p.get("source") or (srcs[0]["version_id"] if srcs else "")),
                                                   plants, W.SEED, role=str(p["role"]) if p.get("role") else None)
                made.append(p["name"] if done else f"{p['name']} refused: " + "; ".join(c["says"] for c in checks if not c["ok"]))
        session.say((f"showing started — {st.get('name') or story_file} on {_fmt_day(day)}, the face acting as {opens_as}" + (f"; plans: {', '.join(made)}" if made else "")
                     + f"; what stood before is set aside") if ok else "the run stopped; the log says where — what stood before is set aside and can be brought back", ok)
        return redirect(url_for("plan.demonstration") if ok else url_for("plan.run"))

    @bp.post("/demonstration/bring_back")
    def demonstration_bring_back():
        who = who_fn()
        root = CONFIG.root
        data = showing.data(root)
        sid = request.form.get("id") or ""
        src = data / showing.ASIDE / sid
        if not sid or "/" in sid or ".." in sid or not src.is_dir():
            session.say("refused: no such showing set aside", False)
            return redirect(url_for("plan.demonstration"))
        if _answering():
            session.say("refused: a question is being answered — wait for it, or stop it", False)
            return redirect(url_for("plan.demonstration"))
        try:
            back = json.loads((src / showing.RECORD).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            back = {}
        _set_aside(who, "set aside to bring back another")
        for name in showing.SIX:
            if (data / name).exists():
                (data / name).rmdir()          # the empty folder the setting aside left; refused, and nothing moved, were anything in it
            if (src / name).exists():
                os.replace(src / name, data / name)
            else:
                (data / name).mkdir(exist_ok=True)
        if back.get("first") or not back.get("story"):
            (data / showing.RECORD).unlink(missing_ok=True)
        else:
            _write_json(data / showing.RECORD, {k: v for k, v in back.items() if k not in ("set_aside_at", "set_aside_by", "why", "counts")})
        (src / showing.RECORD).unlink(missing_ok=True)
        src.rmdir()
        if back.get("opens_as") and back["opens_as"] in set(roles.principals()):
            session.become(back["opens_as"])
        ok = run_plan(who)
        session.say("brought back — the run took it in" if ok else "the run stopped; the log says where", ok)
        return redirect(url_for("plan.demonstration") if ok else url_for("plan.run"))

    @bp.post("/demonstration/arrive")
    def demonstration_arrive():
        from . import graph
        try:
            said = graph.apply_arrival(request.form.get("key") or "")
        except Busy:
            said = None
        kind = next((str((x.get("change") or {}).get("kind")) for x in graph._demo()["arrivals"] if str(x["key"]) == str(request.form.get("key"))), "")
        session.say((f"arrived: {said} — " + ("placed; it is in the plan after the next run" if kind in ("estimate", "order") else "in the main plan")) if said
                    else "refused: the story has no such arrival", bool(said))
        return redirect(url_for("plan.demonstration") + "#offer")
