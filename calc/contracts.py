"""A supply contract's position in a plan (ambiguity #285): what the balance draws of it, cycle by cycle, against what it
obliges and entitles. Read from a material balance (`calc.purchases` rows) — a purchasing plan's as typed, or an IBP
plan's as it stands — so the position and the balance cannot disagree.

  cycle                 a continuous contract's is the fiscal year, the periods of it inside the term; a cycle the term
                        covers part of carries that part of the minimum and maximum. A seasonal contract's is the
                        material's intake window in each year
  drawn                 what every plant the contract delivers to receives of the material in a period of the cycle: the
                        scheduled call-off (the balance's contracted receipts) and the additional receipts alike
  before the plan       the periods of a cycle before the plan opens, taken as called off to schedule — a stand-in for
                        the ERP's cumulative call-off at the actuals cutoff
  cumulative            before the plan + drawn to the period, carried like a closing
  obligation            what is still to take to reach the minimum; right — what may still be taken up to the maximum
  marks                 a period over its limit; a cycle over its maximum, from the period it passes it; a cycle that
                        ends under its minimum — said only where the plan reaches the cycle's end

Nothing here changes a balance: it marks, it does not prevent."""
from __future__ import annotations

from collections import defaultdict

from calc.purchases import window_periods


def cycles(contract: dict, cal: list[dict]) -> dict[int, tuple[list[str], float]]:
    """A contract's cycles by fiscal year: the periods of each, in order, and the share of the band it carries."""
    out: dict[int, tuple[list[str], float]] = {}
    by_year: dict[int, list[dict]] = defaultdict(list)
    for c in cal:
        by_year[int(c["fiscal_year"])].append(c)
    for fy, ps in by_year.items():
        if contract["kind"] == "seasonal":
            inside = window_periods(contract.get("season"), {c["period"]: int(c["fiscal_period"]) for c in ps})
            mine, share = [c["period"] for c in ps if c["period"] in inside], 1.0
        else:
            mine = [c["period"] for c in ps if (not contract.get("term_from") or c["period"] >= contract["term_from"])
                    and (not contract.get("term_through") or c["period"] <= contract["term_through"])]
            share = len(mine) / len(ps) if ps else 0.0
        if mine:
            out[fy] = (sorted(mine), share)
    return out


def position(stock: list[dict], contracts: list[dict], keys: list[dict], cal: list[dict], absent: set[str] | frozenset = frozenset()) -> list[dict]:
    """Every contract's position on one plan's balance: a row for each period of a cycle the plan plans. A plant the
    balance does not hold (`absent` — a purchasing plan made for one plant) is taken as calling off to its schedule."""
    plan = sorted({r["period"] for r in stock})
    if not plan:
        return []
    got: dict[tuple, float] = defaultdict(float)             # (input, plant, period) → received
    for r in stock:
        got[(r["input_code"], r["plant_code"], r["period"])] += float(r.get("contracted_quantity") or 0.0) + float(r.get("additional_quantity") or 0.0)
    out: list[dict] = []
    for c in contracts:
        plants = [x for x in str(c.get("plants") or "").split(",") if x]
        each = {k["plant_code"]: float(k.get("contract_quantity") or 0.0) for k in keys if k["input_code"] == c["input_code"] and k["plant_code"] in plants}
        schedule = sum(each.values())
        limit = None if c.get("period_limit") in (None, "") else float(c["period_limit"])
        for fy, (ps, share) in sorted(cycles(c, cal).items()):
            inside = [p for p in ps if plan[0] <= p <= plan[-1]]
            if not inside:
                continue
            lo, hi = float(c.get("minimum_quantity") or 0.0) * share, float(c.get("maximum_quantity") or 0.0) * share
            before = schedule * sum(1 for p in ps if p < plan[0])
            complete, cum = ps[-1] <= plan[-1], before
            for p in inside:
                by = {pl: each.get(pl, 0.0) if pl in absent else got.get((c["input_code"], pl, p), 0.0) for pl in plants}
                drawn = sum(by.values())
                cum += drawn
                last = p == inside[-1]
                out.append({"contract_code": c["contract_code"], "input_code": c["input_code"], "kind": c["kind"], "cycle": fy, "period": p,
                            "drawn": drawn, "by_plant": by, "before": before, "cumulative": cum, "minimum": lo, "maximum": hi, "period_limit": limit,
                            "remaining_obligation": max(0.0, lo - cum), "remaining_right": max(0.0, hi - cum), "complete": complete,
                            "over_limit": limit is not None and drawn > limit + 1e-9, "over_maximum": cum > hi + 1e-9,
                            "under_minimum": last and complete and cum < lo - 1e-9})
    return out
