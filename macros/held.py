"""A closed plan's figures are held and put back after every calculation (calc/held.py; ambiguity #347)."""
from sqlglot import parse_one
from sqlmesh import macro

from calc.held import hold_closed, overlay


@macro()
def held_figures(evaluator):
    """After a model of the plan schema has worked: the held rows of every held plan in place of what it worked for them."""
    if evaluator.runtime_stage not in ("creating", "evaluating"):      # asked once, when the table is made, and the answer kept for the working
        return None
    parts = [p.strip('"') for p in str(evaluator.this_model_fqn).split(".")]
    if len(parts) < 2 or parts[-2] != "plan":
        return None
    this = str(evaluator.this_model)
    columns = list(evaluator.engine_adapter.columns(this))
    return [parse_one(s, dialect="duckdb") for s in overlay("plan." + parts[-1], this, columns, evaluator.engine_adapter.fetchall)] or None


@macro()
def hold_closed_plans(evaluator):
    """After a run of the plan in force: every plan found closed and not yet held is held as the run left it."""
    if evaluator.runtime_stage == "after_all" and str(evaluator.this_env) == "prod":
        hold_closed(evaluator.engine_adapter.fetchall, evaluator.engine_adapter.execute)
    return None
