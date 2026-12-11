"""What production draws of each key raw material (DEC-20261116-04 point 2): by version × input × plant × period, the
plan's cases made at the plant × the bill in use × expected usage (the plant's usage assumption, % of the bill; 100 until
someone moves it). Cases made are the inventory plan's production requirement at each plant — a typed production
quantity where one stands (DEC-20261117-02 point 6). The bill is the standard unless an approved alternate is in use for
the product at the plant in the period (ambiguity #289, #293). Made by `calc.bills.requirement_sql`, the one calculation
a purchasing plan also runs over its copies, so the planner's plan and the Plan give the same answer on the same bills.

Each working keeps the bills it drew on, plan by plan (ambiguity #346: an input is kept because it was read, `facts.used`)."""
from __future__ import annotations

import typing as t
from datetime import datetime

import pandas as pd
from sqlmesh import ExecutionContext, model

from calc.bills import REQUIREMENT_COLUMNS, bills_read_sql, requirement_sql
from calc.held import held
from facts.used import record
from facts.store import key_of


@model(
    "plan.material_requirement",
    kind="FULL",
    grain=["version_id", "input_code", "plant_code", "period"],
    depends_on=["plan.production_requirement", "dims.ref_bill", "dims.ref_bom", "dims.ref_key_material", "plan.assumption_in_force",
                "plan.bill_in_use_act", "dims.dim_period"],
    columns=REQUIREMENT_COLUMNS,
    description="Key raw materials: what production draws through the bill in use, by version, plant and period.",
)
def execute(context: ExecutionContext, start: datetime, end: datetime, execution_time: datetime, **kwargs: t.Any) -> t.Iterator[pd.DataFrame]:
    df = context.fetchdf(requirement_sql(context.resolve_table))
    if not len(df):                                     # nothing planned to be made: an empty model, not an empty frame
        yield from ()
        return
    read: dict[str, dict[str, list[list]]] = {}        # plan → a bill of a product at a plant → the key materials' lines read on it
    for r in context.fetchdf(bills_read_sql(context.resolve_table)).itertuples(index=False):
        read.setdefault(r.version_id, {}).setdefault(key_of("bills_of_materials", r.plant_code, r.material_code, r.bill_code), []).append(
            [r.component_material, float(r.quantity_per_case), r.uom if isinstance(r.uom, str) else ""])
    closed = held()                                    # a plan whose figures are held is not worked: what was worked for it here is put aside
    for plan, bills in read.items():
        if plan not in closed:
            record(plan, "raw_material_requirements", bills)
    yield df[list(REQUIREMENT_COLUMNS)]
