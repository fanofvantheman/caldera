"""The acts on a materials plan of one's own that an agent uses as well as a page (ambiguity #426 (d)): starting a plan from
another, keeping a source of the plan's own with its price, typing planned purchases, entering a transfer, putting a bill in
use. Each is one function that checks and does — who prepares the fact at the plant, whether the plan is one the actor may
work in — and returns its checks and whether it was done; the page's route calls it, and so does an agent. The receipt is the
caller's: a page writes one for each act, an agent's run one for the run.

Who may work in a plan (#426 (e)): its owner; or the agent that made it for its owner, on the run that made it, and in no
other plan. Whether the actor is an agent is read from the register of agents (face/reviews.is_agent), never passed. A
branch (#430 (b)) is worked by its agent alone: its owner reads it, adopts a step from it, or forks it as a scenario of their own.

The acts on the person's side of the plan (#431, #432) are here too: fork, swap, remove and remove all.

Who may enter a fact (#449 (a), #450 (a)) is asked in one place, `entering`: in a plan of one's own — My plan, a scenario —
whether the plan is one the actor may work in, whoever prepares the fact; in an option — a branch — whether its holder reads
the plan asked on, and the step is marked another role's where the plan's role does not own the fact there (`whose`); with no
plan of one's own, who prepares the fact at the plant. Only the push is held to the owner: a push sends what its sender owns.
A page asks the same (`opens`) and keeps no check of its own.

Each act that does is one step of the plan's History (#430 (c)), kept with the act and what it was asked with, so that a step
of a branch can be adopted — made again, by the person, in the plan asked on, through the same act (`adopt`) — and a step
taken out of a person's own plan (`take_out`)."""
from __future__ import annotations

from chassis.warehouse import q

from . import purchasing_plan as W
from . import reads
from .reviews import is_agent

PLAN_FACTS = ("planned_requirement", "purchases_under_contract", "purchases_open_market", "purchase_prices", "material_transfers", "bills_in_use")
TFACT, BFACT = "material_transfers", "bills_in_use"


WHOSE_CHECKS = ("who prepares it", "who prepares it at the plant", "who prepares transfers at both plants", "who chooses the bill in use")


def own_plan(actor: str, p: dict | None) -> bool:
    """A plan of one's own the actor works in: My plan or a scenario they may work in — not an option (#450 (a))."""
    return bool(p) and not p.get("branch_of") and may_work(actor, p)["ok"]


def entering(actor: str, p: dict | None, facts: str | tuple[str, ...], sites: tuple = (None,), check: str = "who prepares it") -> dict:
    """Which check an act that enters a fact meets, written once (#449 (a), #450 (a)). In a plan of one's own — My plan, a
    scenario — the fact may be entered whoever prepares it: what is asked is whether the plan is the actor's to work in. In an
    option — a branch — whether the plan is read, the plan asked on being its holder's, and what that plan carries its holder
    reads; an agent is held to what its holder may read and to no less (#449 (c)). Only with no plan of one's own to work in,
    who prepares the fact at each site (DEC-20261208-01 point 4; #297). Nothing enters a no member by entry (#417 (c))."""
    facts = (facts,) if isinstance(facts, str) else tuple(dict.fromkeys(facts))
    if own_plan(actor, p):
        from . import conform
        g = conform.check_entry(facts)
        if not g["ok"]:
            return g
        return {"check": check, "ok": True, "says": f"{p['name']}: a plan of yours — entered whoever prepares it; only the push is held to the owner"}
    if p and p.get("branch_of"):
        asked = W.plan(p["branch_of"])
        ok = bool(asked) and W.may_open(p.get("owner"), asked)
        if ok:
            from . import conform
            g = conform.check_entry(facts)              # nothing enters a no member by entry (#417 (c)), in an option as anywhere
            if not g["ok"]:
                return g
        return {"check": "entered in an option", "ok": ok,
                "says": f"an option of {asked['name']}: entered whoever prepares it — only the push is held to the owner" if ok
                else "an option is worked in freely only by the holder of the plan it is a branch of, and their agent"}
    for site in sites:
        c = reads.entering(actor, facts, site)
        if not c["ok"]:
            return {**c, "check": check}
    return {**c, "check": check}


def opens(actor: str, p: dict | None, fact: str, site: str | None = None) -> bool:
    """Whether a page opens a fact's cells to the actor in a plan: the act's own check, asked and nothing added (#450 (b))."""
    return bool(entering(actor, p, fact, (site,))["ok"])


