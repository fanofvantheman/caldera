"""An agent invoked on a plan of one's own (ambiguity #426 (f), (g); #434): a principal the register of agents lists, holding a
role the person holds, answers the person's question — by a model where the agent's row names one (#434 (b)), else by the
script the demonstration declares. Each response is a branch of the plan asked on, forked whole (#430 (a)), owned by the
person who invoked it and made by the agent; each step is one of the checked acts a page uses (face/plan_acts.py), done or
refused with its reason. The agent is handed no act that pushes, pulls from the main plan, or touches the plan asked on.

A run goes on behind the page (#434 (h)): the ask checks, records the question at once as being answered, starts the run and
returns. One run at a time for a person; Stop ends it after what is in flight; a run the face did not see end — the face
started again under it — reads *cut short* at the next reading, with what it made. One receipt when it ends, a line a
response and a step.

The script is the story's (charter rule 10): read each time from the demonstration's file under `agent:` — the agent's
principal and its responses in order, each a name and its steps with their figures. `answer: script` there says the script
answers even where a model is supplied, for a showing. A model's call that fails ends the run saying so; the script never
answers in its place unasked. The build holds no response of its own."""
from __future__ import annotations

import datetime as dt
import threading

from chassis import receipts
from chassis.behind import Behind
from chassis.warehouse import q

from . import plan_acts, questions
from . import purchasing_plan as W

STEP_SAID = {"buy": "buy elsewhere", "transfer": "a transfer", "bill": "another bill in use"}
# The models the build has been tested with (#434 (l)): a model goes on this list when a pass has run the test — the story's
# question on the short crop answered inside the ceiling, every act through the checked acts, its responses read beside the
# script's on the profile — and not otherwise. A model off the list is the business's own risk (brief 4.4).
# A model is tested under a wording of the model's part (face/wordings.py): a new wording earns the list again (#455 (l)).
TESTED: dict[str, str] = {"claude-opus-5-6": "2026-12-29b"}


def tested(model: str | None, wording: str | None = None) -> bool:
    """Whether a model is on the tested list under a wording — the one in force where none is named."""
    from . import wordings
    return bool(model) and TESTED.get(model) == (wording or wordings.in_force()["name"])
RUNS = Behind()                 # the runs going on behind the page, one a person
LOCK = threading.RLock()        # a run's act and a page reading the plans it writes take turns, so a page never reads half a write
CLIENT = None                   # the provider's client is made with no arguments (the sign-in on the machine); a stand-in may be set here
FALLBACK_BETA = "server-side-fallback-2026-07-01"   # the provider's beta carrying the server-side fallback, in its "default" form


def script() -> dict | None:
    """The demonstration's script for an agent, as declared (`agent:` in the story in force), or None. What answers a
    question is the showing's where one has been started, else the story's own `answer` (#452 (i))."""
    from chassis import CONFIG
    from ingest import showing
    d = showing.story(CONFIG.root).get("agent")
    if not isinstance(d, dict) or not d.get("principal"):
        return None
    rec = showing.record(CONFIG.root)
    if rec and rec.get("answers"):
        d = {**d, "answer": "script" if rec["answers"] == "script" else "model"}
    return {"principal": str(d["principal"]), "name": str(d.get("name") or d["principal"]),
            "question": str(d.get("question") or "").strip(),      # the words offered as the ask's starting text (#428 (a), #455 (h))
            "gaps": [{"material": str(g.get("material") or ""), "plant": str(g.get("plant") or ""), "kind": str(g.get("kind") or "")}
                     for g in (d.get("gaps") or []) if isinstance(g, dict)],      # the gaps its script answers (#455 (h))
            "answer": str(d.get("answer") or "").strip().lower(),  # "script": the script answers whatever the register supplies (#434 (b))
            "responses": [r for r in (d.get("responses") or []) if isinstance(r, dict) and r.get("name")]}


