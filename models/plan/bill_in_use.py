"""The bills in use, one row a period (ambiguity #289, #293): version × plant × product × period → the other
bill it runs on; a product with no row runs on its primary bill. Made by `calc.bills.in_use_sql`, the text a
purchasing plan also runs over its own copies, so the plan and the warehouse resolve a bill the same way."""
from __future__ import annotations

import typing as t
from datetime import datetime

import pandas as pd
from sqlmesh import ExecutionContext, model

from calc.bills import IN_USE_COLUMNS, in_use_sql


@model(
    "plan.bill_in_use",
    kind="FULL",
    grain=["version_id", "plant_code", "material_code", "period"],
    depends_on=["plan.bill_in_use_act", "dims.ref_bill", "dims.dim_period", "dims.provisional_succession"],
    columns=IN_USE_COLUMNS,
    description="The other bill each product runs on at a plant in a period, where one is in use; elsewhere its primary bill.",
)
def execute(context: ExecutionContext, start: datetime, end: datetime, execution_time: datetime, **kwargs: t.Any) -> t.Iterator[pd.DataFrame]:
    df = context.fetchdf(in_use_sql(context.resolve_table))
    if not len(df):                                     # no plan runs on an alternate: an empty model, not an empty frame
        yield from ()
        return
    yield df[list(IN_USE_COLUMNS)]