def whose(p: dict | None, fact: str, place: str | None) -> dict:
    """Whose a fact at a place is to push, read from the role of the plan asked on (#449 (b), #445 (b)): {mine, role, people,
    said} — *this plan's role*, or the role that prepares it there and who holds it. The same person's other role is another
    role's; the agent's own assignment decides nothing."""
    from . import levers
    base = (W.plan(p["branch_of"]) or p) if p and p.get("branch_of") else p
    role = W.role_of(base)[0] if base else None
    pieces = set(levers._read(("role_pieces", role), lambda: W.role_pieces(role))) if role else set()
    if (fact, place or "") in pieces or (fact, "") in pieces:
        return {"mine": True, "role": W.role_name(role), "people": "", "said": "this plan's role"}
    o = (levers._owners(fact, place or "") or [{}])[0]
    name = o.get("role_name") or "nobody yet"
    return {"mine": False, "role": name, "role_no": o.get("role_no"), "people": o.get("people") or "",
            "said": name + (f" ({o['people']})" if o.get("people") else "")}


def _others(p: dict | None, touched: list[tuple[str, str]]) -> list[dict]:
    """The facts and places a step enters that are another role's to push, with whose (#449 (b))."""
    out = []
    for fact, place in dict.fromkeys(touched):
        w = whose(p, fact, place)
        if not w["mine"]:
            out.append({"fact": fact, "place": place or "", "role": w["role"], "people": w["people"]})
    return out


def may_work(actor: str, p: dict | None, run: str | None = None) -> dict:
    """A plan the actor may work in: the owner's, or the agent's that made it for the owner on this run (#426 (e)); a branch,
    only the agent's that made it, on that run (#430 (b))."""
    if not p:
        return {"check": "a plan of yours", "ok": False, "says": "no plan of yours is chosen"}
    if p.get("branch_of") and not is_agent(actor):
        return {"check": "a plan of yours", "ok": False,
                "says": f"{p['name']} is a branch the agent made — it is read, not typed in: adopt a step from it, or fork it as a scenario of your own"}
    if is_agent(actor):
        ok = p.get("made_by") == actor and bool(run) and p.get("run") == run
        return {"check": "a plan the agent made", "ok": ok, "says": f"{p['name']}, made by {actor} on this run" if ok
                else f"{p['name']} is not a plan {actor} made on this run — an agent works only in the plans it made"}
    ok = W.may_open(actor, p)                          # its keeper; a role's My plan, every holder of the role (#445 (e))
    return {"check": "a plan of yours", "ok": ok, "says": p["name"] if ok else
            (f"{p['name']} is a scenario of {p['owner']}'s now" if W.until(None, p["id"]) else f"{p['name']} is not yours")}


def start(actor: str, owner: str, name: str, source: str, plants: list[str], start_from: str | None,
          run: str | None = None, role: str | None = None) -> tuple[list[dict], bool, dict | None]:
    """A new plan for `owner`, its consumption from the IBP plan `source`, started from another of the owner's plans or from
    nothing. Made by an agent, it says so and which run made it; it is the owner's all the same (#426 (e))."""
    c = reads.entering(actor, PLAN_FACTS)
    src = W.plan(start_from) if start_from and start_from != W.SEED else None
    checks = [c, {"check": "a name", "ok": bool(name), "says": name or "a plan has a name"},
              {"check": "a plant", "ok": bool(plants), "says": ", ".join(plants) if plants else "a plan buys for a plant"}]
    if start_from and start_from != W.SEED:
        checks.append({"check": "started from a plan of the owner's", "ok": W.may_open(owner, src),
                       "says": src["name"] if W.may_open(owner, src) else "not a plan of the owner's"})
    held = W.mat_roles(owner)                           # the plan's role, named as it is made (#445 (c))
    if not role and len(held) == 1:
        role = held[0]["role"]
    if held:
        ok = any(r["role"] == role for r in held)
        checks.append({"check": "a role of the owner's", "ok": ok, "says": W.role_name(role) if ok else
                       f"choose which of {' or '.join(r['name'] for r in held)} the plan is of"})
    if src and role and not W.role_side(role)["my_plan"]:       # a role's plan is made once; another plan is where a scenario begins (#473 (h))
        checks.append({"check": "a scenario", "ok": False, "says": f"{W.role_name(role)} has no My plan yet: it is made from the main plan — start from another plan for a scenario"})
    if is_agent(actor):
        checks.append({"check": "for whoever invoked it", "ok": bool(run) and owner != actor, "says": f"for {owner}" if run else "an agent makes a plan only when invoked"})
    elif owner != actor:
        checks.append({"check": "a plan of yours", "ok": False, "says": "a person makes plans of their own"})
    if not all(x["ok"] for x in checks):
        return checks, False, None
    if not is_agent(actor):
        W.pin_role(role)                                # the role's My plan as read, written before a plan is made (#431 (c), #445)
    try:
        p = W.make(owner, name, source, plants, start_from or None, role)
    except ValueError as e:
        return checks + [{"check": "made", "ok": False, "says": str(e)}], False, None
    if is_agent(actor):
        p.update({"made_by": actor, "run": run})
        W._save_plan(p)
    return checks, True, p


