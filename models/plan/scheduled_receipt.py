"""The scheduled receipts standing in each plan (ambiguity #388 (e)): the ERP's orders as each plan reads them, worked by the one
rule a plan of one's own and a push read by too (`calc.purchases.standing_orders`). At a plant whose owner has pushed them, the
orders are the piece pushed (plan.scheduled_receipt_act), and they move only by the next push. Until then they are as taken with
the plan's cut: the world's extract, which stands in for every plan's cut, and any order seen during the cycle on or before the
day the plan was named. An order seen after that is not in the plan until its owner pulls it and pushes. Read by the material
balance (plan.material_stock), and by a plan of one's own at a plant its owner does not keep them at, by its consumption copy."""
from __future__ import annotations

import typing as t
from datetime import datetime

import pandas as pd
from sqlmesh import ExecutionContext, model

from calc.purchases import ORDER_COLUMNS, period_finder, standing_orders

COLUMNS = {"version_id": "TEXT", **{c: "TEXT" for c in ORDER_COLUMNS}, "quantity": "DOUBLE", "delivered_quantity": "DOUBLE", "ordered_quantity": "DOUBLE",
           "period": "TEXT", "first_due": "TEXT", "times_moved": "INT", "delivered": "BOOLEAN", "pushed": "BOOLEAN"}


def _records(df: pd.DataFrame) -> list[dict]:
    df = df.astype(object)
    return df.where(df.notna(), None).to_dict("records")


@model(
    name="plan.scheduled_receipt",
    kind="FULL",
    grain=["version_id", "order_no", "line_no"],
    depends_on=["dims.ref_open_order", "plan.scheduled_receipt_act", "dims.ctl_version", "plan.version_act", "plan.version_state", "dims.dim_period"],
    columns=COLUMNS,
    description="The orders standing in each plan: as their owner pushed them at a plant, else as taken with the plan's cut.",
)
def execute(context: ExecutionContext, start: datetime, end: datetime, execution_time: datetime, **kwargs: t.Any) -> t.Iterator[pd.DataFrame]:
    T = context.resolve_table
    fetch = lambda sql: _records(context.fetchdf(sql))
    cal = fetch(f"select period, period_start, period_end from {T('dims.dim_period')}")
    of = period_finder(cal)
    end_of = {c["period"]: c["period_end"] for c in cal}
    versions = fetch(f"""select v.version_id, v.from_period,
                                coalesce((select min(a.entered_on) from {T('plan.version_act')} a where a.version_id = coalesce(s.named_first, v.version_id) and a.act = 'name'),
                                         strftime(coalesce(f.named_on, v.named_on), '%Y-%m-%d'), '') as named_at
                         from {T('dims.ctl_version')} v left join {T('plan.version_state')} s on s.version_id = v.version_id
                         left join {T('dims.ctl_version')} f on f.version_id = s.named_first   -- a fork keeps the cut of the plan it was forked from (#469 (a))
                         where v.version_kind <> 'actual' and v.from_period is not null""")
    seen = fetch(f"select * from {T('dims.ref_open_order')}")
    pushed = fetch(f"select * from {T('plan.scheduled_receipt_act')} where order_no is not null")
    pieces = {(r["version_id"], r["plant_code"]) for r in fetch(f"select distinct version_id, plant_code from {T('plan.scheduled_receipt_act')}")}
    out: list[dict] = []
    for v in versions:
        close = end_of.get(v["from_period"])
        if close is None:
            continue
        named = str(v["named_at"] or "")[:10]
        cut = [o for o in seen if not o["during_cycle"] or str(o["seen_on"])[:10] <= named]
        plants = sorted({o["plant_code"] for o in cut} | {pl for (vv, pl) in pieces if vv == v["version_id"]})
        for pl in plants:
            mine = (v["version_id"], pl) in pieces
            rows = [o for o in pushed if o["version_id"] == v["version_id"] and o["plant_code"] == pl] if mine else [o for o in cut if o["plant_code"] == pl]
            for o in standing_orders(rows, close, of):
                out.append({"version_id": v["version_id"], **{c: (None if o.get(c) is None else str(o[c])[:10] if c.endswith(("_on", "_date")) else o.get(c)) for c in ORDER_COLUMNS},
                            "quantity": o["quantity"], "delivered_quantity": o.get("delivered_quantity"), "ordered_quantity": o["ordered_quantity"],
                            "period": o["period"], "first_due": o["first_due"], "times_moved": o["times_moved"], "delivered": o["delivered"], "pushed": mine})
    if out:
        yield pd.DataFrame(out, columns=list(COLUMNS))
    else:
        yield from ()
