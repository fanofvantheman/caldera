/* Fixed overhead against the standard, by version × plant × fixed pool × period (DEC-20261116-02 point 5,
   DEC-20261116-03 point 8): a plant's money, not a case's.
     as budgeted  the business plan's pool cost in the period less what the standard rate absorbs on the cases it makes itself
               there — the season's shape, nil over the year, and no variance (DEC-20270102-07; ambiguity #475 (d))
     spending  the plan's pool cost in the period less the business plan's in the same period
     volume    the standard rate × (the cases the business plan makes there in the period − the cases the plan makes): a timing
               shift is a variance that reverses. Where it is adverse it is idle capacity — capacity the business plan meant to
               use in the period and the plan does not
   Summed over the pools they are plan.standard_absorption's three. Only where the rate is held from
   the business plan of the period's year; on the business plan itself spending and volume are nil. */
MODEL (name plan.fixed_variance, kind FULL, grain (version_id, plant_code, pool_code, period));
WITH rate AS (                                         -- the standard rate per case of each fixed pool, as the plan holds it
  SELECT DISTINCT version_id, plant_code, period, pool_code, per_case, denominator_version
  FROM plan.planned_unit_cost_pool WHERE component = 'fixed_overhead' AND fixed_held
),
cases AS (SELECT version_id, plant_code, period, SUM(made) AS cases FROM plan.cases_made GROUP BY ALL)
SELECT p.version_id, p.plant_code, p.pool_code, p.period, r.denominator_version AS set_on, p.amount AS incurred, b.amount AS budget_incurred,
       r.per_case AS std_rate, c.cases, r.per_case * c.cases AS absorbed, bc.cases AS budget_cases,
       b.amount - r.per_case * COALESCE(bc.cases, 0) AS as_budgeted,
       p.amount - b.amount AS spending, r.per_case * (COALESCE(bc.cases, 0) - COALESCE(c.cases, 0)) AS volume,
       GREATEST(0, r.per_case * (COALESCE(bc.cases, 0) - COALESCE(c.cases, 0))) AS idle
FROM plan.cost_pool_rate p
JOIN rate r ON r.version_id = p.version_id AND r.plant_code = p.plant_code AND r.pool_code = p.pool_code AND r.period = p.period
LEFT JOIN plan.cost_pool_rate b ON b.version_id = r.denominator_version AND b.plant_code = p.plant_code AND b.pool_code = p.pool_code AND b.period = p.period
LEFT JOIN cases c ON c.version_id = p.version_id AND c.plant_code = p.plant_code AND c.period = p.period
LEFT JOIN cases bc ON bc.version_id = r.denominator_version AND bc.plant_code = p.plant_code AND bc.period = p.period
WHERE p.component = 'fixed_overhead'
