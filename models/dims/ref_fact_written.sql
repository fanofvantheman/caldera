/* The grain each fact's figures are written at (ambiguity #417 (a)): the build's rows — a row a fact and dimension, the level the
   figures are written at, the column of its figures that carries it (dims.ref_fact_figure; empty where no figure is tied, or no
   column of its figures carries it yet), how its members combine, and the role where a fact holds one level twice. What is
   stored is never rewritten when a fact's grain is set under Admin: a grain set stands in place of these rows for how the fact
   is held and read (dims.ref_fact_dimension), and the figures written here are conformed to it when read — a dimension they
   hold and the grain does not added away by the combine, a dimension the grain holds and they do not read as its no member
   under the deepest parent they hold. The words of each column below are dims.ref_fact_dimension's.
   Entered at, held at, spread by (ambiguity #418 (b)): a row may say a level beneath the one the fact is entered at where the
   build holds its figures there by a spread the method declares — `held_level`, the column of its figures that carries it
   (`held_column`), and the rule in a few words (`spread_by`). Read at that level the figures are the plan's own, spread from
   the level entered; never a no member. Said only where the method declares the spread, never because a table happens to
   carry a finer column. Refused (fact_written_spread_known): a level held at that is not beneath the level entered through a
   structure the build holds, or one said without its column and its rule; that the column is in every table of the fact's
   figures is asked after the run (macros/facts.py).
   Set at the level held (ambiguity #457 (c)): a fact held beneath the level it is entered at is set, by default, at the level
   entered — where it is owned and reviewed (#418 (b)) — unless it is listed here as set at the level held (`set_at_held`): demand —
   sales volume and the baseline beneath it — which the IBP plan holds by ship-to (CH, 2026-12-31). dims.ref_fact_dimension reads it. Refused: one listed with no
   level held beneath. */
