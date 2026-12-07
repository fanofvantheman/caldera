"""The opex schedule at its grain — entity × the plan's cost centre × account × period: each line a driver and a rate,
each month calculated as driver × rate, adjusted where someone typed a figure, held where someone locked it.

Written once, called from two places:

- the run (`models/plan/opex_schedule.py`) computes the schedule from its inputs and every act on file, in the order
  typed;
- the face (`face/schedule_live.py`) computes the same from the same inputs, the acts on file and the person's unsaved
  acts, the moment one is typed.

Both read their inputs through `read_inputs` (the same queries, the table names resolved by the caller) and hand the
rules of `plan.ref_grid_measure` (grid `schedule`) to `rules_from`; so what the page shows before a save is what the run
makes of it after.

The rules the calculation obeys from the register: how a figure reads at a total (`rollup`: the sum of every figure
beneath; the sum of one line's months; or the line's own figure, not added across lines) and which figures are typed
(a `verb`). The formulas are written below, in `compute`, and `tests/measure_register.py` checks them against the
register's words.

A month is in one of three states (DEC-20261115-05): *calculated* (driver × rate), *adjusted* (driver × rate + an
adjustment, an amount — it goes on following the driver), *locked* (the amount as it stood when locked — the driver no
longer moves it; the calculated amount is kept beside it).

An act is one of these, applied in the order typed:
  driver   the line's driver (a typed rate goes back to calculated — it was in the old driver's units; adjustments and
           locks stay)
  rate     the rate in use, typed over the calculated one; no value returns it to calculated
  adjust   a month's adjustment: the figure typed less the calculated amount at that moment
  lock     a month locked at its amount at that moment (the calculated amount then kept beside it)
  month    a month typed and held — a lock at the figure typed. Every month typed before adjustments existed is one of
           these, which is why nothing typed before moved when they came; typing into a locked month writes one
  unlock   a locked month following its driver again, keeping any adjustment it had
  reset    a month back to calculated — its adjustment and its lock both — or every month of the line when no period is named
"""
from __future__ import annotations

from collections import defaultdict
from typing import Callable, Iterable

ROLLUPS = ("sum", "months", "line")
QUANTITY = ("cases_made_ech", "cases_made_lox", "cases_shipped", "net_sales")
MODELS = ("labour_model", "capex_model", "freight_model")   # lines another model fills: the labour model, the capital plan, freight between plants
DRIVERS = QUANTITY + ("none", "last_year") + MODELS
MOVED = 0.5                    # half a dollar: a calculated amount that has moved since a month was typed
WINDOW = 12                    # the rolling year a rate is calculated over
STEP = "opex_schedule"         # the schedule's row of dims.ref_step_horizon: how many periods it plans

COLUMNS = ["version_id", "entity_code", "cost_centre_code", "account_code", "period", "fiscal_year", "driver", "driver_qty",
           "rate_calc", "rate", "rate_typed", "amount_calc", "amount", "state", "typed_calc", "moved", "rate_edit_id", "month_edit_id",
           "adjustment", "adjust_edit_id"]
STATES = ("calculated", "adjusted", "locked", "model")
MONTH_ACTS = ("adjust", "lock", "month", "unlock")

Line = tuple       # (entity, cost centre, account)
Rules = dict


def rules_from(rows: Iterable[dict], grid: str = "schedule") -> Rules:
    out = {r["measure"]: dict(r) for r in sorted((r for r in rows if r["grid"] == grid), key=lambda r: r["ord"])}
    for m, r in out.items():
        if r["rollup"] not in ROLLUPS:
            raise ValueError(f"{grid}.{m}: roll-up {r['rollup']!r} is not one the schedule knows")
    if not out:
        raise ValueError(f"no measures registered for the {grid} grid")
    return out


def total(cells: list[dict], measure: str, rules: Rules) -> float | None:
    """A figure read over several cells by its registered roll-up."""
    r = rules[measure]
    f = r["field"]
    vals = [c[f] for c in cells if c.get(f) is not None]
    if not vals:
        return None
    lines = {(c["entity_code"], c["cost_centre_code"], c["account_code"]) for c in cells}
    if r["rollup"] == "sum":
        return sum(vals)
    if len(lines) != 1:
        return None                                   # a line's figure is never added across lines
    return sum(vals) if r["rollup"] == "months" else vals[0]


