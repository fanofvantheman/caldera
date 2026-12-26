"""The acts on a materials plan of one's own that an agent uses as well as a page (ambiguity #426 (d)): starting a plan from
another, keeping a source of the plan's own with its price, typing planned purchases, entering a transfer, putting a bill in
use. Each is one function that checks and does — who prepares the fact at the plant, whether the plan is one the actor may
work in — and returns its checks and whether it was done; the page's route calls it, and so does an agent. The receipt is the
caller's: a page writes one for each act, an agent's run one for the run.

Who may work in a plan (#426 (e)): its owner; or the agent that made it for its owner, on the run that made it, and in no
other plan. Whether the actor is an agent is read from the register of agents (face/reviews.is_agent), never passed."""
from __future__ import annotations

from . import purchasing_plan as W
from . import reads
from .reviews import is_agent

PLAN_FACTS = ("planned_requirement", "purchases_under_contract", "purchases_open_market", "purchase_prices", "material_transfers", "bills_in_use")
TFACT, BFACT = "material_transfers", "bills_in_use"


def may_work(actor: str, p: dict | None, run: str | None = None) -> dict:
    """A plan the actor may work in: the owner's, or the agent's that made it for the owner on this run (#426 (e))."""
    if not p:
        return {"check": "a plan of yours", "ok": False, "says": "no plan of yours is chosen"}
    if is_agent(actor):
        ok = p.get("made_by") == actor and bool(run) and p.get("run") == run
        return {"check": "a plan the agent made", "ok": ok, "says": f"{p['name']}, made by {actor} on this run" if ok
                else f"{p['name']} is not a plan {actor} made on this run — an agent works only in the plans it made"}
    ok = p.get("owner") == actor
    return {"check": "a plan of yours", "ok": ok, "says": p["name"] if ok else f"{p['name']} is not yours"}


def start(actor: str, owner: str, name: str, source: str, plants: list[str], start_from: str | None,
          run: str | None = None) -> tuple[list[dict], bool, dict | None]:
    """A new plan for `owner`, its consumption from the IBP plan `source`, started from another of the owner's plans or from
    nothing. Made by an agent, it says so and which run made it; it is the owner's all the same (#426 (e))."""
    c = reads.entering(actor, PLAN_FACTS)
    src = W.plan(start_from) if start_from and start_from != W.SEED else None
    checks = [c, {"check": "a name", "ok": bool(name), "says": name or "a plan has a name"},
              {"check": "a plant", "ok": bool(plants), "says": ", ".join(plants) if plants else "a plan buys for a plant"}]
    if start_from and start_from != W.SEED:
        checks.append({"check": "started from a plan of the owner's", "ok": bool(src) and src.get("owner") == owner,
                       "says": src["name"] if src and src.get("owner") == owner else "not a plan of the owner's"})
    if is_agent(actor):
        checks.append({"check": "for whoever invoked it", "ok": bool(run) and owner != actor, "says": f"for {owner}" if run else "an agent makes a plan only when invoked"})
    elif owner != actor:
        checks.append({"check": "a plan of yours", "ok": False, "says": "a person makes plans of their own"})
    if not all(x["ok"] for x in checks):
        return checks, False, None
    try:
        p = W.make(owner, name, source, plants, start_from or None)
    except ValueError as e:
        return checks + [{"check": "made", "ok": False, "says": str(e)}], False, None
    if is_agent(actor):
        p.update({"made_by": actor, "run": run})
        W._save_plan(p)
    return checks, True, p


def keep_source(actor: str, p: dict | None, plant: str, fact: str, row: dict, run: str | None = None) -> tuple[list[dict], bool]:
    """A source of the plan's own held in it, with its price (#298 (e)): typed by whoever prepares `fact` at the plant."""
    may = reads.may_enter(actor, fact, plant)
    checks = [may_work(actor, p, run),
              {"check": "who prepares it at the plant", "ok": may, "says": f"{actor} prepares {fact.replace('_', ' ')} at {plant}" if may
               else f"typed by whoever prepares {fact.replace('_', ' ')} at {plant} — {actor} does not"}]
    if not all(x["ok"] for x in checks):
        return checks, False
    W.keep_source(p["id"], row, actor)
    return checks, True


