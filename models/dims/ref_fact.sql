/* The planning facts an organisation assigns (DEC-20261124-06 point 2): a row per fact — its name, its grain, whether it
   is *calculated* in the cycle or *standing* (set on its own, when its own event happens, and dated — point 4), and the
   right the app asks for to enter it, where a page already reads the table (`right_verb`; blank: the page still reads its
   right from the roles). Who prepares each is not here: that is the entitlements, dims.planning_entitlement. The list is the
   example CH gave, a storage capacity beside it. Each fact belongs to one planning process (`process`, dims.ref_process —
   DEC-20261124-08): finance's three facts to financial planning, the rest to integrated business planning. Each also names
   the part of the chain it belongs to (`business_process` — the parts the planning graph's foot names; ambiguity #322).
   `ord` is where the fact stands on the planning graph — the parts in the graph's order, and within a part left to
   right as its objects stand (ambiguity #354): a new fact is given its place when it is added.

   What a fact carries beyond that (ambiguity #351; the Fact library reads it) is the second list below, a row a fact:
     fact_role  what it is: 'outcome' (someone is judged on it — a call to action), 'managed' (someone sets it in the
                cycle — a working sheet), 'step' (worked from others on the way), 'given' (standing: maintained, not
                planned in the cycle), 'set_up'; null: not said yet
     says       its definition, a sentence
     physical   the unit its quantity is in; 'none': it has no quantity; null: not said yet (ambiguity #353)
     financial  what it is in money, where no measure values it — a quantity's total value, a rate's unit (ambiguity #359);
                'none': it has no reading in money; null: not said yet
     valued_in  the measure it is valued in (dims.ref_gap_measure); null: not valued, or not said yet
     held_in    where its figures are held; null: not tied to its figures yet (a gap's are worked when the graph opens)
     gap_kind   for an outcome, the kind of gap calc/gaps.py works it as */