class Inputs:
    """What the schedule is computed from (a plain class: SQLMesh carries this module into the model by its source).
      periods       planned: after the version's last actual period, the lesser of the schedule's own window
                    (dims.ref_step_horizon) and the version's horizon
      window        the twelve periods up to the version's last actual one
      prior         period → the same period a year earlier
      actual        (line, period) → actual, over the window
      driver_plan   (driver, period) → the version's plan quantity
      driver_actual driver → its actual over the window
      index         last year's index: 1 + CPI on the version
      labour        (line, period) → the labour model's amount; labour_lines the lines it fills
      capex         (line, period) → the capital plan's depreciation or lease charge; capex_lines the lines it fills"""

    def __init__(self, version, open_, periods, window, fy_of, prior, lines, actual, driver_plan, driver_actual, index):
        self.version, self.open, self.periods, self.window, self.fy_of, self.prior = version, open_, periods, window, fy_of, prior
        self.lines, self.actual, self.driver_plan, self.driver_actual, self.index = lines, actual, driver_plan, driver_actual, index
        self.labour: dict = {}
        self.labour_lines: set = set()
        self.capex: dict = {}                     # (line, period) → the capital plan's charge (plan.capex_charge)
        self.capex_lines: set = set()
        self.freight: dict = {}                   # (line, period) → the freight on transfers between plants, as published (plan.transfer_freight)
        self.freight_lines: set = set()


def read_inputs(fetch: Callable[[str], list[dict]], T: Callable[[str], str], version: str, labour: bool = True, capex: bool = True, freight: bool = True) -> Inputs:
    """The schedule's inputs, read the same way by the run and by the face. `fetch(sql)` → rows as dicts; `T(name)` the
    table a model name resolves to. `version` is a version id (no quotes in ids)."""
    v = version.replace("'", "")
    per = fetch(f"select period, fiscal_year, prior_year_period, period_state from {T('dims.dim_period')} order by period")
    ver = (fetch(f"""select horizon_start, horizon_end, status, version_kind, from_period, horizon_periods, plan_through
                     from {T('dims.ctl_version')} where version_id = '{v}'""") or [{}])[0]
    is_open = ver.get("status") == "open"
    # every plan carries a schedule, open or not (DEC-20261115-06 point 1): a frozen business plan is read, never typed on
    planned = ver.get("version_kind") not in (None, "actual")
    # the version says which periods are actual, not the calendar: the rate's window ends at its from point, and the
    # schedule plans the periods after it — its own window, never more than the version's horizon
    upto = ver.get("from_period") or ""
    window = [p["period"] for p in per if p["period"] <= upto][-WINDOW:]
    step = fetch(f"select horizon_periods from {T('dims.ref_step_horizon')} where step = '{STEP}'")
    n = min(int(step[0]["horizon_periods"]) if step else 0, int(ver.get("horizon_periods") or 0))
    after = [p["period"] for p in per if upto and p["period"] > upto][:n]
    periods = [p for p in after if ver["horizon_start"] <= p <= ver["horizon_end"] and p <= (ver.get("plan_through") or "")] if planned else []
    fy_of = {p["period"]: int(p["fiscal_year"]) for p in per}
    prior = {p["period"]: p["prior_year_period"] for p in per}
    inn = ",".join(f"'{p}'" for p in window) or "''"
    # material consumed is the cost of goods' own, read through the pools — never a line of the opex schedule
    act = fetch(f"""select entity_code, cost_centre_code, account_code, period, sum(amount) amount from {T('plan.cost_actual')}
                    where state = 'mapped' and coalesce(cost_family, '') <> 'material' and period in ({inn}) group by all""")
    actual = {((a["entity_code"], a["cost_centre_code"], a["account_code"]), a["period"]): float(a["amount"]) for a in act}
    lines = sorted({k[0] for k in actual})
    plant = f"""(select material_code, lower(plant_code) plant from {T('dims.ref_route')} where is_primary)"""
    da = fetch(f"""select 'cases_shipped' driver, sum(s.cases) q from {T('history.shipments')} s where s.period in ({inn})
                   union all select 'net_sales', sum(s.net_sales) from {T('history.shipments')} s where s.period in ({inn})
                   union all select 'cases_made_' || r.plant, sum(s.cases) from {T('history.shipments')} s join {plant} r using (material_code)
                             where s.period in ({inn}) group by r.plant""")
    driver_actual = {d["driver"]: float(d["q"] or 0) for d in da}
    pinn = ",".join(f"'{p}'" for p in periods) or "''"
    dp = fetch(f"""select 'cases_shipped' driver, d.period, sum(d.cases) q from {T('plan.demand_financialised')} d where d.version_id = '{v}' and d.period in ({pinn}) group by all
                   union all select 'net_sales', d.period, sum(d.net_sales) from {T('plan.demand_financialised')} d where d.version_id = '{v}' and d.period in ({pinn}) group by all
                   union all select 'cases_made_' || r.plant, d.period, sum(d.cases) from {T('plan.demand_financialised')} d join {plant} r using (material_code)
                             where d.version_id = '{v}' and d.period in ({pinn}) group by all""")
    driver_plan = {(d["driver"], d["period"]): float(d["q"] or 0) for d in dp}
    # CPI in force at the first period the schedule plans (amendments included) — one index for its twelve periods; the
    # version's own value where it plans none
    first = periods[0] if periods else (ver.get("horizon_start") or "")
    cpi = fetch(f"select value from {T('plan.assumption_in_force')} where assumption_code = 'CPI' and version_id = '{v}' and period = '{first}'") or \
        fetch(f"select value from {T('dims.reg_assumption')} where assumption_code = 'CPI' and version_id = '{v}' and period = 'ALL'")
    inp = Inputs(version, is_open, periods, window, fy_of, prior, lines, actual, driver_plan, driver_actual, 1 + float(cpi[0]["value"] if cpi else 0))
    if labour:
        for r in fetch(f"""select entity_code, cost_centre_code, account_code, period, sum(amount) amount from {T('plan.labour_cost')}
                           where version_id = '{v}' group by all"""):
            line = (r["entity_code"], r["cost_centre_code"], r["account_code"])
            inp.labour[(line, r["period"])] = float(r["amount"])
            inp.labour_lines.add(line)
    if capex:
        pin = ",".join(f"'{p}'" for p in periods) or "''"
        for r in fetch(f"""select entity_code, cost_centre_code, account_code, period, sum(amount) amount from {T('plan.capex_charge')}
                           where version_id = '{v}' and period in ({pin}) group by all"""):
            line = (r["entity_code"], r["cost_centre_code"], r["account_code"])
            inp.capex[(line, r["period"])] = float(r["amount"] or 0)
            inp.capex_lines.add(line)
    if freight:
        pin = ",".join(f"'{p}'" for p in periods) or "''"
        try:
            rows = fetch(f"""select entity_code, cost_centre_code, account_code, period, sum(amount) amount from {T('plan.transfer_freight')}
                             where version_id = '{v}' and period in ({pin}) group by all""")
        except Exception:                         # the model not yet built in this warehouse: no freight booked
            rows = []
        for r in rows:
            line = (r["entity_code"], r["cost_centre_code"], r["account_code"])
            inp.freight[(line, r["period"])] = float(r["amount"] or 0)
            inp.freight_lines.add(line)
    return inp