def pull_across(actor: str, p: dict | None, seen: str | None = None) -> tuple[list[dict], bool, dict | None]:
    """The pull that crosses a roll (#473): My plan or a scenario moved whole onto the plan the main side is on. It asks first
    where entries would be left behind: `seen` is how many the actor was shown, and the act is refused, naming none as gone,
    until they have been. One act: what was taken, what was left behind, and the plan now stood on."""
    v = W.rolled_to(p)
    left = W.left_behind(p, v) if v else []
    checks = [{**may_work(actor, p), "check": "a plan of yours"},
              {"check": "the main plan has rolled", "ok": bool(v), "says": f"to {W.plan_name(v['version_id'])}, from {W.plan_name(W.stands_on(p))}" if v
               else "the plan stands on the plan the main side is on, or is a branch — a pull is by dependency"},
              {"check": "a person's act", "ok": not is_agent(actor), "says": "pulled by whoever works the plan"},
              {"check": "what it leaves behind, seen first", "ok": not left or str(seen or "") == str(len(left)),
               "says": "nothing" if not left else f"{len(left)} entr{'ies' if len(left) != 1 else 'y'} — read them on My plan, then pull" if str(seen or "") != str(len(left))
               else f"{len(left)} entr{'ies' if len(left) != 1 else 'y'}"}]
    if not all(c["ok"] for c in checks):
        return checks, False, None
    try:
        r = W.pull_across(p, actor)
    except ValueError as e:
        return checks + [{"check": "pulled", "ok": False, "says": str(e)}], False, None
    checks.append({"check": "taken", "ok": True, "says": f"each place's consumption, the structures and the actuals to {r['now'][0]}, planned through {r['now'][1]}"})
    checks += [{"check": "another role's figures", "ok": True, "says": t["says"]} for t in r["took"]]
    checks += [{"check": "left behind", "ok": True, "flag": True,
                "says": f"{x['fact']} at {x['place']} in {x['period']}: {x['material']}" + (f", {x['quantity']:,.0f}" if x["quantity"] is not None else "") + f" — {x['why']}"} for x in r["left"]]
    checks.append({"check": "now stands on", "ok": True, "says": r["to_name"]})
    return checks, True, r


def branch(actor: str, owner: str, asked: dict | None, name: str, run: str | None) -> tuple[list[dict], bool, dict | None]:
    """A response made as a branch of the plan asked on (#430 (a)): an agent, invoked by the plan's owner, forks it whole."""
    checks = [reads.entering(actor, PLAN_FACTS),
              {"check": "asked on a plan of the owner's", "ok": W.may_open(owner, asked) and not asked.get("branch_of"),
               "says": asked["name"] if W.may_open(owner, asked) and not asked.get("branch_of") else "a branch is made of a plan of the owner's own"},
              {"check": "for whoever invoked it", "ok": is_agent(actor) and bool(run) and owner != actor,
               "says": f"for {owner}" if is_agent(actor) and run else "an agent makes a branch only when invoked"}]
    if not all(x["ok"] for x in checks):
        return checks, False, None
    from . import questions
    point = (questions.one(run) or {}).get("point") if run else None      # every branch of a run forked from the question's point (#444 (h))
    return checks, True, W.fork(asked, owner, name, actor, run, at=point)


def fork(actor: str, src: dict | None, name: str, held: str | None = None) -> tuple[list[dict], bool, dict | None]:
    """A scenario of the person's own, forked whole from My plan, a scenario or a branch (#431 (d)): every row it holds and
    the same copies, none of its pushes and none of its steps — asked with a name and nothing else, and free from then on.
    With `held`, the plan as it stood before a colleague's swap (#445 (f)): offered to every other holder of the role while
    the role's record holds it, forked from that state."""
    if held:
        role = W.role_of(src)[0] if src else None
        h = W.role_side(role).get("held") or {}
        mark = W.swap_mark(actor, W.plan(W.role_side(role)["my_plan"]) or {}) if role else None
        ok = bool(src) and h.get("plan") == src["id"] and h.get("state") == held and bool(mark) and any(r["role"] == role for r in W.mat_roles(actor))
        checks = [reads.entering(actor, PLAN_FACTS),
                  {"check": "the plan as it stood before a colleague's swap", "ok": ok and not is_agent(actor),
                   "says": f"{src['name']} as it stood before {h.get('by')} swapped it out" if ok else "no plan held from before a colleague's swap"},
                  {"check": "a name", "ok": bool(name), "says": name or "a scenario has a name"}]
        if not all(x["ok"] for x in checks):
            return checks, False, None
        W.pin_role(role)
        p = W.fork(src, actor, name, at=held)
        checks.append({"check": "forked", "ok": True, "says": f"{name}: {src['name']} as it stood before the swap — a scenario of yours"})
        return checks, True, p
    checks = [reads.entering(actor, PLAN_FACTS),
              {"check": "a plan of yours", "ok": W.may_open(actor, src) and not is_agent(actor),
               "says": src["name"] if W.may_open(actor, src) else "a person forks a plan they keep"},
              {"check": "a name", "ok": bool(name), "says": name or "a scenario has a name"}]
    if not all(x["ok"] for x in checks):
        return checks, False, None
    W.pin_role(W.role_of(src)[0])                       # a fork keeps the role of what it was forked from (#445 (c))
    p = W.fork(src, actor, name)
    checks.append({"check": "forked", "ok": True,
                   "says": f"{name}: every row of {src['name']} and the same copies, none of its pushes and none of its steps — a scenario of yours"})
    return checks, True, p


