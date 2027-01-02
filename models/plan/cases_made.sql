/* The cases of each material a plan makes and sells, by version × material × period, at the plant it is costed at (ambiguity #475):
   made — the plan's production (plan.production_requirement); sold — the demand plan's. A plan that packs a season makes in a few
   periods what it sells in twelve. `weight` is what a year's average over a plan's own cases is taken on: the cases made, or
   the cases sold of a material the plan makes none of in the year. A good bought in is made nowhere and is not here. */
MODEL (name plan.cases_made, kind FULL, grain (version_id, material_code, period));
WITH sold AS (SELECT version_id, material_code, period, SUM(cases) AS cases FROM plan.demand_financialised GROUP BY ALL),
made AS (SELECT version_id, material_code, period, SUM(quantity) AS cases FROM plan.production_requirement GROUP BY ALL),
route AS (SELECT material_code, plant_code FROM dims.ref_route WHERE is_primary),
x AS (
  SELECT COALESCE(s.version_id, m.version_id) AS version_id, COALESCE(s.material_code, m.material_code) AS material_code, COALESCE(s.period, m.period) AS period,
         COALESCE(s.cases, 0) AS sold, COALESCE(m.cases, 0) AS made
  FROM sold s FULL JOIN made m ON m.version_id = s.version_id AND m.material_code = s.material_code AND m.period = s.period
)
SELECT x.version_id, x.material_code, r.plant_code, x.period, p.fiscal_year::INT AS fiscal_year, x.sold, x.made,
       CASE WHEN SUM(x.made) OVER (PARTITION BY x.version_id, x.material_code, p.fiscal_year) > 0 THEN x.made ELSE x.sold END AS weight
FROM x JOIN route r USING (material_code) JOIN dims.dim_period p ON p.period = x.period