def carried(fetch: Callable[[str], list[dict]], T: Callable[[str], str], version: str) -> list[dict]:
    """The lines a business plan carries (DEC-20261115-06 point 6, `?`; caldera ambiguity #48): the first latest view
    named for its fiscal year, its drivers and rates as first declared — the acts entered on or before the day that view
    was named. No month (typed, adjusted or locked) and nothing after the naming: those are this cycle's. Read from the
    record as entered, so a later withdrawal on the latest view does not move a frozen plan. Every other version: none."""
    v = version.replace("'", "")
    return fetch(f"""with bp as (select fiscal_year from {T('dims.ctl_version')} where version_id = '{v}' and version_kind = 'business_plan'),
                     lv as (select l.version_id, l.named_on from {T('dims.ctl_version')} l join bp using (fiscal_year)
                            where l.version_kind = 'latest_view' order by l.named_on, l.version_id limit 1)
                     select e.* exclude (withdrawn_by_act, withdrawn_by, withdrawn_on) from {T('plan.schedule_edit')} e join lv using (version_id)
                     where e.action in ('driver', 'rate') and e.entered_on::date <= lv.named_on
                     order by e.entered_on, e.edit_id""")


def calculated_rate(inp: Inputs, line: Line, driver: str) -> float | None:
    """Line actuals ÷ driver actuals over the twelve periods up to the version's last actual one; a flat amount is the year ÷ 12; last year's
    rate is the index on it."""
    if driver == "last_year":
        return inp.index
    if driver in MODELS:
        return None
    act = sum(inp.actual.get((line, p), 0.0) for p in inp.window)
    if driver == "none":
        return act / len(inp.window) if inp.window else None
    d = inp.driver_actual.get(driver) or 0.0
    return act / d if d else None


def driver_quantity(inp: Inputs, line: Line, driver: str, period: str) -> float | None:
    if driver == "none":
        return 1.0
    if driver == "last_year":
        return inp.actual.get((line, inp.prior.get(period)), 0.0)
    if driver in MODELS:
        return None
    return inp.driver_plan.get((driver, period), 0.0)


