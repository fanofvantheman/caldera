"""What production draws of each key raw material (DEC-20261116-04 point 2): by version × input × plant × period, the
plan's cases made at the plant × the bill in use × expected usage (the plant's usage assumption, % of the bill; 100 until
someone moves it). Cases made are the inventory plan's production requirement at each plant — a typed production
quantity where one stands (DEC-20261117-02 point 6). The bill is the primary unless another bill is in use for
the product at the plant in the period (ambiguity #289, #293). Made by `calc.bills.requirement_sql`, the one calculation
a purchasing plan also runs over its copies, so the planner's plan and the Plan give the same answer on the same bills."""
from __future__ import annotations

import typing as t
from datetime import datetime

import pandas as pd
from sqlmesh import ExecutionContext, model

from calc.bills import REQUIREMENT_COLUMNS, requirement_sql


@model(
    "plan.material_requirement",
    kind="FULL",
    grain=["version_id", "input_code", "plant_code", "period"],
    depends_on=["plan.production_requirement", "plan.plant_demand", "dims.ref_bill", "dims.ref_bom", "dims.ref_key_material", "plan.assumption_in_force",
                "plan.bill_in_use_act", "dims.dim_period", "dims.provisional_succession"],
    columns=REQUIREMENT_COLUMNS,
    description="Key raw materials: what production draws through the bill in use, by version, plant and period.",
)
def execute(context: ExecutionContext, start: datetime, end: datetime, execution_time: datetime, **kwargs: t.Any) -> t.Iterator[pd.DataFrame]:
    df = context.fetchdf(requirement_sql(context.resolve_table))
    if not len(df):                                     # nothing planned to be made: an empty model, not an empty frame
        yield from ()
        return
    yield df[list(REQUIREMENT_COLUMNS)]
