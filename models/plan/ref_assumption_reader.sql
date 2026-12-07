/* What reads each assumption: one row per assumption × the calculation that uses it, how it uses it, and whether that
   calculation is built. Shown on the assumptions page beside each assumption, so a person changing one sees what will
   move before they save; an assumption with no row here is read by nothing, and the page says so. Kept by hand beside the
   calculations it names — a calculation that starts reading an assumption adds its row; the rows one a plant and one a
   crop are made from the plants and the contracts (ambiguity #295). */
MODEL (name plan.ref_assumption_reader, kind FULL, grain (assumption_code, reader));
SELECT * FROM (VALUES
  ('FX_AUDUSD',    'export prices', 'The plan valued', 'plan.money', NULL,
   'a list price in US dollars ÷ AUD/USD in force in the period of the sale', TRUE),
  ('RETURNS_RATE', 'gross-to-net: returns', 'The plan valued', 'plan.money', NULL,
   'returns and ullage = invoice value × the rate in force in the period', TRUE),
  ('CLAIMS_RATE',  'gross-to-net: claims', 'The plan valued', 'plan.money', NULL,
   'shortage and damage claims = invoice value × the rate in force in the period', TRUE),
  ('CPI',          'opex schedule: last year', 'Opex schedule', 'plan.schedule', NULL,
   'every line on last year: rate = 1 + CPI in force at the first period the schedule plans — one index for its twelve periods', TRUE),
  ('ENERGY_IDX',   'standard: energy', 'Standard by plant', 'plan.rung', 'standard',
   'the standard cost of the input materials linked to the index', FALSE),
  ('TINPLATE_IDX', 'standard: tinplate', 'Standard by plant', 'plan.rung', 'standard',
   'the standard cost of the input materials linked to the index', FALSE),
  ('RESIN_IDX',    'standard: resin', 'Standard by plant', 'plan.rung', 'standard',
   'the standard cost of the input materials linked to the index', FALSE),
  ('SUGAR_IDX',    'standard: sugar', 'Standard by plant', 'plan.rung', 'standard',
   'the standard cost of the input materials linked to the index', FALSE)
) AS t(assumption_code, reader, page_label, page, page_slug, how, built)
UNION ALL                                             -- one a plant: its usage and its efficiency (ambiguity #295)
SELECT 'USAGE_' || n.node_code, 'planned unit cost: usage', 'Material stock', 'plan.material_stock', NULL,
       'the quantity of each input a case at ' || n.node_name || ' consumes = the bill × usage ÷ 100; and the purchase plan''s requirement', TRUE
FROM dims.dim_node n WHERE n.node_kind = 'plant'
UNION ALL
SELECT 'EFFICIENCY_' || n.node_code, 'planned unit cost: efficiency', 'Cost of goods', 'plan.revenue', NULL,
       'the crew hours of a case at ' || n.node_name || ' = the route''s hours ÷ (efficiency ÷ 100)', TRUE
FROM dims.dim_node n WHERE n.node_kind = 'plant'
UNION ALL                                             -- one a crop and region: the yield assumption its contract names
SELECT c.yield_assumption, 'crop intake: ' || string_agg(c.contract_name, '; ' ORDER BY c.contract_code), 'Material stock', 'plan.material_stock', NULL,
       'the crop received in each period of the intake window = the area contracted × the yield at contract × this ÷ 100', TRUE
FROM dims.supply_contract c WHERE c.kind = 'seasonal' AND c.yield_assumption IS NOT NULL GROUP BY c.yield_assumption