def agents() -> list[dict]:
    """The register of agents with what answers for each (#434 (a)); a warehouse before the columns reads as no model."""
    try:
        return q("select * from dims.agent order by principal")
    except Exception:                      # noqa: BLE001 — a warehouse before the register of agents
        return []


def ceiling_of(row: dict) -> dict:
    return {"responses": int(row.get("most_responses") or 0), "acts": int(row.get("most_acts") or 0), "minutes": float(row.get("most_minutes") or 0),
            "cost": float(row.get("most_cost") or 0), "currency": row.get("cost_currency") or "", "price_in": float(row.get("price_in_per_million") or 0),
            "price_out": float(row.get("price_out_per_million") or 0), "effort": row.get("effort") or "", "may_fall_back": bool(row.get("may_fall_back")),
            "cache": bool(row.get("cache")), "price_cache_write": _price(row.get("price_cache_write_per_million")),
            "price_cache_read": _price(row.get("price_cache_read_per_million"))}


def _price(x) -> float | None:
    """A price on the register, or None where it gives none — the loop then counts at the input price."""
    return None if x is None or x == "" else float(x)


def offered(who: str) -> dict | None:
    """The agent a person may ask: one that shares a planning role with them and has a model or a script (#434 (b)) — the
    model where its row names one and the story does not say the script answers."""
    s = script()
    for row in agents():
        a = row["principal"]
        shared = q("""select 1 as x from dims.planning_assignment x join dims.planning_assignment y using (role_no)
                      where x.person = ? and y.person = ? and x.live and y.live limit 1""", a, who)
        if not shared:
            continue
        scripted = s if s and s["principal"] == a and s["responses"] else None
        model = row.get("model") if not (scripted and scripted["answer"] == "script") else None
        if not model and not scripted:
            continue
        return {"principal": a, "name": scripted["name"] if scripted else (row.get("agent_name") or a),
                "question": s["question"] if s and s["principal"] == a else "", "model": model or None, "tested": tested(model),
                "script_gaps": scripted["gaps"] if scripted and not model else None,      # a script answers only its own gaps (#455 (h))
                "ceiling": ceiling_of(row) if model else None, "responses": scripted["responses"] if scripted and not model else []}
    return None


SAYS = {"short": "short of requirement", "excess": "more than can be used, written off", "above_cover": "held above cover"}


def gap_key(material: str, plant: str, kind: str) -> str:
    """A gap as a form names it: its material, plant and kind."""
    return f"{material}|{plant}|{kind}"


def _kept(gz: dict, g: dict, p: dict) -> dict:
    """A gap as the build read it at the ask, kept with the question as asked (#455 (a)): the fact it is a figure of, the
    material, plant and kind, its first and last period, its size by period, its amount over the horizon in each measure,
    whose decision it is and on which fact, and each response registered for its kind — its lever family, whose it is to push
    at the plant, and whether one stands planned."""
    from . import plan_acts
    periods = gz["periods"]
    judged = gz["judged"]
    mname = {m["measure"]: m["name"] for m in gz["measures"]}
    meas = (judged.get(g["fact"]) or {}).get("measure")
    fam = {r["response"]: r["family_name"] for r in q("""select r.response, coalesce(f.family_name, r.family) family_name from dims.ref_response r
                                                          left join dims.ref_lever_family f on f.family = r.family""")}
    behind = g.get("behind")
    resp = []
    for r in g.get("responses") or []:
        w = plan_acts.whose(p, r["fact"], g["plant"])
        resp.append({"response": r["name"], "lever": fam.get(r["response"], ""), "fact": r["fact"].replace("_", " "),
                     "whose_to_push": w["said"], "planned": bool(r.get("planned"))})
    return {"fact": g["fact"], "fact_name": (judged.get(g["fact"]) or {}).get("name") or g["fact"], "material": g["material"], "material_name": g["label"],
            "plant": g["plant"], "plant_name": g["plant_name"], "kind": g["kind"], "says": g["says"], "first": g["first"], "last": g.get("last") or g["first"],
            "unit": g.get("unit") or "", "size": {per: x for per, x in zip(periods, g.get("size") or []) if abs(x) > 1e-9}, "size_total": g.get("size_total"),
            "amount": {mname.get(m, m): x for m, x in (g.get("total") or {}).items() if x}, "valued_in": mname.get(meas, meas or ""),
            "amount_valued": (g.get("total") or {}).get(meas) if meas else None, "whose_decision": g.get("level_name") or "",
            "on": judged[behind]["name"] if behind and behind != g["fact"] and behind in judged else None, "responses": resp}


