/* The standard's material, input by input: material × plant × fiscal year × input, set on the business plan of the year
   (DEC-20261116-02 point 2) — the standard usage, the input's quantity over the year ÷ the business plan's cases of the
   material over the year (an input a bill takes in some periods only, its share of the year), and the standard price, the input's cost
   over the year ÷ its quantity over the year on the business plan's own cases. It holds because the business plan is
   closed. A year with no business plan, or a material it plans no cases of, has no standard.
   The business plan's cases run on the bills it expects (plan.bill_in_use, as every plan's do), so an alternate expected
   in the year is in the standard as its share of the year (ambiguity #367). Beside the usage, the bill's own quantity
   before the plant's usage assumption, as the bill and usage variances read the two apart.
   Every input a bill of the material at the plant takes has a standard price — approved or not (ambiguity #390, #392 (h)) — so a move in its cost reads as
   price wherever a plan takes it (ambiguity #367 (f)): where the business plan's cases took the input at the plant, the
   price the standard has for it there — its cost over its quantity across the plant's materials where this material did
   not take it; elsewhere what the business plan values the input at over the year — its balance's cost where it has one,
   else its price in force — the mean of the year's periods. An input the business plan's cases did not take at this
   material has a usage of nil (taken false). */
MODEL (name plan.standard_input, kind FULL, grain (material_code, plant_code, fiscal_year, input_code));
WITH bp AS (
  SELECT fiscal_year::INT AS fiscal_year, version_id AS bp_version FROM dims.ctl_version
  WHERE version_kind = 'business_plan' AND base_version IS NULL
  QUALIFY ROW_NUMBER() OVER (PARTITION BY fiscal_year ORDER BY named_on, version_id) = 1
),
cases AS (SELECT version_id, material_code, period, SUM(cases) AS cases FROM plan.demand_financialised GROUP BY ALL),
taken AS (                                            -- what the business plan's own cases took over its year
  SELECT i.material_code, i.plant_code, b.fiscal_year, i.input_code, ANY_VALUE(i.pool_code) AS pool_code, b.bp_version AS set_on,
         SUM(COALESCE(i.bill_quantity, i.quantity * 100 / COALESCE(u.value, 100)) * c.cases) AS bill_qty,
         SUM(i.per_case * c.cases) AS cost, SUM(i.quantity * c.cases) AS qty
  FROM plan.planned_material_input i
  JOIN dims.dim_period p ON p.period = i.period
  JOIN bp b ON b.bp_version = i.version_id AND b.fiscal_year = p.fiscal_year::INT
  JOIN cases c ON c.version_id = i.version_id AND c.material_code = i.material_code AND c.period = i.period
  LEFT JOIN plan.assumption_in_force u ON u.version_id = i.version_id AND u.period = i.period AND u.assumption_code = 'USAGE_' || i.plant_code
  WHERE c.cases > 0
  GROUP BY i.material_code, i.plant_code, b.fiscal_year, i.input_code, b.bp_version
),
mats AS (                                             -- the materials with a standard, and the business plan's cases of each
  SELECT l.material_code, l.plant_code, b.fiscal_year, b.bp_version AS set_on, SUM(c.cases) AS bp_cases
  FROM plan.planned_labour l JOIN dims.dim_period p ON p.period = l.period
  JOIN bp b ON b.bp_version = l.version_id AND b.fiscal_year = p.fiscal_year::INT
  JOIN cases c ON c.version_id = l.version_id AND c.material_code = l.material_code AND c.period = l.period
  WHERE c.cases > 0 AND l.material_code IN (SELECT material_code FROM taken) GROUP BY ALL
),
any_bill AS (                                         -- every input a bill of the material at its plant takes
  SELECT DISTINCT m.material_code, m.plant_code, m.fiscal_year, m.set_on, m.bp_cases, bo.component_material AS input_code, pl.pool_code
  FROM mats m
  JOIN dims.ref_bill bh ON bh.plant_code = m.plant_code AND bh.parent_material = m.material_code
  JOIN dims.ref_bom bo ON bo.plant_code = m.plant_code AND bo.parent_material = m.material_code AND bo.bill_code = bh.bill_code
  JOIN dims.dim_input_material im ON im.material_code = bo.component_material AND im.material_type <> 'utility'
  JOIN dims.ref_cost_pool pl ON pl.input_type = im.material_type
),
at_plant AS (SELECT plant_code, fiscal_year, input_code, SUM(cost) / NULLIF(SUM(qty), 0) AS price FROM taken GROUP BY ALL),
stock AS (                                            -- a key raw material: what the business plan's balance values its consumption at
  SELECT version_id, input_code, plant_code, period, COALESCE(consumption_value / NULLIF(consumption_quantity, 0), average_cost) AS avg_cost
  FROM plan.material_stock WHERE version_id NOT IN (SELECT version_id FROM plan.purchase_published_version)
  UNION ALL
  SELECT version_id, input_code, plant_code, period, COALESCE(consumption_value / NULLIF(consumption_quantity, 0), average_cost) AS avg_cost
  FROM plan.material_stock_published
),
valued AS (                                           -- what the business plan values an input at over the year, the mean of its periods
  SELECT x.plant_code, x.fiscal_year, x.input_code, AVG(COALESCE(s.avg_cost, pr.price)) AS price
  FROM (SELECT DISTINCT plant_code, fiscal_year, set_on, input_code FROM any_bill) x
  JOIN dims.dim_period p ON p.fiscal_year::INT = x.fiscal_year
  JOIN plan.input_price_in_force pr ON pr.version_id = x.set_on AND pr.period = p.period AND pr.input_code = x.input_code
  LEFT JOIN stock s ON s.version_id = x.set_on AND s.input_code = x.input_code AND s.plant_code = x.plant_code AND s.period = p.period
  GROUP BY ALL
)
SELECT t.material_code, t.plant_code, t.fiscal_year, t.input_code, t.pool_code, t.set_on,
       t.qty / m.bp_cases AS std_quantity, t.bill_qty / m.bp_cases AS std_bill_quantity,
       t.cost / NULLIF(t.qty, 0) AS std_price, m.bp_cases, TRUE AS taken
FROM taken t JOIN mats m USING (material_code, plant_code, fiscal_year)
UNION ALL
SELECT a.material_code, a.plant_code, a.fiscal_year, a.input_code, a.pool_code, a.set_on, 0.0, 0.0,
       COALESCE(ap.price, v.price), a.bp_cases, FALSE
FROM any_bill a
LEFT JOIN at_plant ap ON ap.plant_code = a.plant_code AND ap.fiscal_year = a.fiscal_year AND ap.input_code = a.input_code
LEFT JOIN valued v ON v.plant_code = a.plant_code AND v.fiscal_year = a.fiscal_year AND v.input_code = a.input_code
WHERE NOT EXISTS (SELECT 1 FROM taken t WHERE t.material_code = a.material_code AND t.plant_code = a.plant_code
                    AND t.fiscal_year = a.fiscal_year AND t.input_code = a.input_code)
