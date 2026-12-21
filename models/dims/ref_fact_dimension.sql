/* What each fact is held by (ambiguity #373 (c)): a row a fact and dimension — the level it is held at, the column of its
   figures that carries it (dims.ref_fact_figure; empty where no figure is tied, or no column of its figures carries it yet),
   and how its members combine:
     add       summed
     overlap   each member by itself; a case may stand in two, so the total is their union and the overlap a line of its own
     balance   read at the end, never summed (what dims.ref_gap_measure.stock says of a measure)
   apart     the members are read one at a time and never combined; the fact has no total across it — what a rate, a class, a bill
             or a contract's terms is across what it is held by
   Empty: not declared — only lost sales due to material availability across materials, whether a case short of two materials
   is counted once being open. The grain in words is worked from these rows
   (dims.ref_fact), in their order. Refused: a dimension or level the list does not hold; after the run, a column not in the fact's figures (macros/facts.py).
   `role` (ambiguity #408 (e)): said where a fact holds one dimension at one level twice, and nowhere else — the plants *from*
   and *to*; the materials of a bill, *parent* and *component*; of the allocation of supply, *drawn* and *made*; of lost sales
   due to material availability, *short* and *not made*. Material is one dimension, a finished good and an input alike (#408 (c)):
   what the dimension's name once said — product, the material made; material, the one drawn — the role says where both are held.
   Refused: two rows of a fact alike in fact, dimension, level and role; a role on a row held once; none where held twice.
   A grain set (ambiguity #414 (f), #415): whoever sets up the business may set a fact's grain on the Fact library, a register of
   acts (plan/reg_fact_grain) — an act a fact's whole grain, a row a part. A fact's latest act stands in place of the rows below
   for it; `grain_act`, `grain_set_by`, `grain_set_on` say which act stands, empty where the build's rows do. The figures stay
   where the build writes them (#414 (h)): a grain set is recorded and shown, and drives no figure yet. */
