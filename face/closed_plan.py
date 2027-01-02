"""What a closed plan's figure is (ambiguity #472 (j), #417 (κ)): for every fact on a report of the set, and every measure of a
report's grid, whether on a closed plan it is held, worked only from held figures, or read from something live — a register, a
definition or history as it stands now. Read only: it says how each reads today and changes nothing.

Read from where the figures are held: a figure of the plan schema carrying its plan is written at the close (calc/held.py), and an
entry in a plan is not taken after it, so both are held; the standard is worked from the year's closed budget alone; what is
held in no plan is live. A fact whose figures are not tied yet is said in UNTIED, from what its report reads — and so is one
whose report reads the plan's own copy of a register (HELD_WITH). A fact on no report is said as that, not guessed at."""
from __future__ import annotations

from calc import held
from chassis.warehouse import q

KINDS = (("held", "Held", "written when the plan closes, or an entry in it that nothing changes after"),
         ("from_held", "From held figures", "worked when it is read, from figures that are themselves held"),
         ("live", "Live", "read or worked from something that can change after the plan closes"),
         ("no_report", "On no report", "on no report of the set, so not said"))
NAME = {k: n for k, n, _ in KINDS}
SAYS = {k: s for k, _, s in KINDS}
# worked in no plan, from the year's closed budget and nothing else
FROM_BUDGET = {"plan.standard_cost", "plan.standard_cost_pool", "plan.standard_input"}
UNTIED = {
    "inventory_targets": ("held", "the target of each period, held with the plan's stock flow"),
    "purchase_prices": ("held", "the price each purchase was planned at, held with the material stock"),
    "expected_supply": ("held", "what each contract was expected to bring, held with the material stock"),
    "bills_in_use": ("held", "each bill put in use is an entry in the plan"),
    "sales_prices": ("live", "the price lists as they stand now"),
}
HELD_WITH = {"storage_capacity": "the capacity the plan was read against, held with its storage load"}

MEASURES = {("finance", "undivided"): ("from_held", "worked from the plan's own copy of what was invoiced")}


def _by_plan() -> set[str]:
    return {f"{r['s']}.{r['t']}" for r in q("select table_schema s, table_name t from information_schema.columns where column_name = 'version_id'")}


def _of(table: str, by_plan: set[str]) -> tuple[str, str]:
    """A table's figures on a closed plan: the kind, and why."""
    schema, name = table.split(".", 1)
    if table in FROM_BUDGET:
        return "from_held", "worked from the year's closed budget"
    if schema == "plan" and table in by_plan:
        return ("held", "written with the plan's figures when it closes") if held.is_figure(name) else ("held", "an entry in the plan, and a closed plan takes none")
    return "live", "one register across every plan, read as it stands now"


def facts() -> dict[str, dict]:
    """Every fact: {kind, name, why}."""
    from . import review_pages
    on = {f for p in review_pages.pages() for f in p["shows"] + ([p["commentary_fact"]] if p["commentary_fact"] else [])}
    by_plan = _by_plan()
    tables: dict[str, list[str]] = {}
    for g in q("select fact, held_in from dims.ref_fact_figure"):
        tables.setdefault(g["fact"], []).append(g["held_in"])
    out = {}
    for f in (r["fact"] for r in q("select fact from dims.ref_fact")):
        if f not in on:
            k, why = "no_report", SAYS["no_report"]
        elif f in HELD_WITH:
            k, why = "held", HELD_WITH[f]
        elif f in tables:
            got = [_of(t, by_plan) for t in tables[f]]
            k, why = next((x for kind in ("live", "from_held", "held") for x in got if x[0] == kind))      # as live as its most live figure
        else:
            k, why = UNTIED.get(f, ("live", "its figures are not tied, and nothing says it is held"))
        out[f] = {"kind": k, "name": NAME[k], "why": why}
    return out


def measures() -> dict[tuple[str, str], dict]:
    """Every grid measure, by grid and measure: a figure of its own is as its table is; a ratio, or a figure beside a report's
    line, is worked from the grid's held columns."""
    from . import review_pages
    on = {(m["grid"], m["measure"]) for p in review_pages.pages() for m in p["measures"]}
    by_plan = _by_plan()
    out = {}
    for m in q("select grid, measure, relation, value_column, rollup from plan.ref_grid_measure"):
        key = (m["grid"], m["measure"])
        if key not in on:
            k, why = "no_report", SAYS["no_report"]
        elif key in MEASURES:
            k, why = MEASURES[key]
        elif not m["relation"]:
            k, why = "live", "nothing says where it is held"
        else:
            k, why = _of(m["relation"], by_plan)
            if k == "held" and not m["value_column"]:
                k, why = "from_held", "a ratio of figures held with the plan"
        out[key] = {"kind": k, "name": NAME[k], "why": why}
    return out
