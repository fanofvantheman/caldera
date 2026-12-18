/* The grain a planning process holds a fact at, where it is not the grain of the process that owns the number (ambiguity
   #395 (f); DEC-20261218-01 points 6 and 7): a row a fact, process, dimension and level, of a process that holds the fact
   by declaration (dims.ref_fact_process). No row for a fact and process: it is held there at the owner's grain
   (dims.ref_fact_dimension). The finer grain is always the owner's, so a fact taken is held at the owner's grain or one
   it totals to (dims.ref_level_total) — a dimension left out is totalled over, and only where its members add — and a
   grain no totalling reaches is an allocation. Both are refused where they do not hold, in dims.fact_in_process. */
MODEL (name dims.ref_fact_process_dimension, kind FULL, grain (fact, process, dimension, level), audits (fact_process_dimension_known));
WITH t AS (SELECT * FROM (VALUES
  -- the purchases as finance takes them: the sources summed (DEC-20261116-04 point 5)
  ('purchases_under_contract', 'financial', 'material', 'material'),
  ('purchases_under_contract', 'financial', 'site',     'plant'),
  ('purchases_under_contract', 'financial', 'period',   'period'),
  ('purchases_open_market',    'financial', 'material', 'material'),
  ('purchases_open_market',    'financial', 'site',     'plant'),
  ('purchases_open_market',    'financial', 'period',   'period')
) AS t (fact, process, dimension, level)),
n AS (SELECT *, ROW_NUMBER() OVER () AS ord FROM t)      -- the grain in words is said in the rows' order
SELECT n.fact, n.process, n.dimension, n.level, n.ord,
       (n.dimension, n.level) IN (SELECT (dimension, level) FROM dims.ref_dimension) AS dimension_known,
       (n.fact, n.process) IN (SELECT (fact, process) FROM dims.ref_fact_process) AS held_known
FROM n