def swap(actor: str, p: dict | None) -> tuple[list[dict], bool]:
    """A scenario of the person's named My plan; the plan it replaces becomes a scenario (#431 (e)). One act, one receipt, one
    entry in the person's record. Refused on a branch and on a plan of another's."""
    role = W.role_of(p)[0] if p else None              # a scenario of that role named the role's My plan (#445 (f))
    s = W.role_side(role)
    was = W.plan(s["my_plan"])
    holds = any(r["role"] == role for r in W.mat_roles(actor))
    ok = bool(p) and p.get("owner") == actor and not p.get("branch_of") and s["my_plan"] != p["id"] and holds
    checks = [reads.entering(actor, PLAN_FACTS),
              {"check": "a scenario of yours", "ok": ok and not is_agent(actor),
               "says": "no plan chosen" if not p else f"{p['name']} is not yours" if p.get("owner") != actor
               else f"{p['name']} is a branch — fork it as a scenario of your own, and swap that in" if p.get("branch_of")
               else f"{p['name']} is My plan already" if s["my_plan"] == p["id"]
               else f"{p['name']} is a plan of {W.role_name(role)}, a role you do not hold" if not holds else f"{p['name']}, a scenario of yours"}]
    if not all(x["ok"] for x in checks):
        return checks, False
    W.swap_in(actor, p)
    checks.append({"check": "swapped", "ok": True, "says": f"{p['name']} is My plan for {W.role_name(role)}" + (f"; {was['name']} is a scenario of yours" if was else "")})
    return checks, True


def remove(actor: str, p: dict | None) -> tuple[list[dict], bool]:
    """A scenario or a branch of the person's removed outright, never My plan (#432 (a), (b)): a scenario takes the branches
    asked on it with it. One act, one receipt, a line for each plan that went. Nothing brings it back."""
    mine = W.is_my_plan(p)
    ok = bool(p) and p.get("owner") == actor and not mine
    checks = [reads.entering(actor, PLAN_FACTS),
              {"check": "a scenario or a branch of yours", "ok": ok and not is_agent(actor),
               "says": "no plan chosen" if not p else f"{p['name']} is not yours" if p.get("owner") != actor
               else f"{p['name']} is My plan — it is not removed: swap another in first" if mine
               else f"{p['name']}, a {W.kind_of(p).lower()} of yours"}]
    if not all(x["ok"] for x in checks):
        return checks, False
    gone = W.remove_plan(actor, p)
    checks += [_gone(g) for g in gone]
    return checks, True


def remove_all(actor: str) -> tuple[list[dict], bool]:
    """Every scenario and every branch the person keeps removed — the branches of My plan too — and My plan left as it stands,
    with its History (#432 (e)). One act, one receipt, a line for each plan removed."""
    mps = W.my_plans_of(actor)
    gone = [p for p in W.plans(actor, branches=True) if p["owner"] == actor and not W.is_my_plan(p)]
    checks = [reads.entering(actor, PLAN_FACTS),
              {"check": "My plan stays", "ok": bool(mps) and not is_agent(actor),
               "says": f"{' and '.join(x['name'] for x in mps)} stay{'s' if len(mps) == 1 else ''} as {'it stands' if len(mps) == 1 else 'they stand'}, with {'its' if len(mps) == 1 else 'their'} History" if mps else "you keep no plan"},
              {"check": "something to remove", "ok": bool(gone), "says": f"{len(gone)} plan{'s' if len(gone) != 1 else ''}" if gone else "no scenario or branch of yours"}]
    if not all(x["ok"] for x in checks):
        return checks, False
    for p in sorted(gone, key=lambda x: bool(x.get("branch_of"))):      # the scenarios first, each taking its branches with it
        if W.plan(p["id"]):
            checks += [_gone(g) for g in W.remove_plan(actor, p)]
    return checks, True


