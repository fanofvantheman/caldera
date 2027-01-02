/* A material's actual cost per case in an actual period, as a share (DEC-20261117-01 point 4): its standard on its cases
   plus its share of each pool's variance at its plant, in proportion to the standard it absorbed from that pool — so each
   pool's actual per case is the standard's × actual ÷ absorbed at the plant. No other allocation is offered, and the page
   marks the figure as apportioned. Summed over the materials at a plant it is the ledger's cost, to the dollar.
   Only where the period's year has a standard: the variance lines are whole by component — material, labour, variable
   overhead, fixed overhead — with nothing split into price and usage or rate and efficiency (point 5).
   A finished good bought in has no standard: its actual cost is what the ledger booked for the goods bought in at the plant, by the
   price each is bought at on its cases, whole in material and with no variance (ambiguity #474 (d)).
   By version, as plan.actual_cost_pool (ambiguity #417 (xiv)): ACTUAL from the actuals, each plan from its own copy. */
MODEL (name plan.actual_unit_cost, kind FULL, grain (version_id, material_code, period));
WITH route AS (SELECT material_code, plant_code FROM dims.ref_route WHERE is_primary),
shipped AS (
  SELECT 'ACTUAL' AS version_id, material_code, period, cases FROM history.shipments
  UNION ALL SELECT version_id, material_code, period, cases FROM plan.version_shipments
),
cases AS (
  SELECT s.version_id, s.material_code, r.plant_code, s.period, p.fiscal_year::INT AS fiscal_year, SUM(s.cases) AS cases
  FROM shipped s JOIN route r USING (material_code) JOIN dims.dim_period p ON p.period = s.period GROUP BY ALL
),
pool AS (
  SELECT c.version_id, c.material_code, c.plant_code, c.period, c.fiscal_year, c.cases, s.pool_code, s.component, s.std_per_case, a.actual, a.absorbed, s.set_on,
         s.std_per_case * COALESCE(a.actual, 0) / NULLIF(a.absorbed, 0) AS actual_per_case
  FROM cases c
  JOIN plan.standard_cost_pool s ON s.material_code = c.material_code AND s.plant_code = c.plant_code AND s.fiscal_year = c.fiscal_year
  LEFT JOIN plan.actual_cost_pool a ON a.version_id = c.version_id AND a.plant_code = c.plant_code AND a.pool_code = s.pool_code AND a.period = c.period
  WHERE c.cases > 0
)
SELECT version_id, material_code, ANY_VALUE(plant_code) AS plant_code, period, ANY_VALUE(fiscal_year) AS fiscal_year, ANY_VALUE(set_on) AS set_on, ANY_VALUE(cases) AS cases,
       SUM(CASE WHEN component = 'material' THEN actual_per_case END) AS material_cost,
       SUM(CASE WHEN component = 'labour' THEN actual_per_case END) AS labour_cost,
       SUM(CASE WHEN component = 'variable_overhead' THEN actual_per_case END) AS variable_overhead,
       SUM(CASE WHEN component = 'fixed_overhead' THEN actual_per_case END) AS fixed_overhead,
       SUM(actual_per_case) AS unit_cost,
       SUM(CASE WHEN component = 'material' THEN std_per_case END) AS std_material,
       SUM(CASE WHEN component = 'labour' THEN std_per_case END) AS std_labour,
       SUM(CASE WHEN component = 'variable_overhead' THEN std_per_case END) AS std_variable,
       SUM(CASE WHEN component = 'fixed_overhead' THEN std_per_case END) AS std_fixed,
       SUM(std_per_case) AS std_cost,
       SUM(CASE WHEN component = 'material' THEN actual_per_case - std_per_case END) AS var_material,
       SUM(CASE WHEN component = 'labour' THEN actual_per_case - std_per_case END) AS var_labour,
       SUM(CASE WHEN component = 'variable_overhead' THEN actual_per_case - std_per_case END) AS var_oh,
       SUM(CASE WHEN component = 'fixed_overhead' THEN actual_per_case - std_per_case END) AS fixed_oh,
       SUM(actual_per_case - std_per_case) AS var_total
FROM pool GROUP BY version_id, material_code, period
UNION ALL
SELECT b.version_id, b.material_code, b.plant_code, b.period, b.fiscal_year, NULL, b.cases, b.per_case, NULL, NULL, NULL, b.per_case,
       NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL
FROM (
  SELECT s.version_id, s.material_code, c.plant_code, s.period, p.fiscal_year::INT AS fiscal_year, s.cases,
         a.actual * pr.price / NULLIF(SUM(s.cases * pr.price) OVER (PARTITION BY s.version_id, c.plant_code, s.period), 0) AS per_case
  FROM (SELECT version_id, material_code, period, SUM(cases) AS cases FROM shipped GROUP BY ALL) s
  JOIN dims.product_source c ON c.material_code = s.material_code AND c.source = 'bought'
  JOIN (SELECT material_code, MIN_BY(price, price_from) AS price FROM dims.reg_input_price GROUP BY 1) pr ON pr.material_code = s.material_code
  JOIN dims.dim_period p ON p.period = s.period
  JOIN plan.actual_cost_pool a ON a.version_id = s.version_id AND a.plant_code = c.plant_code AND a.pool_code = 'BOUGHT_IN' AND a.period = s.period
  WHERE s.cases > 0
) b
