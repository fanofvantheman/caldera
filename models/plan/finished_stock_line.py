"""The variances of making kept in the finished stock, line by line, by version × plant × material × period (ambiguity #475 (b), (c)): what
stood at the open, what arose on the cases made, what the cases sold released, what is retained at the close."""
from __future__ import annotations

import typing as t
from datetime import datetime

import pandas as pd
from sqlmesh import ExecutionContext, model

from calc.stock_cost import LINE, STOCK, read


@model(
    "plan.finished_stock_line",
    kind="FULL",
    grain=["version_id", "plant_code", "material_code", "period", "line"],
    depends_on=["plan.inventory_flow", "plan.cases_made", "plan.planned_unit_cost", "plan.cost_variance", "dims.ctl_version"],
    columns={c: "TEXT" if c in ("version_id", "plant_code", "material_code", "period", "line") else "INT" if c == "fiscal_year" else "DOUBLE" for c in LINE},
    description="The variances of making retained in the finished stock, by line: opening, arose, released, retained.",
)
def execute(context: ExecutionContext, start: datetime, end: datetime, execution_time: datetime, **kwargs: t.Any) -> pd.DataFrame:
    def fetch(sql: str) -> list[dict]:
        d = context.fetchdf(sql).astype(object)
        return d.where(d.notna(), None).to_dict("records")
    return pd.DataFrame(read(fetch, context.resolve_table)[1], columns=LINE)