def _gone(g: dict) -> dict:
    return {"check": f"removed — {g['kind'].lower()}", "ok": True,
            "says": f"{g['name']}: {g['entries']} entr{'ies' if g['entries'] != 1 else 'y'}, {g['steps']} step{'s' if g['steps'] != 1 else ''}"}


def keep_source(actor: str, p: dict | None, plant: str, fact: str, row: dict, run: str | None = None) -> tuple[list[dict], bool]:
    """A source of the plan's own held in it, with its price (#298 (e)): typed by whoever prepares `fact` at the plant."""
    checks = [may_work(actor, p, run), entering(actor, p, fact, (plant,), "who prepares it at the plant")]
    if not all(x["ok"] for x in checks):
        return checks, False
    with _step(actor, p, run, "keep_source", f"source kept: {row.get('contract_name') or row.get('contract_code')} for {row.get('input_code')} at {plant}"
               + (f", at {float(row['price']):,.2f}" if str(row.get("price") or "").strip() else ""), {"plant": plant, "fact": fact, "row": row}, [(fact, plant)]):
        W.keep_source(p["id"], row, actor)
    return checks, True


def keep_purchases(actor: str, p: dict | None, plant: str, facts: tuple[str, ...], cells: dict, bad: list[str] | None = None,
                   run: str | None = None) -> tuple[list[dict], bool]:
    """Planned purchases typed in the plan (#298 (b)): {(material, plant, source, period): quantity or None}. `bad` — what the
    caller found wrong with the cells as typed."""
    bad = bad or []
    checks = [entering(actor, p, facts, (plant,)), may_work(actor, p, run), buyable(p, cells), open_periods(p, cells),
              {"check": "a quantity on an open source", "ok": bool(cells) and not bad,
               "says": "; ".join(bad) if bad else (f"{len(cells)} cell{'s' if len(cells) != 1 else ''}" if cells else "nothing typed differs from what was shown")}]
    if not all(x["ok"] for x in checks):
        return checks, False
    tonnes = sum(v for v in cells.values() if v)
    with _step(actor, p, run, "keep_purchases", f"planned purchases: {len(cells)} cell{'s' if len(cells) != 1 else ''} at {plant}"
               + (f", {tonnes:,.0f} in all" if tonnes else ""), {"plant": plant, "facts": list(facts), "cells": [[*k, v] for k, v in cells.items()]},
               [(_purchase_fact(p, k[2], facts), k[1]) for k in cells]):
        W.set_purchases(p["id"], cells, {}, actor)
    return checks, True


def lead_shut():
    """Whether a period is inside a source's lead time, by the send's own test (ambiguity #399 (f)): the day to place by on or
    before the day the main plan stands at. With no main plan to measure from, the count from the plan's first period."""
    from . import supply_requests as SR
    pos = SR._position(SR.working_scenario())
    cal = SR._periods() if pos else None

    def shut(period: str, lead: int, i: int) -> bool:
        if not pos:
            return i < lead
        by = SR.place_by(period, lead, cal)
        return bool(by) and by <= pos
    return shut


def open_periods(p: dict | None, cells: dict) -> dict:
    """Whether each purchase falls in a period its source is open in, written here once for a page and an agent alike (moved
    from the Material balance, as #430 (g) moved the source check): out of the material's season nothing can be bought, and
    inside the source's lead time a figure may be emptied, not typed. A cell emptied asks nothing; a source the balance does
    not show is `buyable`'s to refuse."""
    typed = {k: x for k, x in cells.items() if x is not None}
    if not p or not typed:
        return {"check": "a period the source is open in", "ok": True, "says": "nothing typed to buy"}
    at: dict = {}
    for r in W.balance(p):
        at.setdefault((r["input_code"], r["plant_code"]), {})[r["period"]] = r
    late, bad = lead_shut(), []
    label = lambda x: (x or "").replace("P", " P", 1)
    for (m, pl, src, period), x in sorted(typed.items()):
        rows = at.get((m, pl)) or {}
        s_ = next((s for s in (rows.get(period) or {}).get("sources") or [] if s["contract_code"] == src), None)
        if not s_:
            continue
        name = s_.get("contract_name") or src
        if s_.get("closed"):
            bad.append(f"{name} in {label(period)}: out of season — nothing can be bought")
            continue
        try:
            lead = int(float(s_.get("lead_periods") or 0))
        except (TypeError, ValueError):
            lead = 0
        if late(period, lead, sorted(rows).index(period)):
            bad.append(f"{name} in {label(period)}: inside its lead time of {lead} period{'s' if lead != 1 else ''} — a figure there may be emptied, not typed")
    return {"check": "a period the source is open in", "ok": not bad,
            "says": "; ".join(bad) if bad else "every purchase in a period its source is open"}


