"""An agent invoked on a plan of one's own (ambiguity #426 (f), (g), first slice): a principal the register of agents lists,
holding a role the person holds, works through a script the demonstration declares. Each response in the script is a plan
started from the plan asked on, owned by the person who invoked it and made by the agent; each step is one of the checked
acts a page uses (face/plan_acts.py), done or refused with its reason. One act, one receipt: the agent, the plan asked on, a
line for each step. The agent stops when the script ends; it is handed no act that pushes, pulls from the main plan, or
touches the plan asked on. The ask carries the person's question; it is kept when the run ends (face/questions.py; #428).

The script is the story's (charter rule 10): read each time from the demonstration's file under `agent:` — the agent's
principal and its responses in order, each a name and its steps with their figures. The build holds no response of its own;
with no script declared, nothing is offered."""
from __future__ import annotations

import datetime as dt

from chassis.warehouse import q

from . import plan_acts, questions
from . import purchasing_plan as W
from .reviews import is_agent

STEP_SAID = {"buy": "buy elsewhere", "transfer": "a transfer", "bill": "another bill in use"}


def script() -> dict | None:
    """The demonstration's script for an agent, as declared (`agent:` in the demonstration's file), or None."""
    import os
    import yaml
    from chassis import CONFIG
    path = os.environ.get("CALDERA_DEMO_SCENARIO") or CONFIG.root / "demo" / "plan_on_a_page.yaml"
    try:
        with open(path, encoding="utf-8") as f:
            d = (yaml.safe_load(f) or {}).get("agent")
    except (OSError, yaml.YAMLError, AttributeError):
        return None
    if not isinstance(d, dict) or not d.get("principal") or not isinstance(d.get("responses"), list):
        return None
    return {"principal": str(d["principal"]), "name": str(d.get("name") or d["principal"]),
            "question": str(d.get("question") or "").strip(),      # the words the script answers, offered as the line's starting text (#428 (a))
            "responses": [r for r in d["responses"] if isinstance(r, dict) and r.get("name")]}


def offered(who: str) -> dict | None:
    """The script, where its agent is in the register and holds a planning role the person holds (#426 (f))."""
    s = script()
    if not s or not is_agent(s["principal"]):
        return None
    shared = q("""select 1 as x from dims.planning_assignment a join dims.planning_assignment b using (role_no)
                  where a.person = ? and b.person = ? and a.live and b.live limit 1""", s["principal"], who)
    return s if shared else None


def run(who: str, asked: dict, words: str) -> list[dict]:
    """The script run on the plan asked on, to answer the person's question: a check line for each response made and each step —
    done or refused, and why. The question is recorded once, when the run ends; a run that made nothing records none (#428 (a))."""
    s = offered(who)
    if not s:
        return [{"check": "an agent offered", "ok": False, "says": "no agent shares a role of yours, or the demonstration declares no script"}]
    if not asked or asked.get("owner") != who:
        return [{"check": "a plan of yours", "ok": False, "says": "an agent is invoked on a plan of your own"}]
    words = " ".join((words or "").split())
    if not words:
        return [{"check": "a question", "ok": False, "says": "an ask says what you want answered"}]
    agent, asked_at = s["principal"], W._now()
    run_id = f"AG-{dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')}"
    source = next((c["source"] for c in W.reads_of(asked)["consumption"].values() if c), None)
    lines: list[dict] = []
    kept: list[dict] = []                              # the same lines, as the question keeps them: the response, the step, the plan

    def say(r: dict, step: str, ok: bool, says: str, plan: str | None = None) -> None:
        lines.append({"check": f"{r['name']} — {step}" if step else r["name"], "ok": ok, "says": says})
        kept.append({"response": r["name"], "step": step, "ok": ok, "says": says, "plan": plan})
    try:
        for r in s["responses"]:
            checks, made, p = plan_acts.start(agent, who, f"{asked['name']} — {r['name']}", source or "", list(asked["plants"]), asked["id"], run_id)
            if not made:
                say(r, "", False, "not started: " + "; ".join(c["says"] for c in checks if not c["ok"]))
                continue
            say(r, "", True, f"started from {asked['name']}", p["id"])
            refused = []
            for st in r.get("steps") or []:
                checks, done = _step(agent, p, st, run_id)
                said = STEP_SAID.get(st.get("act"), str(st.get("act")))
                if done:
                    say(r, said, True, "done", p["id"])
                else:
                    why = "; ".join(c["says"] for c in checks if not c["ok"])
                    say(r, said, False, "refused: " + why, p["id"])
                    refused.append(why)
            if refused:                                    # its plan left as started, and said so wherever it is listed (#426 (i))
                p = W.plan(p["id"])
                p["refused"] = "; ".join(refused)
                W._save_plan(p)
            W.fill(W.plan(p["id"]))
    finally:                                           # a run cut short has still made what it made: its question is kept with it
        if any(x["plan"] for x in kept):
            questions.record(run_id, who, agent, s["name"], asked, words, asked_at, kept)
    return lines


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