def asked_gaps(who: str, asked: dict, picks: list[str], script_gaps: list[dict] | None) -> tuple[list[dict], list[dict]]:
    """The checks a question's gaps meet at the ask (#455 (b)) — named, found in the plan now by the one calculation, the
    asker's to address by the one rule (#454 (a)), and, where the story's script answers, its own — and the gaps as kept."""
    from . import gaps as GA
    from . import levers
    picks = list(dict.fromkeys(x for x in picks if x))
    gz = (levers.worked(asked).get("gaps") or {"gaps": [], "periods": [], "judged": {}, "measures": []}) if picks else None
    have = {gap_key(g["material"], g["plant"], g["kind"]): g for g in (gz or {}).get("gaps", []) if not g.get("gone")}
    if gz:
        GA.yours(who, list(have.values()))
    said = lambda k: (lambda m, pl, kd: f"{m} at {pl}, {SAYS.get(kd, kd)}")(*(k.split("|") + ["", "", ""])[:3])
    lost = [k for k in picks if k not in have]
    theirs = [k for k in picks if k in have and not have[k].get("mine")]
    checks = [{"check": "a gap named", "ok": bool(picks), "says": f"{len(picks)} gap{'s' if len(picks) != 1 else ''}" if picks else "a question starts from a gap of your plan — tick one"},
              {"check": "found", "ok": bool(picks) and not lost, "says": "each stands in the plan now" if picks and not lost
               else "; ".join(said(k) for k in lost) + " — not a gap of the plan now" if lost else "no gap named"},
              {"check": "yours to address", "ok": bool(picks) and not lost and not theirs, "says": "a response to each enters a fact you prepare at its plant" if picks and not lost and not theirs
               else "; ".join(f"{have[k]['label']} at {have[k]['plant_name']}, {have[k]['says']}" for k in theirs) + " — no response to it enters a fact you prepare there" if theirs else "no gap of yours named"}]
    if script_gaps is not None:                         # a script answers only the gaps it was written for (#455 (h))
        own = {gap_key(g["material"], g["plant"], g["kind"]) for g in script_gaps}
        off = [k for k in picks if k not in own]
        names = "; ".join(said(k) for k in sorted(own)) or "no gap"
        checks.append({"check": "the script's gap", "ok": bool(picks) and not off, "says": f"the story's script answers {names}" if not off and picks
                       else f"the story's script answers {names} and nothing else"})
    kept = [_kept(gz, have[k], asked) for k in picks if k in have] if all(c["ok"] for c in checks) else []
    return checks, kept