def buyable(p: dict | None, cells: dict) -> dict:
    """Whether each purchase is on a source the plan can buy from (#430 (g), moved here from the page): one of the plan's own
    sources for the material at the plant, or a source the register holds for it there. A cell emptied asks nothing. The
    sources wanted are carried (`wants`), so a caller can say which row is missing."""
    if not p:
        return {"check": "a source the plan buys from", "ok": True, "says": "no plan", "wants": []}
    own = {r["contract_code"]: r for r in W.own_sources(p["id"])}
    reg = W.register_sources()
    try:
        lines = {(r["contract_code"], r["plant_code"]) for r in q("select contract_code, plant_code from dims.supply_contract_line")}
    except Exception:                      # noqa: BLE001 — a warehouse not yet rebuilt with sources
        lines = set()
    wants = []
    for (m, pl, src, per), x in cells.items():
        if x is None:
            continue
        o = own.get(src)
        if o and o.get("input_code") == m and pl in str(o.get("plants") or "").split(";") + str(o.get("plants") or "").split(","):
            continue
        r = reg.get(src)
        if r and r.get("input_code") == m and (src, pl) in lines:
            continue
        wants.append((src, m, pl))
    wants = sorted(set(wants))
    return {"check": "a source the plan buys from", "ok": not wants, "wants": wants,
            "says": "; ".join(f"{src} is not a source of {m} at {pl} in this plan" for src, m, pl in wants) if wants else "every source is the plan's"}


def set_transfers(actor: str, p: dict | None, material: str, plant: str, other: str, moved: dict, bad: list[str] | None = None,
                  run: str | None = None) -> tuple[list[dict], bool]:
    """Transfers typed as a plant's net with the one other plant (#281): {(material, plant, other, period): net}. Typed by
    whoever prepares transfers at both plants, and only where both hold the material in the plan."""
    bad = bad or []
    there = bool(p) and W.applies(p, {"input_code": material, "from_plant": other, "to_plant": plant})
    checks = [entering(actor, p, TFACT, (plant, other), "who prepares transfers at both plants"),
              may_work(actor, p, run),
              {"check": "both plants hold it in the plan", "ok": there or not p, "says": f"{material} at {plant} and {other}" if there else f"{material} is not held at both {plant} and {other} in this plan"},
              {"check": "a transfer typed", "ok": bool(moved) and not bad, "says": "; ".join(bad) if bad else f"{len(moved)} period{'s' if len(moved) != 1 else ''}" if moved else "nothing differs"}]
    if not all(x["ok"] for x in checks):
        return checks, False
    with _step(actor, p, run, "set_transfers", f"transfers of {material} between {other} and {plant}: {len(moved)} period{'s' if len(moved) != 1 else ''}",
               {"material": material, "plant": plant, "other": other, "moved": [[*k, v] for k, v in moved.items()]}, [(TFACT, plant), (TFACT, other)]):
        W.set_net(p["id"], moved, actor)
    return checks, True


def hold_bills(actor: str, p: dict | None, picked: list[tuple[str, str, str]], start: str, end: str, reason: str,
               run: str | None = None) -> tuple[list[dict], bool]:
    """Other bills held in use for products at a plant from one period to another (#289, #293): picked — (product, plant, bill)."""
    alts = {(a["parent_material"], a["plant_code"], a["bill_code"]) for a in W.alternates(p)} if p else set()
    ps = W.periods(p)["plan"] if p else []
    bad = [f"{m} at {pl} on {bc}: not another bill of the product at the plant in this plan's bills" for m, pl, bc in picked if (m, pl, bc) not in alts]
    one = len({(m, pl) for m, pl, _ in picked}) == len(picked)
    checks = [entering(actor, p, BFACT, tuple(sorted({pl for _, pl, _ in picked})) or (None,), "who chooses the bill in use"),
              may_work(actor, p, run),
              {"check": "products on another bill", "ok": bool(picked) and not bad, "says": "; ".join(bad) if bad else f"{len(picked)} product{'s' if len(picked) != 1 else ''}" if picked else "no product chosen"},
              {"check": "periods of the plan", "ok": start in ps and end in ps and start <= end, "says": f"{start} to {end}" if start in ps and end in ps and start <= end else "a from and a to among the plan's periods, in order"},
              {"check": "one bill a product and plant", "ok": one, "says": "each product once" if one else "a product chosen on two bills at once"}]
    if not all(x["ok"] for x in checks):
        return checks, False
    groups: dict = {}
    for m, pl, bc in picked:
        groups.setdefault((pl, bc), []).append(m)
    with _step(actor, p, run, "hold_bills", f"{len(picked)} product{'s' if len(picked) != 1 else ''} on {', '.join(sorted({bc for _, _, bc in picked}))} "
               f"at {', '.join(sorted({pl for _, pl, _ in picked}))}, {start} to {end}",
               {"picked": [list(x) for x in picked], "start": start, "end": end, "reason": reason}, [(BFACT, pl) for _, pl, _ in picked]):
        for (pl, bc), group in groups.items():
            W.hold_bill(p["id"], group, pl, start, end, bc, reason, actor)
    return checks, True


