/* The measures a gap is figured in (ambiguity #343 (g), #425 (e)): each kept apart, never added. The build keeps no profit of
   its own here: a measure for each definition the business has declared (dims.profit_definition), under the business's name
   for it, the one steered by first and marked; a gap's amounts are counted in each by the lines they stand on
   (dims.ref_gap_amount, dims.profit_amount_coverage). What is left of the build's is working capital, a balance — read at its
   largest in a window, not summed (`stock`). A measure holds no limits: they are held by fact (dims.ref_delegation_limit).
   `worked_from` stays empty: no measure is worked from another. */
MODEL (name dims.ref_gap_measure, kind FULL, grain (measure));
WITH defs AS (SELECT DISTINCT definition, definition_name, steered FROM dims.profit_definition)
SELECT 'profit_' || definition AS measure, definition_name AS measure_name,
       ROW_NUMBER() OVER (ORDER BY steered DESC, definition_name) AS ord, NULL::TEXT AS worked_from, FALSE AS stock, definition, steered
FROM defs
UNION ALL
SELECT 'working_capital', 'working capital', 1000, NULL, TRUE, NULL, FALSE
