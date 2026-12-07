/* The supply contracts key raw materials are bought under (ambiguity #285, #286): one material and the plants it delivers
   to. Two kinds:
     continuous   runs through its term; its cycle is the fiscal year, and each plant calls off against it period by
                  period. For each cycle a minimum the business must take, a maximum it may take and, for some, the
                  most it may take in one period; a cycle the term covers part of carries that part of the band
     seasonal     for a crop, and for an area: the hectares contracted for delivery to each plant (declared with the
                  material at the plant) and the yield expected of a hectare. The business takes the whole crop, in the
                  material's intake window each year — no minimum, no maximum. The yield as now expected is an
                  assumption of the plan (yield_assumption), a percentage of the yield here, 100 until moved
   The price is the contract's own (fixed, or × its index ÷ 100) or, with none, the price in force when it is received —
   a crop's is settled at intake. What a plant calls off a period is declared with the material at the plant
   (dims.ref_key_material.contract_quantity); a contract's position in a plan is read from the balance (calc.contracts).
   Specimen figures: Caldera loads no contracts — declared, not a client's values. */
MODEL (name dims.ref_supply_contract, kind FULL, grain (contract_code));
SELECT c.contract_code::TEXT AS contract_code, c.contract_name::TEXT AS contract_name, c.input_code::TEXT AS input_code, c.plants::TEXT AS plants,
       c.kind::TEXT AS kind, i.campaign_window::TEXT AS season, c.term_from::TEXT AS term_from, c.term_through::TEXT AS term_through,
       c.minimum_quantity::DOUBLE AS minimum_quantity, c.maximum_quantity::DOUBLE AS maximum_quantity, c.period_limit::DOUBLE AS period_limit,
       c.yield_per_hectare::DOUBLE AS yield_per_hectare, c.yield_assumption::TEXT AS yield_assumption,
       c.price::DOUBLE AS price, c.price_index::TEXT AS price_index, c.note::TEXT AS note
FROM (VALUES
  ('SUGAR-A',  'Sugar supply agreement',     'SUGAR',     'ECH,LOX', 'continuous', '2026P01', '2028P06', 1200.0,     1700.0,     160.0,     NULL,  NULL,           870.0,  'SUGAR_IDX', 'annual supply contract tied to the sugar index; both plants call off against it'),
  ('BEANS-A',  'Dry bean supply contract',   'BEANS_DRY', 'ECH',     'continuous', '2026P01', '2027P12', 1200.0,     1500.0,     140.0,     NULL,  NULL,           1360.0, NULL,        'fixed price to December; spot after it'),
  ('CANS-A',   'Can supply agreement',       'CAN_410_E', 'ECH,LOX', 'continuous', '2026P01', '2028P06', 36000000.0, 54000000.0, 5000000.0, NULL,  NULL,           0.048,  NULL,        'fixed for the year; both plants call off against it'),
  ('TOMATO-G', 'Tomato grower contracts',    'TOMATO',    'ECH',     'seasonal',   NULL,      NULL,      NULL,       NULL,       NULL,      100.0, 'YIELD_TOMATO', NULL,   NULL,        'grower blocks: the whole crop is taken, settled at intake'),
  ('PEACH-G',  'Peach grower contracts',     'PEACH',     'ECH,LOX', 'seasonal',   NULL,      NULL,      NULL,       NULL,       NULL,      30.0,  'YIELD_PEACH',  NULL,   NULL,        'orchard blocks, each delivering to its plant: the whole crop is taken'),
  ('PEAR-G',   'Pear grower contracts',      'PEAR',      'ECH,LOX', 'seasonal',   NULL,      NULL,      NULL,       NULL,       NULL,      30.0,  'YIELD_PEAR',   NULL,   NULL,        'orchard blocks, each delivering to its plant: the whole crop is taken')
) AS c (contract_code, contract_name, input_code, plants, kind, term_from, term_through, minimum_quantity, maximum_quantity, period_limit, yield_per_hectare, yield_assumption, price, price_index, note)
JOIN dims.dim_input_material i ON i.material_code = c.input_code