def in_force(acts: Iterable[dict]) -> list[dict]:
    """The acts that stand, in order: a `withdraw` row names an earlier act (its edit_id) or a whole save (its save_id) and
    takes it out of force; the withdrawal itself is not an act on the schedule. Nothing is removed from the record — the
    schedule is calculated again from what remains, so a month an earlier act had typed comes back where a later one is
    withdrawn."""
    acts = list(acts)
    out_ = {a["withdraws"] for a in acts if a.get("action") == "withdraw" and a.get("withdraws")}
    return [a for a in acts if a.get("action") != "withdraw" and a.get("edit_id") not in out_ and a.get("save_id") not in out_]


def compute(inp: Inputs, acts: Iterable[dict], rules: Rules | None = None) -> dict[tuple, dict]:
    """Every cell of the schedule: (entity, cost centre, account, period) → its figures. Acts in the order typed."""
    driver: dict[Line, str] = {l: "last_year" for l in inp.lines}
    rate_typed: dict[Line, tuple] = {}
    locked: dict[tuple, tuple] = {}           # (line, period) → (amount, calculated when locked, act)
    adjusted: dict[tuple, tuple] = {}         # (line, period) → (adjustment, act)
    for e in acts:
        line = (e["entity_code"], e["cost_centre_code"], e["account_code"])
        driver.setdefault(line, "last_year")
        a, p = e["action"], e.get("period") or None
        if a == "driver":
            driver[line] = e["driver"]
            rate_typed.pop(line, None)
        elif a == "rate":
            if e.get("value") is None:
                rate_typed.pop(line, None)
            else:
                rate_typed[line] = (float(e["value"]), e["edit_id"])
        elif a in ("month", "lock") and p:
            locked[(line, p)] = (float(e["value"]), None if e.get("calc_at_entry") is None else float(e["calc_at_entry"]), e["edit_id"])
        elif a == "adjust" and p:
            adjusted[(line, p)] = (float(e["value"] or 0.0), e["edit_id"])
        elif a == "unlock" and p:
            locked.pop((line, p), None)
        elif a == "reset":
            for held in (locked, adjusted):
                for k in [k for k in held if k[0] == line and (p is None or k[1] == p)]:
                    held.pop(k)
    for line in inp.labour_lines:
        driver[line] = "labour_model"
    for line in inp.capex_lines:
        driver[line] = "capex_model"
    for line in inp.freight_lines:
        driver[line] = "freight_model"
    out: dict[tuple, dict] = {}
    for line, d in driver.items():
        if d not in DRIVERS:
            raise ValueError(f"{line}: driver {d!r} is not one the schedule knows")
        rc = calculated_rate(inp, line, d)
        rt = rate_typed.get(line) if d not in MODELS else None
        rate = rt[0] if rt else rc
        for p in inp.periods:
            q = driver_quantity(inp, line, d, p)
            if d in MODELS:                                          # another model's amount: not typed here
                calc = {"labour_model": inp.labour, "capex_model": inp.capex, "freight_model": inp.freight}[d].get((line, p), 0.0)
            else:
                calc = q * rate if q is not None and rate is not None else None
            t = locked.get((line, p)) if d not in MODELS else None
            j = adjusted.get((line, p)) if d not in MODELS else None
            following = None if calc is None and not j else (calc or 0.0) + (j[0] if j else 0.0)
            amount = t[0] if t else following
            moved = bool(t and t[1] is not None and calc is not None and abs(calc - t[1]) > MOVED)
            out[(*line, p)] = {"version_id": inp.version, "entity_code": line[0], "cost_centre_code": line[1], "account_code": line[2],
                               "period": p, "fiscal_year": inp.fy_of.get(p), "driver": d, "driver_qty": q, "rate_calc": rc, "rate": rate,
                               "rate_typed": bool(rt), "amount_calc": calc, "amount": amount,
                               "state": "model" if d in MODELS else ("locked" if t else "adjusted" if j else "calculated"),
                               "typed_calc": t[1] if t else None, "moved": moved, "rate_edit_id": rt[1] if rt else None,
                               "month_edit_id": t[2] if t else (j[1] if j else None),
                               "adjustment": j[0] if j else None, "adjust_edit_id": j[1] if j else None}
    return out


def lines_of(cells: dict[tuple, dict]) -> dict[Line, list[dict]]:
    by: dict[Line, list[dict]] = defaultdict(list)
    for c in cells.values():
        by[(c["entity_code"], c["cost_centre_code"], c["account_code"])].append(c)
    return by
