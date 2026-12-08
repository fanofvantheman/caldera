"""A supply contract's position in a plan (ambiguity #285, #286): what the balance draws of it, cycle by cycle, against what
it obliges and entitles — or, for a crop, against the crop its area was contracted to yield. Read from a material balance (`calc.purchases` rows) — a purchasing plan's as typed, or an IBP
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

A seasonal contract is for an area and the whole crop is taken, so it has no minimum, maximum or limit. Its rows read:

  crop                  the balance's contracted receipts in the window — the area × the yield × the yield assumption
  on top                the additional receipts in the window: bought spot beside the crop, no part of it
  at contract           the area contracted at the covered plants × the contract's yield
  estimate              the crop of the whole cycle as the plan has it; to come — the estimate less the cumulative

Nothing here changes a balance: it marks, it does not prevent.

With sources of supply (ambiguity #298, #303), a continuous contract draws only what names it: the open orders on it (on
order — committed) and the planned purchases under it (planned); `before` stands for what was received. Read from a
balance's rows where they carry each source and order (a purchasing plan's); from the warehouse's rows, which carry the
sums only, as the scheduled receipts and the planned purchases under contract of the material at the plant."""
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
    balance does not hold (`absent` — a purchasing plan made for one plant) is taken as calling off to its schedule, or
    as receiving its crop at the contract's yield."""
    plan = sorted({r["period"] for r in stock})
    if not plan:
        return []
    num = lambda x: float(x) if x not in (None, "") else 0.0
    con: dict[tuple, float] = defaultdict(float)             # (input, plant, period) → contracted receipts
    add: dict[tuple, float] = defaultdict(float)             # … → additional receipts
    own: dict[tuple, list] = {}                              # (contract, plant, period) → [on order, planned], where the rows say
    for r in stock:
        k = (r["input_code"], r["plant_code"], r["period"])
        con[k] += num(r.get("contracted_quantity"))
        add[k] += num(r.get("additional_quantity"))
        for x in r.get("fields") or []:                      # a crop's intake by the contract its field is under (ambiguity #304)
            own.setdefault(("crop", x["contract_code"], r["plant_code"], r["period"]), [0.0, 0.0])[1] += num(x.get("quantity"))
        if "sources" in r:
            for x in r.get("sources") or []:
                own.setdefault((x["contract_code"], r["plant_code"], r["period"]), [0.0, 0.0])[1] += num(x.get("quantity"))
            for o in r.get("orders") or []:
                own.setdefault((o.get("source_code"), r["plant_code"], r["period"]), [0.0, 0.0])[0] += num(o.get("quantity"))
        elif "scheduled_quantity" in r:
            own.setdefault(("*", r["input_code"], r["plant_code"], r["period"]), [num(r.get("scheduled_quantity")), num(r.get("planned_contract_quantity"))])
    out: list[dict] = []
    for c in contracts:
        plants = [x for x in str(c.get("plants") or "").split(",") if x]
        mine = {k["plant_code"]: k for k in keys if k["input_code"] == c["input_code"] and k["plant_code"] in plants
                and k.get("contract_code") in (None, "", c["contract_code"])}       # a line is its own contract's; a material's row any contract's
        seasonal = c["kind"] == "seasonal"
        for fy, (ps, share) in sorted(cycles(c, cal).items()):
            inside = [p for p in ps if plan[0] <= p <= plan[-1]]
            if not inside:
                continue
            if seasonal:                                     # a plant's crop a window period at the contract's yield, or what it was scheduled
                area = sum(num(k.get("contract_area")) for k in mine.values())
                each = {pl: num(k.get("contract_area")) * num(c.get("yield_per_hectare")) / len(ps) or num(k.get("contract_quantity")) for pl, k in mine.items()}
                at_contract = area * num(c.get("yield_per_hectare")) or None
            else:
                each = {pl: num(k.get("contract_quantity")) for pl, k in mine.items()}
            schedule = sum(each.values())
            before = schedule * sum(1 for p in ps if p < plan[0])
            complete, cum = ps[-1] <= plan[-1], before
            def split(pl: str, p: str) -> list[float] | None:      # [on order, planned] of this contract at the plant, where the rows say
                return own.get((c["contract_code"], pl, p)) or own.get(("*", c["input_code"], pl, p)) if own else None
            parts = {p: {pl: (split(pl, p) or [0.0, 0.0]) for pl in plants if pl not in absent} for p in inside} if own and not seasonal else {}
            if seasonal:                                         # several growers' contracts may share a plant: each takes its own fields
                share = {pl: (num(k.get("contract_area")) / tot) if (tot := sum(num(k2.get("contract_area")) for k2 in keys if k2["input_code"] == c["input_code"]
                                                                                and k2["plant_code"] == pl)) else 1.0 for pl, k in mine.items()}
                crop = {p: {pl: (own[("crop", c["contract_code"], pl, p)][1] if ("crop", c["contract_code"], pl, p) in own
                                 else (each.get(pl, 0.0) if pl in absent else con.get((c["input_code"], pl, p), 0.0) * share.get(pl, 1.0)))
                            for pl in plants} for p in inside}
            by = crop if seasonal else {p: {pl: each.get(pl, 0.0) if pl in absent else (sum(parts[p][pl]) if parts else
                                                                  con.get((c["input_code"], pl, p), 0.0) + (0.0 if seasonal else add.get((c["input_code"], pl, p), 0.0)))
                      for pl in plants} for p in inside}
            base = {"contract_code": c["contract_code"], "input_code": c["input_code"], "kind": c["kind"], "cycle": fy, "before": before, "complete": complete}
            if seasonal:
                estimate = before + sum(sum(x.values()) for x in by.values())
                for p in inside:
                    drawn = sum(by[p].values())
                    cum += drawn
                    out.append({**base, "period": p, "drawn": drawn, "by_plant": by[p], "cumulative": cum, "to_come": estimate - cum,
                                "on_top": sum(add.get((c["input_code"], pl, p), 0.0) for pl in plants if pl not in absent),
                                "area": area, "at_contract": at_contract, "estimate": estimate})
                continue
            lo, hi = num(c.get("minimum_quantity")) * share, num(c.get("maximum_quantity")) * share
            limit = None if c.get("period_limit") in (None, "") else float(c["period_limit"])
            for p in inside:
                drawn = sum(by[p].values())
                cum += drawn
                out.append({**base, "period": p, "drawn": drawn, "by_plant": by[p], "cumulative": cum, "minimum": lo, "maximum": hi, "period_limit": limit,
                            "on_order": sum(x[0] for x in parts.get(p, {}).values()) if parts else None,
                            "planned": sum(x[1] for x in parts.get(p, {}).values()) if parts else None,
                            "remaining_obligation": max(0.0, lo - cum), "remaining_right": max(0.0, hi - cum),
                            "over_limit": limit is not None and drawn > limit + 1e-9, "over_maximum": cum > hi + 1e-9,
                            "under_minimum": p == inside[-1] and complete and cum < lo - 1e-9})
    return out
