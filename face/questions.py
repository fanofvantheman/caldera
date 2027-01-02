"""The decision kept, for an agent asked on a plan of one's own (ambiguity #428; #434 (h)–(k)): the question is the one thing
recorded — at the ask, in the person's words, as *being answered*, its lines added as the run makes them and closed when the
run ends; never changed after that. What answered it is read. The responses are the plans made on the run; which was sent is
read from the pushes of those plans; no plan, row or push is marked as belonging to a decision.

A file a question, beside the person's plans and in their form:

  workspaces/purchasing/questions/<run>.json      the run, who asked, when, the agent, the plan asked on, the words; what
                                                  answered — the script, or the model by name, and any other model that
                                                  served a call; the ceiling as it stood; the run's lines as they came — each
                                                  response started or not, each step done or refused with its reason; every
                                                  reading in order with what it returned, whole; the calls made, the tokens
                                                  and the cost as the build counts them (not the provider's bill); how it ended

A question being answered whose run the face does not have — the face started again under it — reads *cut short*, with what
it made; reading it writes nothing. Private as the plans are (#254): only whoever asked reads it. The audit's receipt of the
run is written apart and never read here."""
from __future__ import annotations

import json
import os
import pathlib

from . import purchasing_plan as W

STANDS = {"answering": "being answered", "open": "open", "sent": "an option sent", "own": "your own plan sent", "nothing": "nothing taken", "taken": "settled — steps taken",
          "removed": "plan removed"}


def _dir() -> pathlib.Path:
    return W._plans_dir().parent / "questions"


ENDED = {"finished": "finished", "ceiling": "the ceiling reached", "stopped": "stopped", "declined": "the model declined", "failed": "the call failed",
         "cut short": "cut short"}


def _file(run: str) -> pathlib.Path:
    return _dir() / f"{run}.json"


def _write(r: dict) -> None:
    _dir().mkdir(parents=True, exist_ok=True)
    tmp = _file(r["id"]).with_suffix(".tmp")
    tmp.write_text(json.dumps(r, indent=1, default=str), encoding="utf-8")
    os.replace(tmp, _file(r["id"]))                      # whole or not at all: a page reading it never reads half


def one(run: str) -> dict | None:
    f = _file(run)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def begin(run: str, who: str, agent: str, agent_name: str, asked: dict, words: str, asked_at: str, answered_by: str, ceiling: dict | None,
          instructions: str | None = None, wording: str | None = None, gaps: list[dict] | None = None) -> dict:
    """The question, recorded at the ask as being answered (#434 (h)), with the standing instructions a model is sent, word
    for word (#436 (c)); a script is sent none. The gaps it is asked from, as the build read them at the ask (#455 (a)), are
    kept with it and are its first reading, *the gaps asked from* (#455 (g)). A second beginning of the same run is refused."""
    if _file(run).exists():
        raise FileExistsError(run)
    r = {"id": run, "asked_by": who, "asked_at": asked_at, "ended_at": None, "agent": agent, "agent_name": agent_name,
         "plan": asked["id"], "plan_name": asked["name"], "words": words, "lines": [], "branched": True, "answering": True,
         "answered_by": answered_by, "served_by": [], "ceiling": ceiling, "readings": [], "calls": [], "tokens_in": 0, "tokens_out": 0,
         "cost": 0.0, "ended": None, "ended_says": "", "ended_part": None, "instructions": instructions,
         "wording": wording,                               # the wording of the model's part it is answered under (#440 (d))
         "point": W.point(asked["id"]),                    # the state the plan stood at when asked: a point on its chain (#444 (h))
         "gaps": gaps or []}                               # the gaps asked from, as read at the ask (#455 (a)); none before a question named one
    if gaps:
        r["readings"].append({"n": 1, "at": asked_at, "reading": "the gaps asked from", "asked": {}, "ok": True, "returned": gaps})
    _write(r)
    return r


