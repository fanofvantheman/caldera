/* The planning facts an organisation assigns (DEC-20261124-06 point 2): a row per fact — its name, whether it
   is *calculated* in the cycle or *standing* (set on its own, when its own event happens, and dated — point 4), and the
   right the app asks for to enter it, where a page already reads the table (`right_verb`; blank: the page still reads its
   right from the roles). Who prepares each is not here: that is the entitlements, dims.planning_entitlement. The list is the
   example CH gave, a storage capacity beside it. Each fact belongs to one planning process (`process`, dims.ref_process —
   DEC-20261124-08): finance's facts to financial planning, the rest to integrated business planning. That process owns the number
   (DEC-20261218-01 point 2); how another process comes by the fact, at what grain, and who owns it there is
   dims.ref_fact_plan, dims.ref_fact_plan_dimension and dims.fact_owner, read together in dims.fact_in_plan (ambiguity #395, #398). Each also names
   its function (`function` — Demand, Distribution, Supply, Materials: where it sits in the chain, a finance fact as much as any;
   empty for set-up; ambiguity #322, #412).
   `ord` is where the fact stands on the planning graph — the parts in the graph's order, and within a part left to
   right as its objects stand (ambiguity #354): a new fact is given its place when it is added.

   What a fact carries beyond that (ambiguity #351; the Fact library reads it) is the second list below, a row a fact:
     category   who moves the number (ambiguity #407): 'atomic' — a person's act or a load sets it, and its owner pushes it
                (a figure filled from a calculation and then held and adjusted by its owner is atomic); 'calculated' —
                worked from others on the way, to be worked into something else; 'consumption' — worked, and read, judged or
                decided on in its own right at a review: a line of a statement, or a gap someone answers for; 'set_up';
                null: not said yet. With `kind` beside it — in the cycle or standing — the two say what the four words once did
     says       its definition, a sentence
     physical   the unit its quantity is in; 'none': it has no quantity; null: not said yet (ambiguity #353) — read from its
                figure where one is tied (dims.ref_fact_figure, ambiguity #373 (a)), and said here only where none is
     financial  what it is in money, where no measure values it — a quantity's total value, a rate's unit (ambiguity #359); the
                rate a quantity's value is worked at is no word here but a relation, valued_at (dims.ref_fact_relation, #374);
                'none': it has no reading in money; null: not said yet — read from its figure where one is tied, as physical
     valued_in  what it is valued in (ambiguity #425 (e)): 'steered' — the profit the business steers by, whichever definition is
                named (dims.profit_definition), so naming another re-values the fact and rewrites none; 'own_money' — a fact
                whose own money is one line, valued in that money whatever is steered by; 'working_capital' — a balance;
                null: not valued, or not said yet
     gap_kind   for a fact for consumption, the kind of gap calc/gaps.py works it as (its figures: plan.gap); the Material balance judges
                three of them, and `past_life` (finished stock passing its life, ambiguity #384 (e)) is on no object of the graph
   Where a fact's figures are held is dims.ref_fact_figure; what it is held by, and the grain in words worked from that,
   dims.ref_fact_dimension (ambiguity #373 (a), (c)). The review a fact belongs to (`review`, dims.ref_review) is read from
   its process, then its function (ambiguity #377 (a), #412 (b), #468 (f)): a fact of financial planning has none; Demand's the demand
   review; Distribution's, Supply's and Materials' the supply review.
   A fact held by no plan (`no_plan`; ambiguity #386 (e)) is one register across every plan — the freight rates between the
   plants, the sources of supply — not a figure each plan holds its own of: an act on it carries no plan, its state is read in
   every plan from the one record, and its save is refused while its review is closed in any plan still open. It is the third
   list below; only a standing fact can be on it. Where its figures are tied, the tables they are held in say the same — no
   plan on any of them — unless a figure is its money worked in each plan from the one record (dims.ref_fact_figure.worked_in_plan); and a fact whose tied figures are all in tables with no plan is on the list (macros/facts.py). */
MODEL (name dims.ref_fact, kind FULL, grain (fact), depends_on (dims.ref_review),  -- its audit reads the reviews
       audits (fact_process_known, fact_shape_known, fact_registers_known, fact_review_known, fact_no_plan_known, fact_pnl_line_known, revenue_says_which(named := fact_name)));
