/* What is the model's and what is the business's (ambiguity #427): the one place that says it. A row a thing, in the business's
   words — a dimension, the name a level goes by, a definition of profit, a lane — and not a row a table. It states what is so
   today and makes nothing settable. Read by the page *What is the business's* (face/whose.py) and, as rows, by an agent.
     kind      the kind of object it is: one of the nine of the development map
     whose     'model' — a new one is a capability asked for, and the row says no more than its sentence — or 'business'
     how       how a business's thing comes to be set, as it stands: 'page' — a recorded act on a page; 'supplied' — with the
               business's rows when it is set up, on no page; 'loaded' — from its systems. Empty for the model's
     entry     what sets it, or who would answer for it: 'fact:<fact of the library>' or 'right:<right>', several apart by ';'.
               Required where it is set on a page. Who holds it and which page it is are read from it, never written here
     held_in   the registers that hold it, apart by ';' — what the run counts
   What a choice must respect is dims.ref_must_respect. The figures of a plan are not listed: they are what is planned, entered
   by whoever prepares each fact. A table two things name is one that holds both — the bills the ERP sends and those planning holds.
   Refused (whose_known): a thing twice, or with no sentence; a kind not of the nine; a business's thing with no word for how it is
   set, or a model's with one; a thing set on a page with no entry; an entry the library or the rights do not hold; a set-up entry
   of the library that no thing names. Refused after the run (macros/behaviours.py, whose_kept): a register of dims that no thing
   names — a register being a model that takes in rows of its own, from what is supplied or loaded or written in it; one that
   reads only other models is a reading and is left out — a thing naming a table the build lacks, and a thing set on a page that
   no page of the face's menu names. */
