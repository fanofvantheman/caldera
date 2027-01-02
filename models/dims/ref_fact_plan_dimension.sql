/* The grain a plan holds a fact at, where it is not the grain of the plan that owns the number (ambiguity #395 (f), #398;
   DEC-20261218-01 points 6 and 7): a row a fact, plan, dimension and level, of a plan that holds the fact by declaration
   (dims.ref_fact_plan). No row for a fact and plan: it is held there at the owner's grain (dims.ref_fact_dimension). The
   finer grain is always the owner's, so a fact taken is held at the owner's grain or one it totals to
   (dims.ref_level_total) — a dimension left out is totalled over, and only where its members add — and a grain no
   totalling reaches is an allocation. Both are refused where they do not hold, in dims.fact_in_plan. */
MODEL (name dims.ref_fact_plan_dimension, kind FULL, grain (fact, plan, dimension, level), audits (fact_plan_dimension_known));
WITH t AS (SELECT * FROM (VALUES
  -- sales volume as financial planning holds it, in the forecast and the budget alike (CH, 2026-12-31; ambiguity #457 (d)): the IBP
  -- plan's ship-to × material × period totalled to channel × brand × period, and adjusted there
  ('demand_forecast',          'forecast', 'customer', 'channel'),
  ('demand_forecast',          'forecast', 'material', 'brand'),
  ('demand_forecast',          'forecast', 'period',   'period'),
  ('demand_forecast',          'budget',   'customer', 'channel'),
  ('demand_forecast',          'budget',   'material', 'brand'),
  ('demand_forecast',          'budget',   'period',   'period'),
  -- the list price, the promotions, the terms and the revenues worked from them, at the grain the volume is taken at (ambiguity #462 (o))
  ('sales_prices', 'forecast', 'customer', 'channel'),
  ('sales_prices', 'forecast', 'material', 'brand'),
  ('sales_prices', 'forecast', 'period', 'period'),
  ('sales_prices', 'budget', 'customer', 'channel'),
  ('sales_prices', 'budget', 'material', 'brand'),
  ('sales_prices', 'budget', 'period', 'period'),
  ('promotions', 'forecast', 'customer', 'channel'),
  ('promotions', 'forecast', 'material', 'brand'),
  ('promotions', 'forecast', 'period', 'period'),
  ('promotions', 'budget', 'customer', 'channel'),
  ('promotions', 'budget', 'material', 'brand'),
  ('promotions', 'budget', 'period', 'period'),
  ('revenue', 'forecast', 'customer', 'channel'),
  ('revenue', 'forecast', 'material', 'brand'),
  ('revenue', 'forecast', 'period', 'period'),
  ('revenue', 'budget', 'customer', 'channel'),
  ('revenue', 'budget', 'material', 'brand'),
  ('revenue', 'budget', 'period', 'period'),
  ('gross_revenue', 'forecast', 'customer', 'channel'),
  ('gross_revenue', 'forecast', 'material', 'brand'),
  ('gross_revenue', 'forecast', 'period', 'period'),
  ('gross_revenue', 'budget', 'customer', 'channel'),
  ('gross_revenue', 'budget', 'material', 'brand'),
  ('gross_revenue', 'budget', 'period', 'period'),
  ('terms', 'forecast', 'customer', 'channel'),
  ('terms', 'forecast', 'term', 'term'),
  ('terms', 'budget', 'customer', 'channel'),
  ('terms', 'budget', 'term', 'term'),
  -- the purchases as finance takes them, in the forecast and the budget alike: the sources summed (DEC-20261116-04 point 5)
  ('purchases_under_contract', 'forecast', 'material', 'material'),
  ('purchases_under_contract', 'forecast', 'site',     'plant'),
  ('purchases_under_contract', 'forecast', 'period',   'period'),
  ('purchases_open_market',    'forecast', 'material', 'material'),
  ('purchases_open_market',    'forecast', 'site',     'plant'),
  ('purchases_open_market',    'forecast', 'period',   'period'),
  ('purchases_under_contract', 'budget',   'material', 'material'),
  ('purchases_under_contract', 'budget',   'site',     'plant'),
  ('purchases_under_contract', 'budget',   'period',   'period'),
  ('purchases_open_market',    'budget',   'material', 'material'),
  ('purchases_open_market',    'budget',   'site',     'plant'),
  ('purchases_open_market',    'budget',   'period',   'period')
) AS t (fact, plan, dimension, level)),
n AS (SELECT *, ROW_NUMBER() OVER () AS ord FROM t)      -- the grain in words is said in the rows' order
SELECT n.fact, n.plan, n.dimension, n.level, n.ord,
       (n.dimension, n.level) IN (SELECT (dimension, level) FROM dims.ref_dimension) AS dimension_known,
       (n.fact, n.plan) IN (SELECT (fact, plan) FROM dims.ref_fact_plan) AS held_known
FROM n