def _step(actor: str, p: dict, run: str | None, act: str, says: str, asked: dict, touched: list[tuple[str, str]] = ()):
    """The act's one step in the plan's History, with what it was asked with (#430 (c)); an agent's in its own branch on its run.
    In an option, a step on a fact the plan's role does not own there is marked another role's as it is made, with whose
    (#449 (b))."""
    others = _others(p, list(touched)) if p and p.get("branch_of") else []
    return W.step(p["id"], actor, act, says, asked, writer=(actor, run) if is_agent(actor) else None, others=others or None)


def _purchase_fact(p: dict | None, src: str, facts: tuple[str, ...]) -> str:
    """The fact a purchase on a source is: under contract or on the open market, by the source (`W._receipt_fact`)."""
    if len(facts) == 1:
        return facts[0]
    return W._receipt_fact({"source_code": src}, W.register_sources())


def redo(actor: str, p: dict, act: str, asked: dict) -> tuple[list[dict], bool]:
    """The act that made a step made again, with what it was asked with, by `actor` in `p` — through the same checked act."""
    a = asked or {}
    if act == "keep_source":
        return keep_source(actor, p, a.get("plant", ""), a.get("fact", ""), a.get("row") or {})
    if act == "keep_purchases":
        return keep_purchases(actor, p, a.get("plant", ""), tuple(a.get("facts") or ()), {tuple(c[:4]): c[4] for c in a.get("cells") or []})
    if act == "set_transfers":
        return set_transfers(actor, p, a.get("material", ""), a.get("plant", ""), a.get("other", ""), {tuple(c[:4]): c[4] for c in a.get("moved") or []})
    if act == "hold_bills":
        return hold_bills(actor, p, [tuple(x) for x in a.get("picked") or []], a.get("start", ""), a.get("end", ""), a.get("reason", ""))
    return [{"check": "an act that can be made again", "ok": False, "says": f"{act or 'this step'} is not an act that can be adopted"}], False


def adopt(who: str, branch: dict | None, sid: str, question: dict | None, together: str | None = None) -> tuple[list[dict], bool]:
    """A step of a branch adopted (#430 (f), (g)): the act that made it made again, with what it was asked with, in the plan
    asked on, by the person — so what is asked is the person's own, and whatever the act refuses is refused with its
    reason; a step on another role's fact is adopted like any other (#450 (d)). The step it makes says it was adopted: the agent, the question, the branch and which of its steps. The branch is
    not changed. A step adopted and still standing is not adopted twice."""
    asked = W.plan(branch["branch_of"]) if branch else None
    st = next((x for x in W.history(branch["id"])["steps"] if x["id"] == sid), None) if branch else None
    twice = bool(asked) and any(x["adopted"]["step"] == sid for x in W.adopted_from(asked["id"], branch["id"]))
    mine = bool(branch and asked) and branch.get("owner") == who and W.may_open(who, asked)
    checks = [{"check": "a branch of a plan of yours", "ok": mine,          # the plan swapped out by a colleague is theirs now (#445 (g))
               "says": f"{branch['name']}, a branch of {asked['name']}" if mine else
               f"{asked['name']} is a scenario of {asked['owner']}'s now — fork the branch as a scenario of your own" if branch and asked and branch.get("owner") == who
               else "no branch of a plan of yours"},
              {"check": "its question open", "ok": bool(question) and question.get("stands") == "open",
               "says": "open" if question and question.get("stands") == "open" else "a step is adopted while its question is open"},
              {"check": "a step of the branch", "ok": bool(st), "says": W.said(st) if st else "no such step in the branch"},
              {"check": "not adopted already", "ok": not twice, "says": "adopted and still standing in your plan" if twice else "not yet in your plan"}]
    if not all(c["ok"] for c in checks):
        return checks, False
    with W.marked(adopted={"agent": branch.get("made_by"), "question": branch.get("run"), "branch": branch["id"], "branch_name": branch["name"],
                           "step": sid, "step_said": W.said(st), **({"together": together} if together else {})}):
        done_checks, done = redo(who, asked, st.get("act") or "", st.get("asked") or {})
    if not done:                                       # a row an earlier step of the branch wrote, and that does not stand in the plan (#430 (g))
        for c in done_checks:
            if c["ok"] or not c.get("wants"):
                continue
            standing = {x["adopted"]["step"] for x in W.adopted_from(asked["id"], branch["id"])}
            need = [x for x in W.history(branch["id"])["steps"] if x["id"] != sid and x["id"] not in standing
                    and any(ch["file"] == "sources.csv" and ch["key"][0] in {w[0] for w in c["wants"]} for ch in x.get("changes") or [])]
            if need:
                c["says"] += " — adopt first the branch's step that keeps it: " + "; ".join(W.said(x) for x in need)
    return checks + done_checks, done


