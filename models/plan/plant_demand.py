"""What each plant's walk is made from, week by week (ambiguity #384 (b)): what the centres it supplies and the customers it
ships to direct ask of it, its safety stock, its opening on hand and the review period — by version × plant × material ×
week. `calc.inventory.plant` over these, the typed figures and an allocation is a plant's production; a person's own
material plan copies it with each plant's consumption (face/purchasing_plan.py), so a pack in that plan is worked through
the plant's finished stock as the run works it. Made by the same flow as plan.inventory_flow, which nothing here changes."""
from __future__ import annotations

import typing as t
from datetime import datetime

import pandas as pd
from sqlmesh import ExecutionContext, model

from calc.inventory import DEMAND_COLUMNS, DEMAND_TYPES, compute, plant_demand, read_inputs


def _records(df: pd.DataFrame) -> list[dict]:
    df = df.astype(object)
    return df.where(df.notna(), None).to_dict("records")


@model(
    "plan.plant_demand",
    kind="FULL",
    grain=["version_id", "plant_code", "material_code", "week_id"],
    depends_on=["plan.unconstrained_demand", "dims.ref_serving_node", "plan.sourcing_rule", "dims.ref_lane", "plan.demand_variability",
                "plan.service_class", "dims.ref_replenishment", "plan.production_act", "dims.dim_node", "dims.dim_week", "dims.ctl_version", "dims.product_source", "dims.ref_opening_stock",
                "plan.allocation_act", "dims.dim_material"],
    columns={c: DEMAND_TYPES[c] for c in DEMAND_COLUMNS},
    audits=["product_made_or_bought"],
    description="What each plant's walk is made from, by week: what the centres and the customers it ships to direct ask of it, its safety stock and opening.",
)
def execute(context: ExecutionContext, start: datetime, end: datetime, execution_time: datetime, **kwargs: t.Any) -> pd.DataFrame:
    T = context.resolve_table
    fetch = lambda sql: _records(context.fetchdf(sql))
    rows: list[dict] = []
    for v in fetch(f"select version_id from {T('dims.ctl_version')} where version_kind <> 'actual' and from_period is not null order by 1"):
        inp = read_inputs(fetch, T, v["version_id"])
        if inp:
            rows += plant_demand(compute(inp, v["version_id"], age=False)[0], inp, v["version_id"])
    return pd.DataFrame(rows, columns=DEMAND_COLUMNS)
