/* Under- or over-absorption, a line of its own (DEC-20261115-04 point 3, DEC-20261115-06 point 3): each plant's fixed
   overhead (its fixed pools, DEC-20261116-03) in a planned period against what the standard absorbs on the cases the version makes there — the period's fixed
   overhead per case × cases. Positive is under-absorbed: fixed cost the cases made do not carry; a plant that packs a season
   carries more than it incurs in the campaign and less the rest of the year. Never folded into the unit
   cost.
   Where the rate is held from the business plan of the period's year, the amount splits in three (caldera #48, #475 (d); DEC-20270102-07):
     as_budgeted   the business plan's incurred less what the rate absorbs on the cases it makes itself in the period — the season's
                   shape, nil over the year, and no variance
     cost_moved    the plan's fixed overhead incurred less the business plan's in the same period — the cost moved
     volume_moved  the rate × (the cases the business plan makes in the period − the cases the plan makes) — the volume moved
   They sum to the amount not absorbed. On the business plan itself the last two are nil. A period whose rate is the plan's
   own (no business plan for its year) is not split. */
MODEL (name plan.standard_absorption, kind FULL, grain (version_id, plant_code, period));
WITH fixed AS (                                      -- the fixed pools' lines at the plant, as the map declares them
  SELECT version_id, plant_code, period, SUM(lines_amount) AS fixed_lines
  FROM plan.cost_pool_rate WHERE component = 'fixed_overhead' GROUP BY ALL
),
absorbed AS (
  SELECT d.version_id, s.plant_code, d.period, SUM(d.cases) AS cases, SUM(d.cases * s.fixed_overhead) AS absorbed, SUM(d.cases * s.labour_cost) AS direct_labour,
         ANY_VALUE(s.fixed_overhead) AS fixed_overhead, ANY_VALUE(s.denominator_version) AS rate_version, BOOL_AND(s.fixed_held) AS fixed_held
  FROM (SELECT version_id, material_code, period, made AS cases FROM plan.cases_made) d
  JOIN plan.planned_unit_cost s USING (version_id, material_code, period) WHERE NOT s.bought GROUP BY ALL     -- a case bought in absorbs nothing
),
incurred AS (
  SELECT f.version_id, f.plant_code, f.period, f.fixed_lines, a.direct_labour, f.fixed_lines - COALESCE(a.direct_labour, 0) AS fixed_overhead_incurred,
         a.cases, a.fixed_overhead AS fixed_per_case, a.absorbed, a.rate_version, COALESCE(a.fixed_held, FALSE) AS fixed_held
  FROM fixed f LEFT JOIN absorbed a USING (version_id, plant_code, period)
)
SELECT i.version_id, i.plant_code, i.period, i.fixed_lines, i.direct_labour, i.fixed_overhead_incurred, i.cases, i.fixed_per_case, i.absorbed,
       i.fixed_overhead_incurred - COALESCE(i.absorbed, 0) AS under_absorbed,
       i.rate_version, i.fixed_held, b.fixed_overhead_incurred AS rate_version_incurred,
       CASE WHEN i.fixed_held THEN i.fixed_overhead_incurred - b.fixed_overhead_incurred END AS cost_moved,
       CASE WHEN i.fixed_held THEN b.fixed_overhead_incurred - COALESCE(b.absorbed, 0) END AS as_budgeted,
       CASE WHEN i.fixed_held THEN COALESCE(b.absorbed, 0) - COALESCE(i.absorbed, 0) END AS volume_moved
FROM incurred i
LEFT JOIN incurred b ON i.fixed_held AND b.version_id = i.rate_version AND b.plant_code = i.plant_code AND b.period = i.period