def note(run: str, line: dict | None = None, reading: dict | None = None, call: dict | None = None, served: list | None = None) -> None:
    """What the run made, added as it is made: a line, a reading, a call (with the counts), the models that served. Refused
    once the question has ended — after that it is never changed."""
    r = one(run)
    if not r or not r.get("answering"):
        raise ValueError(f"{run} is not being answered")
    if line:
        r["lines"].append(line)
    if reading:
        r["readings"].append(reading)
    if call:
        r["calls"].append(call)
        r["tokens_in"] += int(call.get("tokens_in") or 0)
        r["tokens_out"] += int(call.get("tokens_out") or 0)
        r["tokens_cache_read"] = int(r.get("tokens_cache_read") or 0) + int(call.get("tokens_cache_read") or 0)
        r["tokens_cache_written"] = int(r.get("tokens_cache_written") or 0) + int(call.get("tokens_cache_written") or 0)
        r["cost"] += float(call.get("cost") or 0)
        for m in [call.get("model"), *(call.get("fell_back_to") or [])]:
            if m and m not in r["served_by"]:
                r["served_by"].append(m)
    if served:
        r["served_by"] = list(dict.fromkeys([*r["served_by"], *served]))
    r["touched_at"] = W._now()
    _write(r)


SAID = ("restated", "lever_lines", "recommended", "unseen", "guide", "strategy")


def say(run: str, kind: str, value: dict, key: str | None = None) -> None:
    """The model's own words kept with the question while it is answered (ambiguity #439 (f)): a response said again
    (`restated`, by its branch), a line on a lever family (`lever_lines`, by family), the recommendation (`recommended`, one,
    the last standing) or a limit it could not see (`unseen`, a list). Refused once the question has ended."""
    if kind not in SAID:
        raise ValueError(kind)
    r = one(run)
    if not r or not r.get("answering"):
        raise ValueError(f"{run} is not being answered")
    if kind in ("recommended", "guide", "strategy"):     # the guide, and the strategy, as it stood when read (#440 (d), #456 (f)): the last reading stands
        r[kind] = value
    elif kind == "unseen":
        r["unseen"] = (r.get("unseen") or []) + [value]
    else:
        r.setdefault(kind, {})[key] = value
    r["touched_at"] = W._now()
    _write(r)


def end(run: str, ended: str, says: str, part: str | None = None) -> None:
    """The question closed: how it ended, said. From here it is never changed."""
    r = one(run)
    if not r or not r.get("answering"):
        return
    r.update({"answering": False, "ended": ended, "ended_says": says, "ended_part": part, "ended_at": W._now()})
    _write(r)


def _state(r: dict) -> dict:
    """Being answered, or how it ended — a question being answered with no run behind it in this face reads cut short."""
    from . import agent
    if r.get("answering"):
        if agent.RUNS.running(r["asked_by"]) == r["id"]:
            return {**r, "state": "answering", "running": True, "ended_said": "being answered"}
        return {**r, "state": "ended", "running": False, "ended": "cut short", "ended_at": r.get("touched_at") or r["asked_at"],
                "ended_said": "cut short — the face started again while it was being answered; what it made stands"}
    if "answering" not in r:                              # a question recorded before a run went on behind the page
        return {**r, "state": "ended", "running": False, "ended_said": ""}
    return {**r, "state": "ended", "running": False, "ended_said": ENDED.get(r.get("ended") or "", r.get("ended") or "") + (f" — {r['ended_says']}" if r.get("ended_says") else "")}


