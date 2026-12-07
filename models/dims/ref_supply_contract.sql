/* The supply contracts key raw materials are bought under (ambiguity #285): one material, the plants it delivers to, and
   for each contract cycle a minimum the business must take, a maximum it may take and, for some, the most it may take in
   one period. Two kinds:
     continuous   runs through its term; its cycle is the fiscal year, and each plant calls off against it period by
                  period. A cycle the term covers part of carries that part of the band
     seasonal     for a crop; its cycle is the material's intake window in each year. What is contracted arrives in the
                  window, and what is not taken then cannot be bought later
   The price is the contract's own (fixed, or × its index ÷ 100) or, with none, the price in force when it is received —
   a crop's is settled at intake. What a plant calls off a period is declared with the material at the plant
   (dims.ref_key_material.contract_quantity); a contract's position in a plan is read from the balance (calc.contracts).
   Specimen figures: Caldera loads no contracts — declared, not a client's values. */
MODEL (name dims.ref_supply_contract, kind FULL, grain (contract_code));
SELECT c.contract_code::TEXT AS contract_code, c.contract_name::TEXT AS contract_name, c.input_code::TEXT AS input_code, c.plants::TEXT AS plants,
       c.kind::TEXT AS kind, i.campaign_window::TEXT AS season, c.term_from::TEXT AS term_from, c.term_through::TEXT AS term_through,
       c.minimum_quantity::DOUBLE AS minimum_quantity, c.maximum_quantity::DOUBLE AS maximum_quantity, c.period_limit::DOUBLE AS period_limit,
       c.price::DOUBLE AS price, c.price_index::TEXT AS price_index, c.note::TEXT AS note
FROM (VALUES
  ('SUGAR-A',  'Sugar supply agreement',     'SUGAR',     'ECH,LOX', 'continuous', '2026P01', '2028P06', 1200.0,     1700.0,     160.0,     870.0,  'SUGAR_IDX', 'annual supply contract tied to the sugar index; both plants call off against it'),
  ('BEANS-A',  'Dry bean supply contract',   'BEANS_DRY', 'ECH',     'continuous', '2026P01', '2027P12', 1200.0,     1500.0,     140.0,     1360.0, NULL,        'fixed price to December; spot after it'),
  ('CANS-A',   'Can supply agreement',       'CAN_410_E', 'ECH,LOX', 'continuous', '2026P01', '2028P06', 36000000.0, 54000000.0, 5000000.0, 0.048,  NULL,        'fixed for the year; both plants call off against it'),
  ('TOMATO-G', 'Tomato grower contracts',    'TOMATO',    'ECH',     'seasonal',   NULL,      NULL,      14000.0,    17000.0,    NULL,      NULL,   NULL,        'the contracted crop, settled at intake'),
  ('PEACH-G',  'Peach grower contracts',     'PEACH',     'ECH,LOX', 'seasonal',   NULL,      NULL,      10500.0,    12200.0,    NULL,      NULL,   NULL,        'the contracted crop, delivered to either plant in the window'),
  ('PEAR-G',   'Pear grower contracts',      'PEAR',      'ECH,LOX', 'seasonal',   NULL,      NULL,      2200.0,     2600.0,     NULL,      NULL,   NULL,        'the contracted crop, delivered to either plant in the window')
) AS c (contract_code, contract_name, input_code, plants, kind, term_from, term_through, minimum_quantity, maximum_quantity, period_limit, price, price_index, note)
JOIN dims.dim_input_material i ON i.material_code = c.input_code
