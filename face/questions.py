"""The decision kept, for an agent asked on a plan of one's own (ambiguity #428): the question is the one thing recorded — once,
when the agent's run ends, in the person's words — and what answered it is read. The responses are the plans made on the run;
which was sent is read from the pushes of those plans; no plan, row or push is marked as belonging to a decision.

A file a question, beside the person's plans and in their form, never changed after it is written:

  workspaces/purchasing/questions/<run>.json      the run, who asked, when, the agent, the plan asked on, the words, and the
                                                  run's lines as they came back — each response started or not, each step done
                                                  or refused with its reason

Private as the plans are (#254): only whoever asked reads it. The audit's receipt of the run is written apart and never read here."""
from __future__ import annotations

import json
import pathlib

from . import purchasing_plan as W

STANDS = {"open": "open", "sent": "a response sent", "own": "your own plan sent", "nothing": "nothing taken", "taken": "settled — steps taken",
          "removed": "plan removed"}


def _dir() -> pathlib.Path:
    return W._plans_dir().parent / "questions"


def record(run: str, who: str, agent: str, agent_name: str, asked: dict, words: str, asked_at: str, lines: list[dict]) -> dict:
    """The question, written once. A second writing of the same run is refused: a question is never changed."""
    r = {"id": run, "asked_by": who, "asked_at": asked_at, "ended_at": W._now(), "agent": agent, "agent_name": agent_name,
         "plan": asked["id"], "plan_name": asked["name"], "words": words, "lines": lines}
    _dir().mkdir(parents=True, exist_ok=True)
    with (_dir() / f"{run}.json").open("x", encoding="utf-8") as f:
        json.dump(r, f, indent=1)
    return r


def asked_by(who: str) -> list[dict]:
    """The questions this person asked, the newest first; nobody else's are read."""
    d = _dir()
    out = [json.loads(x.read_text(encoding="utf-8")) for x in d.glob("*.json")] if d.is_dir() else []
    return sorted([r for r in out if r["asked_by"] == who], key=lambda r: r["id"], reverse=True)


def worked_since(p: dict, agent: str, ended_at: str) -> int:
    """How many of a response's rows someone other than the agent entered after the run ended — read from who entered each. A
    planned requirement counts where it was adjusted, not where the plan's own calculation filled it. A row taken away leaves
    nothing to read."""
    pid = p["id"]
    rows = [*W.typed(pid), *W.transfers(pid), *W.bills(pid), *W.allocation(pid), *W.own_sources(pid), *W.own_estimates(pid).values(),
            *[r for r in W.planned(pid) if str(r.get("adjusted") or "").lower() == "true"]]
    return sum(1 for r in rows if r.get("entered_by") != agent and str(r.get("entered_at") or "") > ended_at)


def read(who: str, plans: list[dict]) -> list[dict]:
    """Each question with what answered it, read from the person's plans and their pushes (#428 (b), (c))."""
    qs = asked_by(who)
    out = []
    every = {**{p["id"]: p for p in W.plans(who, branches=True)}, **{p["id"]: p for p in plans}}
    gone = W.removed(who)                                 # plans removed, each by the name it had (#432 (c), (d))
    for r in qs:
        made = {pid: p for pid, p in every.items() if p.get("run") == r["id"]}
        gone_made = {x["plan"]: gone[x["plan"]] for x in r["lines"] if x.get("plan") in gone}
        if any(p.get("branch_of") for p in made.values()) or any(g.get("kind") == W.BRANCH for g in gone_made.values()):
            out.append(_branched(r, qs, made, every, gone_made, gone.get(r["plan"])))
            continue
        named = {x["plan"]: x["response"] for x in r["lines"] if x.get("plan")}
        own = next((p for p in plans if p["id"] == r["plan"]), None)
        later = min((x["asked_at"] for x in qs if x["plan"] == r["plan"] and x["id"] > r["id"]), default=None)
        pushes = [{**s, "plan": pid, "plan_name": p["name"], "response": named.get(pid) or p["name"], "own": False}
                  for pid, p in made.items() for s in W.pushes(pid, who)]
        # the plan asked on answers this question until it is asked on again; from then its pushes answer the later one
        pushes += [{**s, "plan": r["plan"], "plan_name": r["plan_name"], "response": "", "own": True}
                   for s in W.pushes(r["plan"], who) if s["at"] >= r["ended_at"] and (later is None or s["at"] < later)]
        pushes.sort(key=lambda s: s["at"])
        last = pushes[-1] if pushes else None
        stands = ("own" if last["own"] else "sent") if last else "nothing" if later else "removed" if r["plan"] in gone else "open"
        lines, seen = [], set()
        for x in r["lines"]:
            p = made.get(x.get("plan") or "")
            first = x["response"] not in seen
            seen.add(x["response"])
            lines.append({**x, "first": first, "p": p, "worked": worked_since(p, r["agent"], r["ended_at"]) if p and first else 0})
        refused = {x["response"] for x in r["lines"] if not x["ok"]}
        out.append({**r, "stands": stands, "stands_said": STANDS[stands], "last": last, "earlier": pushes[:-1][::-1], "n_made": len(made) + len(gone_made),
                    "n_left": len(made), "n_refused": len(refused), "rows": lines, "own_there": bool(own),
                    "settled_at": gone[r["plan"]]["at"] if stands == "removed" else None})
    return out


