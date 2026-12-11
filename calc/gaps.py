"""The gaps of a plan (ambiguity #343, #344): where a material's balance at a plant does not hold, what it costs in each
measure period by period, and whose decision it is. One calculation; the graph and anything after it read it through
`face/gaps.py`, which gathers its inputs from the plan presenting. Nothing here reads the warehouse.

A gap is one of three kinds, for one material at one plant:
  short         less than is asked of it — costed by the shares of the shortage where they are entered, and by the
                default cut over the demand lines that draw on it where they are not (`cut`)
  excess        more than can be used within its life — written off at cost (the balance's own excess value)
  above_cover   stock beyond the cover the business declares, in periods of use — in working capital at the closing cost

Every figure is read from the plan as it stands, so it is net of what the plan already holds; it is the local reading
(#343 (g2)): what the gap costs settled at its own object, nothing else in the plan moved. Figures overlap across objects
and are not added. Costs are below zero, working capital held above zero."""
from __future__ import annotations

import math

KINDS = ("short", "excess", "above_cover")
LEVELS = ("local decision", "function review", "business review")
COVER_AHEAD = 3                    # the periods ahead whose average requirement a cover is read in (as calc.purchases)
CLASS_RANK = {"D": 0, "C": 1, "B": 2, "A": 3}


def shortfall(rows: list[dict]) -> list[float]:
    """The new shortfall each period: how much more of the requirement goes unmet than was unmet at the period's opening."""
    out = []
    for r in rows:
        close, opening = float(r.get("closing_quantity") or 0.0), float(r.get("opening_quantity") or 0.0)
        out.append(max(0.0, max(0.0, -close) - max(0.0, -opening)))
    return out


def cut(short: float, lines: list[dict], order: list[dict]) -> list[tuple[dict, float]]:
    """The default cut of one period's shortfall (#343 (b)): the demand lines drawing on the material — each {cases, per_case
    (the material a case draws), gp_case, customer_class, product_class} — taken in the business's order until what is left fits
    the supply; the last line taken in part. Returns each line cut and the cases cut of it."""
    def key(l: dict) -> tuple:
        k = []
        for o in order:
            a = o["attribute"]
            if a in ("customer_class", "product_class"):
                v = CLASS_RANK.get(l.get(a) or "", -1)
                k.append(v if (o.get("direction") or "").startswith("D") else -v)
            elif a == "margin_per_unit":
                k.append(l["gp_case"] / l["per_case"] if l["per_case"] else math.inf)
            else:
                raise ValueError(f"the cut cannot read {a!r}")       # the supply check refuses it before a run; here too
        return tuple(k)
    out, left = [], short
    for l in sorted((l for l in lines if l["cases"] > 1e-9 and l["per_case"] > 1e-12), key=key):
        if left <= 1e-9:
            break
        take = min(l["cases"], left / l["per_case"])
        out.append((l, take))
        left -= take * l["per_case"]
    return out


def held_above(rows: list[dict], periods_of_use: float | None) -> list[float]:
    """Stock held above the declared cover each period, at the closing cost — working capital, at or above zero."""
    if periods_of_use is None:
        return [0.0] * len(rows)
    req = [float(r.get("requirement") or 0.0) for r in rows]
    out = []
    for i, r in enumerate(rows):
        ahead = req[i + 1:i + 1 + COVER_AHEAD] or [req[i]]
        limit = periods_of_use * sum(ahead) / len(ahead)
        q = float(r.get("closing_quantity") or 0.0)
        cost = (float(r["closing_value"]) / q) if q > 1e-9 and r.get("closing_value") is not None else 0.0
        out.append(max(0.0, q - limit) * cost)
    return out


def windows(periods: list[str], fiscal_year: dict[str, int]) -> dict[str, list[int]]:
    """The four windows, as indices into the plan's periods (#343 (h)): next month the first plan period, next half the next
    six, financial year what is left of the first period's financial year, total the horizon."""
    n = len(periods)
    fy = fiscal_year.get(periods[0]) if periods else None
    return {"month": list(range(min(1, n))), "half": list(range(min(6, n))),
            "year": [i for i, p in enumerate(periods) if fiscal_year.get(p) == fy], "total": list(range(n))}


def over(series: list[float], idx: list[int], stock: bool) -> float:
    """A measure over some periods: a flow summed; a balance at its largest (by size) — stock is not added across periods."""
    xs = [series[i] for i in idx if i < len(series)]
    if not xs:
        return 0.0
    return max(xs, key=abs) if stock else sum(xs)


def profile(series: list[float], stock: bool) -> list[float]:
    """One mark a rolling quarter: a run of three periods from the first."""
    return [over(series, list(range(i, min(i + 3, len(series)))), stock) for i in range(0, len(series), 3)]


def level(totals: dict[str, float], limits: dict[str, tuple[float, float]], order: list[str]) -> tuple[int, str | None]:
    """Whose decision (#343 (f)): the highest level any measure reaches, by its size over the horizon, measures never added.
    Returns the level (0 local, 1 function review, 2 business review) and the measure that reaches it (the first in `order`)."""
    best, why = 0, None
    for m in order:
        v = abs(totals.get(m) or 0.0)
        if v < 0.5:
            continue
        lo, hi = limits[m]
        lv = 0 if v <= lo else 1 if v <= hi else 2
        if why is None or lv > best:
            best, why = lv, m
    return best, why


def worked(by: dict[str, list[float]], measures: list[dict]) -> dict[str, list[float]]:
    """The measures worked from others (operating profit: gross profit + opex + depreciation, costs below zero)."""
    out = dict(by)
    for m in measures:
        if m.get("worked_from"):
            parts = [out.get(x) or [] for x in m["worked_from"].split("+")]
            n = max((len(p) for p in parts), default=0)
            out[m["measure"]] = [sum((p[i] if i < len(p) else 0.0) for p in parts) for i in range(n)]
    return out
