"""A finished good's stock at its weighted average, by version × plant × material × period (ambiguity #475 (a), (b)): cases and value at the
open, made, sold and at the close, and the same value as cases at the standard + what is retained. The stock is the plant's that made it,
whichever of its places or the distribution centres it feeds the cases lie at. One calculation, calc.stock_cost; a good bought in is in the
plant's stock of materials (plan.material_stock), never here."""
from __future__ import annotations

import typing as t
from datetime import datetime

import pandas as pd
from sqlmesh import ExecutionContext, model

from calc.stock_cost import LINE, STOCK, read


@model(
    "plan.finished_stock",
    kind="FULL",
    grain=["version_id", "plant_code", "material_code", "period"],
    depends_on=["plan.inventory_flow", "plan.cases_made", "plan.planned_unit_cost", "plan.cost_variance", "dims.ctl_version"],
    columns={c: "TEXT" if c in ("version_id", "plant_code", "material_code", "period", "line") else "INT" if c == "fiscal_year" else "DOUBLE" for c in STOCK},
    audits=["finished_stock_agrees"],
    description="Each finished good's stock by period: cases, value at the weighted average, at standard and what is retained.",
)
def execute(context: ExecutionContext, start: datetime, end: datetime, execution_time: datetime, **kwargs: t.Any) -> pd.DataFrame:
    def fetch(sql: str) -> list[dict]:
        d = context.fetchdf(sql).astype(object)
        return d.where(d.notna(), None).to_dict("records")
    return pd.DataFrame(read(fetch, context.resolve_table)[0], columns=STOCK)