def note_for(p: dict, qs: list[dict]) -> str:
    """What a push's note starts as where the plan pushed is a response to a question: the question and the response (#428 (e))."""
    r = next((x for x in qs if p.get("run") and x["id"] == p["run"]), None)
    if not r:
        return ""
    return f"{r['words']} — {next((x['response'] for x in r['lines'] if x.get('plan') == p['id']), p['name'])}"


def _branched(r: dict, qs: list[dict], made: dict, every: dict, gone: dict | None = None, plan_gone: dict | None = None) -> dict:
    """A question answered in branches (#430 (k)): a branch is never pushed, so it is read from the plan asked on alone — open
    until that plan is pushed or asked on again, or removed (#432 (c)). What was taken is read: the steps adopted from its
    branches that stood in the plan's History when it was settled; none is nothing taken. `gone` — its branches removed."""
    gone = gone or {}
    own = every.get(r["plan"])
    later = min((x["asked_at"] for x in qs if x["plan"] == r["plan"] and x["id"] > r["id"]), default=None)
    pushes = [{**s, "plan": r["plan"], "plan_name": r["plan_name"], "response": "", "own": True}
              for s in W.pushes(r["plan"], r["asked_by"]) if s["at"] >= r["ended_at"] and (later is None or s["at"] < later)]
    pushes.sort(key=lambda s: s["at"])
    first = pushes[0] if pushes else None
    settled = (plan_gone or {}).get("at") if plan_gone else first["at"] if first else later     # its plan removed: what was taken went with its History
    ids = set(made) | set(gone)
    taken = W.adopted_at(r["plan"], settled, ids) if settled and own else []
    stands = "removed" if plan_gone else ("taken" if taken else "nothing") if settled else "open"
    refused = {x["response"] for x in r["lines"] if not x["ok"]}
    adopted = W.adopted_from(r["plan"]) if own else []
    n_adopted = sum(1 for x in adopted if x["adopted"]["branch"] in ids)
    return {**r, "branched": True, "stands": stands, "stands_said": STANDS[stands] if stands != "taken" else f"settled — {len(taken)} step{'s' if len(taken) != 1 else ''} taken",
            "last": pushes[-1] if pushes else None, "earlier": pushes[:-1][::-1], "n_made": len(made) + len(gone), "n_left": len(made), "n_refused": len(refused),
            "n_adopted": n_adopted, "taken": taken, "settled_at": settled, "rows": [], "own_there": bool(own), "made": made, "gone": gone}


def review(r: dict) -> list[dict]:
    """The review of a question answered in branches (#430 (j)): a row a step of each branch — the response, whether its branch
    is in step, the step, what it does in words, done or refused and why, adopted and when or taken out since. A response
    with no step, or not made, has one row that says so."""
    by_resp: dict = {}
    for x in r["lines"]:
        by_resp.setdefault(x["response"], []).append(x)
    standing = {x["adopted"]["step"]: x for x in W.adopted_from(r["plan"])} if r.get("own_there") else {}
    gone = {}
    if r.get("own_there"):
        for st in W.history(r["plan"])["steps"]:
            t = st.get("took_out")
            if t and t.get("adopted"):
                gone[t["adopted"]["step"]] = st
    out = []
    for resp, lines in by_resp.items():
        pid = next((x["plan"] for x in lines if x.get("plan")), None)
        b = r["made"].get(pid) if pid else None
        g = (r.get("gone") or {}).get(pid) if pid else None
        if g and not b:                                    # its branch removed: the response stays, from the question's record (#432 (d))
            n = sum(1 for x in standing.values() if x["adopted"]["branch"] == pid)
            out.append({"response": resp, "branch": None, "in_step": False, "out_by": "", "step": None, "done": True, "why": "",
                        "said": "the branch was removed" + (f" — {n} step{'s' if n != 1 else ''} adopted from it stand{'s' if n == 1 else ''} in your plan" if n else ""),
                        "how": "removed", "adopted_at": None, "out_at": None, "removed_at": g["at"]})
            continue
        ok, why = W.in_step(b) if b else (False, None)
        steps = W.history(b["id"])["steps"] if b else []
        refused = [x for x in lines if not x["ok"]]
        base = {"response": resp, "branch": b, "in_step": ok, "out_by": W.said(why) if why else ""}
        for st in steps:
            a = standing.get(st["id"])
            t = gone.get(st["id"])
            how = "adopted" if a else ("taken out" if t else "not adopted")
            out.append({**base, "step": st, "said": W.said(st), "done": True, "why": "", "how": how,
                        "adopted_at": a["at"] if a else (t.get("took_out") or {}).get("at") if t else None, "out_at": t["at"] if t and not a else None})
        for x in refused:
            out.append({**base, "step": None, "said": x["step"] or "started", "done": False, "why": x["says"], "how": "refused",
                        "adopted_at": None, "out_at": None})
        if not steps and not refused:
            out.append({**base, "step": None, "said": "no step — the response is the plan as it stood" if b else "not made", "done": bool(b),
                        "why": "" if b else "; ".join(x["says"] for x in lines), "how": "no step", "adopted_at": None, "out_at": None})
    return out