MODEL (name dims.ref_fact, kind FULL, grain (fact), audits (fact_process_known, fact_shape_known));
WITH t AS (SELECT * FROM (VALUES
  ('demand_forecast',          'Sales demand forecast',           'material × customer × period', 'calculated', NULL, 1, 'ibp', 'Demand'),
  ('production_quantities',    'Production quantities',           'material × plant × period',    'calculated', NULL, 7, 'ibp', 'Supply'),
  ('raw_material_requirements','Raw material requirements',       'material × plant × period',    'calculated', NULL, 14, 'ibp', 'Materials'),
  ('inventory_targets',        'Inventory target levels',         'material × node',              'standing',   NULL, 4, 'ibp', 'Distribution'),
  -- what is bought, as two facts (ambiguity #372): the planner's call-off of what is agreed, and the buy beyond it — the source says which
  ('purchases_under_contract', 'Planned purchases under contract', 'material × plant × contract × period', 'calculated', 'register.supply_plan.maintain', 15, 'ibp', 'Materials'),
  ('purchases_open_market',    'Planned purchases on the open market', 'material × plant × source × period', 'calculated', 'register.supply_plan.maintain', 16, 'ibp', 'Materials'),
  ('purchase_prices',          'Material purchase prices',        'material × plant × period',    'standing',   'register.supply_plan.maintain', 23, 'ibp', 'Materials'),
  ('storage_capacity',         'Storage capacity',                'node × storage class',         'standing',   NULL, 6, 'ibp', 'Distribution'),
  ('shrinkage_volume',         'Inventory shrinkage volume',      'material × node × period',     'standing',   NULL, 5, 'ibp', 'Distribution'),
  ('shrinkage_expense',        'Inventory shrinkage expense',     'entity × period',              'calculated', NULL, 31, 'financial', 'Financial'),
  ('factory_headcount',        'Factory headcount',               'plant × role × period',        'standing',   NULL, 9, 'ibp', 'Supply'),
  ('labour_rates',             'Labour rates',                    'agreement × role',             'standing',   NULL, 10, 'ibp', 'Supply'),
  ('labour_productivity',      'Labour productivity',             'line × period',                'standing',   NULL, 11, 'ibp', 'Supply'),
  ('manufacturing_overhead',   'Manufacturing overhead forecast', 'plant × period',               'calculated', NULL, 30, 'financial', 'Financial'),
  -- the rate a material's consumption and stock are valued at: a fact of its own, worked by the material balance (ambiguity #359)
  ('raw_material_average_cost','Raw material average cost',       'material × plant × period',    'calculated', NULL, 27, 'financial', 'Financial'),
  ('inventory_valuation',      'Inventory valuation',             'material × plant × period',    'calculated', NULL, 28, 'financial', 'Financial'),
  -- a transfer between plants of two companies, as each company's books read it: a sale at cost (ambiguity #362)
  ('intercompany_material_sales', 'Intercompany sales of raw material', 'material × plant × plant × period', 'calculated', NULL, 29, 'financial', 'Financial'),
  -- what a case is expected to cost, set on the year's business plan and held: what a plan's cost is read against (ambiguity #371)
  ('standard_cost',            'Standard cost',                   'product × plant × fiscal year', 'standing',   NULL, 32, 'financial', 'Financial'),
  ('material_transfers',       'Material transfers between plants', 'material × plant × plant × period', 'calculated', 'register.supply_plan.maintain', 17, 'ibp', 'Materials'),
  ('material_write_offs',      'Material write-off assumptions',  'material × plant',             'standing',   NULL, 26, 'ibp', 'Materials'),
  ('supply_contracts',         'Supply contracts',                'contract; contract × plant',   'standing',   NULL, 24, 'ibp', 'Materials'),
  ('transfer_freight',         'Freight on transfers between plants', 'transfer',                  'calculated', NULL, 18, 'ibp', 'Materials'),
  ('bills_in_use',             'Bills of materials in use',       'material × plant × period',    'calculated', NULL, 13, 'ibp', 'Materials'),
  ('expected_supply',          'Supply expected against contract', 'contract element × day',      'standing',   NULL, 25, 'ibp', 'Materials'),
  ('bills_of_materials',       'Bills of materials',              'material × plant × bill',      'standing',   NULL, 12, 'ibp', 'Supply'),
  ('supply_allocation',        'Allocation of supply to production', 'material × plant × period × product', 'calculated', NULL, 19, 'ibp', 'Materials'),
  -- what the default cut of a shortage runs through (ambiguity #343 (d)): declared, A to D, standing
  ('customer_class',           'Customer class',                  'customer',                     'standing',   NULL, 2, 'ibp', 'Demand'),
  ('product_class',            'Product class',                   'product',                      'standing',   NULL, 3, 'ibp', 'Demand'),
  -- what a gap costs, as facts of the object it is on (ambiguity #345): each answered for by the role type that prepares it;
  -- they overlap and are never added. The first three are the kinds of gap calc/gaps.py works; the fourth is declared, not worked
  ('lost_sales_material',      'Lost sales due to material availability', 'material × plant × product × customer × period', 'calculated', NULL, 20, 'ibp', 'Materials'),
  ('excess_material_write_off','Excess material written off',     'material × plant × period',    'calculated', NULL, 21, 'ibp', 'Materials'),
  ('stock_above_cover',        'Material stock held above cover', 'material × plant × period',    'calculated', NULL, 22, 'ibp', 'Materials'),
  ('lost_sales_production',    'Lost sales due to production constraints', 'product × plant × customer × period', 'calculated', NULL, 8, 'ibp', 'Supply'),
  -- administrative (ambiguity #324): not facts of the plan — who sets up a planning process's roles, owned and assigned as a fact is
  ('ibp_roles_setup',          'Set-up of IBP planning roles',        'planning process',            'administrative', NULL, 90, 'ibp', NULL),
  ('financial_roles_setup',    'Set-up of financial planning roles',  'planning process',            'administrative', NULL, 91, 'financial', NULL),
  -- administrative (ambiguity #343 (e)): how far a planner and the function's review may settle a gap, by measure
  ('delegation_limits',        'Delegation limits',                   'measure',                     'administrative', NULL, 92, 'ibp', NULL)
) AS t (fact, fact_name, grain, kind, right_verb, ord, process, business_process)),
s AS (SELECT * FROM (VALUES
  ('demand_forecast',          'managed', 'cases', 'net sales', NULL,              'plan.unconstrained_demand_period', NULL, 'The cases each customer is expected to buy of each product in each period, before any limit of supply.'),
  ('production_quantities',    'managed', 'cases', 'none', NULL,              'plan.production_requirement',      NULL, 'The cases each plant is to make of each product in each period.'),
  ('raw_material_requirements','step', 'the material''s unit', '$, at the raw material average cost', NULL,              'plan.material_requirement',        NULL, 'What production draws of each key raw material at each plant in each period: the cases made, by the bill in use.'),
  ('inventory_targets',        'given', NULL, 'none',   NULL,              NULL,                               NULL, 'The stock each stocking point is to hold of each material.'),
  ('purchases_under_contract', 'managed', 'the material''s unit', '$, at the contract''s price', NULL,              'plan.purchase_act',                NULL, 'The receipts of each key raw material planned against a supply contract, at each plant in each period: what is to be called off of what has been agreed.'),
  ('purchases_open_market',    'managed', 'the material''s unit', '$, at the material purchase price', NULL,              'plan.purchase_act',                NULL, 'The receipts of each key raw material planned from the open market, at each plant in each period: what is to be bought beyond what has been agreed.'),
  ('purchase_prices',          'given', 'none', '$ a unit of the material',   NULL,              NULL,                               NULL, 'The price paid for a key raw material at a plant in a period.'),
  ('storage_capacity',         'given', 'pallet positions', '$ a pallet a week, in overflow',   NULL,              'dims.ref_storage_capacity',        NULL, 'The pallet positions each site has in each class of storage.'),
  ('shrinkage_volume',         'given', NULL, 'none',   NULL,              NULL,                               NULL, 'The stock expected to be lost in store, by material, site and period.'),
  ('shrinkage_expense',        NULL, 'none', '$',      NULL,              NULL,                               NULL, 'The cost of the stock lost in store, by entity and period.'),
  ('factory_headcount',        'given', 'FTE', 'none',   NULL,              'dims.reg_position',                NULL, 'The positions each plant runs with, by role and period.'),
  ('labour_rates',             'given', 'none', '$ an hour',   NULL,              'dims.reg_agreement',               NULL, 'The hourly rate of each role under each agreement.'),
  ('labour_productivity',      'given', NULL, 'none',   NULL,              NULL,                               NULL, 'What each line makes for the labour it runs with, by period.'),
  ('manufacturing_overhead',   NULL, 'none', '$',      NULL,              NULL,                               NULL, 'The overhead each plant is expected to carry in each period.'),
  ('raw_material_average_cost','step', 'none', '$ a unit of the material', NULL,     'plan.material_stock',              NULL, 'What a unit of each key raw material in stock has cost, at each plant in each period: the value held at the opening and of what has been received since, over their quantity. Its standard, the price the standard cost holds for it, is what it came to over the year on the year''s business plan.'),
  ('standard_cost',            'given', 'none', '$ a case', NULL,           'plan.standard_cost',               NULL, 'What a case of each product is expected to cost at its plant in a fiscal year — its materials, labour and overhead — set on the year''s business plan and held through the year: what every plan of the year is read against.'),
  ('inventory_valuation',      NULL, 'none', '$',      NULL,              NULL,                               NULL, 'The value of the stock held of each material at each plant at the end of each period.'),
  ('material_transfers',       'managed', 'the material''s unit', '$, at the raw material average cost of the plant it leaves', NULL, 'plan.transfer_act', NULL, 'Key raw material moved from one plant to another in a period. Between plants of two companies it is a sale by the one to the other, at what the stock has cost: no price is set and no margin made.'),
  ('intercompany_material_sales', 'step', 'the material''s unit', '$, at the raw material average cost of the plant it leaves', NULL, 'plan.intercompany_entry', NULL, 'What a transfer between plants of two companies is in each company''s books: a sale by the company the material leaves and a purchase by the one it reaches, at cost — what each is owed and owes, its sales and their cost, and the stock that moves.'),
  ('material_write_offs',      'given', NULL, 'none',   NULL,              NULL,                               NULL, 'What is assumed written off of each key raw material at each plant.'),
  ('supply_contracts',         'given', NULL, NULL,   NULL,              'dims.supply_contract',             NULL, 'What has been agreed with each supplier of a key raw material, and where it delivers.'),
  ('transfer_freight',         'managed', 'none', '$', 'opex',            'plan.transfer_freight',            NULL, 'What logistics charges for each transfer between plants.'),
  ('bills_in_use',             'managed', 'the component''s unit a case', '$ a case, at each input''s cost', NULL,              'plan.bill_in_use',                 NULL, 'The bill of materials each product runs on at each plant in each period: its primary bill, or an approved alternate.'),
  ('expected_supply',          'given', 'the material''s unit', 'none',   NULL,              'plan.supply_estimate',             NULL, 'The quantity now expected from each piece of contracted ground, and when, as last estimated.'),
  ('bills_of_materials',       'given', 'the component''s unit a case', 'none',   NULL,              'dims.ref_bom',                     NULL, 'What a case of each product takes of each key component at each plant, by bill.'),
  ('supply_allocation',        'managed', NULL, 'none', NULL,              NULL,                               NULL, 'Which products a material goes to at a plant in a period, where there is not enough for all.'),
  ('customer_class',           'given', 'none', 'none',   NULL,              'dims.ref_customer_class',          NULL, 'The class of each customer, A to D: the order a shortage is cut in.'),
  ('product_class',            'given', 'none', 'none',   NULL,              'dims.ref_product_class',           NULL, 'The class of each product, A to D: the order a shortage is cut in.'),
  ('lost_sales_material',      'outcome', 'cases', '$', 'gross_profit',    NULL,                               'short',       'The sales lost because a key raw material is not at the plant when production needs it.'),
  ('excess_material_write_off','outcome', 'the material''s unit', '$', 'gross_profit',    NULL,                               'excess',      'Key raw material that will pass its life unused and be written off.'),
  ('stock_above_cover',        'outcome', 'the material''s unit', '$', 'working_capital', NULL,                               'above_cover', 'Key raw material held beyond the cover the business declares.'),
  ('lost_sales_production',    'outcome', 'cases', '$', 'gross_profit',    NULL,                               NULL,          'The sales lost because a plant cannot make what is asked of it.'),
  ('ibp_roles_setup',          'set_up', 'none', 'none',  NULL,              NULL,                               NULL, 'Who sets up the planning roles of integrated business planning.'),
  ('financial_roles_setup',    'set_up', 'none', 'none',  NULL,              NULL,                               NULL, 'Who sets up the planning roles of financial planning.'),
  ('delegation_limits',        'set_up', 'none', '$',  NULL,              'dims.ref_delegation_limit',        NULL, 'How far a planner, and a function''s review, may settle a gap alone.')
) AS s (fact, fact_role, physical, financial, valued_in, held_in, gap_kind, says))
SELECT t.*, t.process IN (SELECT process FROM dims.ref_process) AS process_known,
       s.fact_role, s.says, s.physical, s.financial, s.valued_in, s.held_in, s.gap_kind,
       s.fact IS NOT NULL AS shaped, (s.valued_in IS NULL OR s.valued_in IN (SELECT measure FROM dims.ref_gap_measure)) AS valued_known
FROM t LEFT JOIN s USING (fact)
