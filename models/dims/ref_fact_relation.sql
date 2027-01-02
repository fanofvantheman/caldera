/* How the facts stand to one another (DEC-20261124-06 points 3–4; DEC-20261213-04). A fact *uses* another in one of two
   ways, kept apart (`way`):
     worked_from          its figure is calculated from the other, and is worked again when the other moves
     decided_in_light_of  it is entered by its owner, who reads the other: when the other moves nothing is worked again,
                          and what was entered may need another look
   Each use is placed by what the build does when the other fact moves. A fact worked from others and typed over —
   production quantities, the bills in use — is worked from them: what is typed over a worked figure rests on what the
   figure is worked from, and that is not said a second time (ambiguity #365).
   Or a fact is *reconciled_with* another — each set on its own, compared, a difference an alert to both owners and nothing
   waiting. Order is here and nowhere else: a role is upstream of another only through the facts it owns. A loop of
   worked-from is refused — nothing could be worked first. A decision resting on a fact that is worked from it is the
   plan's own cycle, closed by a person (dims.ref_response), and is not refused.
   Or a fact is *part_of* another (ambiguity #373 (e)): a member of the whole's reason dimension, still one role's, no way
   said. Members may overlap — a case counted under two — so the whole is their union, not their sum. A part is no use:
   whatever reads a use reads on unchanged.
   Or a fact is *valued_at* another (ambiguity #374): the rate its quantity's value is worked at — no way said, and neither
   a use nor a reconciliation. It is outside the order and outside the refusal of a loop: nothing waits on a rate to be
   worked, the quantity is worked without it. A fact may be valued at more than one.
   A use decided in light of another may say what the fact reads until its owner first pushes it (`until_pushed`):
     follows   at a place never pushed in a plan, the fact reads the other — so a push that moves the other moves it too,
               and puts it in no doubt; from the first push there it stands as pushed (ambiguity #387 (g), (q))
   Null: what stands before the first push is what the plan was started with, or the world supplied.
   And it says whether a push of the other marks the fact that uses it with an upstream change (`marks`; ambiguity #467): yes for
   every fact but one listed as never put in doubt — what a change upstream does to a transfer is read in the stock each place is
   left with and the load on each lane, both shown already (CH, 2027-01-02). Null where the way is not decided in light of. */