WITH t AS (SELECT * FROM (VALUES
  -- the demand plan's layer 1, beneath the forecast (ambiguity #406)
  ('baseline_volume',          'Baseline volume',       'calculated', NULL, 1, 'ibp', 'Demand'),
  ('demand_forecast',          'Sales volume',          'calculated', NULL, 1, 'ibp', 'Demand'),
  -- the commentary a review page brings (ambiguity #409 (d)): words, written on the page's screen at each copy, pushed as any fact
  ('demand_summary_commentary','Demand summary commentary', 'calculated', NULL, 1, 'ibp', 'Demand'),
  ('production_quantities',    'Production quantities',    'calculated', NULL, 7, 'ibp', 'Supply'),
  ('raw_material_requirements','Raw material requirements',    'calculated', NULL, 14, 'ibp', 'Materials'),
  -- the requirement as its owner holds it, beside the calculated one (ambiguity #387): what is adjusted and pushed
  ('planned_requirement',      'Planned raw material requirements', 'calculated', NULL, 14, 'ibp', 'Materials'),
  -- what the material balance rests on (ambiguity #388 (a)): the orders placed, a movement pulled by its owner; the position at the
  -- cut and what is on its way then; and the cover each material is held at, one fact holding the least and the most
  ('scheduled_receipts',       'Scheduled receipts',               'calculated', NULL, 15, 'ibp', 'Materials'),
  ('raw_material_opening_stock','Raw material opening stock',      'standing',   NULL, 25, 'ibp', 'Materials'),
  ('raw_material_in_transit',  'Raw material in transit',          'standing',   NULL, 25, 'ibp', 'Materials'),
  ('raw_material_cover',       'Raw material cover',               'standing',   NULL, 26, 'ibp', 'Materials'),
  ('inventory_targets',        'Inventory target levels',              'standing',   NULL, 4, 'ibp', 'Distribution'),
  -- what is bought, as two facts (ambiguity #372): the planner's call-off of what is agreed, and the buy beyond it — the source says which
  ('purchases_under_contract', 'Planned purchases under contract', 'calculated', 'register.supply_plan.maintain', 15, 'ibp', 'Materials'),
  ('purchases_open_market',    'Planned purchases on the open market', 'calculated', 'register.supply_plan.maintain', 16, 'ibp', 'Materials'),
  -- the rate freight on a transfer between plants is worked at, a pallet a lane (ambiguity #375 (a))
  ('freight_rates',            'Freight rates between plants',    'standing',   NULL, 23, 'ibp', 'Materials'),
  ('purchase_prices',          'Material purchase prices',    'standing',   'register.supply_plan.maintain', 23, 'ibp', 'Materials'),
  -- what overflow storage costs: a rate of its own, where the capacity's tiers are held (ambiguity #374 (e))
  ('overflow_storage_rates',   'Overflow storage rates',          'standing',   NULL, 6, 'ibp', 'Distribution'),
  ('storage_capacity',         'Storage capacity',         'standing',   NULL, 6, 'ibp', 'Distribution'),
  -- what finished stock will not sell within its life (ambiguity #384 (e)): an outcome on no object of the graph (#384 (g))
  ('finished_stock_past_life', 'Finished stock passing its life unsold', 'calculated', NULL, 6, 'ibp', 'Distribution'),
  ('shrinkage_volume',         'Inventory shrinkage volume',     'standing',   NULL, 5, 'ibp', 'Distribution'),
  ('shrinkage_expense',        'Inventory shrinkage expense',              'calculated', NULL, 31, 'financial', 'Distribution'),
  ('factory_headcount',        'Factory headcount',        'standing',   NULL, 9, 'ibp', 'Supply'),
  ('labour_rates',             'Labour rates',             'standing',   NULL, 10, 'ibp', 'Supply'),
  ('labour_productivity',      'Labour productivity',                'standing',   NULL, 11, 'ibp', 'Supply'),
  ('manufacturing_overhead',   'Manufacturing overhead forecast',               'calculated', NULL, 30, 'financial', 'Supply'),
  -- the rate a material's consumption and stock are valued at: a fact of its own, worked by the material balance (ambiguity #359)
  ('raw_material_average_cost','Raw material average cost',    'calculated', NULL, 27, 'financial', 'Materials'),
  ('inventory_valuation',      'Inventory valuation',    'calculated', NULL, 28, 'financial', 'Distribution'),
  -- a transfer between plants of two companies, as each company's books read it: a sale at cost (ambiguity #362)
  ('intercompany_material_sales', 'Intercompany sales of raw material', 'calculated', NULL, 29, 'financial', 'Materials'),
  -- what a case is expected to cost, set on the year's business plan and held: what a plan's cost is read against (ambiguity #371)
  ('standard_cost',            'Standard cost', 'standing',   NULL, 32, 'financial', 'Supply'),
  -- CH's case of a fact in two processes (DEC-20261218-01; ambiguity #395 (g), #396 (a)): the price is integrated business planning's
  -- number, as the volume is — Finance's people keep the lists (DEC-20261111-05) in the process whose plan they price. It is the list
  -- price: the net price of a case is a ratio, net revenue over cases, and no fact (ambiguity #462 (c)). Gross revenue is worked from the
  -- volume at it, and net revenue from gross revenue, the terms and the promotions
  ('sales_prices',             'List prices', 'standing',   NULL, 33, 'ibp',       'Demand'),
  -- what takes gross revenue to net, each a fact with an owner of its own (ambiguity #462, #463): what is agreed with each customer,
  -- and the events planned there
  ('terms_on_list',            'Terms on list price',     'standing', NULL, 33, 'ibp',   'Demand'),
  ('terms_on_invoice',         'Terms on invoiced value', 'standing', NULL, 33, 'ibp',   'Demand'),
  ('terms_as_amounts',         'Terms as amounts',        'standing', NULL, 33, 'ibp',   'Demand'),
  ('promo_volume',             'Promotional volume',             'calculated', NULL, 2, 'ibp', 'Demand'),
  ('promo_funding_per_case',   'Promotional funding a case',     'calculated', NULL, 2, 'ibp', 'Demand'),
  ('promo_funding_amounts',    'Promotional funding as amounts', 'calculated', NULL, 2, 'ibp', 'Demand'),
  ('revenue',                  'Net revenue', 'calculated', NULL, 34, 'financial', 'Demand'),
  -- volume at the list price, before promotions and terms: the revenue line, net revenue's beside it (ambiguity #410 (1))
  ('gross_revenue',            'Gross revenue', 'calculated', NULL, 34, 'financial', 'Demand'),
  -- financial planning's typed figures (ambiguity #424 (e)): what each cost centre is expected to spend, and the capital plan —
  -- filled from a calculation, then held and adjusted by the budget holder; in the cycle, in no part of the chain
  ('operating_expenses',       'Operating expenses', 'calculated', NULL, 35, 'financial', NULL),
  ('capital_plan',             'Capital plan',       'calculated', NULL, 36, 'financial', NULL),
  ('material_transfers',       'Material transfers between plants', 'calculated', 'register.supply_plan.maintain', 17, 'ibp', 'Materials'),
  ('material_write_offs',      'Material write-off assumptions',             'standing',   NULL, 26, 'ibp', 'Materials'),
  ('supply_contracts',         'Supply contracts',   'standing',   NULL, 24, 'ibp', 'Materials'),
  ('transfer_freight',         'Freight on transfers between plants',                  'calculated', NULL, 18, 'ibp', 'Materials'),
  ('bills_in_use',             'Bills of materials in use',    'calculated', NULL, 13, 'ibp', 'Materials'),
  ('expected_supply',          'Supply expected against contract',      'standing',   NULL, 25, 'ibp', 'Materials'),
  ('bills_of_materials',       'Bills of materials',      'standing',   NULL, 12, 'ibp', 'Supply'),
  ('supply_allocation',        'Allocation of supply to production', 'calculated', NULL, 19, 'ibp', 'Materials'),
  -- what the default cut of a shortage runs through (ambiguity #343 (d)): declared, A to D, standing
  ('customer_class',           'Customer class',                     'standing',   NULL, 2, 'ibp', 'Demand'),
  ('product_class',            'Product class',                      'standing',   NULL, 3, 'ibp', 'Demand'),
  -- what a gap costs, as facts of the object it is on (ambiguity #345): each answered for by the role type that prepares it;
  -- they overlap and are never added. The first three are the kinds of gap calc/gaps.py works; the fourth is declared, not worked
  ('lost_sales_material',      'Lost sales due to material availability', 'calculated', NULL, 20, 'ibp', 'Materials'),
  ('excess_material_write_off','Excess material written off',    'calculated', NULL, 21, 'ibp', 'Materials'),
  ('stock_above_cover',        'Material stock held above cover',    'calculated', NULL, 22, 'ibp', 'Materials'),
  -- lost sales, one fact with a reason dimension whose members are the two above (ambiguity #373 (e)): declared, not worked
  ('lost_sales',               'Lost sales',                      'calculated', NULL, 8, 'ibp', 'Supply'),
  ('lost_sales_production',    'Lost sales due to production constraints', 'calculated', NULL, 8, 'ibp', 'Supply'),
  -- administrative (ambiguity #324): not facts of the plan — who sets up a planning process's roles, owned and assigned as a fact is
  ('ibp_roles_setup',          'Set-up of IBP planning roles',            'administrative', NULL, 90, 'ibp', NULL),
  ('financial_roles_setup',    'Set-up of financial planning roles',            'administrative', NULL, 91, 'financial', NULL),
  -- administrative (ambiguity #343 (e), #383): how far a fact's owner and its review may settle a gap, by fact
  ('delegation_limits',        'Delegation limits',                     'administrative', NULL, 92, 'ibp', NULL),
  -- administrative (ambiguity #377 (g)): who closes a review of the process, and who reopens one — one of each a process
  ('ibp_review_close',         'Closing an IBP review',                 'administrative', NULL, 93, 'ibp', NULL),
  ('ibp_review_reopen',        'Reopening an IBP review',               'administrative', NULL, 94, 'ibp', NULL),
  -- administrative (ambiguity #469 (c)): the acts on the main plan whole — one of each a process
  ('ibp_plan_fork',            'Forking the IBP plan',                  'administrative', NULL, 95, 'ibp', NULL),
  ('ibp_plan_back',            'Going back from a fork of the IBP plan', 'administrative', NULL, 96, 'ibp', NULL),
  ('ibp_plan_final',           'Closing the IBP plan',                  'administrative', NULL, 97, 'ibp', NULL),
  -- administrative (ambiguity #425 (b)): the business's definitions of profit, and the one it steers by
  ('profit_steered_by',        'Profit steered by',                     'administrative', NULL, 97, 'financial', NULL),
  -- administrative (ambiguity #440 (b)): the business's guide for a response, read by an agent and held loosely
  ('ibp_response_guide',       'Guide for a response',                  'administrative', NULL, 98, 'ibp', NULL),
  -- administrative (ambiguity #456 (a)): the business's strategy, its statements and its priority by channel and category
  ('strategy_statements',      'Strategy: statements',                  'administrative', NULL, 100, 'ibp', NULL),
  ('strategy_priority',        'Strategy: priority by channel and category', 'administrative', NULL, 101, 'ibp', NULL),
  -- administrative (ambiguity #442 (a)): who calls a cut of the IBP plan, announces it and takes it
  ('ibp_cut',                  'Calling a cut',                         'administrative', NULL, 99, 'ibp', NULL)
) AS t (fact, fact_name, kind, right_verb, ord, process, function)),
s AS (SELECT * FROM (VALUES
  ('baseline_volume',          'atomic', NULL, NULL, NULL, NULL, 'The cases each customer would buy of each product in each period with nothing planned on top: the forecasting system''s run for the accounts it sends, our own calculation from history for the rest.'),
  ('demand_forecast',          'atomic', NULL, NULL, NULL, NULL, 'The cases each customer is expected to buy of each product in each period, before any limit of supply.'),
  ('demand_summary_commentary','atomic', 'none', 'none', NULL, NULL, 'What the demand planner says of the demand of each account of class A, on DR1 – Demand Summary: written at the account and pushed with the rest of what they hold.'),
  ('production_quantities',    'atomic', NULL, 'none', NULL, NULL, 'The cases each plant is to make of each product in each period.'),
  ('raw_material_requirements','calculated', NULL, '$', NULL, NULL, 'What production draws of each key raw material at each plant in each period: the cases made, by the bill in use.'),
  ('planned_requirement',      'atomic', NULL, NULL, NULL, NULL, 'What production is planned to draw of each key raw material at each plant in each period, as its owner holds it: filled from the calculated requirement, adjusted by its owner with a reason, and pushed whole. The material balance is worked from it; the calculated requirement is shown beside it, at policy.'),
  ('scheduled_receipts',       'atomic', NULL, NULL, NULL, NULL, 'What has been ordered of each key raw material and had not shipped at the cut, at each plant, by the period it is due: the ERP''s orders, taken into the plan when its owner chooses. An order delivered since the cut stays, in the period it arrived.'),
  ('raw_material_opening_stock','atomic', 'the material''s unit', '$', NULL, NULL, 'What is on hand of each key raw material at each plant at the cut: its quantity, its cost and its days of life left.'),
  ('raw_material_in_transit',  'atomic', NULL, NULL, NULL, NULL, 'What is owned and on its way to each plant at the cut, by the period it arrives.'),
  ('raw_material_cover',       'atomic', 'periods of use', 'none', NULL, NULL, 'The cover each key raw material is to be held at, at each plant: the least, below which its closing is marked, and the most, above which stock is held above cover.'),
  ('inventory_targets',        'atomic', NULL, 'none', NULL, NULL, 'The stock each stocking point is to hold of each material.'),
  ('purchases_under_contract', 'atomic', NULL, NULL, NULL, NULL, 'The receipts of each key raw material planned against a supply contract, at each plant in each period: what is to be called off of what has been agreed.'),
  ('purchases_open_market',    'atomic', NULL, NULL, NULL, NULL, 'The receipts of each key raw material planned from the open market, at each plant in each period: what is to be bought beyond what has been agreed.'),
  ('freight_rates',            'atomic', 'none', NULL, NULL, NULL, 'What a pallet moved on each lane between the plants costs, one direction, from a period: the rate logistics holds.'),
  ('purchase_prices',          'atomic', 'none', '$ a unit of the material', NULL, NULL, 'The price paid for a key raw material at a plant in a period.'),
  ('overflow_storage_rates',   'atomic', 'none', NULL, NULL, NULL, 'What a pallet a week of storage costs at each site in each class of storage, where stock overflows what the site holds of its own.'),
  ('storage_capacity',         'atomic', NULL, 'none', NULL, NULL, 'The pallet positions each site has in each class of storage.'),
  ('finished_stock_past_life', 'consumption', NULL, NULL, 'steered', 'past_life', 'Finished goods at each stocking point whose life ends before they are sold, counted in the period it ends. Shown, never written off: the cases stay in the stock and are shipped later.'),
  ('shrinkage_volume',         'atomic', NULL, 'none', NULL, NULL, 'The stock expected to be lost in store, by material, site and period.'),
  ('shrinkage_expense',        'consumption', 'none', '$', NULL, NULL, 'The cost of the stock lost in store, by entity and period.'),
  ('factory_headcount',        'atomic', NULL, 'none', NULL, NULL, 'The positions each plant runs with, by role and period.'),
  ('labour_rates',             'atomic', 'none', NULL, NULL, NULL, 'The hourly rate of each role under each agreement.'),
  ('labour_productivity',      'atomic', NULL, 'none', NULL, NULL, 'What each line makes for the labour it runs with, by period.'),
  ('manufacturing_overhead',   'consumption', 'none', '$', NULL, NULL, 'The overhead each plant is expected to carry in each period.'),
  ('raw_material_average_cost','calculated', 'none', NULL, NULL, NULL, 'What a unit of each key raw material in stock has cost, at each plant in each period: the value held at the opening and of what has been received since, over their quantity. Its standard, the price the standard cost holds for it, is what it came to over the year on the year''s business plan.'),
  ('standard_cost',            'atomic', 'none', NULL, NULL, NULL, 'What a case of each product is expected to cost at its plant in a fiscal year — its materials, labour and overhead — set on the year''s business plan and held through the year: what every plan of the year is read against.'),
  ('inventory_valuation',      'consumption', 'none', NULL, NULL, NULL, 'The value of the stock held of each material and each finished good at each plant at the end of each period: a finished good at the standard, with the variances of making it retained beside.'),
  ('sales_prices',             'atomic', 'none', '$ a case at list', NULL, NULL, 'What a case of each product sells for on each price list, from a date. Each customer buys on one list.'),
  ('terms_on_list',            'atomic', 'none', NULL, NULL, NULL, 'What is agreed with each customer as a share of the list price, taken on the invoice: a rate on each of the business''s named terms of that kind, from a date. In money, what those terms take from gross revenue.'),
  ('terms_on_invoice',         'atomic', 'none', NULL, NULL, NULL, 'What is agreed with each customer as a share of what is invoiced, given back after the invoice: a rate on each of the business''s named terms of that kind, from a date. In money, what those terms take from gross revenue.'),
  ('terms_as_amounts',         'atomic', 'none', NULL, NULL, NULL, 'What is agreed with each customer as an amount over a span: dollars committed on each of the business''s named terms of that kind, from a date. In money, what promotions draw on it, counted here and nowhere else; what none has drawn is in no plan''s net revenue.'),
  ('promo_volume',             'atomic', NULL, NULL, NULL, NULL, 'The cases each promotion puts on top of the baseline: the uplift, the dip after, and what it takes from a neighbour.'),
  ('promo_funding_per_case',   'atomic', NULL, NULL, NULL, NULL, 'What each promotion gives the customer on every case sold in its window, by the kind of funding. In money, that times the cases.'),
  ('promo_funding_amounts',    'atomic', NULL, NULL, NULL, NULL, 'What each promotion pays the customer as an amount — a fee for a placement, media money — by the kind of funding. A draw on a co-op envelope is the envelope''s, under the terms.'),
  ('revenue',                  'consumption', 'none', NULL, NULL, NULL, 'What the cases each customer is expected to buy come to after promotional funding and terms, by product and period: gross revenue less what each takes — the rates and the amounts alike — and less returns and claims.'),
  ('gross_revenue',            'consumption', 'none', NULL, NULL, NULL, 'What the cases each customer is expected to buy come to at the list price, before promotional funding and terms, by product and period. They take it to net revenue.'),
  ('operating_expenses',       'atomic', 'none', NULL, NULL, NULL, 'What each cost centre is expected to spend on each account in each period: a line''s driver and rate, and a month following them until its owner adjusts or locks it. It reaches a line of the statement through the map of cost centres and accounts, and names none itself. The lines filled by the labour model, the capital plan and the freight on transfers are worked, and are not this.'),
  ('capital_plan',             'atomic', 'none', NULL, NULL, NULL, 'What is planned to be spent on each project, sustaining rate and lease, with the period it comes into service, its class and its life.'),
  ('material_transfers',       'atomic', NULL, '$', NULL, NULL, 'Key raw material moved from one plant to another in a period. Between plants of two companies it is a sale by the one to the other, at what the stock has cost: no price is set and no margin made.'),
  ('intercompany_material_sales', 'calculated', 'the material''s unit', '$, at the raw material average cost of the plant it leaves', NULL, NULL, 'What a transfer between plants of two companies is in each company''s books: a sale by the company the material leaves and a purchase by the one it reaches, at cost — what each is owed and owes, its sales and their cost, and the stock that moves.'),
  ('material_write_offs',      'atomic', NULL, 'none', NULL, NULL, 'What is assumed written off of each key raw material at each plant.'),
  ('supply_contracts',         'atomic', NULL, NULL, NULL, NULL, 'What has been agreed with each supplier of a key raw material, and where it delivers.'),
  ('transfer_freight',         'atomic', 'none', NULL, 'own_money', NULL, 'What each transfer between plants costs to move: the pallets moved at the lane''s rate, or what logistics typed over it.'),
  ('bills_in_use',             'atomic', 'the component''s unit a case', '$ a case', NULL, NULL, 'The bill of materials each product runs on at each plant in each period: its primary bill, or another bill of the product.'),
  ('expected_supply',          'atomic', 'the material''s unit', 'none', NULL, NULL, 'The quantity now expected from each piece of contracted ground, and when, as last estimated.'),
  ('bills_of_materials',       'atomic', NULL, 'none', NULL, NULL, 'What a unit of each material made takes of each key component at each plant, by bill: a case of a product, or a unit of a material made from another. A component made at the plant has a bill of its own, so a product is read down to what is bought.'),
  ('supply_allocation',        'atomic', NULL, 'none', NULL, NULL, 'What a key raw material at a plant is given to in a period: made into another material, packed beyond demand, shared among the products that take it where there is not enough for all, or sold.'),
  ('customer_class',           'atomic', 'none', 'none', NULL, NULL, 'The class of each customer, A to D: the order a shortage is cut in.'),
  ('product_class',            'atomic', 'none', 'none', NULL, NULL, 'The class of each product, A to D: the order a shortage is cut in.'),
  ('lost_sales_material',      'consumption', NULL, NULL, 'steered', 'short',       'The sales lost because a key raw material is not at the plant when production needs it.'),
  ('excess_material_write_off','consumption', NULL, NULL, 'steered', 'excess',      'Key raw material that will pass its life unused and be written off.'),
  ('stock_above_cover',        'consumption', NULL, NULL, 'working_capital', 'above_cover', 'Key raw material held beyond the cover the business declares.'),
  ('lost_sales',               'consumption', 'cases', NULL, 'steered', NULL, 'The sales lost, for whichever reason: a case lost is counted once, though it is lost for want of material and of production both.'),
  ('lost_sales_production',    'consumption', 'cases', '$', 'steered', NULL,          'The sales lost because a plant cannot make what is asked of it.'),
  ('ibp_roles_setup',          'set_up', 'none', 'none', NULL, NULL, 'Who sets up the planning roles of integrated business planning.'),
  ('financial_roles_setup',    'set_up', 'none', 'none', NULL, NULL, 'Who sets up the planning roles of financial planning.'),
  ('delegation_limits',        'set_up', 'none', '$', NULL, NULL, 'How far the role that answers for a fact, and the review the fact belongs to, may settle a gap on it alone.'),
  ('ibp_review_close',         'set_up', 'none', 'none', NULL, NULL, 'Who closes a review of integrated business planning, which approves everything in it.'),
  ('ibp_review_reopen',        'set_up', 'none', 'none', NULL, NULL, 'Who reopens a closed review of integrated business planning, and every review resting on it.'),
  ('ibp_plan_fork',            'set_up', 'none', 'none', NULL, NULL, 'Who forks the plan of integrated business planning: a what-if of it that everyone works in from then.'),
  ('ibp_plan_back',            'set_up', 'none', 'none', NULL, NULL, 'Who takes the plan back from a fork to the scenario it was forked from.'),
  ('ibp_plan_final',           'set_up', 'none', 'none', NULL, NULL, 'Who closes the plan of integrated business planning once its reviews are closed: it is then Base, the last finished plan.'),
  ('profit_steered_by',        'set_up', 'none', 'none', NULL, NULL, 'The definitions of profit the business declares — each the statement lines it takes in — and the one it steers by.'),
  ('ibp_response_guide',       'set_up', 'none', 'none', NULL, NULL, 'The business''s standing preference among responses to a gap: short statements in its own words, in an order — a guide an agent reads and follows or departs from, never a rule.'),
  ('strategy_statements',      'set_up', 'none', 'none', NULL, NULL, 'The business''s strategy in its own words: short statements of where it is going, read by an agent and by anyone, never a rule.'),
  ('strategy_priority',        'set_up', 'none', 'none', NULL, NULL, 'Whether market share or margin is the priority, by channel and category: it says how the sales a shortage loses are read and who goes short first.'),
  ('ibp_cut',                  'set_up', 'none', 'none', NULL, NULL, 'Who calls a cut of an IBP plan: announces its moment, moves or withdraws it, and takes it — every holder''s plan pushed as it stands then.')
) AS s (fact, category, physical, financial, valued_in, gap_kind, says)),
-- held by no plan (ambiguity #386 (e)): the registers every plan reads one of. Tied, and their tables carry no plan: the rates,
-- the sources, storage, headcount, the agreements' rates, the bills and the standard cost. Not tied, and held in registers
-- with no plan: the supply expected (one record, a person's own plan reading its own revisions over it) and the two classes. The terms are one register, and what they take is worked in each plan from it (ambiguity #462 (h))
n AS (SELECT * FROM (VALUES ('raw_material_cover'), ('freight_rates'), ('supply_contracts'), ('storage_capacity'), ('overflow_storage_rates'), ('factory_headcount'),
  ('labour_rates'), ('bills_of_materials'), ('standard_cost'), ('expected_supply'), ('customer_class'), ('product_class'), ('sales_prices'), ('terms_on_list'), ('terms_on_invoice'), ('terms_as_amounts')) AS n (fact)),
-- the line of the statement each fact carries money into (ambiguity #410): one or none (dims.ref_pnl_line). A rate is on the line of
-- what it prices; a quantity valued at a rate, on the line its money reaches. None: no reading in money, or money that is no
-- trial-balance number — lost sales, a gap judged, a sale between the business's own companies, a transfer at cost (CH, 2026-12-20)
m AS (SELECT * FROM (VALUES
  ('gross_revenue', 'revenue'),
  ('sales_prices', 'revenue'),
  ('revenue', 'net_revenue'), ('terms_on_list', 'net_revenue'), ('terms_on_invoice', 'net_revenue'), ('terms_as_amounts', 'net_revenue'),
  ('promo_funding_per_case', 'net_revenue'), ('promo_funding_amounts', 'net_revenue'),
  ('standard_cost', 'cost_of_goods'), ('bills_in_use', 'cost_of_goods'), ('shrinkage_expense', 'cost_of_goods'), ('material_write_offs', 'cost_of_goods'),
  ('excess_material_write_off', 'cost_of_goods'), ('finished_stock_past_life', 'cost_of_goods'),
  ('purchase_prices', 'variance'), ('raw_material_average_cost', 'variance'), ('purchases_under_contract', 'variance'), ('purchases_open_market', 'variance'),
  ('manufacturing_overhead', 'variance'), ('labour_rates', 'variance'), ('raw_material_requirements', 'variance'),
  ('transfer_freight', 'below_gross_profit'), ('freight_rates', 'below_gross_profit'), ('overflow_storage_rates', 'below_gross_profit'),
  ('inventory_valuation', 'balance_sheet'), ('raw_material_opening_stock', 'balance_sheet')) AS m (fact, pnl_line))
SELECT t.fact, t.fact_name,
       -- the grain in words, worked from what the fact is held by (ambiguity #373 (c)): each part its dimension and level in the
       -- register's words, its role after it where the fact holds the level twice (#408 (f))
       (SELECT string_agg(r.level_words || COALESCE(' (' || d.role || ')', ''), ' × ' ORDER BY d.ord)
        FROM dims.ref_fact_dimension d JOIN dims.ref_dimension r ON r.dimension = d.dimension AND r.level = d.level WHERE d.fact = t.fact) AS grain,
       t.kind, t.right_verb, t.ord, t.process, t.function, t.process IN (SELECT process FROM dims.ref_process) AS process_known,
       -- the review a fact of the plan belongs to (ambiguity #377 (a), #412 (b)): financial planning has no review (#468 (f)); else read
       -- from its function — Demand's the demand review, the rest of the chain's the supply review
       CASE WHEN t.kind = 'administrative' THEN NULL WHEN t.process <> 'ibp' THEN NULL WHEN t.function = 'Demand' THEN 'demand'
            WHEN t.function IN ('Distribution', 'Supply', 'Materials') THEN 'supply' END AS review,
       s.category, s.says,
       -- a reading's unit is its figure's wherever a figure is tied (ambiguity #373 (a)); the words below only where none is
       COALESCE((SELECT g.unit FROM dims.ref_fact_figure g WHERE g.fact = t.fact AND g.reading = 'physical'), s.physical) AS physical,
       COALESCE((SELECT g.unit FROM dims.ref_fact_figure g WHERE g.fact = t.fact AND g.reading = 'financial'), s.financial) AS financial,
       s.valued_in, s.gap_kind, m.pnl_line, m.pnl_line IS NULL OR m.pnl_line IN (SELECT pnl_line FROM dims.ref_pnl_line) AS pnl_line_known,
       CASE WHEN t.kind = 'administrative' THEN NULL ELSE t.fact IN (SELECT fact FROM n) END AS no_plan,
       (SELECT COUNT(*) FROM n WHERE n.fact NOT IN (SELECT fact FROM t)) = 0 AS no_plan_listed_known,
       s.fact IS NOT NULL AS shaped, (s.valued_in IS NULL OR s.valued_in IN ('steered', 'own_money', 'working_capital')) AS valued_known
FROM t LEFT JOIN s USING (fact) LEFT JOIN m USING (fact)
