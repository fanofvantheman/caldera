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

STANDS = {"open": "open", "sent": "a response sent", "own": "your own plan sent", "nothing": "nothing taken"}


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
    for r in qs:
        made = {p["id"]: p for p in plans if p.get("run") == r["id"]}
        named = {x["plan"]: x["response"] for x in r["lines"] if x.get("plan")}
        own = next((p for p in plans if p["id"] == r["plan"]), None)
        later = min((x["asked_at"] for x in qs if x["plan"] == r["plan"] and x["id"] > r["id"]), default=None)
        pushes = [{**s, "plan": pid, "plan_name": p["name"], "response": named.get(pid) or p["name"], "own": False}
                  for pid, p in made.items() for s in W.pushes(pid)]
        # the plan asked on answers this question until it is asked on again; from then its pushes answer the later one
        pushes += [{**s, "plan": own["id"], "plan_name": own["name"], "response": "", "own": True}
                   for s in (W.pushes(own["id"]) if own else []) if s["at"] >= r["ended_at"] and (later is None or s["at"] < later)]
        pushes.sort(key=lambda s: s["at"])
        last = pushes[-1] if pushes else None
        stands = ("own" if last["own"] else "sent") if last else "nothing" if later else "open"
        lines, seen = [], set()
        for x in r["lines"]:
            p = made.get(x.get("plan") or "")
            first = x["response"] not in seen
            seen.add(x["response"])
            lines.append({**x, "first": first, "p": p, "worked": worked_since(p, r["agent"], r["ended_at"]) if p and first else 0})
        refused = {x["response"] for x in r["lines"] if not x["ok"]}
        out.append({**r, "stands": stands, "stands_said": STANDS[stands], "last": last, "earlier": pushes[:-1][::-1], "n_made": len(made),
                    "n_refused": len(refused), "rows": lines, "own_there": bool(own)})
    return out


def note_for(p: dict, qs: list[dict]) -> str:
    """What a push's note starts as where the plan pushed is a response to a question: the question and the response (#428 (e))."""
    r = next((x for x in qs if p.get("run") and x["id"] == p["run"]), None)
    if not r:
        return ""
    return f"{r['words']} — {next((x['response'] for x in r['lines'] if x.get('plan') == p['id']), p['name'])}"