def ask(who: str, asked: dict | None, picks: list[str], words: str) -> tuple[list[dict], str | None]:
    """The ask: checked, the question recorded at once as being answered, the run started behind the page. A question names
    one or more gaps of the asker's My plan (#455 (a)–(e)); the words are what a gap cannot say, and may be left out. The
    checks, and the question's id where it started."""
    a = offered(who)
    words = " ".join((words or "").split())
    held = {r["role"] for r in W.mat_roles(who)}
    mine = bool(asked) and W.may_open(who, asked) and not asked.get("branch_of") and W.kind_of(asked) == W.MY_PLAN and W.role_of(asked)[0] in held
    checks = [{"check": "an agent offered", "ok": bool(a), "says": a["name"] if a else "no agent shares a role of yours with a model or a script to answer"},
              {"check": "My plan", "ok": mine,                  # the My plan of a role the asker holds (#455 (b)): no question on a scenario
               "says": asked["name"] if mine else "a question is asked on the My plan of a role you hold"}]
    kept: list[dict] = []
    if mine:
        more, kept = asked_gaps(who, asked, picks, (a or {}).get("script_gaps"))
        checks += more
    checks.append({"check": "one run at a time", "ok": not RUNS.running(who), "says": "nothing of yours is being answered" if not RUNS.running(who)
                   else "a question of yours is being answered — stop it, or wait for it to end"})
    if not all(c["ok"] for c in checks):
        return checks, None
    run_id = f"AG-{dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')}"
    told = wording = None
    if a["model"]:
        from . import agent_ops
        told = agent_ops.instructions(a["ceiling"])             # what the model is sent before the person's words, kept as sent (#436 (c))
        wording = agent_ops.wording()                           # and the wording it was sent in, named (#440 (d))
    questions.begin(run_id, who, a["principal"], a["name"], asked, words, W._now(), a["model"] or "script", a["ceiling"], instructions=told, wording=wording, gaps=kept)
    fn = (lambda stop: _model_run(stop, a, who, asked, words, run_id, kept)) if a["model"] else (lambda stop: _script_run(stop, a, who, asked, run_id))
    if not RUNS.start(who, fn, tag=run_id):                     # another ask got in first
        questions.end(run_id, "failed", "another question of yours was being answered")
        return checks + [{"check": "started", "ok": False, "says": "another question of yours was being answered"}], None
    return checks + [{"check": "started", "ok": True, "says": f"{a['name']} is answering — {('with ' + a['model']) if a['model'] else 'from the script'}"}], run_id


def stop(who: str, run_id: str) -> bool:
    """Stop, on the question's line or its review: the run ends after what is in flight; what it made stands."""
    return RUNS.running(who) == run_id and RUNS.stop(who)


def _receipt(who: str, agent: str, asked: dict, run_id: str) -> None:
    r = questions.one(run_id) or {}
    lines = [{"check": f"{x['response']} — {x['step']}" if x.get("step") else x["response"], "ok": x["ok"], "says": x["says"]} for x in r.get("lines") or []]
    lines.append({"check": "how it ended", "ok": r.get("ended") in ("finished", "ceiling", "stopped"), "says": r.get("ended_says") or ""})
    receipts.write("agent.run", who, f"{agent} on {asked['name']}", lines, any(x.get("plan") for x in r.get("lines") or []))


def _script_run(stop_set: threading.Event, a: dict, who: str, asked: dict, run_id: str) -> None:
    """The script run on the plan asked on, each line kept with the question as it is made."""
    agent = a["principal"]
    ended, says = "finished", "the script ended"
    try:
        for r in a["responses"]:
            if stop_set.is_set():
                ended, says = "stopped", "you stopped it"
                break
            with LOCK:                                         # each response a branch of the plan asked on, forked whole (#430 (a))
                checks, made, p = plan_acts.branch(agent, who, asked, f"{asked['name']} — {r['name']}", run_id)
            if not made:
                questions.note(run_id, line={"response": r["name"], "step": "", "ok": False, "says": "not started: " + "; ".join(c["says"] for c in checks if not c["ok"]), "plan": None})
                continue
            questions.note(run_id, line={"response": r["name"], "step": "", "ok": True, "says": f"a branch of {asked['name']}", "plan": p["id"]})
            refused = []
            for st in r.get("steps") or []:
                if stop_set.is_set():
                    break
                with LOCK:
                    checks, done = _step(agent, p, st, run_id)
                said = STEP_SAID.get(st.get("act"), str(st.get("act")))
                why = "; ".join(c["says"] for c in checks if not c["ok"])
                questions.note(run_id, line={"response": r["name"], "step": said, "ok": done, "says": "done" if done else "refused: " + why, "plan": p["id"]})
                if not done:
                    refused.append(why)
            if refused:                                        # its plan left as started, and said so wherever it is listed (#426 (i))
                with LOCK, W.quiet():
                    p = W.plan(p["id"])
                    p["refused"] = "; ".join(refused)
                    W._save_plan(p)
    except Exception as e:                                     # noqa: BLE001 — a fault ends the run, said; what it made stands
        ended, says = "failed", f"{type(e).__name__}: {e}"
    questions.end(run_id, ended, says)
    _receipt(who, agent, asked, run_id)


