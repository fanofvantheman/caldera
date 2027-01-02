/* Where a fact's figures are held (ambiguity #373 (a)): a row a fact and reading — physical, its quantity; financial, its
   value or its rate — naming the table and the column that hold it, and its unit. It takes the place of saying in words
   where a fact is held and what its unit is (`reading` physical, financial, or text — words, shown and never totalled; #409 (d)): wherever a figure is tied, its unit is read from here (dims.ref_fact).
   The table named is the one the build reads when it works what uses the fact; where two tables hold one fact — the acts as
   typed and the figure as it stands — the figure is the one named. `keyed_by`: where one table holds several facts' figures,
   the column that says which fact a row is of. A fact with no figure tied says *not tied yet*, and is not refused.
   `worked_in_plan`: the fact is one register across every plan, and this figure is its money, worked in each plan from that one
   record (ambiguity #462 (h)) — so the table carries a plan though the fact is held by none.
   Refused by the build: a table or a column named that is not there, a reading said twice. */
MODEL (name dims.ref_fact_figure, kind FULL, grain (fact, reading), audits (fact_figure_there));
SELECT t.*, (t.fact, t.reading) IN (('terms_on_list', 'financial'), ('terms_on_invoice', 'financial'), ('terms_as_amounts', 'financial')) AS worked_in_plan FROM (VALUES
  -- words: a third reading, shown and never totalled or split (ambiguity #409 (d)) — a page's commentary, and the class a page's
  -- condition reads
  ('demand_summary_commentary', 'text',      'plan.page_commentary',        'words',                    'fact', 'words'),
  ('customer_class',            'text',      'dims.ref_customer_class',     'customer_class',           NULL,   'a class, A to D'),
  ('baseline_volume',           'physical',  'plan.unconstrained_demand',   'baseline_cases',           NULL,   'cases'),
  ('demand_forecast',           'physical',  'plan.unconstrained_demand',   'cases',                    NULL,   'cases'),
  -- valued at the list price (ambiguity #462 (d)): its reading in net revenue is net revenue's figure
  ('demand_forecast',           'financial', 'plan.demand_financialised',   'gross_at_list',            NULL,   '$ of gross revenue at list'),
  ('production_quantities',     'physical',  'plan.production_requirement', 'quantity',                 NULL,   'cases'),
  ('raw_material_requirements', 'physical',  'plan.material_requirement',   'quantity',                 NULL,   'the material''s unit'),
  ('planned_requirement',       'physical',  'plan.planned_requirement',    'quantity',                 NULL,   'the material''s unit'),
  ('scheduled_receipts',        'physical',  'plan.material_stock',         'scheduled_quantity',       NULL,   'the material''s unit'),
  ('scheduled_receipts',        'financial', 'plan.material_stock',         'scheduled_value',          NULL,   '$'),
  ('raw_material_in_transit',   'physical',  'plan.material_stock',         'transit_quantity',         NULL,   'the material''s unit'),
  ('raw_material_in_transit',   'financial', 'plan.material_stock',         'transit_value',            NULL,   '$'),
  ('purchases_under_contract',  'physical',  'plan.material_stock',         'planned_contract_quantity', NULL,  'the material''s unit'),
  ('purchases_under_contract',  'financial', 'plan.material_stock',         'planned_contract_value',   NULL,   '$'),
  ('purchases_open_market',     'physical',  'plan.material_stock',         'planned_market_quantity',  NULL,   'the material''s unit'),
  ('purchases_open_market',     'financial', 'plan.material_stock',         'planned_market_value',     NULL,   '$'),
  ('storage_capacity',          'physical',  'dims.ref_storage_capacity',   'pallets',                  NULL,   'pallet positions'),
  ('overflow_storage_rates',    'financial', 'dims.ref_storage_capacity',   'rate_per_pallet_week',     NULL,   '$ a pallet a week'),
  ('supply_contracts',          'financial', 'dims.supply_contract',        'price',                    NULL,   '$ a unit of the material'),
  ('factory_headcount',         'physical',  'dims.reg_position',           'fte',                      NULL,   'FTE'),
  ('labour_rates',              'financial', 'dims.reg_agreement',          'hourly_rate',              NULL,   '$ an hour'),
  ('raw_material_average_cost', 'financial', 'plan.material_stock',         'average_cost',             NULL,   '$ a unit of the material'),
  ('inventory_valuation',       'financial', 'plan.inventory_valuation',    'closing_value',            NULL,   '$'),
  ('standard_cost',             'financial', 'plan.standard_cost_pool',     'std_per_case',             NULL,   '$ a case'),
  -- revenue as integrated business planning works it, the demand plan valued (ambiguity #395 (g)); finance's own is not tied yet
  ('revenue',                   'financial', 'plan.demand_financialised',   'net_sales',                NULL,   '$ of net revenue'),
  ('gross_revenue',             'financial', 'plan.demand_financialised',   'gross_at_list',            NULL,   '$ of gross revenue at list'),
  -- the lines of the gross to net by the fact whose money each is, and the promotions' cases beside them (ambiguity #462, #463, #476)
  ('terms_on_list',              'financial', 'plan.trade_line',            'amount',                   'fact', '$ taken from gross revenue'),
  ('terms_on_invoice',           'financial', 'plan.trade_line',            'amount',                   'fact', '$ taken from gross revenue'),
  ('terms_as_amounts',           'financial', 'plan.trade_line',            'amount',                   'fact', '$ taken from gross revenue'),
  ('promo_funding_per_case',     'financial', 'plan.trade_line',            'amount',                   'fact', '$ taken from gross revenue'),
  ('promo_funding_amounts',      'financial', 'plan.trade_line',            'amount',                   'fact', '$ taken from gross revenue'),
  ('promo_volume',               'physical',  'plan.trade_line',            'cases',                    'fact', 'cases on top of the baseline'),
  ('material_transfers',        'physical',  'plan.transfer_act',           'quantity',                 NULL,   'the material''s unit'),
  ('supply_allocation',         'physical',  'plan.allocation_act',         'quantity',                 NULL,   'the material''s unit'),
  ('transfer_freight',          'financial', 'plan.transfer_freight',       'amount',                   NULL,   '$'),
  ('operating_expenses',        'financial', 'plan.opex_schedule',         'amount',                   NULL,   '$'),
  ('capital_plan',              'financial', 'plan.capex_line',            'spend',                    NULL,   '$'),
  ('freight_rates',             'financial', 'dims.reg_freight_rate',       'rate_per_pallet',          NULL,   '$ a pallet'),
  -- every bill read as one, a product's and one that makes one material from another (ambiguity #411 (b), (c))
  ('bills_of_materials',        'physical',  'dims.bill_line',              'quantity_per_unit',        NULL,   'the component''s unit a unit of the material made'),
  ('lost_sales_material',       'physical',  'plan.gap',                    'quantity',                 'fact', 'cases'),
  ('lost_sales_material',       'financial', 'plan.gap',                    'amount',                   'fact', '$ of gross profit'),
  ('excess_material_write_off', 'physical',  'plan.gap',                    'quantity',                 'fact', 'the material''s unit'),
  ('excess_material_write_off', 'financial', 'plan.gap',                    'amount',                   'fact', '$ of gross profit'),
  ('stock_above_cover',         'physical',  'plan.gap',                    'quantity',                 'fact', 'the material''s unit'),
  ('stock_above_cover',         'financial', 'plan.gap',                    'amount',                   'fact', '$ of working capital'),
  ('finished_stock_past_life',  'physical',  'plan.gap',                    'quantity',                 'fact', 'cases'),
  ('finished_stock_past_life',  'financial', 'plan.gap',                    'amount',                   'fact', '$ of gross profit')
) AS t (fact, reading, held_in, column_name, keyed_by, unit)
