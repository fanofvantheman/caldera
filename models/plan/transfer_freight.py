"""The freight on transfers between plants on each IBP plan (ambiguity #288, #292, #375): for every transfer as last
published on a plan, the pallets it moves, the freight worked from the lane's rate in force, the amount typed by logistics
where one was — typed against the transfer in the main plan (plan.transfer_freight_act, #377 (c)); a published file of the
older form, which carried it as the transfer's third row (freight, at the plant it leaves, the amount in the price column),
is still read where nothing has been typed since — and what stands: the typed amount over the worked one (`calc.freight`).
Booked as a cost of the period it moves in, on 6510 Freight between plants in the logistics cost centre (entity CF): the
opex schedule fills that line from here. The transfer's value and the receiving plant's cost basis are untouched."""
from __future__ import annotations

import typing as t
from datetime import datetime

import pandas as pd
from sqlmesh import ExecutionContext, model

from calc.freight import pallets, rate_in_force, standing, worked

COLUMNS = {"act_id": "TEXT", "version_id": "TEXT", "input_code": "TEXT", "from_plant": "TEXT", "to_plant": "TEXT", "period": "TEXT", "quantity": "DOUBLE",
           "pallets": "DOUBLE", "rate_per_pallet": "DOUBLE", "worked": "DOUBLE", "typed": "DOUBLE", "amount": "DOUBLE", "stands": "TEXT",
           "entity_code": "TEXT", "cost_centre_code": "TEXT", "account_code": "TEXT", "entered_by": "TEXT", "entered_at": "TEXT"}


def _records(df: pd.DataFrame) -> list[dict]:
    df = df.astype(object)
    return df.where(df.notna(), None).to_dict("records")


@model(
    name="plan.transfer_freight",
    kind="FULL",
    grain=["version_id", "input_code", "from_plant", "to_plant", "period"],
    depends_on=["dims.reg_freight_rate", "dims.ref_storage_attribute", "plan.transfer_freight_act"],
    columns=COLUMNS,
    description="Freight on transfers between plants as published on each plan: the pallets, the worked amount, the typed amount, and what stands.",
)
def execute(context: ExecutionContext, start: datetime, end: datetime, execution_time: datetime, **kwargs: t.Any) -> t.Iterator[pd.DataFrame]:
    T = context.resolve_table
    moves = _records(context.fetchdf(f"""
        WITH rows AS (
          SELECT regexp_replace(act_id::TEXT, '-[OIF]$', '') AS act_id, action::TEXT AS action, version_id::TEXT AS version_id, input_code::TEXT AS input_code,
                 plant_code::TEXT AS plant_code, period::TEXT AS period, TRY_CAST(NULLIF(quantity::TEXT, '') AS DOUBLE) AS quantity,
                 TRY_CAST(NULLIF(price::TEXT, '') AS DOUBLE) AS price, entered_by::TEXT AS entered_by, entered_at::TEXT AS entered_at
          FROM bronze.reg_purchase_act
          WHERE COALESCE(source_file, '') LIKE 'published-%' AND action::TEXT IN ('move_out', 'move_in', 'freight')
        )
        SELECT o.act_id, o.version_id, o.input_code, o.plant_code AS from_plant, i.plant_code AS to_plant, o.period, o.quantity,
               f.price AS typed, o.entered_by, o.entered_at
        FROM rows o JOIN rows i ON i.act_id = o.act_id AND i.version_id = o.version_id AND i.action = 'move_in'
        LEFT JOIN rows f ON f.act_id = o.act_id AND f.version_id = o.version_id AND f.action = 'freight'
        WHERE o.action = 'move_out'
        QUALIFY ROW_NUMBER() OVER (PARTITION BY o.version_id, o.input_code, o.plant_code, i.plant_code, o.period ORDER BY o.entered_at DESC, o.act_id DESC) = 1"""))
    typed = {(r["version_id"], r["input_code"], r["from_plant"], r["to_plant"], r["period"]): r for r in _records(context.fetchdf(
        f"select version_id, input_code, from_plant, to_plant, period, amount, entered_by, entered_at from {T('plan.transfer_freight_act')}"))}
    for m in moves:                             # typed in the main plan stands over the older form's third row
        k = typed.get((m["version_id"], m["input_code"], m["from_plant"], m["to_plant"], m["period"]))
        if k:
            m["typed"] = k["amount"]
    rates = _records(context.fetchdf(f"select from_plant, to_plant, rate_from, rate_per_pallet from {T('dims.reg_freight_rate')}"))
    upp = {r["item_code"]: r["units_per_pallet"] for r in _records(context.fetchdf(
        f"select item_code, units_per_pallet from {T('dims.ref_storage_attribute')} where item_kind = 'input'"))}
    out = []
    for m in moves:
        rate = rate_in_force(rates, m["from_plant"], m["to_plant"], m["period"])
        w = worked(m["quantity"], upp.get(m["input_code"]), rate)
        amount, stands = standing(m["typed"], w)
        out.append({**m, "pallets": pallets(m["quantity"], upp.get(m["input_code"])), "rate_per_pallet": rate, "worked": w, "amount": amount, "stands": stands,
                    "entity_code": "CF", "cost_centre_code": "CC_LOG", "account_code": "6510"})
    if out:
        yield pd.DataFrame(out, columns=list(COLUMNS))
    else:                                       # nothing to hold: an empty table, not an empty frame
        yield from ()