MODEL (name dims.ref_fact_dimension, kind FULL, grain (fact, dimension, level, role), audits (fact_dimension_known, fact_dimension_role_known));
WITH t AS (SELECT * FROM (VALUES
  ('baseline_volume',           'material',          'material',          'material_code',  'add', NULL),
  ('baseline_volume',           'customer',         'account',         'account_code',   'add', NULL),
  ('baseline_volume',           'period',           'period',           'period',         'add', NULL),
  ('demand_forecast',           'material',          'material',          'material_code',  'add', NULL),
  ('demand_forecast',           'customer',         'account',         'account_code',   'add', NULL),
  ('demand_forecast',           'period',           'period',           'period',         'add', NULL),
  -- a commentary fact is held at its page's cut, each member by itself (ambiguity #409 (d)); its words carry the member
  ('demand_summary_commentary', 'customer',         'account',          'member',         'apart', NULL),
  ('production_quantities',     'material',          'material',          'material_code',  'add', NULL),
  ('production_quantities',     'site',             'plant',            'plant_code',     'add', NULL),
  ('production_quantities',     'period',           'period',           'period',         'add', NULL),
  ('raw_material_requirements', 'material',         'material',         'input_code',     'add', NULL),
  ('raw_material_requirements', 'site',             'plant',            'plant_code',     'add', NULL),
  ('raw_material_requirements', 'period',           'period',           'period',         'add', NULL),
  ('scheduled_receipts',        'material',         'material',         'input_code',     'add', NULL),
  ('scheduled_receipts',        'site',             'plant',            'plant_code',     'add', NULL),
  ('scheduled_receipts',        'period',           'period',           'period',         'add', NULL),
  ('raw_material_opening_stock','material',         'material',         NULL,             'add', NULL),
  ('raw_material_opening_stock','site',             'plant',            NULL,             'add', NULL),
  ('raw_material_in_transit',   'material',         'material',         'input_code',     'add', NULL),
  ('raw_material_in_transit',   'site',             'plant',            'plant_code',     'add', NULL),
  ('raw_material_in_transit',   'period',           'period',           'period',         'add', NULL),
  ('raw_material_cover',        'material',         'material',         NULL,             'apart', NULL),
  ('raw_material_cover',        'site',             'plant',            NULL,             'apart', NULL),
  ('planned_requirement',       'material',         'material',         'input_code',     'add', NULL),
  ('planned_requirement',       'site',             'plant',            'plant_code',     'add', NULL),
  ('planned_requirement',       'period',           'period',           'period',         'add', NULL),
  ('inventory_targets',         'material',          'material',          NULL,             'add', NULL),
  ('inventory_targets',         'site',             'node',             NULL,             'add', NULL),
  ('purchases_under_contract',  'material',         'material',         'input_code',     'add', NULL),
  ('purchases_under_contract',  'site',             'plant',            'plant_code',     'add', NULL),
  ('purchases_under_contract',  'source',           'contract',         NULL,             'add', NULL),
  ('purchases_under_contract',  'period',           'period',           'period',         'add', NULL),
  ('purchases_open_market',     'material',         'material',         'input_code',     'add', NULL),
  ('purchases_open_market',     'site',             'plant',            'plant_code',     'add', NULL),
  ('purchases_open_market',     'source',           'source',           NULL,             'add', NULL),
  ('purchases_open_market',     'period',           'period',           'period',         'add', NULL),
  ('purchase_prices',           'material',         'material',         NULL,             'apart', NULL),
  ('purchase_prices',           'site',             'plant',            NULL,             'apart', NULL),
  ('purchase_prices',           'period',           'period',           NULL,             'apart', NULL),
  ('storage_capacity',          'site',             'node',             'node_code',      'add', NULL),
  ('storage_capacity',          'storage_class',    'storage class',    'storage_class',  'add', NULL),
  ('overflow_storage_rates',    'site',             'node',             'node_code',      'apart', NULL),
  ('overflow_storage_rates',    'storage_class',    'storage class',    'storage_class',  'apart', NULL),
  ('shrinkage_volume',          'material',         'material',         NULL,             'add', NULL),
  ('shrinkage_volume',          'site',             'node',             NULL,             'add', NULL),
  ('shrinkage_volume',          'period',           'period',           NULL,             'add', NULL),
  ('shrinkage_expense',         'entity',           'entity',           NULL,             'add', NULL),
  ('shrinkage_expense',         'period',           'period',           NULL,             'add', NULL),
  ('factory_headcount',         'site',             'plant',            NULL,             'add', NULL),
  ('factory_headcount',         'role',             'role',             'classification', 'add', NULL),
  ('factory_headcount',         'period',           'period',           NULL,             'balance', NULL),
  ('labour_rates',              'agreement',        'agreement',        'agreement',      'apart', NULL),
  ('labour_rates',              'role',             'role',             'classification', 'apart', NULL),
  ('labour_productivity',       'line',             'line',             NULL,             'apart', NULL),
  ('labour_productivity',       'period',           'period',           NULL,             'apart', NULL),
  ('manufacturing_overhead',    'site',             'plant',            NULL,             'add', NULL),
  ('manufacturing_overhead',    'period',           'period',           NULL,             'add', NULL),
  ('raw_material_average_cost', 'material',         'material',         'input_code',     'apart', NULL),
  ('raw_material_average_cost', 'site',             'plant',            'plant_code',     'apart', NULL),
  ('raw_material_average_cost', 'period',           'period',           'period',         'apart', NULL),
  ('inventory_valuation',       'material',         'material',         'input_code',     'add', NULL),
  ('inventory_valuation',       'site',             'plant',            'plant_code',     'add', NULL),
  ('inventory_valuation',       'period',           'period',           'period',         'balance', NULL),
  ('intercompany_material_sales', 'material',       'material',         NULL,             'add', NULL),
  ('intercompany_material_sales', 'site',           'plant',            NULL,             'add', 'from'),
  ('intercompany_material_sales', 'site',           'plant',            NULL,             'add', 'to'),
  ('intercompany_material_sales', 'period',         'period',           NULL,             'add', NULL),
  ('standard_cost',             'material',          'material',          'material_code',  'apart', NULL),
  ('standard_cost',             'site',             'plant',            'plant_code',     'apart', NULL),
  ('standard_cost',             'period',           'fiscal year',      'fiscal_year',    'apart', NULL),
  -- a price is read one at a time; revenue adds (ambiguity #395 (g))
  ('sales_prices',              'customer',         'account',         NULL,             'apart', NULL),
  ('sales_prices',              'material',          'material',          NULL,             'apart', NULL),
  ('sales_prices',              'period',           'period',           NULL,             'apart', NULL),
  ('revenue',                   'material',          'material',          'material_code',  'add', NULL),
  ('revenue',                   'customer',         'account',         'account_code',   'add', NULL),
  ('revenue',                   'period',           'period',           'period',         'add', NULL),
  ('gross_revenue',             'material',         'material',         'material_code',  'add', NULL),
  ('gross_revenue',             'customer',         'account',          'account_code',   'add', NULL),
  ('gross_revenue',             'period',           'period',           'period',         'add', NULL),
  ('material_transfers',        'material',         'material',         'input_code',     'add', NULL),
  ('material_transfers',        'site',             'plant',            'from_plant',     'add', 'from'),
  ('material_transfers',        'site',             'plant',            'to_plant',       'add', 'to'),
  ('material_transfers',        'period',           'period',           'period',         'add', NULL),
  ('material_write_offs',       'material',         'material',         NULL,             'add', NULL),
  ('material_write_offs',       'site',             'plant',            NULL,             'add', NULL),
  ('supply_contracts',          'source',           'contract',         'contract_code',  'apart', NULL),
  ('supply_contracts',          'site',             'plant',            NULL,             'apart', NULL),
  ('freight_rates',             'site',             'plant',            'from_plant',     'apart', 'from'),
  ('freight_rates',             'site',             'plant',            'to_plant',       'apart', 'to'),
  ('freight_rates',             'period',           'period',           'rate_from',      'apart', NULL),
  ('transfer_freight',          'material',         'material',         'input_code',     'add', NULL),
  ('transfer_freight',          'site',             'plant',            'from_plant',     'add', 'from'),
  ('transfer_freight',          'site',             'plant',            'to_plant',       'add', 'to'),
  ('transfer_freight',          'period',           'period',           'period',         'add', NULL),
  ('bills_in_use',              'material',          'material',          NULL,             'apart', NULL),
  ('bills_in_use',              'site',             'plant',            NULL,             'apart', NULL),
  ('bills_in_use',              'period',           'period',           NULL,             'apart', NULL),
  ('expected_supply',           'contract_element', 'contract element', NULL,             'add', NULL),
  ('expected_supply',           'period',           'day',              NULL,             'add', NULL),
  ('bills_of_materials',        'material',          'material',          'parent_material', 'apart', 'parent'),
  ('bills_of_materials',        'material',         'material',         'component_material', 'apart', 'component'),
  ('bills_of_materials',        'site',             'plant',            'plant_code',     'apart', NULL),
  ('bills_of_materials',        'bill',             'bill',             'bill_code',      'apart', NULL),
  ('supply_allocation',         'material',         'material',         'input_code',    'add', 'drawn'),
  ('supply_allocation',         'material',          'material',          NULL,             'add', 'made'),
  ('supply_allocation',         'site',             'plant',            'plant_code',    'add', NULL),
  ('supply_allocation',         'period',           'period',           'period',        'add', NULL),
  ('customer_class',            'customer',         'account',         'account_code',   'apart', NULL),
  ('product_class',             'material',          'material',          NULL,             'apart', NULL),
  -- whether the business's figure across materials is their sum or counts a case once is open (the Fact library's Across objects)
  ('lost_sales_material',       'material',         'material',         'input_code',     NULL, 'short'),
  ('lost_sales_material',       'material',          'material',          'material_code',  'add', 'not made'),
  ('lost_sales_material',       'site',             'plant',            'plant_code',     'add', NULL),
  ('lost_sales_material',       'customer',         'account',         'account_code',   'add', NULL),
  ('lost_sales_material',       'period',           'period',           'period',         'add', NULL),
  ('excess_material_write_off', 'material',         'material',         'input_code',     'add', NULL),
  ('excess_material_write_off', 'site',             'plant',            'plant_code',     'add', NULL),
  ('excess_material_write_off', 'period',           'period',           'period',         'add', NULL),
  ('stock_above_cover',         'material',         'material',         'input_code',     'add', NULL),
  ('stock_above_cover',         'site',             'plant',            'plant_code',     'add', NULL),
  ('stock_above_cover',         'period',           'period',           'period',         'balance', NULL),
  -- counted once, in the period its life ends, at the point it stands: the members add (ambiguity #384 (e)); a stocking point
  -- is a plant or a centre, held in plan.gap's plant_code
  ('finished_stock_past_life',  'material',          'material',          'material_code',  'add', NULL),
  ('finished_stock_past_life',  'site',             'node',             'plant_code',     'add', NULL),
  ('finished_stock_past_life',  'period',           'period',           'period',         'add', NULL),
  -- lost sales, whose reasons are facts of their own (ambiguity #373 (e)): they overlap, a case lost counted once in the whole
  ('lost_sales',                'material',          'material',          NULL,             'add', NULL),
  ('lost_sales',                'customer',         'account',         NULL,             'add', NULL),
  ('lost_sales',                'period',           'period',           NULL,             'add', NULL),
  ('lost_sales',                'reason',           'reason',           NULL,             'overlap', NULL),
  ('lost_sales_production',     'material',          'material',          NULL,             'add', NULL),
  ('lost_sales_production',     'site',             'plant',            NULL,             'add', NULL),
  ('lost_sales_production',     'customer',         'account',         NULL,             'add', NULL),
  ('lost_sales_production',     'period',           'period',           NULL,             'add', NULL),
  ('ibp_roles_setup',           'process',          'planning process', NULL,             'apart', NULL),
  ('financial_roles_setup',     'process',          'planning process', NULL,             'apart', NULL),
  ('delegation_limits',         'fact',             'fact',             NULL,             'apart', NULL),
  ('ibp_review_close',          'process',          'planning process', NULL,             'apart', NULL),
  ('ibp_review_reopen',         'process',          'planning process', NULL,             'apart', NULL),
  ('financial_review_close',    'process',          'planning process', NULL,             'apart', NULL),
  ('financial_review_reopen',   'process',          'planning process', NULL,             'apart', NULL)
) AS t (fact, dimension, level, column_name, combine, role)),
b AS (SELECT *, ROW_NUMBER() OVER () AS ord FROM t),
-- a grain set under Admin (ambiguity #414 (f), #415): the fact's latest act stands in place of the build's rows for it, whole
acts AS (
  SELECT act_id::TEXT AS act_id, fact::TEXT AS fact, dimension::TEXT AS dimension, level::TEXT AS level, NULLIF(role::TEXT, '') AS role,
         TRY_CAST(ord AS DOUBLE) AS part_ord, set_by::TEXT AS set_by, set_on::TEXT AS set_on, source_file, file_row_number
  FROM bronze.reg_fact_grain
  WHERE fact::TEXT NOT IN (SELECT fact FROM dims.ref_fact_retired)      -- an act on a fact since split or withdrawn is passed over (#372)
),
latest AS (SELECT fact, act_id, set_by, set_on FROM acts QUALIFY ROW_NUMBER() OVER (PARTITION BY fact ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1),
n AS (
  SELECT b.fact, b.dimension, b.level, b.role, b.column_name, b.combine, b.ord::DOUBLE AS ord, NULL::TEXT AS grain_act, NULL::TEXT AS grain_set_by, NULL::TEXT AS grain_set_on
  FROM b WHERE b.fact NOT IN (SELECT fact FROM latest)
  UNION ALL
  -- how a part's members combine and the column that carries it are the build's, carried over where the build holds the fact
  -- the same way; empty — not declared, carried by no column — for a part the build has none of
  SELECT a.fact, a.dimension, a.level, a.role, k.column_name, k.combine,
         COALESCE((SELECT MIN(x.ord) FROM b x WHERE x.fact = a.fact), 100000) + COALESCE(a.part_ord, 0) / 100.0 AS ord,
         l.act_id, l.set_by, l.set_on
  FROM acts a JOIN latest l ON l.fact = a.fact AND l.act_id = a.act_id
  LEFT JOIN b k ON k.fact = a.fact AND k.dimension = a.dimension AND k.level = a.level AND k.role IS NOT DISTINCT FROM a.role
  WHERE COALESCE(a.dimension, '') <> ''
)
SELECT n.fact, n.dimension, n.level, n.role, n.column_name, n.combine, n.ord,
       (n.dimension, n.level) IN (SELECT (dimension, level) FROM dims.ref_dimension) AS dimension_known,
       -- a role where, and only where, the fact holds the dimension at the level twice; and no two rows alike in all four
       (COUNT(*) OVER (PARTITION BY n.fact, n.dimension, n.level) > 1) = (n.role IS NOT NULL)
         AND COUNT(*) OVER (PARTITION BY n.fact, n.dimension, n.level, n.role) = 1 AS role_known,
       n.grain_act, n.grain_set_by, n.grain_set_on
FROM n