MODEL (name dims.ref_whose, kind FULL, grain (thing), depends_on (dims.ref_fact, dims.ref_verb), audits (whose_known));
SELECT t.*, ROW_NUMBER() OVER () AS ord FROM (VALUES
  -- Dimensions: what a figure is held by
  ('dimension', 'A dimension', 'Dimensions', 'model', NULL, NULL, 'dims.ref_dimension', 'What a figure can be held by: material, customer, site, period and the rest. A new one is a capability asked for.'),
  ('level', 'A level of a dimension', 'Dimensions', 'model', NULL, NULL, 'dims.ref_dimension;dims.ref_level_total', 'Where in a dimension a figure can be held, and which level totals to which.'),
  ('attribute', 'An attribute of a level', 'Dimensions', 'model', NULL, NULL, 'dims.ref_attribute;dims.ref_cost_family', 'A column of a level''s members that selects and groups figures and never holds them, with the list of values where the plan reads them.'),
  ('dimension_behaviour', 'What a dimension does', 'Dimensions', 'model', NULL, NULL, 'dims.ref_dimension_behaviour', 'What the plan does, and will not do, because a figure is held at a dimension, a level or an attribute.'),
  ('dimension_name', 'The name a dimension or a level goes by', 'Dimensions', 'business', 'page', 'right:register.dimensions.maintain', 'dims.ref_dimension', 'The word every heading, filter and choice shows. It changes the word and nothing the dimension does.'),
  ('materials', 'The materials and their structure', 'Dimensions', 'business', 'loaded', NULL, 'dims.dim_material;dims.dim_input_material;dims.dim_material_hierarchy', 'Each finished good and input, with the category, product and format a finished good belongs to.'),
  ('customers', 'The customers and their structure', 'Dimensions', 'business', 'loaded', NULL, 'dims.dim_account;dims.dim_ship_to;dims.dim_customer_hierarchy', 'The accounts, the ship-tos beneath them and the planning units above.'),
  ('sites', 'The sites and their structure', 'Dimensions', 'business', 'loaded', NULL, 'dims.dim_node;dims.dim_line;dims.dim_location_hierarchy', 'The plants and stocking points, and the areas and lines inside a plant.'),
  ('companies', 'The companies and their ledgers'' cost centres', 'Dimensions', 'business', 'loaded', NULL, 'dims.dim_entity;dims.dim_ledger_cost_centre;dims.ref_plant_entity', 'The legal entities the costs come from, each ledger''s own cost centres, and the company each plant belongs to.'),
  ('chart_of_accounts', 'The chart of accounts', 'Dimensions', 'business', 'loaded', NULL, 'dims.dim_gl_account', 'The company''s own GL accounts, each arriving with the cost family it belongs to.'),
  ('cost_centres', 'The plan''s own cost centres', 'Dimensions', 'business', 'supplied', NULL, 'dims.dim_cost_centre;dims.dim_organisation_hierarchy', 'One set of cost centres over every company''s ledger, with the functions above them.'),
  ('calendar', 'The trading calendar', 'Dimensions', 'business', 'supplied', NULL, 'dims.dim_period;dims.dim_week', 'The weeks and periods the business trades by, and which period is open.'),
  ('the_day', 'The day it is', 'Dimensions', 'business', 'supplied', NULL, 'dims.the_day', 'The one day the plan is worked on: who holds a role, what has arrived, what is late and what is due are read from it, never from the clock.'),
  ('promo_group', 'A promotion group', 'Dimensions', 'business', 'supplied', NULL, 'dims.ref_promo_group', 'The products promoted together as one range: every finished product is in exactly one. A promotion is on a group, or on one product.'),
  -- Facts: what a figure means, and how it is held
  ('fact', 'A fact', 'Facts', 'model', NULL, NULL, 'dims.ref_fact;dims.ref_fact_retired;dims.ref_fact_figure', 'A figure or a decision the plan has: what it means, its unit, and where its figures are held. A new one is a capability asked for.'),
  ('fact_written', 'The grain a fact''s figures are written at', 'Facts', 'model', NULL, NULL, 'dims.ref_fact_written', 'The level of each dimension a figure is stored at. It stays as written whatever grain the business sets.'),
  ('fact_plan', 'How each plan comes by a fact', 'Facts', 'model', NULL, NULL, 'dims.ref_fact_plan;dims.ref_fact_plan_dimension;dims.ref_process_plan', 'Which plans there are, and in each, whether a fact is entered, taken from another plan or worked out.'),
  ('fact_grain', 'The grain a fact is held at', 'Facts', 'business', 'page', 'right:register.dimensions.maintain', 'dims.ref_fact_dimension', 'The level of each dimension a fact is entered and read at, in the process that owns it.'),
  ('customer_class', 'The class of a customer', 'Facts', 'business', 'supplied', 'fact:customer_class', 'dims.ref_customer_class', 'A to D: the order a shortage is cut in runs through it.'),
  ('product_class', 'The class of a product', 'Facts', 'business', 'supplied', 'fact:product_class', 'dims.ref_product_class', 'A to D: the order a shortage is cut in runs through it.'),
  ('storage', 'Storage and what it can hold', 'Facts', 'business', 'supplied', 'fact:storage_capacity;fact:overflow_storage_rates', 'dims.ref_storage_capacity;dims.ref_storage_attribute', 'The pallet positions at each site by class, own and overflow, the rate for overflow, and what each thing stored takes.'),
  ('freight_rate', 'The freight rate on a lane between plants', 'Facts', 'business', 'page', 'fact:freight_rates', 'dims.reg_freight_rate', 'Dollars a pallet from a period; the rate in force is the latest at or before it.'),
  ('supply_source', 'A source of supply', 'Facts', 'business', 'page', 'fact:supply_contracts', 'dims.supply_contract;dims.supply_contract_line', 'A contract or an open-market source for a material, with where it delivers and on what terms.'),
  ('bill_planning', 'A bill of materials planning holds before the ERP does', 'Facts', 'business', 'page', 'fact:bills_of_materials', 'dims.ref_bill;dims.ref_bom', 'A bill the plan can use until the ERP sends it, matched to the ERP''s when it arrives.'),
  ('headcount', 'The positions and the people in them', 'Facts', 'business', 'supplied', 'fact:factory_headcount', 'dims.reg_position;dims.reg_person', 'The factory''s positions by cost centre and classification, and the people in the overhead cost centres by name.'),
  ('machine_capacity', 'The hours a line has', 'Facts', 'business', 'supplied', NULL, 'dims.reg_capacity_machine;dims.ref_line_crew', 'The hours a period each line can run, the downtime planned, how well it runs, and the crew it runs with.'),
  -- The graph: how facts stand to one another
  ('fact_relation', 'How one fact stands to another', 'The graph', 'model', NULL, NULL, 'dims.ref_fact_relation', 'Which fact is worked from which, decided in light of which, or reconciled with which.'),
  ('statement_line', 'A statement line and its section', 'The graph', 'model', NULL, NULL, 'dims.ref_statement_line;dims.ref_pnl_line', 'Where money lands: a closed set, each line with its normal balance. A subtotal is not one.'),
  ('gap_money', 'Where the money of a gap lands', 'The graph', 'model', NULL, NULL, 'dims.ref_gap_amount', 'The statement lines each amount a gap is figured in stands on.'),
  ('steered_by', 'The profit the business steers by', 'The graph', 'business', 'page', 'fact:profit_steered_by', 'dims.profit_definition', 'The one of its definitions of profit that every gap is judged in.'),
  -- Rules: what is worked out, and what is refused
  ('profit_definition', 'A definition of profit', 'Rules', 'business', 'page', 'fact:profit_steered_by', 'dims.profit_definition', 'A name of the business''s own and the statement lines it takes in.'),
  ('whose_list', 'What is the model''s and what is the business''s', 'Rules', 'model', NULL, NULL, 'dims.ref_whose;dims.ref_must_respect', 'This list, and what each choice must respect.'),
  ('gap_response', 'A response to a gap', 'Rules', 'model', NULL, NULL, 'dims.ref_response', 'The acts that can close a gap, each entering a fact the plan has, and the kind of lever each pulls.'),
  ('agent_told', 'What an agent is told of how to answer', 'Rules', 'model', NULL, NULL, 'dims.agent_wording', 'How the work goes, the kinds of lever and what a good answer has: the same at any business, each change a new wording named on every question.'),
  ('response_guide', 'The guide for a response', 'Rules', 'business', 'page', 'fact:ibp_response_guide', 'dims.response_guide', 'Short statements of which responses the business prefers, in an order: read by an agent and followed or departed from, never enforced.'),
  ('strategy_statement', 'The business''s strategy', 'Rules', 'business', 'page', 'fact:strategy_statements', 'dims.strategy_statement', 'Short statements in the business''s own words of where it is going: read by an agent with every question and followed or departed from, never enforced.'),
  ('strategy_priority', 'Market share or margin, by channel and category', 'Rules', 'business', 'page', 'fact:strategy_priority', 'dims.strategy_priority', 'Which of the two the business protects in each cell: how the sales a shortage loses are read, and who goes short first.'),
  ('cut', 'A cut of the plan', 'Workflow', 'business', 'page', 'fact:ibp_cut', 'plan.cut', 'A moment announced on an IBP plan at which every holder''s plan is taken as it stands: one basis at one moment, numbered in order.'),
  ('lever_family', 'The kinds of lever', 'Rules', 'model', NULL, NULL, 'dims.ref_lever_family', 'The few kinds of lever a planner has when a plan runs short of or over anything, and accept, the baseline the others are measured against.'),
  ('override_point', 'Where a figure can be typed over', 'Rules', 'model', NULL, NULL, 'dims.ref_override_point', 'The places a person''s figure may stand in for the calculated one.'),
  ('cost_pool', 'A cost pool', 'Rules', 'model', NULL, NULL, 'dims.ref_cost_pool', 'A kind of factory cost, in one of the four components of the cost of a case.'),
  ('cost_driver', 'What a cost line can be driven by', 'Rules', 'model', NULL, NULL, 'dims.ref_cost_driver', 'The quantities a line of the cost schedule may follow.'),
  ('entitlement_kind', 'A kind of pay entitlement', 'Rules', 'model', NULL, NULL, 'dims.ref_entitlement_kind', 'The kinds an agreement''s clauses are read as; the labour cost is worked from them.'),
  ('promotion_words', 'What a promotion can be paid by and stand at', 'Rules', 'model', NULL, NULL, 'dims.ref_funding_type;dims.ref_promo_status', 'The kinds of funding a promotion can carry, and the states it can be in.'),
  ('term', 'A term agreed with customers', 'Rules', 'business', 'supplied', NULL, 'dims.ref_term', 'A name of the business''s own for something agreed with customers, on one basis: a share of the list price, a share of what is invoiced, or an amount.'),
  ('mechanic', 'A promotion mechanic', 'Rules', 'business', 'supplied', NULL, 'dims.ref_mechanic', 'What the shopper sees, and the uplift and dip assumed where a promotion says nothing else.'),
  ('assumption', 'A planning assumption', 'Rules', 'business', 'page', 'right:register.assumptions.maintain', 'dims.reg_assumption;plan.assumption_in_force', 'The rates and indices every plan is valued with, from a period.'),
  ('price_list', 'A price on a price list', 'Rules', 'business', 'page', 'right:register.price_list.maintain', 'history.price_list', 'The list price of a material from a day.'),
  ('input_price', 'The price of an input', 'Rules', 'business', 'supplied', NULL, 'dims.reg_input_price;dims.ref_currency', 'What each input costs from a period, the index it moves with, and the currency it is quoted in.'),
  ('agreement', 'An agreement''s pay entitlements', 'Rules', 'business', 'page', 'right:register.agreement.maintain', 'dims.reg_entitlement', 'The rates and loadings of an agreement, each with the clause it came from.'),
  ('on_cost', 'What is paid on top of wages', 'Rules', 'business', 'supplied', NULL, 'dims.ref_on_cost', 'Superannuation, payroll tax and workers'' compensation, by company.'),
  ('asset_class', 'A class of asset and how it wears', 'Rules', 'business', 'supplied', NULL, 'dims.ref_asset_class', 'The depreciation method, life and residual of each class.'),
  ('cost_map', 'Where a ledger''s cost lands', 'Rules', 'business', 'page', 'right:register.cost_centre_map.maintain', 'plan.cost_pool_map', 'The cost pool or statement line each cost centre and account of a ledger reaches.'),
  ('cover_held', 'The cover beyond which stock is too much', 'Rules', 'business', 'supplied', NULL, 'dims.ref_cover_held', 'Periods of use, by material and plant.'),
  ('cut_order', 'The order a shortage is cut in', 'Rules', 'business', 'supplied', NULL, 'dims.ref_cut_order', 'What a line of demand is ranked by when there is not enough.'),
  ('service_level', 'The service level of a class of material', 'Rules', 'business', 'supplied', NULL, 'dims.ref_service_level;dims.ref_replenishment', 'The fill rate each class is stocked for, and how often each kind of site is replenished. Both are assumptions the plan carries today, until the business gives its own.'),
  ('material_buying', 'How each key material is bought', 'Rules', 'business', 'supplied', NULL, 'dims.ref_key_material', 'Under contract, spot or in its season, with the cover kept and what is on hand when a plan opens.'),
  ('supplier_standard', 'What a supplier is held to', 'Rules', 'business', 'supplied', NULL, 'dims.ref_supplier_standard', 'How far short still counts as in full, and the level expected.'),
  ('life_band', 'The bands stock is read in by days of life', 'Rules', 'business', 'supplied', NULL, 'dims.ref_life_band', 'Each band''s upper bound and its words.'),
  ('crop_element', 'A crop contract''s fields, and the words for them', 'Rules', 'business', 'supplied', NULL, 'dims.contract_element;dims.ref_variety;dims.ref_label', 'Each piece of ground a crop is grown on, its variety and season, and what the business calls it.'),
  ('making_bill', 'A bill that makes one material from another', 'Rules', 'business', 'supplied', NULL, 'dims.ref_making_bill', 'At a plant: what is taken, what is made, the yield and the cost.'),
  ('plant_lane', 'A lane between plants and what it carries', 'Rules', 'business', 'supplied', NULL, 'dims.ref_plant_lane', 'Which plants can move material to which, and how much in a period.'),
  -- Roles: who may do what
  ('process', 'A planning process and its domains', 'Roles', 'model', NULL, NULL, 'dims.ref_process;dims.ref_domain', 'Integrated business planning and financial planning, and the areas of the business each plans in.'),
  ('right', 'A right', 'Roles', 'model', NULL, NULL, 'dims.ref_verb', 'The things a person can be let do. A closed list.'),
  ('role_type', 'A role type', 'Roles', 'business', 'page', 'fact:ibp_roles_setup;fact:financial_roles_setup;right:register.roles.maintain', 'dims.planning_role_type', 'A kind of planning job, and what tells one role of it from another.'),
  ('entitlement', 'Who prepares each fact', 'Roles', 'business', 'page', 'fact:ibp_roles_setup;fact:financial_roles_setup;right:register.roles.maintain', 'dims.planning_entitlement;dims.fact_owner', 'The role type that owns a fact: enters it and sends it.'),
  ('fact_access', 'Who sees a fact', 'Roles', 'business', 'page', 'fact:ibp_roles_setup;fact:financial_roles_setup;right:register.roles.maintain', 'dims.fact_access', 'Open to everyone, or kept to those let in.'),
  ('role', 'A planning role', 'Roles', 'business', 'page', 'fact:ibp_roles_setup;fact:financial_roles_setup;right:register.roles.maintain', 'dims.planning_role', 'A role type at one place: a plant, an account, a function.'),
  ('assignment', 'Who holds a planning role', 'Roles', 'business', 'page', 'fact:ibp_roles_setup;fact:financial_roles_setup;right:register.roles.maintain', 'dims.planning_assignment', 'A person, or an agent, given a role from a day.'),
  ('role_composed', 'A role made of rights', 'Roles', 'business', 'page', 'right:register.roles.maintain', 'dims.ctl_role_definition;dims.ctl_role_action', 'A name and the rights it grants, made by the business beside those the plan comes with.'),
  ('role_holder', 'Who holds a role made of rights', 'Roles', 'business', 'supplied', NULL, 'dims.ctl_role_assignment', 'A person, the role, and where in the business it reaches.'),
  ('agent', 'An agent', 'Roles', 'business', 'supplied', NULL, 'dims.agent', 'Something that is not a person and can be given a planning role.'),
  -- Workflow: how planning is run
  ('review', 'A review and its order', 'Workflow', 'model', NULL, NULL, 'dims.ref_review', 'What each process reviews, and which review rests on which.'),
  ('workflow_act', 'An act of the workflow', 'Workflow', 'model', NULL, NULL, 'plan.fact_act;plan.review_state', 'Pushing a fact, closing a review, reopening one, sending a request to the ERP.'),
  ('stage', 'A stage a plan is worked in', 'Workflow', 'model', NULL, NULL, 'dims.ref_stage', 'Each handover from one owner to the next, in order.'),
  ('plan_kind', 'A kind of plan and what it feeds', 'Workflow', 'model', NULL, NULL, 'dims.ref_plan_kind;dims.ref_plan_figure', 'The plans that feed the main plan, and the figures each owns and reads.'),
  ('plan_reach', 'How far each kind of plan reaches', 'Workflow', 'business', 'supplied', NULL, 'dims.ref_version_kind;dims.ref_step_horizon', 'The periods a business plan and a latest view plan by month, and any step that plans fewer.'),
  ('plan_named', 'A plan', 'Workflow', 'business', 'page', 'right:version.name', 'dims.ctl_version', 'A named plan: the last period it takes as actual, how far it plans, and what it is read against.'),
  ('recalculation', 'Whether a change is recalculated at once', 'Workflow', 'business', 'page', 'right:version.name', 'plan.recalc_setting', 'At once after a figure is typed over, or when someone asks.'),
  ('review_close', 'Who closes a review, and who reopens it', 'Workflow', 'business', 'page', 'fact:ibp_review_close;fact:ibp_review_reopen', 'plan.review_state', 'Closing a review approves everything in it; reopening it reopens every review resting on it.'),
  ('plan_whole', 'Who forks the plan, who goes back, and who closes it', 'Workflow', 'business', 'page', 'fact:ibp_plan_fork;fact:ibp_plan_back;fact:ibp_plan_final', 'plan.version_state', 'A fork is a what-if of the plan that everyone works in until the plan goes back; a plan is closed once its reviews are.'),
  ('delegation_limit', 'How large a gap an owner may settle alone', 'Workflow', 'business', 'supplied', 'fact:delegation_limits', 'dims.ref_delegation_limit', 'For each fact a gap is judged on: its owner''s limit, and the review''s above it.'),
  ('agent_setting', 'What an agent may do', 'Workflow', 'business', 'supplied', NULL, 'dims.agent_setting', 'For each act of the workflow, whether an agent may do it, the same in every role.'),
  -- Manifestations: an arrangement of what is already meant
  ('review_page', 'A report of the set', 'Manifestations', 'model', NULL, NULL, 'dims.ref_review_page', 'The screens a plan is read through — each review''s, and those of a process with no review — in order, and the commentary one brings.'),
  -- Integrations: where the plan meets the systems beyond
  ('erp_holds', 'What the ERP holds and what planning keeps', 'Integrations', 'business', 'supplied', NULL, 'dims.ref_attribute_holder', 'For a source or a bill, which of its details are the ERP''s.'),
  ('structure_load', 'What each system sent, and when', 'Integrations', 'business', 'loaded', NULL, 'dims.structure_load;dims.structure_change', 'Each load of a structure, and what changed since the one before.'),
  ('cost_centre_map', 'Which of the plan''s cost centres a ledger''s belongs to', 'Integrations', 'business', 'page', 'right:register.cost_centre_map.maintain', 'dims.reg_cost_centre_map;plan.cost_centre_map', 'Each company''s own cost centre against one of the plan''s, from a day.'),
  ('provisional_match', 'What a record planning held first turned out to be', 'Integrations', 'business', 'page', 'fact:supply_contracts;fact:bills_of_materials', 'dims.provisional_succession', 'The ERP''s record that takes the place of one planning held before it.'),
  ('erp_bill', 'The bills and routes the ERP holds', 'Integrations', 'business', 'loaded', NULL, 'dims.ref_bill;dims.ref_bom;dims.ref_route', 'What each product is made of at each plant, and the line it runs on.'),
  ('lane', 'The lanes to sites and customers', 'Integrations', 'business', 'loaded', NULL, 'dims.ref_lane', 'How goods move from each site: the mode, the days and the cost a pallet.'),
  ('open_order', 'The orders and stock the ERP holds', 'Integrations', 'business', 'loaded', NULL, 'dims.ref_open_order;dims.ref_stock_layer;dims.ref_opening_stock;dims.ref_crop_intake', 'Orders placed and not yet received, what stands of last season''s pack when a plan opens, the days of life left in stock on hand, and what each field delivered.'),
  ('asset', 'The assets on the ledgers', 'Integrations', 'business', 'loaded', NULL, 'dims.reg_asset', 'Each asset''s class, cost and depreciation to date.')
) AS t (thing, thing_name, kind, whose, how, entry, held_in, says)
