"""A finished good's stock at its weighted average, held as the standard and the variances of making it retained beside (caldera
ambiguity #475; DEC-20270102-07): one good at one plant, rolled period by period. Pure: rows in, rows out.

  opening    the plan's opening cases at the standard, nothing retained; a year with no standard, at the planned unit cost whole
  made       the cases made × the planned unit cost of the period they were made in, its fixed overhead at the standard rate
  leaving    the cases sold × (opening value + value made) ÷ (opening cases + cases made)
  closing    carried to the next period

Each period is held two ways that agree to the dollar: the value, and cases × the standard + the balance retained line by line.
What arises on the cases made joins a line's balance; what leaves with the cases sold leaves in the same proportion. A year with no
standard has nothing to retain against: the stock is held at its average whole, and what was retained is taken into it. A year
with a standard of its own holds what it opens with at that standard, the difference on a line of its own."""
from __future__ import annotations

# the lines a variance of making is kept by: the reconciliation's own, per case of plan.cost_variance
LINES = ["mat_bill", "mat_price", "mat_usage", "material_whole", "lab_bill", "lab_mix", "lab_rate", "lab_eff", "labour_whole", "var_oh", "standard_moved"]
SMALL = 1e-6


def roll(periods: list[dict], opening: float) -> tuple[list[dict], list[dict]]:
    """`periods`, in order: {period, fiscal_year, made, sold, std (a case, None: the year has none), unit_cost (planned, whole), lines:
    {line: a case}}. Returns the stock's rows and its lines' rows."""
    stock, lines = [], []
    cases, value, kept, std_was, started = float(opening), 0.0, {k: 0.0 for k in LINES}, None, False
    for p in periods:
        std, made, sold = p["std"], float(p["made"] or 0), float(p["sold"] or 0)
        each = {k: float(p["lines"].get(k) or 0.0) for k in LINES} if std is not None else {}
        cost = std + sum(each.values()) if std is not None else p["unit_cost"]
        if cost is None:
            cost = (value / cases) if cases > SMALL else 0.0
        if not started:
            value, started = cases * (std if std is not None else cost), True
        elif std is None and std_was is not None:
            kept = {k: 0.0 for k in LINES}                                  # taken into the average whole
        elif std is not None and std != std_was:
            kept["standard_moved"] += value - cases * std - sum(kept.values())
        o_cases, o_value, o_kept = cases, value, dict(kept)
        have, worth = cases + made, value + made * cost
        average = worth / have if have > SMALL else cost
        gone = sold / have if have > SMALL else 0.0
        released = {}
        for k in LINES if std is not None else ():
            arose = made * each[k]
            released[k] = (kept[k] + arose) * gone
            kept[k] = kept[k] + arose - released[k]
            if any(abs(x) > 0.005 for x in (o_kept[k], arose, released[k], kept[k])):
                lines.append({"period": p["period"], "line": k, "opening": o_kept[k], "arose": arose, "released": released[k], "retained": kept[k]})
        cases, left = have - sold, sold * average
        value = worth - left
        stock.append({"period": p["period"], "fiscal_year": p["fiscal_year"], "std_cost": std, "opening_cases": o_cases, "made_cases": made, "sold_cases": sold, "closing_cases": cases,
                      "opening_value": o_value, "made_value": made * cost, "average_cost": average, "sold_value": left, "closing_value": value,
                      "closing_at_standard": cases * std if std is not None else None, "retained": sum(kept.values()) if std is not None else None,
                      "sold_at_standard": sold * std if std is not None else None, "released": sum(released.values()) if std is not None else None})
        std_was = std
    return stock, lines


def read(fetch, T) -> tuple[list[dict], list[dict]]:
    """Every plan's finished stock and its lines: what it opens with (the flow's opening, on hand and on the road), what it makes and sells
    (plan.cases_made), the planned unit cost and the variances a case (plan.planned_unit_cost, plan.cost_variance)."""
    opening = {(r["version_id"], r["material_code"]): float(r["cases"] or 0) for r in fetch(f"""select f.version_id, f.material_code, sum(f.opening + f.in_transit) cases
        from {T('plan.inventory_flow')} f join (select version_id, min(period) period from {T('plan.inventory_flow')} group by 1) x using (version_id, period) group by all""")}
    rows = fetch(f"""select c.version_id, c.material_code, c.plant_code, c.period, c.fiscal_year, c.made, c.sold, u.unit_cost, v.std_cost, v.mat_bill, v.mat_price, v.mat_usage,
        case when v.typed_material then v.var_material end material_whole, v.lab_bill, v.lab_mix, v.lab_rate, v.lab_eff, case when v.typed_labour then v.var_labour end labour_whole, v.var_oh
        from {T('plan.cases_made')} c join {T('dims.ctl_version')} x on x.version_id = c.version_id and x.version_kind <> 'actual' and c.period > x.from_period and c.period <= x.plan_through
        left join {T('plan.planned_unit_cost')} u on u.version_id = c.version_id and u.material_code = c.material_code and u.period = c.period and u.complete
        left join {T('plan.cost_variance')} v on v.version_id = c.version_id and v.material_code = c.material_code and v.period = c.period
        order by 1, 2, 4""")
    of: dict[tuple, list[dict]] = {}
    for r in rows:
        of.setdefault((r["version_id"], r["plant_code"], r["material_code"]), []).append(r)
    stock, lines = [], []
    for (v, pl, m), rs in of.items():
        a, b = roll([{"period": r["period"], "fiscal_year": r["fiscal_year"], "made": r["made"], "sold": r["sold"], "std": r["std_cost"], "unit_cost": r["unit_cost"], "lines": r} for r in rs],
                    opening.get((v, m), 0.0))
        stock += [{"version_id": v, "plant_code": pl, "material_code": m, **x} for x in a]
        lines += [{"version_id": v, "plant_code": pl, "material_code": m, **x} for x in b]
    return stock, lines


STOCK = ["version_id", "plant_code", "material_code", "period", "fiscal_year", "std_cost", "opening_cases", "made_cases", "sold_cases", "closing_cases", "opening_value", "made_value",
         "average_cost", "sold_value", "closing_value", "closing_at_standard", "retained", "sold_at_standard", "released"]
LINE = ["version_id", "plant_code", "material_code", "period", "line", "opening", "arose", "released", "retained"]