def asked_by(who: str) -> list[dict]:
    """The questions this person asked, the newest first; nobody else's are read."""
    d = _dir()
    out = [json.loads(x.read_text(encoding="utf-8")) for x in d.glob("*.json")] if d.is_dir() else []
    return sorted([_state(r) for r in out if r["asked_by"] == who], key=lambda r: r["id"], reverse=True)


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
        r["ended_at"] = r.get("ended_at") or r.get("touched_at") or r["asked_at"]
        made = {pid: p for pid, p in every.items() if p.get("run") == r["id"]}
        gone_made = {x["plan"]: gone[x["plan"]] for x in r["lines"] if x.get("plan") in gone}
        if r.get("branched") or any(p.get("branch_of") for p in made.values()) or any(g.get("kind") == W.BRANCH for g in gone_made.values()):
            out.append(_branched(r, qs, made, every, gone_made, gone.get(r["plan"])))
            continue
        named = {x["plan"]: x["response"] for x in r["lines"] if x.get("plan")}
        own = next((p for p in plans if p["id"] == r["plan"]), None)
        later = min((x["asked_at"] for x in qs if x["plan"] == r["plan"] and x["id"] > r["id"]), default=None)
        pushes = [{**s, "plan": pid, "plan_name": p["name"], "response": named.get(pid) or p["name"], "own": False}
                  for pid, p in made.items() for s in W.pushes(pid, who) if not s.get("cut")]
        # the plan asked on answers this question until it is asked on again; from then its pushes answer the later one
        pushes += [{**s, "plan": r["plan"], "plan_name": r["plan_name"], "response": "", "own": True}
                   for s in W.pushes(r["plan"], who) if not s.get("cut") and s["at"] >= r["ended_at"] and (later is None or s["at"] < later)]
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
    until that plan is pushed or asked on again, or removed (#432 (c)), or left with no branch and nothing of it standing in
    the plan (#441), whichever is first; with no branch left and an adopted step standing it stays open and says so. What was taken is read: the steps adopted from its
    branches that stood in the plan's History when it was settled; none is nothing taken. `gone` — its branches removed."""
    gone = gone or {}
    own = every.get(r["plan"])
    later = min((x["asked_at"] for x in qs if x["plan"] == r["plan"] and x["id"] > r["id"]), default=None)
    pushes = [{**s, "plan": r["plan"], "plan_name": r["plan_name"], "response": "", "own": True}
              for s in W.pushes(r["plan"], r["asked_by"]) if not s.get("cut") and s["at"] >= r["ended_at"] and (later is None or s["at"] < later)]
    pushes.sort(key=lambda s: s["at"])
    first = pushes[0] if pushes else None
    ids = set(made) | set(gone)
    adopted = W.adopted_from(r["plan"]) if own else []
    n_adopted = sum(1 for x in adopted if x["adopted"]["branch"] in ids)
    bare = _no_branch_left(r, made, gone, n_adopted, own)      # no branch left and nothing of it standing (#441)
    settled = (plan_gone or {}).get("at") if plan_gone else min([x for x in (first["at"] if first else None, later, bare) if x], default=None)
    taken = W.adopted_at(r["plan"], settled, ids) if settled and own else []
    stands = "answering" if r.get("running") else "removed" if plan_gone else ("taken" if taken else "nothing") if settled else "open"
    refused = {x["response"] for x in r["lines"] if not x["ok"]}
    said = STANDS[stands] if stands != "taken" else f"settled — {len(taken)} step{'s' if len(taken) != 1 else ''} taken"
    if stands == "open" and not made and n_adopted:
        said = f"open — {n_adopted} step{'s' if n_adopted != 1 else ''} adopted, no branch left"
    return {**r, "branched": True, "stands": stands, "stands_said": said,
            "last": pushes[-1] if pushes else None, "earlier": pushes[:-1][::-1], "n_made": len(made) + len(gone), "n_left": len(made), "n_refused": len(refused),
            "n_adopted": n_adopted, "taken": taken, "settled_at": settled, "rows": [], "own_there": bool(own), "made": made, "gone": gone}


def _no_branch_left(r: dict, made: dict, gone: dict, n_adopted: int, own: dict | None) -> str | None:
    """When a question answered in branches was left with nothing to decide (#441 (a), (b)): every branch removed — or none
    made — and no step adopted from them standing in the plan asked on. The moment is the last of: the last branch removed,
    the last such step taken out, or the run's end where no branch was made. None while a branch or an adopted step stands,
    or while it is being answered. Read from the record of removals and the plan's History; nothing is written."""
    if r.get("running") or made or n_adopted:
        return None
    ats = [g["at"] for g in gone.values() if g.get("at")]
    if own:
        ats += [st["at"] for st in W.history(r["plan"])["steps"] if ((st.get("took_out") or {}).get("adopted") or {}).get("branch") in set(gone)]
    return max(ats) if ats else r.get("ended_at")


def left_with_nothing(who: str, keep: str | None) -> int:
    """How many open questions removing every branch would leave with nothing taken (#441 (d)): those asked on the plan that
    stays, with no step adopted from their branches standing. A question on a plan removed reads plan removed, not counted."""
    return sum(1 for x in read(who, W.plans(who, branches=True)) if x.get("branched") and x["stands"] == "open" and x["plan"] == keep and not x.get("n_adopted"))


def to_push(b: dict | None, st: dict) -> str:
    """Whose a step of an option is to push (#449 (b)): marked as it was made — or, for a step made before the mark, read from
    the rows it changed — *this plan's role*, or another role's with whose."""
    from . import plan_acts as PA
    o = st.get("others")
    if o is None and b:
        reg = W.register_sources()
        touched = []
        for c in st.get("changes") or []:
            f = c.get("file")
            r = dict(zip(W.KEYS.get(f, []), c.get("key") or [])) | (c.get("after") or c.get("before") or {})
            if f == "receipts.csv":
                touched.append((W._receipt_fact(r, reg), r.get("plant_code") or ""))
            elif f == "transfers.csv":
                touched += [(PA.TFACT, r.get("to_plant") or ""), (PA.TFACT, r.get("from_plant") or "")]
            elif f == "bills.csv":
                touched.append((PA.BFACT, r.get("plant_code") or ""))
            elif f == "sources.csv":
                fact = "purchases_open_market" if (r.get("kind") or "") == "market" else "purchases_under_contract"
                touched += [(fact, pl) for pl in str(r.get("plants") or "").replace(",", ";").split(";") if pl]
        o = PA._others(b, touched)
    if not o:
        return "this plan's role"
    return "another role's to push: " + "; ".join(dict.fromkeys(x["role"] + (f" ({x['people']})" if x.get("people") else "") for x in o))


def review(r: dict) -> list[dict]:
    """The review of a question answered in branches (#430 (j)): a row a step of each branch — the response, whether its branch
    is in step, the step, what it does in words, done or refused and why, adopted and when or taken out since. A response
    with no step, or not made, has one row that says so."""
    by_resp: dict = {}                                  # a response is known by its branch; its name the last said (#439 (g))
    for x in r["lines"]:
        by_resp.setdefault(x.get("plan") or x["response"], []).append(x)
    restated = r.get("restated") or {}
    standing = {x["adopted"]["step"]: x for x in W.adopted_from(r["plan"])} if r.get("own_there") else {}
    gone = {}
    if r.get("own_there"):
        for st in W.history(r["plan"])["steps"]:
            t = st.get("took_out")
            if t and t.get("adopted"):
                gone[t["adopted"]["step"]] = st
    out = []
    for _, lines in by_resp.items():
        pid = next((x["plan"] for x in lines if x.get("plan")), None)
        resp = (restated.get(pid) or {}).get("name") or lines[0]["response"]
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
        base = {"response": resp, "branch": b, "in_step": ok, "out_by": W.said(why) if why else "",
                "line": (b or {}).get("line") or next((x.get("line") for x in reversed(lines) if x.get("line")), "")}      # the agent's own words, marked as its
        for st in steps:
            a = standing.get(st["id"])
            t = gone.get(st["id"])
            how = "adopted" if a else ("taken out" if t else "not adopted")
            out.append({**base, "step": st, "said": W.said(st), "to_push": to_push(b, st), "done": True, "why": "", "how": how,
                        "adopted_at": a["at"] if a else (t.get("took_out") or {}).get("at") if t else None, "out_at": t["at"] if t and not a else None})
        for x in refused:
            out.append({**base, "step": None, "said": x["step"] or "started", "done": False, "why": x["says"], "how": "refused",
                        "adopted_at": None, "out_at": None})
        if not steps and not refused:
            out.append({**base, "step": None, "said": "no step — the option is the plan as it stood" if b else "not made", "done": bool(b),
                        "why": "" if b else "; ".join(x["says"] for x in lines), "how": "no step", "adopted_at": None, "out_at": None})
    return out


def gaps_left(r: dict, cols: list[dict], worked: dict) -> list[dict]:
    """The gaps asked from, read in the plan asked on and in each option (#455 (i)): a row a gap a plan — as asked (kept at the
    ask, the point options are measured from, #446) and left (read from the plan's own gaps, which the review works already)
    — and what the plan does to it: closed, eased, unchanged or larger, by its size in the material's unit. `worked`: each
    plan's `levers.worked` as planned, by plan id; a plan whose gaps are not worked (a run going on) is left out."""
    out = []
    for c in cols:
        gz = (worked.get(c["key"]) or {}).get("gaps")
        if not gz:
            continue
        by = {(g["material"], g["plant"], g["kind"]): g for g in gz["gaps"] if not g.get("gone")}
        meas = {m["name"]: m["measure"] for m in gz["measures"]}
        for k in r.get("gaps") or []:
            g = by.get((k["material"], k["plant"], k["kind"]))
            was, now = float(k.get("size_total") or 0.0), float((g or {}).get("size_total") or 0.0)
            m = meas.get(k.get("valued_in") or "")
            left = float(((g or {}).get("total") or {}).get(m) or 0.0) if m else None
            tol = max(abs(was) * 0.005, 1e-6)
            reads = "closed" if now <= tol else "eased" if now < was - tol else "larger" if now > was + tol else "unchanged"
            out.append({"ga_option": "your plan as it stands" if c["kind"] == "asked on" else c["name"], "ga_material": k["material_name"],
                        "ga_plant": k["plant_name"], "ga_kind": k["says"], "size_asked": was, "size_left": now, "unit": k.get("unit") or "",
                        "amount_asked": k.get("amount_valued"), "amount_left": left, "valued_in": k.get("valued_in") or "", "reads": reads})
    return out


def lost_by_priority(r: dict, cols: list[dict], worked: dict) -> list[dict]:
    """The sales the gaps asked from lose, by the business's priority for their cell (#456 (e1)): a row a priority for the plan
    asked on and for each option — cases, net revenue and profit lost, each reading beside the others and never added. `worked`:
    each plan's `levers.worked` as planned, by plan id; a plan whose gaps are not worked is left out."""
    from . import gaps as GA
    keys = {(g["material"], g["plant"]) for g in r.get("gaps") or [] if g.get("kind") == "short"}
    out = []
    for c in cols:
        gz = (worked.get(c["key"]) or {}).get("gaps")
        if not gz or not keys:
            continue
        for x in GA.lost_by_priority(gz, keys):
            out.append({"sl_option": "your plan as it stands" if c["kind"] == "asked on" else c["name"], "sl_priority": x["reads"], **x})
    return out


MEASURES = (("short", "Tonnes short"), ("closing", "Closing stock"), ("spend", "Spent on material"))


def profile(r: dict, material: str | None = None, plant: str | None = None, balances: dict | None = None) -> dict:
    """The profile of a question's responses (#434 (k)), for the script's branches as for a model's: a column for the plan
    asked on and one for each branch, and as rows, by period, tonnes short, closing stock and what is spent on material — for
    one material at one plant, opening on the pair most steps touched — then what is spent on every material at every plant.
    Tonnes are not summed across materials (their units differ): a response that moves the need to another material shows as
    that material's shortfall, chosen in the filters.
    Read from each plan's own balance (`purchasing_plan.balance`), nothing worked here: short is the closing below nothing,
    spend the planned purchases at each source's price (the balance's `additional_value`). `balances`: each plan's balance as
    already read — at another demand, or held (face/levers.py) — by plan id; a plan not in it is read here."""
    cols = []
    own = W.plan(r["plan"]) if r.get("own_there") else None
    if own:
        cols.append({"key": own["id"], "name": own["name"], "kind": "asked on", "p": own})
    seen = []
    for x in r["lines"]:
        pid = x.get("plan")
        b = (r.get("made") or {}).get(pid) if pid else None
        if b and pid not in seen:
            seen.append(pid)
            cols.append({"key": pid, "name": ((r.get("restated") or {}).get(pid) or {}).get("name") or x["response"], "kind": "response", "p": b})
    bal = {}
    for c in cols:
        if balances is not None and c["key"] in balances:
            bal[c["key"]] = balances[c["key"]]
            continue
        try:
            bal[c["key"]] = W.balance(c["p"])
        except Exception:                                  # noqa: BLE001 — a branch being written as the page is drawn: its column waits
            bal[c["key"]] = None
    touched: dict = {}
    for c in cols[1:] if own else cols:
        for st in W.history(c["key"])["steps"]:
            a = st.get("asked") or {}
            pairs = [(cl[0], cl[1]) for cl in a.get("cells") or []] + [(m[0], m[1]) for m in a.get("moved") or []]
            if (a.get("row") or {}).get("input_code"):
                pairs.append((a["row"]["input_code"], a.get("plant")))
            for k in pairs:
                touched[k] = touched.get(k, 0) + 1
    for rd in r.get("readings") or []:                    # what the agent read, where the steps name no material
        a = rd.get("asked") or {}
        if a.get("material") and a.get("plant") and rd.get("reading") == "the balance":
            touched[(a["material"], a["plant"])] = touched.get((a["material"], a["plant"]), 0) + 0.5
    pairs = sorted({(x["input_code"], x["plant_code"]) for rows in bal.values() if rows for x in rows})
    mats = sorted({m for m, _ in pairs})
    plants = sorted({pl for _, pl in pairs})
    # opening on the first gap asked from (#455 (i)); the pair most steps touched only for a question asked before one named a gap
    first = ((r["gaps"][0]["material"], r["gaps"][0]["plant"]) if r.get("gaps") else
             max(touched, key=lambda k: (touched[k], k)) if touched else (pairs[0] if pairs else ("", "")))
    mat = material if material in mats else first[0]
    pl = plant if plant in plants else first[1]
    periods = W.periods(cols[0]["p"])["plan"] if cols else []
    rows = []

    def val(rows_, pick):
        return rows_ and {x["period"]: pick(x) for x in rows_}
    for key, said in MEASURES:
        pick = {"short": lambda x: max(0.0, -float(x.get("closing_quantity") or 0)), "closing": lambda x: float(x.get("closing_quantity") or 0),
                "spend": lambda x: float(x.get("additional_value") or 0)}[key]
        by = {c["key"]: val([x for x in (bal[c["key"]] or []) if x["input_code"] == mat and x["plant_code"] == pl], pick) for c in cols}
        for per in periods:
            rows.append({"measure": said, "material": mat, "plant": pl, "period": per, "v": [None if by[c["key"]] is None else (by[c["key"]] or {}).get(per) for c in cols]})
    for key, said, pick in (("spend", "Spent on material", lambda x: float(x.get("additional_value") or 0)),):
        for per in periods:
            v = []
            for c in cols:
                rows_ = bal[c["key"]]
                v.append(None if rows_ is None else sum(pick(x) for x in rows_ if x["period"] == per))
            rows.append({"measure": said, "material": "every material", "plant": "every plant", "period": per, "v": v})
    return {"cols": cols, "rows": rows, "materials": mats, "plants": plants, "material": mat, "plant": pl}