def keep_purchases(actor: str, p: dict | None, plant: str, facts: tuple[str, ...], cells: dict, bad: list[str] | None = None,
                   run: str | None = None) -> tuple[list[dict], bool]:
    """Planned purchases typed in the plan (#298 (b)): {(material, plant, source, period): quantity or None}. `bad` — what the
    caller found wrong with the cells as typed."""
    bad = bad or []
    checks = [reads.entering(actor, facts, plant), may_work(actor, p, run),
              {"check": "a quantity on an open source", "ok": bool(cells) and not bad,
               "says": "; ".join(bad) if bad else (f"{len(cells)} cell{'s' if len(cells) != 1 else ''}" if cells else "nothing typed differs from what was shown")}]
    if not all(x["ok"] for x in checks):
        return checks, False
    W.set_purchases(p["id"], cells, {}, actor)
    return checks, True


def set_transfers(actor: str, p: dict | None, material: str, plant: str, other: str, moved: dict, bad: list[str] | None = None,
                  run: str | None = None) -> tuple[list[dict], bool]:
    """Transfers typed as a plant's net with the one other plant (#281): {(material, plant, other, period): net}. Typed by
    whoever prepares transfers at both plants, and only where both hold the material in the plan."""
    bad = bad or []
    scope = reads.prepares(actor, TFACT)
    both = bool(scope) and ("ALL" in scope or {plant, other} <= scope)
    there = bool(p) and W.applies(p, {"input_code": material, "from_plant": other, "to_plant": plant})
    checks = [{"check": "who prepares transfers at both plants", "ok": both, "says": "yours to type" if both else "typed by someone whose roles prepare transfers at both plants"},
              may_work(actor, p, run),
              {"check": "both plants hold it in the plan", "ok": there or not p, "says": f"{material} at {plant} and {other}" if there else f"{material} is not held at both {plant} and {other} in this plan"},
              {"check": "a transfer typed", "ok": bool(moved) and not bad, "says": "; ".join(bad) if bad else f"{len(moved)} period{'s' if len(moved) != 1 else ''}" if moved else "nothing differs"}]
    if not all(x["ok"] for x in checks):
        return checks, False
    W.set_net(p["id"], moved, actor)
    return checks, True


def hold_bills(actor: str, p: dict | None, picked: list[tuple[str, str, str]], start: str, end: str, reason: str,
               run: str | None = None) -> tuple[list[dict], bool]:
    """Other bills held in use for products at a plant from one period to another (#289, #293): picked — (product, plant, bill)."""
    scope = reads.prepares(actor, BFACT)
    owner = reads.fact_preparer(BFACT) or {}
    alts = {(a["parent_material"], a["plant_code"], a["bill_code"]) for a in W.alternates(p)} if p else set()
    ps = W.periods(p)["plan"] if p else []
    bad = [f"{m} at {pl} on {bc}: not another bill of the product at the plant in this plan's bills" for m, pl, bc in picked if (m, pl, bc) not in alts]
    away = sorted({pl for _, pl, _ in picked if not (scope and ("ALL" in scope or pl in scope))})
    one = len({(m, pl) for m, pl, _ in picked}) == len(picked)
    checks = [{"check": "who chooses the bill in use", "ok": bool(scope) and not away,
               "says": (f"{actor} prepares bills in use" if scope else f"chosen by {owner.get('type_name') or 'nobody yet'} — set under Admin → Planning roles")
                       + (f"; not at {', '.join(away)}" if away else "")},
              may_work(actor, p, run),
              {"check": "products on another bill", "ok": bool(picked) and not bad, "says": "; ".join(bad) if bad else f"{len(picked)} product{'s' if len(picked) != 1 else ''}" if picked else "no product chosen"},
              {"check": "periods of the plan", "ok": start in ps and end in ps and start <= end, "says": f"{start} to {end}" if start in ps and end in ps and start <= end else "a from and a to among the plan's periods, in order"},
              {"check": "one bill a product and plant", "ok": one, "says": "each product once" if one else "a product chosen on two bills at once"}]
    if not all(x["ok"] for x in checks):
        return checks, False
    groups: dict = {}
    for m, pl, bc in picked:
        groups.setdefault((pl, bc), []).append(m)
    for (pl, bc), group in groups.items():
        W.hold_bill(p["id"], group, pl, start, end, bc, reason, actor)
    return checks, True
