"""The bill in use (ambiguity #289, #293): which bill of materials a product is made on at a plant in a period, and what
production draws of each key material through it. One calculation, run in two places — the warehouse
(models/plan/bill_in_use.py, models/plan/material_requirement.py) and a purchasing plan over its own copies
(face/purchasing_plan.py) — so the two give the same answer wherever they are given the same inputs.

Each function returns SQL text with every table named through `T` — the warehouse's resolver, or a purchasing plan's
mapping onto the copies it holds — and nothing else differs between the two.

  bill in use     a product at a plant runs on its standard bill unless a bill in use is held for the period: an
                  approved alternate of that product at that plant, from one period to another. Where two are held for
                  the same period, the one entered last stands. A bill not approved, or not the product's at the plant,
                  is never in use
  requirement     the cases made at the plant × the bill in use's quantity a case × the plant's usage assumption (% of
                  the bill; 100 until someone moves it), for each key material at the plant
  effects         each bill in use with its cases, the line it runs on, the line's hours for those cases and the hours
                  the bill adds — counted with the product's hours on its line (no resource of its own is planned)"""
from __future__ import annotations


def in_use_sql(T) -> str:
    """The bills in use held, one row a period: version × plant × product × period → the bill."""
    return f"""
SELECT a.version_id, a.plant_code, a.material_code, p.period, a.bill_code
FROM {T('plan.bill_in_use_act')} a
JOIN {T('dims.ref_bill')} h ON h.plant_code = a.plant_code AND h.parent_material = a.material_code AND h.bill_code = a.bill_code
                            AND h.approved AND NOT h.is_standard
JOIN {T('dims.dim_period')} p ON p.period >= a.from_period AND p.period <= a.to_period
QUALIFY ROW_NUMBER() OVER (PARTITION BY a.version_id, a.plant_code, a.material_code, p.period ORDER BY a.entered_at DESC) = 1"""


def usage_sql(T) -> str:
    """What production draws of each key material, by the product drawing it and the bill it is on: version × input × plant
    × period × product × bill, the quantity and the usage read. The requirement is its sum (`requirement_sql`)."""
    return f"""
WITH cases AS (SELECT version_id, material_code, plant_code, period, quantity AS cases FROM {T('plan.production_requirement')}),
standard AS (SELECT plant_code, parent_material, bill_code FROM {T('dims.ref_bill')} WHERE is_standard),
chosen AS ({in_use_sql(T)}),
pick AS (
  SELECT c.version_id, c.material_code, c.plant_code, c.period, c.cases, COALESCE(u.bill_code, s.bill_code) AS bill_code
  FROM cases c
  JOIN standard s ON s.plant_code = c.plant_code AND s.parent_material = c.material_code
  LEFT JOIN chosen u ON u.version_id = c.version_id AND u.plant_code = c.plant_code AND u.material_code = c.material_code AND u.period = c.period
)
SELECT p.version_id, b.component_material AS input_code, p.plant_code, p.period, p.material_code, p.bill_code,
       p.cases * b.quantity_per_case * COALESCE(u.value, 100) / 100 AS quantity, COALESCE(u.value, 100) AS usage_pct
FROM pick p
JOIN {T('dims.ref_bom')} b ON b.plant_code = p.plant_code AND b.parent_material = p.material_code AND b.bill_code = p.bill_code
JOIN {T('dims.ref_key_material')} k ON k.input_code = b.component_material AND k.plant_code = p.plant_code
LEFT JOIN {T('plan.assumption_in_force')} u ON u.version_id = p.version_id AND u.period = p.period AND u.assumption_code = 'USAGE_' || p.plant_code"""


def requirement_sql(T) -> str:
    """What production draws of each key material: version × input × plant × period, the quantity and the usage read — the
    sum of `usage_sql` over the products drawing it."""
    return f"""
SELECT version_id, input_code, plant_code, period, SUM(quantity) AS quantity, ANY_VALUE(usage_pct) AS usage_pct
FROM ({usage_sql(T)}) x
GROUP BY version_id, input_code, plant_code, period"""


def bills_read_sql(T) -> str:
    """The bills a working of the requirement drew on, as read (ambiguity #346): version × plant × product × bill, with each
    key material's line on it — what is kept as the bills the plan's requirement was worked from."""
    return f"""
SELECT DISTINCT u.version_id, u.plant_code, u.material_code, u.bill_code, b.component_material, b.quantity_per_case, b.uom
FROM (SELECT DISTINCT version_id, plant_code, material_code, bill_code FROM ({usage_sql(T)}) x) u
JOIN {T('dims.ref_bom')} b ON b.plant_code = u.plant_code AND b.parent_material = u.material_code AND b.bill_code = u.bill_code
JOIN {T('dims.ref_key_material')} k ON k.input_code = b.component_material AND k.plant_code = u.plant_code"""


def effects_sql(T) -> str:
    """Each bill in use, a row a period: its cases, its line, the line's hours for them and the hours the bill adds."""
    return f"""
WITH chosen AS ({in_use_sql(T)}),
route AS (SELECT material_code, plant_code, line_code, rate_cases_per_hour FROM {T('dims.ref_route')}
          QUALIFY ROW_NUMBER() OVER (PARTITION BY material_code, plant_code ORDER BY is_primary DESC, line_code) = 1)
SELECT u.version_id, u.plant_code, u.material_code, u.period, u.bill_code, h.bill_name, COALESCE(c.quantity, 0) AS cases, r.line_code,
       COALESCE(c.quantity, 0) / NULLIF(r.rate_cases_per_hour, 0) AS line_hours, COALESCE(c.quantity, 0) * h.added_hours_per_k / 1000 AS added_hours
FROM chosen u
JOIN {T('dims.ref_bill')} h ON h.plant_code = u.plant_code AND h.parent_material = u.material_code AND h.bill_code = u.bill_code
LEFT JOIN {T('plan.production_requirement')} c ON c.version_id = u.version_id AND c.material_code = u.material_code AND c.plant_code = u.plant_code AND c.period = u.period
LEFT JOIN route r ON r.material_code = u.material_code AND r.plant_code = u.plant_code"""


ACT_COLUMNS = ["material_code", "plant_code", "from_period", "to_period", "bill_code", "reason", "entered_by", "entered_at"]
IN_USE_COLUMNS = {"version_id": "TEXT", "plant_code": "TEXT", "material_code": "TEXT", "period": "TEXT", "bill_code": "TEXT"}
REQUIREMENT_COLUMNS = {"version_id": "TEXT", "input_code": "TEXT", "plant_code": "TEXT", "period": "TEXT", "quantity": "DOUBLE", "usage_pct": "DOUBLE"}
