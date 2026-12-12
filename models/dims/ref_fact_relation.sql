/* How the facts stand to one another (DEC-20261124-06 points 3–4): a fact *uses* another — it is calculated from it and
   cannot be run without it, so it waits for it — or is *reconciled_with* another — each set on its own, compared, a
   difference an alert to both owners and nothing waiting. Order is here and nowhere else: a role is upstream of another
   only through the facts it owns. A loop of uses is refused. */
MODEL (name dims.ref_fact_relation, kind FULL, grain (fact, relation, other_fact), audits (fact_relation_known, fact_uses_no_loop));
WITH r AS (SELECT * FROM (VALUES
  ('production_quantities',     'uses', 'demand_forecast'),
  ('production_quantities',     'uses', 'inventory_targets'),
  ('raw_material_requirements', 'uses', 'production_quantities'),
  ('purchasing_quantities',     'uses', 'raw_material_requirements'),
  ('purchasing_quantities',     'uses', 'inventory_targets'),
  ('purchasing_quantities',     'reconciled_with', 'storage_capacity'),
  ('production_quantities',     'reconciled_with', 'storage_capacity'),
  ('production_quantities',     'reconciled_with', 'factory_headcount'),
  ('shrinkage_expense',         'uses', 'shrinkage_volume'),
  ('shrinkage_expense',         'uses', 'inventory_valuation'),
  ('manufacturing_overhead',    'uses', 'factory_headcount'),
  ('manufacturing_overhead',    'uses', 'labour_rates'),
  ('manufacturing_overhead',    'uses', 'labour_productivity'),
  ('manufacturing_overhead',    'uses', 'production_quantities'),
  ('raw_material_average_cost', 'uses', 'purchasing_quantities'),
  ('raw_material_average_cost', 'uses', 'purchase_prices'),
  ('raw_material_average_cost', 'uses', 'material_transfers'),
  ('raw_material_average_cost', 'uses', 'raw_material_requirements'),
  ('inventory_valuation',       'uses', 'raw_material_average_cost'),
  ('inventory_valuation',       'uses', 'purchasing_quantities'),
  ('inventory_valuation',       'uses', 'purchase_prices'),
  ('inventory_valuation',       'uses', 'production_quantities'),
  ('material_transfers',        'uses', 'raw_material_requirements'),
  ('inventory_valuation',       'uses', 'material_transfers'),
  ('transfer_freight',          'uses', 'material_transfers'),
  ('raw_material_requirements', 'uses', 'bills_in_use'),
  ('bills_in_use',              'uses', 'bills_of_materials'),
  ('supply_allocation',         'uses', 'raw_material_requirements'),
  ('lost_sales_material',       'uses', 'raw_material_requirements'),
  ('lost_sales_material',       'uses', 'purchasing_quantities'),
  ('lost_sales_material',       'uses', 'material_transfers'),
  ('lost_sales_material',       'uses', 'supply_allocation'),
  ('lost_sales_material',       'uses', 'customer_class'),
  ('lost_sales_material',       'uses', 'product_class'),
  ('excess_material_write_off', 'uses', 'raw_material_requirements'),
  ('excess_material_write_off', 'uses', 'purchasing_quantities'),
  ('excess_material_write_off', 'uses', 'material_write_offs'),
  ('stock_above_cover',         'uses', 'raw_material_requirements'),
  ('stock_above_cover',         'uses', 'purchasing_quantities'),
  ('lost_sales_production',     'uses', 'production_quantities'),
  ('lost_sales_production',     'uses', 'demand_forecast')
) AS t (fact, relation, other_fact))
SELECT r.*, r.fact IN (SELECT fact FROM dims.ref_fact) AND r.other_fact IN (SELECT fact FROM dims.ref_fact) AS facts_known FROM r
