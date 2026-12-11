/* The planning facts an organisation assigns (DEC-20261124-06 point 2): a row per fact — its name, its grain, whether it
   is *calculated* in the cycle or *standing* (set on its own, when its own event happens, and dated — point 4), and the
   right the app asks for to enter it, where a page already reads the table (`right_verb`; blank: the page still reads its
   right from the roles). Who prepares, reviews and reads each is not here: that is the entitlements, dims.planning_entitlement. The list is the
   example CH gave, a storage capacity beside it. Each fact belongs to one planning process (`process`, dims.ref_process —
   DEC-20261124-08): finance's three facts to financial planning, the rest to integrated business planning. Each also names
   the part of the chain it belongs to (`business_process` — the parts the planning graph's foot names; ambiguity #322). */
MODEL (name dims.ref_fact, kind FULL, grain (fact), audits (fact_process_known));
WITH t AS (SELECT * FROM (VALUES
  ('demand_forecast',          'Sales demand forecast',           'material × customer × period', 'calculated', NULL, 1, 'ibp', 'Demand'),
  ('production_quantities',    'Production quantities',           'material × plant × period',    'calculated', NULL, 2, 'ibp', 'Supply'),
  ('raw_material_requirements','Raw material requirements',       'material × plant × period',    'calculated', NULL, 3, 'ibp', 'Materials'),
  ('inventory_targets',        'Inventory target levels',         'material × node',              'standing',   NULL, 4, 'ibp', 'Distribution'),
  ('purchasing_quantities',    'Purchasing quantities',           'material × plant × period',    'calculated', 'register.supply_plan.maintain', 5, 'ibp', 'Materials'),
  ('purchase_prices',          'Material purchase prices',        'material × plant × period',    'standing',   'register.supply_plan.maintain', 6, 'ibp', 'Materials'),
  ('storage_capacity',         'Storage capacity',                'node × storage class',         'standing',   NULL, 7, 'ibp', 'Distribution'),
  ('shrinkage_volume',         'Inventory shrinkage volume',      'material × node × period',     'standing',   NULL, 8, 'ibp', 'Distribution'),
  ('shrinkage_expense',        'Inventory shrinkage expense',     'entity × period',              'calculated', NULL, 9, 'financial', 'Financial'),
  ('factory_headcount',        'Factory headcount',               'plant × role × period',        'standing',   NULL, 10, 'ibp', 'Supply'),
  ('labour_rates',             'Labour rates',                    'agreement × role',             'standing',   NULL, 11, 'ibp', 'Supply'),
  ('labour_productivity',      'Labour productivity',             'line × period',                'standing',   NULL, 12, 'ibp', 'Supply'),
  ('manufacturing_overhead',   'Manufacturing overhead forecast', 'plant × period',               'calculated', NULL, 13, 'financial', 'Financial'),
  ('inventory_valuation',      'Inventory valuation',             'material × plant × period',    'calculated', NULL, 14, 'financial', 'Financial'),
  ('material_transfers',       'Material transfers between plants', 'material × plant × plant × period', 'calculated', 'register.supply_plan.maintain', 15, 'ibp', 'Materials'),
  ('material_write_offs',      'Material write-off assumptions',  'material × plant',             'standing',   NULL, 16, 'ibp', 'Materials'),
  ('supply_contracts',         'Supply contracts',                'contract; contract × plant',   'standing',   NULL, 17, 'ibp', 'Materials'),
  ('transfer_freight',         'Freight on transfers between plants', 'transfer',                  'calculated', NULL, 18, 'ibp', 'Materials'),
  ('bills_in_use',             'Bills of materials in use',       'material × plant × period',    'calculated', NULL, 19, 'ibp', 'Materials'),
  ('expected_supply',          'Supply expected against contract', 'contract element × day',      'standing',   NULL, 20, 'ibp', 'Materials'),
  ('bills_of_materials',       'Bills of materials',              'material × plant × bill',      'standing',   NULL, 21, 'ibp', 'Supply'),
  ('supply_allocation',        'Allocation of supply to production', 'material × plant × period × product', 'calculated', NULL, 22, 'ibp', 'Materials'),
  -- what the default cut of a shortage runs through (ambiguity #343 (d)): declared, A to D, standing
  ('customer_class',           'Customer class',                  'customer',                     'standing',   NULL, 23, 'ibp', 'Demand'),
  ('product_class',            'Product class',                   'product',                      'standing',   NULL, 24, 'ibp', 'Demand'),
  -- what a gap costs, as facts of the object it is on (ambiguity #345): each answered for by the role type that prepares it;
  -- they overlap and are never added. The first three are the kinds of gap calc/gaps.py works; the fourth is declared, not worked
  ('lost_sales_material',      'Lost sales due to material availability', 'material × plant × product × customer × period', 'calculated', NULL, 25, 'ibp', 'Materials'),
  ('excess_material_write_off','Excess material written off',     'material × plant × period',    'calculated', NULL, 26, 'ibp', 'Materials'),
  ('stock_above_cover',        'Material stock held above cover', 'material × plant × period',    'calculated', NULL, 27, 'ibp', 'Materials'),
  ('lost_sales_production',    'Lost sales due to production constraints', 'product × plant × customer × period', 'calculated', NULL, 28, 'ibp', 'Supply'),
  -- administrative (ambiguity #324): not facts of the plan — who sets up a planning process's roles, owned and assigned as a fact is
  ('ibp_roles_setup',          'Set-up of IBP planning roles',        'planning process',            'administrative', NULL, 90, 'ibp', NULL),
  ('financial_roles_setup',    'Set-up of financial planning roles',  'planning process',            'administrative', NULL, 91, 'financial', NULL),
  -- administrative (ambiguity #343 (e)): how far a planner and the function's review may settle a gap, by measure
  ('delegation_limits',        'Delegation limits',                   'measure',                     'administrative', NULL, 92, 'ibp', NULL)
) AS t (fact, fact_name, grain, kind, right_verb, ord, process, business_process))
SELECT t.*, t.process IN (SELECT process FROM dims.ref_process) AS process_known FROM t