def adopt_all(who: str, branch: dict | None, question: dict | None) -> tuple[list[dict], bool]:
    """A whole response adopted in one move (ambiguity #438 (i)): each step of the branch not yet adopted and standing, in its
    order, through the checks of a single adoption — each a step of its own in the plan's History, marked as adopted together.
    A step on another role's fact is adopted like any other (#450 (d)); a refusal stops it, saying which and why; those before
    it stand. Taking out stays by the step."""
    asked = W.plan(branch["branch_of"]) if branch else None
    if not (branch and asked):
        return [{"check": "a branch of a plan of yours", "ok": False, "says": "no branch of a plan of yours"}], False
    standing = {x["adopted"]["step"] for x in W.adopted_from(asked["id"], branch["id"])}
    todo = [st for st in W.history(branch["id"])["steps"] if st["id"] not in standing]
    if not todo:
        return [{"check": "a step not yet adopted", "ok": False, "says": f"every step of {branch['name']} is adopted and standing"}], False
    together = f"T-{W._now()}"
    out, n, k = [], 0, 0
    for st in todo:
        k += 1
        checks, done = adopt(who, branch, st["id"], question, together)
        if not done:
            bad = [c for c in checks if not c["ok"]]
            out.append({"check": f"step {k} of {len(todo)} refused", "ok": False,
                        "says": f"{W.said(st)}: " + "; ".join(c["says"] for c in bad) + (f" — the {n} before it stand" if n else "")})
            return out, n > 0
        n += 1
        out.append({"check": f"step {k} of {len(todo)}", "ok": True, "says": W.said(st)})
    return out, True


def take_out(who: str, p: dict | None, sid: str) -> tuple[list[dict], bool, list[str]]:
    """A step taken out of a plan of the person's own, from wherever it sits (#430 (h)): each row it changed put back to what it
    held before, where the row still holds what the step left; a row changed since is left and said. Taking out is a step at
    the head, in words, naming the step it took out. Asked: a plan of the person's own, and of each fact it puts back, who
    prepares it at the plant where the plan is not one of the person's own (#450 (a)). A step that took a copy, and a taking-out,
    are not taken out."""
    st = next((x for x in W.history(p["id"])["steps"] if sid in (x["id"], x.get("was"))), None) if p else None
    rows = [c for c in (st or {}).get("changes") or [] if c["file"] in W.KEYS]
    from . import history as H
    record = bool(st) and st["id"] in H.record(W.chain(p["id"], p))
    copy = any(c["file"] == "reads" for c in (st or {}).get("changes") or [])
    checks = [may_work(who, p), {"check": "a step that stands", "ok": bool(st), "says": W.said(st) if st else "no such step stands in the plan"},
              {"check": "after your last push", "ok": not record, "says": "it is before your last push: what came before a push is record — changed by changing it and pushing again" if record else "after your last push"},
              {"check": "a step that changed rows", "ok": bool(rows) and not copy and not (st or {}).get("took_out"),
               "says": "taking a copy is not taken out" if copy else "a taking-out is not taken out" if (st or {}).get("took_out")
               else f"{len(rows)} row{'s' if len(rows) != 1 else ''}" if rows else "it changed no row"}]
    barred = []
    for c in ([] if own_plan(who, p) else rows):             # in a plan of one's own, whoever prepares it (#450 (a))
        r = c["after"] or c["before"] or {}
        plants = [x for x in (r.get("plant_code"), r.get("to_plant"), r.get("from_plant")) if x] or [x for x in str(r.get("plants") or "").replace(",", ";").split(";") if x]
        for pl in plants or [None]:
            if not reads.entering(who, W.KEPT_FACT.get(c["file"], ()), pl)["ok"]:
                barred.append(f"{W.row_said(c)}{' at ' + pl if pl else ''}")
    checks.append({"check": "who prepares what it puts back", "ok": not barred,
                   "says": "you prepare every row it put in" if not barred else "not yours to put back: " + "; ".join(sorted(set(barred)))})
    if not all(c["ok"] for c in checks):
        return checks, False, []
    with W.step(p["id"], who, "take_out", f"took out: {W.said(st)}", None, took_out={"id": st["id"], "at": st["at"], "says": W.said(st), **({"adopted": st["adopted"]} if st.get("adopted") else {})}):
        n, left = W.put_back(p["id"], st)
    checks.append({"check": "put back", "ok": True, "says": f"{n} row{'s' if n != 1 else ''} put back" + (f"; changed since, left as they stand: {'; '.join(left)}" if left else "")})
    return checks, True, left