def _model_run(stop_set: threading.Event, a: dict, who: str, asked: dict, words: str, run_id: str, gaps: list[dict] | None = None) -> None:
    """The model answering, over the readings and acts of face/agent_ops.py, driven by the chassis's loop."""
    from chassis.agent import Ceiling, Loop
    from . import agent_ops
    c = a["ceiling"]
    work = agent_ops.Answering(a["principal"], who, asked, run_id, c)
    ended, says, part = "failed", "", None
    try:
        if CLIENT is not None:
            client = CLIENT()
        else:
            import anthropic
            client = anthropic.Anthropic()                     # the sign-in on the machine; no key is held by the build
        loop = Loop(client, model=a["model"], effort=c["effort"], system=agent_ops.instructions(c),
                    opening=agent_ops.opening(words, asked, gaps), operations=work.operations(),
                    ceiling=Ceiling(minutes=c["minutes"], cost=c["cost"], price_in=c["price_in"], price_out=c["price_out"],
                                    price_cache_write=c.get("price_cache_write"), price_cache_read=c.get("price_cache_read")),
                    fallback=FALLBACK_BETA if c["may_fall_back"] else None, cache=bool(c.get("cache")), stop=stop_set,
                    on_call=lambda call: questions.note(run_id, call=call))
        work.loop = loop
        ending = loop.run()
        ended, says, part = ending["ended"], ending["says"], ending.get("part")
        if ended == "stopped":
            says = "you stopped it"
        elif part == "cost":
            says = f"the ceiling of {c['cost']:,.2f} {c['currency']} of model use, as the build counts it, was reached"
        elif part == "minutes":
            says = f"the ceiling of {c['minutes']:g} minutes was reached"
        questions.note(run_id, served=loop.served)
    except Exception as e:                                     # noqa: BLE001 — no client, no SDK: the run ends saying so
        says = f"the model could not be asked: {type(e).__name__}: {e}"
    questions.end(run_id, ended, says, part)
    _receipt(who, a["principal"], asked, run_id)


def _step(agent: str, p: dict, st: dict, run_id: str) -> tuple[list[dict], bool]:
    act, mat = st.get("act"), str(st.get("material") or "")
    periods = {str(k): float(v) for k, v in (st.get("periods") or {}).items()}
    if act == "buy":                                   # a source of the plan's own at a spot price, and the tonnes on it
        from .material_balance import MFACT, own_source
        plant = str(st.get("plant") or "")
        row = own_source(str(st.get("source") or "Spot purchase"), str(st.get("supplier") or ""), mat, plant, float(st.get("price") or 0))
        checks, ok = plan_acts.keep_source(agent, p, plant, MFACT, row, run_id)
        if not ok:
            return checks, False
        return plan_acts.keep_purchases(agent, p, plant, (MFACT,), {(mat, plant, row["contract_code"], k): v for k, v in periods.items()}, run=run_id)
    if act == "transfer":                              # the net in at the plant receiving, from the other
        to, frm = str(st.get("to") or ""), str(st.get("from") or "")
        return plan_acts.set_transfers(agent, p, mat, to, frm, {(mat, to, frm, k): v for k, v in periods.items()}, run=run_id)
    if act == "bill":
        plant, bill = str(st.get("plant") or ""), str(st.get("bill") or "")
        picked = [(str(m), plant, bill) for m in st.get("products") or []]
        return plan_acts.hold_bills(agent, p, picked, str(st.get("from") or ""), str(st.get("to") or ""), str(st.get("reason") or ""), run_id)
    return [{"check": "a step the agent knows", "ok": False, "says": f"{act!r} is not an act an agent is given"}], False