MODEL (name dims.ref_fact_relation, kind FULL, grain (fact, relation, other_fact), audits (fact_relation_known, fact_worked_from_no_loop));
WITH r AS (SELECT * FROM (VALUES
  ('demand_forecast',             'uses',            'worked_from',          'baseline_volume'),      -- layer 1 beneath the layers above it (ambiguity #406)
  ('production_quantities',       'uses',            'worked_from',          'demand_forecast'),
  ('production_quantities',       'uses',            'worked_from',          'inventory_targets'),
  ('raw_material_requirements',   'uses',            'worked_from',          'production_quantities'),
  -- the planned requirement is filled from the calculated one and not worked again as it moves (ambiguity #387 (b)): what is
  -- bought, moved and allocated is decided in light of the planned amount, and the balance's outcomes are worked from it
  ('planned_requirement',         'uses',            'decided_in_light_of',  'raw_material_requirements'),
  ('purchases_under_contract',    'uses',            'decided_in_light_of',  'planned_requirement'),
  ('purchases_open_market',       'uses',            'decided_in_light_of',  'planned_requirement'),
  ('purchases_under_contract',    'uses',            'decided_in_light_of',  'inventory_targets'),
  ('purchases_open_market',       'uses',            'decided_in_light_of',  'inventory_targets'),
  ('purchases_under_contract',    'reconciled_with', NULL,                   'storage_capacity'),
  ('purchases_open_market',       'reconciled_with', NULL,                   'storage_capacity'),
  ('production_quantities',       'reconciled_with', NULL,                   'storage_capacity'),
  ('production_quantities',       'reconciled_with', NULL,                   'factory_headcount'),
  ('shrinkage_expense',           'uses',            'worked_from',          'shrinkage_volume'),
  ('shrinkage_expense',           'uses',            'worked_from',          'inventory_valuation'),
  ('manufacturing_overhead',      'uses',            'worked_from',          'factory_headcount'),
  ('manufacturing_overhead',      'uses',            'worked_from',          'labour_rates'),
  ('manufacturing_overhead',      'uses',            'worked_from',          'labour_productivity'),
  ('manufacturing_overhead',      'uses',            'worked_from',          'production_quantities'),
  ('raw_material_average_cost',   'uses',            'worked_from',          'purchases_under_contract'),
  ('raw_material_average_cost',   'uses',            'worked_from',          'purchases_open_market'),
  ('raw_material_average_cost',   'uses',            'worked_from',          'purchase_prices'),
  ('raw_material_average_cost',   'uses',            'worked_from',          'material_transfers'),
  ('raw_material_average_cost',   'uses',            'worked_from',          'planned_requirement'),
  ('inventory_valuation',         'uses',            'worked_from',          'raw_material_average_cost'),
  ('inventory_valuation',         'uses',            'worked_from',          'purchases_under_contract'),
  ('inventory_valuation',         'uses',            'worked_from',          'purchases_open_market'),
  ('inventory_valuation',         'uses',            'worked_from',          'purchase_prices'),
  ('inventory_valuation',         'uses',            'worked_from',          'production_quantities'),
  ('material_transfers',          'uses',            'decided_in_light_of',  'planned_requirement'),
  ('inventory_valuation',         'uses',            'worked_from',          'material_transfers'),
  -- freight is worked from the transfer and the lane's rate, a typed amount standing over it (ambiguity #375 (e), revising #365 (b))
  ('transfer_freight',            'uses',            'worked_from',          'material_transfers'),
  ('transfer_freight',            'uses',            'worked_from',          'freight_rates'),
  ('intercompany_material_sales', 'uses',            'worked_from',          'material_transfers'),
  ('intercompany_material_sales', 'uses',            'worked_from',          'raw_material_average_cost'),
  ('raw_material_requirements',   'uses',            'worked_from',          'bills_in_use'),
  -- a bill's content is read into the requirement itself: the bills in use say which bill, and do not move when one's content does (#365 (d))
  ('raw_material_requirements',   'uses',            'worked_from',          'bills_of_materials'),
  ('bills_in_use',                'uses',            'worked_from',          'bills_of_materials'),
  ('supply_allocation',           'uses',            'decided_in_light_of',  'planned_requirement'),
  ('lost_sales_material',         'uses',            'worked_from',          'planned_requirement'),
  ('lost_sales_material',         'uses',            'worked_from',          'purchases_under_contract'),
  ('lost_sales_material',         'uses',            'worked_from',          'purchases_open_market'),
  ('lost_sales_material',         'uses',            'worked_from',          'material_transfers'),
  ('lost_sales_material',         'uses',            'worked_from',          'supply_allocation'),
  ('lost_sales_material',         'uses',            'worked_from',          'customer_class'),
  ('lost_sales_material',         'uses',            'worked_from',          'product_class'),
  ('excess_material_write_off',   'uses',            'worked_from',          'planned_requirement'),
  ('excess_material_write_off',   'uses',            'worked_from',          'purchases_under_contract'),
  ('excess_material_write_off',   'uses',            'worked_from',          'purchases_open_market'),
  ('excess_material_write_off',   'uses',            'worked_from',          'material_write_offs'),
  ('stock_above_cover',           'uses',            'worked_from',          'planned_requirement'),
  ('stock_above_cover',           'uses',            'worked_from',          'purchases_under_contract'),
  ('stock_above_cover',           'uses',            'worked_from',          'purchases_open_market'),
  -- finished stock read by age off the flow (ambiguity #384 (e)): each a term of the flow it is read off. It names the allocation
  -- itself, which is true of the flow; production quantities worked from the allocation is left undeclared (#384 (g))
  ('finished_stock_past_life',    'uses',            'worked_from',          'production_quantities'),
  ('finished_stock_past_life',    'uses',            'worked_from',          'demand_forecast'),
  ('finished_stock_past_life',    'uses',            'worked_from',          'inventory_targets'),
  ('finished_stock_past_life',    'uses',            'worked_from',          'supply_allocation'),
  ('lost_sales_production',       'uses',            'worked_from',          'production_quantities'),
  ('lost_sales_production',       'uses',            'worked_from',          'demand_forecast'),
  -- the two reasons a sale is lost, each a fact of its own, as members of lost sales (ambiguity #373 (e))
  -- what the material balance rests on (ambiguity #388 (c)): the five worked facts are worked from the orders, the opening and what
  -- is in transit, stock above cover from the cover too; what is bought, moved and allocated is decided in light of all four. The
  -- supply expected against contract takes the uses the orders have, and the two excess outcomes are worked from the transfers and
  -- the allocation that move the stock they read
  ('lost_sales_material',         'uses',            'worked_from',          'scheduled_receipts'),
  ('excess_material_write_off',   'uses',            'worked_from',          'scheduled_receipts'),
  ('stock_above_cover',           'uses',            'worked_from',          'scheduled_receipts'),
  ('raw_material_average_cost',   'uses',            'worked_from',          'scheduled_receipts'),
  ('inventory_valuation',         'uses',            'worked_from',          'scheduled_receipts'),
  ('lost_sales_material',         'uses',            'worked_from',          'raw_material_opening_stock'),
  ('excess_material_write_off',   'uses',            'worked_from',          'raw_material_opening_stock'),
  ('stock_above_cover',           'uses',            'worked_from',          'raw_material_opening_stock'),
  ('raw_material_average_cost',   'uses',            'worked_from',          'raw_material_opening_stock'),
  ('inventory_valuation',         'uses',            'worked_from',          'raw_material_opening_stock'),
  ('lost_sales_material',         'uses',            'worked_from',          'raw_material_in_transit'),
  ('excess_material_write_off',   'uses',            'worked_from',          'raw_material_in_transit'),
  ('stock_above_cover',           'uses',            'worked_from',          'raw_material_in_transit'),
  ('raw_material_average_cost',   'uses',            'worked_from',          'raw_material_in_transit'),
  ('inventory_valuation',         'uses',            'worked_from',          'raw_material_in_transit'),
  ('lost_sales_material',         'uses',            'worked_from',          'expected_supply'),
  ('excess_material_write_off',   'uses',            'worked_from',          'expected_supply'),
  ('stock_above_cover',           'uses',            'worked_from',          'expected_supply'),
  ('raw_material_average_cost',   'uses',            'worked_from',          'expected_supply'),
  ('inventory_valuation',         'uses',            'worked_from',          'expected_supply'),
  ('stock_above_cover',           'uses',            'worked_from',          'raw_material_cover'),
  ('purchases_under_contract',    'uses',            'decided_in_light_of',  'scheduled_receipts'),
  ('purchases_open_market',       'uses',            'decided_in_light_of',  'scheduled_receipts'),
  ('material_transfers',          'uses',            'decided_in_light_of',  'scheduled_receipts'),
  ('supply_allocation',           'uses',            'decided_in_light_of',  'scheduled_receipts'),
  ('purchases_under_contract',    'uses',            'decided_in_light_of',  'raw_material_opening_stock'),
  ('purchases_open_market',       'uses',            'decided_in_light_of',  'raw_material_opening_stock'),
  ('material_transfers',          'uses',            'decided_in_light_of',  'raw_material_opening_stock'),
  ('supply_allocation',           'uses',            'decided_in_light_of',  'raw_material_opening_stock'),
  ('purchases_under_contract',    'uses',            'decided_in_light_of',  'raw_material_in_transit'),
  ('purchases_open_market',       'uses',            'decided_in_light_of',  'raw_material_in_transit'),
  ('material_transfers',          'uses',            'decided_in_light_of',  'raw_material_in_transit'),
  ('supply_allocation',           'uses',            'decided_in_light_of',  'raw_material_in_transit'),
  ('purchases_under_contract',    'uses',            'decided_in_light_of',  'raw_material_cover'),
  ('purchases_open_market',       'uses',            'decided_in_light_of',  'raw_material_cover'),
  ('material_transfers',          'uses',            'decided_in_light_of',  'raw_material_cover'),
  ('supply_allocation',           'uses',            'decided_in_light_of',  'raw_material_cover'),
  ('purchases_under_contract',    'uses',            'decided_in_light_of',  'expected_supply'),
  ('purchases_open_market',       'uses',            'decided_in_light_of',  'expected_supply'),
  ('material_transfers',          'uses',            'decided_in_light_of',  'expected_supply'),
  ('supply_allocation',           'uses',            'decided_in_light_of',  'expected_supply'),
  ('excess_material_write_off',   'uses',            'worked_from',          'material_transfers'),
  ('excess_material_write_off',   'uses',            'worked_from',          'supply_allocation'),
  ('stock_above_cover',           'uses',            'worked_from',          'material_transfers'),
  ('stock_above_cover',           'uses',            'worked_from',          'supply_allocation'),
  -- revenue is the volume at the price (DEC-20261218-01; ambiguity #395 (g))
  ('revenue',                     'uses',            'worked_from',          'gross_revenue'),
  ('revenue',                     'uses',            'worked_from',          'terms_on_list'),
  ('revenue',                     'uses',            'worked_from',          'terms_on_invoice'),
  ('revenue',                     'uses',            'worked_from',          'terms_as_amounts'),
  ('revenue',                     'uses',            'worked_from',          'promo_funding_per_case'),
  ('revenue',                     'uses',            'worked_from',          'promo_funding_amounts'),
  -- a promotion's cases are on top of the baseline and in the volume; its owner reads the baseline and what it is funded with (ambiguity #463 (e), #476 (f))
  ('demand_forecast',             'uses',            'worked_from',          'promo_volume'),
  ('promo_volume',                'uses',            'decided_in_light_of',  'baseline_volume'),
  ('promo_volume',                'uses',            'decided_in_light_of',  'promo_funding_per_case'),
  ('promo_volume',                'uses',            'decided_in_light_of',  'promo_funding_amounts'),
  ('promo_funding_amounts',       'uses',            'decided_in_light_of',  'terms_as_amounts'),      -- whose envelope it draws (ambiguity #476 (f))
  ('gross_revenue',               'uses',            'worked_from',          'demand_forecast'),
  -- a page's commentary is decided in light of each fact of its page (ambiguity #409 (d)): a number pushed after it marks it to look again
  ('demand_summary_commentary',   'uses',            'decided_in_light_of',  'baseline_volume'),
  ('demand_summary_commentary',   'uses',            'decided_in_light_of',  'demand_forecast'),
  ('gross_revenue',               'uses',            'worked_from',          'sales_prices'),
  ('lost_sales_material',         'part_of',         NULL,                   'lost_sales'),
  ('lost_sales_production',       'part_of',         NULL,                   'lost_sales'),
  -- the rate each quantity's value is worked at (ambiguity #374 (d)); intercompany sales has none: its figure is already money
  ('raw_material_requirements',   'valued_at',       NULL,                   'raw_material_average_cost'),
  ('planned_requirement',         'valued_at',       NULL,                   'raw_material_average_cost'),
  ('material_transfers',          'valued_at',       NULL,                   'raw_material_average_cost'),
  ('purchases_under_contract',    'valued_at',       NULL,                   'supply_contracts'),
  ('purchases_open_market',       'valued_at',       NULL,                   'purchase_prices'),
  -- an input with a stock balance at its average cost, one without at the price in force (#366, #369)
  ('bills_in_use',                'valued_at',       NULL,                   'raw_material_average_cost'),
  ('bills_in_use',                'valued_at',       NULL,                   'purchase_prices'),
  -- finished stock passing its life, at what a case is expected to cost (ambiguity #384 (e))
  ('finished_stock_past_life',    'valued_at',       NULL,                   'standard_cost'),
  -- sales volume's value is its cases at the price (ambiguity #395 (g))
  ('demand_forecast',             'valued_at',       NULL,                   'sales_prices')
) AS t (fact, relation, way, other_fact)),
-- what a fact reads until its owner first pushes it, a use at a time
u AS (SELECT * FROM (VALUES
  ('planned_requirement',         'raw_material_requirements',  'follows')
) AS t (fact, other_fact, until_pushed)),
-- the facts a change upstream never marks, whatever they are decided in light of (ambiguity #467 (a))
unmarked AS (SELECT * FROM (VALUES ('material_transfers')) AS t (fact))
SELECT r.*, r.fact IN (SELECT fact FROM dims.ref_fact) AND r.other_fact IN (SELECT fact FROM dims.ref_fact) AS facts_known,
       (SELECT u.until_pushed FROM u WHERE u.fact = r.fact AND u.other_fact = r.other_fact AND r.way = 'decided_in_light_of') AS until_pushed,
       CASE WHEN r.way = 'decided_in_light_of' THEN r.fact NOT IN (SELECT fact FROM unmarked) END AS marks
FROM r
