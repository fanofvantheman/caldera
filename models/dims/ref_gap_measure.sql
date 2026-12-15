/* The measures a gap is figured in and a fact is valued in (ambiguity #343 (g)): each kept apart, never added. A measure
   holds no limits: they are held by fact (dims.ref_delegation_limit, ambiguity #383 (e)). `worked_from` — a measure worked from the others (operating profit: gross profit,
   less opex, less depreciation); `stock` — a balance, read at its largest in a window, not summed. The build's list, not the
   business's: a new measure is a capability. */
MODEL (name dims.ref_gap_measure, kind FULL, grain (measure));
SELECT * FROM (VALUES
  ('gross_profit',     'gross profit',     1, NULL,                              FALSE),
  ('operating_profit', 'operating profit', 2, 'gross_profit+opex+depreciation',  FALSE),
  ('opex',             'opex',             3, NULL,                              FALSE),
  ('working_capital',  'working capital',  4, NULL,                              TRUE),
  ('depreciation',     'depreciation',     5, NULL,                              FALSE)
) AS t (measure, measure_name, ord, worked_from, stock)
