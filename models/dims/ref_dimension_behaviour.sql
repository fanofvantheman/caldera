/* What the plan does, or will not do, because a figure is held by a dimension, a level or an attribute — whichever fact it is
   (ambiguity #419 (d)). Not a fact's own rule, which is the Fact library's, nor a page's layout. A row a behaviour: the
   dimension (empty: every dimension); the level or attribute (empty: the dimension as a whole); whether the plan *does* it or
   *does not*; the sentence; and what keeps it — `kept` refused (an audit of the run or a check at the act refuses what would
   make the sentence false), done (the plan's own working does it), or empty: stated only — not supported, and nothing will
   stop you. `kept_by` names what keeps it: audit:<name>, check:<file>:<function>, model:<table>, code:<file>:<function>; that
   each is there is asked after the run (macros/behaviours.py), so what is told and what keeps it cannot part.
   Seeded from what the build already keeps and the rulings that state one, never from the story's rows. A refusal keyed on a
   dimension written from now on takes its words from its row here; the standing ones move when next touched.
   Refused (behaviour_known): a dimension, level or attribute the registers do not hold; a kept said without what keeps it, or
   the other way round. */
MODEL (name dims.ref_dimension_behaviour, kind FULL, grain (ord), audits (behaviour_known));
WITH b AS (SELECT t.*, ROW_NUMBER() OVER () AS ord FROM (VALUES
  -- every dimension
  (NULL, NULL, TRUE,  'A name changes the word wherever it is shown, and nothing the dimension does: the code, its place in the structure, every fact''s grain and every refusal stay as they are.', 'done', 'model:dims.ref_dimension'),
  (NULL, NULL, FALSE, 'No dimension or level takes the word or the name of a level of another dimension, nor of another level of its own: a grain would read the one word twice.', 'refused', 'audit:dimension_name_known'),
  (NULL, NULL, FALSE, 'A business does not add a dimension, a level or an attribute: the list is the plan''s, and a new one is a capability asked for.', 'refused', 'audit:fact_dimension_known'),
  (NULL, NULL, FALSE, 'A member is kept in the business''s own systems: the plan shows the structure as loaded and reports what changed, and does not repair it.', 'done', 'model:dims.structure_change'),
  (NULL, NULL, FALSE, 'No figure is held by an attribute, no planning role is held at one, and an attribute has no no member — a member without the value is not set.', 'refused', 'audit:fact_dimension_known'),
  (NULL, NULL, TRUE,  'A figure never held by a level reads there in the level''s no member, under the deepest member it was held at; nothing is entered or loaded into a no member.', 'refused', 'check:face/conform.py:check_entry'),
  (NULL, NULL, FALSE, 'A change of a fact''s grain rewrites no figure: actuals and closed plans stay as written and are read at the new grain.', 'done', 'code:face/conform.py:frame'),
  (NULL, NULL, FALSE, 'A fact is not made coarser over a dimension whose members stand apart — a rate, a class: it has no total there.', 'refused', 'check:face/fact_library.py:fact_library_grain'),
  -- customer
  ('customer', NULL, TRUE,  'Demand is entered at a member of the customer structure — a planning unit, an account or a ship-to — and spread to the ship-tos beneath it by the layer''s rule.', 'refused', 'audit:layer_entry_scope_resolves'),
  ('customer', 'planning unit', TRUE,  'A planning role may be held at a planning unit; submissions of the demand plan roll through it to the head of demand.', 'refused', 'audit:planning_type_level_known'),
  ('customer', 'account', TRUE,  'A planning role may be held at an account.', 'refused', 'audit:planning_type_level_known'),
  ('customer', 'account', TRUE,  'A forecasting system''s run is taken in account by account, by the planner whose scope reaches the account.', 'refused', 'check:face/__main__.py:forecast_take_in'),
  ('customer', 'ship-to', TRUE,  'Baseline volume, sales volume, revenue and gross revenue are held at the ship-to, spread from the account by the history shape: set there, they read as the plan''s own figures.', 'done', 'model:plan.baseline_in_force'),
  ('customer', 'ship-to', FALSE, 'No planning role is held at a ship-to: what is entered on a ship-to is answered for from its account.', 'refused', 'audit:planning_type_level_known'),
  ('customer', 'ship-to', TRUE,  'Each ship-to belongs to one account.', 'refused', 'audit:ship_to_account_exists'),
  ('customer', 'channel', TRUE,  'A figure held by account totals to the account''s channel: each account trades in one.', NULL, NULL),
  ('customer', 'channel', FALSE, 'Demand is not entered on a channel: an entry names a member of the customer structure.', 'refused', 'audit:layer_entry_scope_resolves'),
  ('customer', 'channel', TRUE,  'The five-year plan holds its years beyond the latest view by category and channel, the channel mix held.', 'done', 'model:plan.strategic_volume'),
  ('customer', 'price list', TRUE,  'An account is valued at the list it is on: a price changed on a list reaches every account on it, from its date.', 'done', 'model:plan.demand_financialised'),
  ('customer', 'stores served', TRUE,  'A material with no history at a ship-to reaches it by the stores the ship-to serves.', 'done', 'model:plan.baseline_in_force'),
  ('customer', 'serving node', TRUE,  'Every ship-to is served by a stocking point of our network, and its demand is routed there.', 'refused', 'audit:ship_to_serving_node_exists'),
  -- material
  ('material', NULL, FALSE, 'An input has no category, product or format: read at those levels, an input''s figures are in the no member.', 'done', 'code:face/conform.py:frame'),
  ('material', 'material', TRUE,  'Every material is held in one master — the finished goods'' or the inputs'' — never both.', 'refused', 'audit:material_in_one_master'),
  ('material', 'material', TRUE,  'A bill''s parent and components are materials, and no material is, through the bills at a plant, a component of itself.', 'refused', 'audit:bill_line_known'),
  ('material', 'product', TRUE,  'Every finished material belongs to a product, and every product declares a useful life.', 'refused', 'audit:material_product_exists'),
  ('material', 'brand', TRUE,  'A figure held by material totals to the material''s brand: each finished good is sold under one, ours or private label.', NULL, NULL),
  ('material', 'material type', TRUE,  'An input''s cost reaches its cost pool by its type; a utility is not costed through the bill.', 'done', 'model:plan.standard_input'),
  -- site
  ('site', 'plant', TRUE,  'A figure held by plant totals to the plant''s company: each plant belongs to one company.', NULL, NULL),
  ('site', 'plant', TRUE,  'Freight between plants is planned only on a lane the business has declared.', 'refused', 'audit:freight_rate_on_a_lane'),
  ('site', 'node', FALSE, 'Nothing held by a stocking point that is not a plant totals to a company: it belongs to none.', 'refused', 'audit:fact_taken_totals'),
  ('site', 'node kind', TRUE,  'Production is required only of a node that is a plant; every other node''s receipts are sourced from one.', 'done', 'model:plan.production_requirement'),
  -- period
  ('period', NULL, TRUE,  'A balance — stock, headcount — is read at its last period, never added across periods.', 'done', 'code:face/conform.py:frame'),
  ('period', NULL, FALSE, 'A fact is never held at one grain for some periods and another for others: one grain stands for every period.', 'done', 'code:face/conform.py:plan'),
  ('period', 'period', TRUE,  'Every week is in exactly one period; no week is split.', 'refused', 'audit:week_in_one_period'),
  ('period', 'period', FALSE, 'A period before a plan''s horizon is a record: nothing is entered in it.', 'refused', 'check:face/__main__.py:_enter'),
  -- cost centre
  ('cost_centre', 'function', TRUE,  'A planning role may be held at a function.', 'refused', 'audit:planning_type_level_known'),
  ('cost_centre', 'cost centre', TRUE,  'A planning role may be held at a cost centre.', 'refused', 'audit:planning_type_level_known'),
  ('cost_centre', 'cost centre', TRUE,  'A ledger cost centre maps to one planning cost centre at a time — many to one, never one to many.', 'refused', 'audit:cost_centre_map_one_target'),
  ('cost_centre', 'labour model', TRUE,  'A cost centre''s labour lines come from the one labour model declared for it, never both.', 'refused', 'audit:labour_model_declared'),
  -- GL account (ambiguity #420 (δ))
  ('gl_account', NULL, TRUE,  'A cell of the ledger — company × cost centre × GL account — is on one statement line at a time, by the most specific rule of the map; a cost in a cost pool reaches cost of goods sold through the cost of a case, and is shown under it, not added to it.', 'done', 'model:plan.cost_pool_cell'),
  ('gl_account', NULL, FALSE, 'Actuals are not rewritten when the map changes: they are read through the map as it stands, so a rule changed is a reading changed, and no actual — nor a plan''s own copy of them — is touched.', 'done', 'code:face/costs.py:cost_actuals'),
  ('gl_account', NULL, TRUE,  'A cell carrying money that no rule puts on a statement line is shown apart wherever a page totals by statement line, and waits on the map''s queue until a rule reaches it.', 'done', 'model:plan.worklist_cost_pool_unmapped'),
  ('gl_account', NULL, TRUE,  'A rule of the map names a pool, a statement line or both, each a pool and a line the plan holds; cost of goods sold is never named, because the pools answer for it.', 'refused', 'audit:cost_pool_rule_known'),
  ('gl_account', NULL, FALSE, 'A figure the plan works from operations — sales, the cost of goods, freight planned — carries no GL account: it reaches its statement line by what it is.', NULL, NULL),
  ('gl_account', NULL, FALSE, 'No budget goes back to the ledger by the company''s own accounts where several of them share a statement line.', NULL, NULL),
  ('gl_account', 'cost family', TRUE,  'Every GL account is in one cost family of the plan''s short list; an account in another is refused when the chart is loaded.', 'refused', 'audit:gl_account_family_known'),
  ('gl_account', 'cost family', FALSE, 'A material account is never a line of the cost schedule: material is costed from the bill, and its actuals reach cost of goods through the cost pools.', 'done', 'code:calc/schedule.py:read_inputs'),
  ('gl_account', 'cost family', TRUE,  'A labour account in a cost centre planned by name is individual pay: it is shown only to those who may read pay, and left out of every total for everyone else.', 'done', 'code:face/costs.py:pay_withheld'),
  -- term (ambiguity #462, #476)
  ('cost_component', NULL, TRUE,  'The components add to the cost of a case, and the pools to their component; the hours, rates and quantities a pool is worked from are read beside it and never totalled.', 'done', 'model:plan.standard_cost'),
  ('term', NULL, TRUE,  'The terms add: what each takes from gross revenue is counted once, a draw on a co-op envelope under the envelope and not under the promotion that draws it.', 'done', 'model:plan.trade_line'),
  ('term', NULL, FALSE, 'A term that is none of the business''s own named terms is not taken in, nor one on a basis no fact of the library holds.', 'refused', 'audit:terms_vocabulary'),
  -- promotion and promo group (ambiguity #477, #478)
  ('promotion', 'promotion', TRUE, 'A promotion is one mechanic at one customer, on a promo group or one product: its cases and its money read by each of them through it.', 'refused', 'audit:promo_event_valid'),
  ('material', 'promo group', TRUE, 'Every finished product is in exactly one promo group, and a group is of one brand.', 'refused', 'audit:promo_group_every_product_once'),
  -- entity
  ('entity', NULL, FALSE, 'Nothing is consolidated: the companies are read alone and together, with no eliminations.', NULL, NULL)
) AS t (dimension, level, does, says, kept, kept_by))
SELECT b.ord, b.dimension, b.level, b.does, b.says, b.kept, b.kept_by,
       CASE WHEN b.level IS NULL THEN NULL
            WHEN (b.dimension, b.level) IN (SELECT (dimension, level) FROM dims.ref_dimension) THEN 'level'
            WHEN (b.dimension, b.level) IN (SELECT (dimension, attribute) FROM dims.ref_attribute) THEN 'attribute' END AS kind,
       (b.dimension IS NULL OR b.dimension IN (SELECT dimension FROM dims.ref_dimension))
         AND (b.level IS NULL OR (b.dimension, b.level) IN (SELECT (dimension, level) FROM dims.ref_dimension)
              OR (b.dimension, b.level) IN (SELECT (dimension, attribute) FROM dims.ref_attribute))
         AND (b.dimension IS NOT NULL OR b.level IS NULL) AS known
FROM b