MODEL (name dims.ref_fact_written, kind FULL, grain (fact, dimension, level, role), audits (fact_written_spread_known));
-- the demand stack's declared spread: entered at the account, held at the ship-to by the history shape (plan.baseline_in_force;
-- plan.unconstrained_demand and plan.demand_financialised hold every demand figure at material × ship-to × week)
WITH RECURSIVE up (dimension, level, to_level) AS (      -- a level and every level of its dimension it totals to
  SELECT dimension, level, to_level FROM dims.ref_level_total WHERE to_dimension = dimension
  UNION SELECT u.dimension, u.level, t.to_level FROM up u JOIN dims.ref_level_total t ON t.dimension = u.dimension AND t.level = u.to_level AND t.to_dimension = t.dimension
),
spread (fact, dimension, level, held_level, held_column, spread_by) AS (VALUES
  ('baseline_volume', 'customer', 'account', 'ship-to', 'ship_to_code', 'the history shape'),
  ('demand_forecast', 'customer', 'account', 'ship-to', 'ship_to_code', 'the history shape'),
  ('revenue',         'customer', 'account', 'ship-to', 'ship_to_code', 'the history shape'),
  ('gross_revenue',   'customer', 'account', 'ship-to', 'ship_to_code', 'the history shape'),
  ('standard_cost',   'cost_component', 'cost component', 'cost pool', 'pool_code', 'each pool as it is worked; the pools add to their component')
),
at_held (fact, dimension) AS (VALUES ('baseline_volume', 'customer'), ('demand_forecast', 'customer')),      -- set at the level held, not the level entered (#457 (c))
w AS (SELECT t.*, ROW_NUMBER() OVER () AS ord FROM (VALUES
  ('baseline_volume',           'customer',         'account',         'account_code',   'add', NULL),
  ('baseline_volume',           'material',          'material',          'material_code',  'add', NULL),
  ('baseline_volume',           'period',           'period',           'period',         'add', NULL),
  ('demand_forecast',           'customer',         'account',         'account_code',   'add', NULL),
  ('demand_forecast',           'material',          'material',          'material_code',  'add', NULL),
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
  ('inventory_valuation',       'material',         'material',         'material_code',     'add', NULL),
  ('inventory_valuation',       'site',             'plant',            'plant_code',     'add', NULL),
  ('inventory_valuation',       'period',           'period',           'period',         'balance', NULL),
  ('intercompany_material_sales', 'material',       'material',         NULL,             'add', NULL),
  ('intercompany_material_sales', 'site',           'plant',            NULL,             'add', 'from'),
  ('intercompany_material_sales', 'site',           'plant',            NULL,             'add', 'to'),
  ('intercompany_material_sales', 'period',         'period',           NULL,             'add', NULL),
  ('standard_cost',             'material',          'material',          'material_code',  'apart', NULL),
  ('standard_cost',             'site',             'plant',            'plant_code',     'apart', NULL),
  ('standard_cost',             'period',           'fiscal year',      'fiscal_year',    'apart', NULL),
  ('standard_cost',             'cost_component',   'cost component',   'component',      'add', NULL),      -- (ambiguity #464)
  -- a price is read one at a time, held where it is kept: on a price list, which each account is on one of (ambiguity #462 (c)); revenue adds
  ('sales_prices',              'customer',         'price list',      NULL,             'apart', NULL),
  ('sales_prices',              'material',          'material',          NULL,             'apart', NULL),
  ('sales_prices',              'period',           'period',           NULL,             'apart', NULL),
  ('terms_on_list',              'customer',         'account',         'account_code',   'add', NULL),
  ('terms_on_list',              'term',             'term',            'term',           'add', NULL),
  ('terms_on_invoice',           'customer',         'account',         'account_code',   'add', NULL),
  ('terms_on_invoice',           'term',             'term',            'term',           'add', NULL),
  ('terms_as_amounts',           'customer',         'account',         'account_code',   'add', NULL),
  ('terms_as_amounts',           'term',             'term',            'term',           'add', NULL),
  -- a promotion names its customer and what it is on, so neither is said twice (ambiguity #477 (c)); by ship-to, material and week beneath
  ('promo_volume',               'promotion',        'promotion',       'promotion',      'add', NULL),
  ('promo_volume',               'period',           'period',          'period',         'add', NULL),
  ('promo_funding_per_case',     'promotion',        'promotion',       'promotion',      'add', NULL),
  ('promo_funding_per_case',     'funding_type',     'funding type',    'funding_type',   'add', NULL),
  ('promo_funding_per_case',     'period',           'period',          'period',         'add', NULL),
  ('promo_funding_amounts',      'promotion',        'promotion',       'promotion',      'add', NULL),
  ('promo_funding_amounts',      'funding_type',     'funding type',    'funding_type',   'add', NULL),
  ('promo_funding_amounts',      'period',           'period',          'period',         'add', NULL),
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
  -- financial planning's typed figures (ambiguity #424 (e)): the schedule by entity, cost centre, GL account and period; the capital
  -- plan by entity, cost centre, period and the item — a dimension only it has, its members the items entered
  ('operating_expenses',        'entity',           'entity',           'entity_code',    'add', NULL),
  ('operating_expenses',        'cost_centre',      'cost centre',      'cost_centre_code', 'add', NULL),
  ('operating_expenses',        'gl_account',       'GL account',       'account_code',   'add', NULL),
  ('operating_expenses',        'period',           'period',           'period',         'add', NULL),
  ('capital_plan',              'entity',           'entity',           'entity_code',    'add', NULL),
  ('capital_plan',              'cost_centre',      'cost centre',      'cost_centre_code', 'add', NULL),
  ('capital_plan',              'period',           'period',           'period',         'add', NULL),
  ('capital_plan',              'item',             'capital item',     'item_id',        'add', NULL),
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
  ('ibp_plan_fork',             'process',          'planning process', NULL,             'apart', NULL),
  ('ibp_plan_back',             'process',          'planning process', NULL,             'apart', NULL),
  ('ibp_plan_final',            'process',          'planning process', NULL,             'apart', NULL)
) AS t (fact, dimension, level, column_name, combine, role)
)
SELECT w.fact, w.dimension, w.level, w.column_name, w.combine, w.role, w.ord, s.held_level, s.held_column, s.spread_by,
       s.held_level IS NULL OR (w.dimension, s.held_level, w.level) IN (SELECT (dimension, level, to_level) FROM up) AS held_beneath,
       (w.fact, w.dimension) IN (SELECT (fact, dimension) FROM at_held) AND w.role IS NULL AS set_at_held
FROM w LEFT JOIN spread s ON s.fact = w.fact AND s.dimension = w.dimension AND s.level = w.level AND w.role IS NULL
