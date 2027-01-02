"""The gaps of every IBP plan, as figures (ambiguity #373 (b)): a row a fact, material, plant, product, customer and
period — the quantity in the fact's unit, the measure it is valued in and the amount. Worked by `calc.gaps.figures`, the
calculation the face also runs over a person's own plan as the page opens; as `plan.material_stock` works `calc.purchases`.
The three outcomes of the Material balance name it as their figures (dims.ref_fact_figure). Being a figure of the plan it
is written when a plan closes and read back unchanged (calc/held.py). Whose decision a gap is is not held: it is read from
the limits when asked. Product and customer are empty for the two outcomes that have none. Finished stock passing its life
unsold (ambiguity #384 (e)) is worked from the inventory flow for every plan that has one (`calc.gaps.past_life`): a product
at a stocking point, no input material, the stocking point in `plant_code`. `amount_kind`, `net_sales` and `cost` say which
amount a row is and, for a sale lost, its two parts (ambiguity #425 (c)); `measure` what the fact is valued in."""
from __future__ import annotations

import re
import typing as t
from datetime import datetime

import pandas as pd
from sqlmesh import ExecutionContext, model

from calc.gaps import figures, past_life

COLUMNS = {"version_id": "TEXT", "fact": "TEXT", "input_code": "TEXT", "plant_code": "TEXT", "material_code": "TEXT", "account_code": "TEXT",
           "period": "TEXT", "quantity": "DOUBLE", "measure": "TEXT", "amount": "DOUBLE", "amount_kind": "TEXT", "net_sales": "DOUBLE", "cost": "DOUBLE"}
READS = ["plan.plant_demand", "dims.product_source", "plan.material_stock", "plan.finance_plan", "plan.production_requirement", "plan.bill_in_use_act", "plan.allocation_act", "dims.ref_bom", "dims.ref_bill",
         "dims.ref_key_material", "dims.ref_customer_class", "dims.ref_product_class", "dims.ref_cut_order", "dims.ref_cover_held", "dims.ref_fact",
         "plan.inventory_flow", "plan.standard_cost", "dims.ref_route", "dims.dim_material", "dims.dim_account", "dims.strategy_priority"]


def _records(df: pd.DataFrame) -> list[dict]:
    df = df.astype(object)
    return df.where(df.notna(), None).to_dict("records")


def _lit(v) -> str:
    return "NULL" if v is None else "'" + str(v).replace("'", "''") + "'"


@model(
    "plan.gap",
    kind="FULL",
    grain=["version_id", "fact", "input_code", "plant_code", "material_code", "account_code", "period"],
    depends_on=READS,
    columns=COLUMNS,
    description="The gaps of every IBP plan: lost sales, excess written off, stock above cover and finished stock passing its life, by material, plant, product, customer and period.",
)
def execute(context: ExecutionContext, start: datetime, end: datetime, execution_time: datetime, **kwargs: t.Any) -> t.Iterator[pd.DataFrame]:
    def read(sql: str, *params) -> list[dict]:
        sql = re.sub(r"\b(dims|plan)\.([a-z_]+)\b", lambda m: context.resolve_table(m.group(0)), sql)
        for p in params:
            sql = sql.replace("?", _lit(p), 1)
        return _records(context.fetchdf(sql))
    fact_of = {r["gap_kind"]: r["fact"] for r in read("select fact, gap_kind from dims.ref_fact where gap_kind is not null")}
    balance: dict[str, list[dict]] = {}
    for r in read("select * from plan.material_stock order by version_id, input_code, plant_code, period"):
        balance.setdefault(r["version_id"], []).append(r)
    out = []
    for version, rows in sorted(balance.items()):
        for r in figures(read, version, rows):
            if r["kind"] in fact_of:
                out.append({"version_id": version, "fact": fact_of[r.pop("kind")], **{k: v for k, v in r.items() if k != "kind"}})
    for v in read("select distinct version_id from plan.inventory_flow order by 1"):
        for r in past_life(read, v["version_id"]):
            if r["kind"] in fact_of:
                out.append({"version_id": v["version_id"], "fact": fact_of[r.pop("kind")], **{k: x for k, x in r.items() if k != "kind"}})
    if out:
        yield pd.DataFrame(out, columns=list(COLUMNS))
    else:                                       # nothing to hold: an empty table, not an empty frame
        yield from ()
