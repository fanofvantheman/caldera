/* The dimensions a fact can be held by (ambiguity #373 (c), #408): the build's short list, each with the levels it is held at.
   Site, customer, material, period, cost centre and source, and the few one fact alone has. `role_type` — for the three a role
   type is told apart by, the column of dims.planning_role that places a role on it: so an entitlement can be read against a
   fact's dimensions from here. `role_level` — the word the role types hold for the level (dims.planning_role_type's
   site_level, customer_level, cost_centre_level): a level is named once, in the register's words, with the role types' word
   beside it, so neither list is rewritten (#408 (a)). `level_words` — a part of a grain in words: 'Dimension: level', the
   level left out where it is named as its dimension; the one place the grain's words are worked (#408 (f)), read by
   dims.ref_fact and dims.fact_in_plan, a role added after it in brackets where a fact holds the level twice.
   Material is one dimension, a finished good and an input alike (#408 (c)): `material` is every member; category, brand, product and
   format are the finished structure's, which an input has none of. Customer has its structure's levels (#408 (b)).
   Channel and brand are levels (ambiguity #457 (b)): the budget holds sales volume by them, so a fact keys on each without going
   through the account or the material — the test that makes a level of an attribute (#419 (a)).
   The build's list, not the business's: a new dimension is a capability.
   GL account (ambiguity #420 (δ)): the company's own chart as loaded, dimension and level one word so that it is never
   *account*, which is a level of customer. No fact of the library is held by it yet, as none is by cost centre: the ledgers'
   actuals and the schedule's lines are held at it, and reach a statement line through the map.
   Names (ambiguity #414 (d), #415): the business may call a dimension or a level by a name of its own — `banner` for account,
   `SKU` for material — set on the Dimensions page under Admin, a register of acts (plan/reg_dimension_name): the latest act on
   a dimension, or on a level of it, standing; an empty name gives the build's word back. `dimension_name` and `level_name` are
   the name set or the build's word, and `level_words` is worked from the two, so every reader of the words follows; a level
   that is its dimension's own (material, period, cost centre) takes the dimension's name unless it is given one. `*_plural`:
   the plural set, or the name made plural (-y after a consonant to -ies, -s, -x, -ch, -sh with -es, else -s). `dimension_word` and `level` stay the build's: the keys are never touched — the facts'
   rows, the role types, the totals and every check read them. Refused (dimension_name_known): an act on a dimension or level
   the list does not hold; a name another dimension has, or another level of the same dimension; a name carrying a colon, a
   multiplication sign or a bracket, which the grain's words are read by.
   Meaning (ambiguity #419 (c)): one sentence a dimension (`dimension_says`) and one a level (`says`) — what a member of it is,
   in the business's terms, and what it is not where that is the mistake people make. It is what a name does not change: the
   Dimensions page shows the two side by side. The sentence is the method's where its notes describe the thing, the build's own
   where they do not (the entry's Built paragraph lists which). The attributes the plan reads are dims.ref_attribute, kept apart
   so that no reader of the levels — the grain picker above all — takes one for a level. */
MODEL (name dims.ref_dimension, kind FULL, grain (dimension, level), audits (dimension_name_known, dimension_meaning_said));
WITH b AS (SELECT t.* FROM (VALUES
  ('site',             'Site',             'plant',             1,  'site',        'plant'),
  ('site',             'Site',             'node',              2,  'site',        'site'),
  ('customer',         'Customer',         'planning unit',     3,  'customer',    'planning_unit'),
  ('customer',         'Customer',         'channel',           4,  'customer',    NULL),
  ('customer',         'Customer',         'account',           5,  'customer',    'account'),
  ('customer',         'Customer',         'ship-to',           6,  'customer',    NULL),
  ('customer',         'Customer',         'price list',        6.5, 'customer',   NULL),      -- where a list price is kept (ambiguity #462 (c))
  ('material',         'Material',         'category',          7,  NULL,          NULL),
  ('material',         'Material',         'brand',             8,  NULL,          NULL),
  ('material',         'Material',         'product',           9,  NULL,          NULL),
  ('material',         'Material',         'format',            10, NULL,          NULL),
  ('material',         'Material',         'promo group',       10.5, NULL,        NULL),      -- what a promotion is on (ambiguity #478)
  ('material',         'Material',         'material',          11, NULL,          NULL),
  ('period',           'Period',           'period',            12, NULL,          NULL),
  ('period',           'Period',           'fiscal year',       13, NULL,          NULL),
  ('period',           'Period',           'day',               14, NULL,          NULL),
  ('cost_centre',      'Cost centre',      'function',          15, 'cost_centre', 'function'),
  ('cost_centre',      'Cost centre',      'cost centre',       16, 'cost_centre', 'cost_centre'),
  ('gl_account',       'GL account',       'GL account',        17, NULL,          NULL),
  ('source',           'Source',           'contract',          18, NULL,          NULL),
  ('source',           'Source',           'source',            19, NULL,          NULL),
  -- the few one fact alone has
  ('entity',           'Entity',           'entity',            20, NULL,          NULL),
  ('storage_class',    'Storage class',    'storage class',     21, NULL,          NULL),
  ('role',             'Role',             'role',              22, NULL,          NULL),
  ('agreement',        'Agreement',        'agreement',         23, NULL,          NULL),
  ('line',             'Line',             'line',              24, NULL,          NULL),
  ('bill',             'Bill',             'bill',              25, NULL,          NULL),
  ('contract_element', 'Contract element', 'contract element',  26, NULL,          NULL),
  ('item',             'Capital item',     'capital item',      27, NULL,          NULL),
  ('reason',           'Reason',           'reason',            28, NULL,          NULL),
  ('term',             'Term',             'term',              28.5, NULL,        NULL),      -- the business's own terms, each on one basis (ambiguity #476 (b))
  ('promotion',        'Promotion',        'mechanic',          28.51, NULL,       NULL),      -- the promotion itself, and the mechanic it totals to (ambiguity #477)
  ('promotion',        'Promotion',        'promotion',         28.52, NULL,       NULL),
  ('funding_type',     'Funding type',     'funding type',      28.53, NULL,       NULL),
  ('cost_component',   'Cost component',   'cost component',    28.6, NULL,        NULL),      -- what a case's cost is made of, and the pools beneath (ambiguity #464)
  ('cost_component',   'Cost component',   'cost pool',         28.7, NULL,        NULL),
  ('fact',             'Fact',             'fact',              29, NULL,          NULL),
  ('process',          'Planning process', 'planning process',  30, NULL,          NULL)
) AS t (dimension, dimension_word, level, ord, role_type, role_level)),
m (dimension, level, says) AS (VALUES      -- level '' is the dimension's own sentence
  ('site',             '',                 'Where we make, hold and ship from: a physical point of our own network.'),
  ('site',             'plant',            'A point of our network that makes — a factory of ours, belonging to one company.'),
  ('site',             'node',             'Any stocking point of our network — a plant, our own distribution centre or a third party''s; a customer''s distribution centre is never one.'),
  ('customer',         '',                 'Who we sell to: one party answering who we plan demand for, who we agree terms with, and where the product goes.'),
  ('customer',         'planning unit',    'The group of accounts one demand planner plans and submits for, through which submissions roll to the head of demand.'),
  ('customer',         'channel',          'One of our channels to market — grocery, discount, foodservice and the rest; each account trades in one, and rarely changes it.'),
  ('customer',         'account',          'Who orders from us, is invoiced and holds the terms, and whom demand is planned for — not a banner over stores we never invoice.'),
  ('customer',         'ship-to',          'The customer''s receiving point — their distribution centre, a store, a port — where the product goes; not one of our stocking points.'),
  ('customer',         'price list',       'The list of prices a customer buys on: each account is on one, and everyone on it sees the same price.'),
  ('material',         '',                 'What we make, sell and buy: every item once, a finished good and an input alike.'),
  ('material',         'category',         'The market definition at which share is read and category growth is planned, in our terms; an input has none.'),
  ('material',         'brand',            'The consumer-facing brand a finished good is sold under — one of ours, or private label; it crosses categories, and an input has none.'),
  ('material',         'product',          'The concept the demand planner thinks in — one recipe or variant across its pack formats; an input has none.'),
  ('material',         'format',           'The pack format and size — container, size and units per pack; an input has none.'),
  ('material',         'promo group',      'The products promoted together as one range; every finished product is in exactly one, and an input has none.'),
  ('material',         'material',         'The item itself — a product in a format, or a physically distinct variant of one, or an input we buy or make — held in one master.'),
  ('period',           '',                 'When: one trading calendar of days, weeks and periods, declared once, every week in exactly one period.'),
  ('period',           'period',           'A fiscal period of the trading calendar — four or five whole weeks, never a calendar month.'),
  ('period',           'fiscal year',      'The fiscal year: twelve fiscal periods.'),
  ('period',           'day',              'A calendar day — the resolution a dated thing is entered at, read in its week and period.'),
  ('cost_centre',      '',                 'Where cost is planned and answered for: the plan''s own cost centres, one normalised set over each company''s ledger.'),
  ('cost_centre',      'function',         'A group of cost centres doing one function, at which a finance role may be held above the cost centre.'),
  ('cost_centre',      'cost centre',      'A planning cost centre, where cost is entered and compared; the ledger''s own cost centres map to it and are never planned on.'),
  ('gl_account',       '',                 'What a cost is, as the company''s ledger books it: its own chart of accounts as loaded, read through the map onto the plan''s statement lines.'),
  ('gl_account',       'GL account',       'A line of the ledger''s chart — an account the company posts to and its trial balance lists. It says what the cost is, never who owns it: that is the cost centre.'),
  ('source',           '',                 'Where a material''s supply comes from when it is bought.'),
  ('source',           'contract',         'A supply contract with a supplier or a grower, its price and volume agreed.'),
  ('source',           'source',           'An open-market source a material is bought from outside contract.'),
  ('entity',           '',                 'The legal companies of the business, each with its own ledger; each reads alone and together, and nothing is consolidated.'),
  ('entity',           'entity',           'A legal company of the business, holding its own ledger.'),
  ('storage_class',    '',                 'The kinds of storage a stocking point offers, by the conditions a position holds.'),
  ('storage_class',    'storage class',    'One kind of storage position — by the conditions it holds — counted in pallet positions.'),
  ('role',             '',                 'The job classifications the factories staff.'),
  ('role',             'role',             'A job classification the factory staffs, priced through its labour agreement.'),
  ('agreement',        '',                 'The labour agreements that set what each classification is paid.'),
  ('agreement',        'agreement',        'A labour agreement, setting the rates of the classifications it covers.'),
  ('line',             '',                 'The production lines inside the plants.'),
  ('line',             'line',             'A production line inside a plant — the lowest level of where we make.'),
  ('bill',             '',                 'The bills of materials.'),
  ('bill',             'bill',             'A bill of materials: what one unit of a material made takes of each component, at a plant.'),
  ('contract_element', '',                 'The parts of supply contracts that supply is expected against.'),
  ('contract_element', 'contract element', 'One part of a supply contract that supply is expected against, day by day.'),
  ('item',             '',                 'The items of the capital plan.'),
  ('item',             'capital item',     'One item of the capital plan — a project, a sustaining rate or a lease, or an asset as loaded — as it is entered.'),
  ('reason',           '',                 'Why a sale was lost.'),
  ('reason',           'reason',           'One constraint a sale was lost to — material, production and the rest, each a fact of its own.'),
  ('term',             '',                 'What is agreed with a customer to be taken off the list price or off the invoice, by the terms the business has named.'),
  ('term',             'term',             'One of the business''s own named terms, each on one basis — a share of the list price, a share of what is invoiced, or an amount; a promotion is never one.'),
  ('promotion',        '',                 'What is run with a customer for a time to sell more: one promotion at a time, each on one mechanic.'),
  ('promotion',        'mechanic',         'What the shopper sees — a price cut, a multi-buy, a display — as the business names it; each promotion is one.'),
  ('promotion',        'promotion',        'One promotion, by its identifier: one customer, one promo group or product, one mechanic and a window.'),
  ('funding_type',     '',                 'How a promotion is paid for.'),
  ('funding_type',     'funding type',     'One of the business''s kinds of promotional funding, each paid a case or as an amount; one promotion may carry several.'),
  ('cost_component',   '',                 'What the cost of a case is made of: material, labour, variable overhead and fixed overhead — the same four for the standard, the planned unit cost and the variance between them.'),
  ('cost_component',   'cost component',   'One of the four parts a case''s cost is made of; they add to the cost. Not a component of a bill of materials, which is an input.'),
  ('cost_component',   'cost pool',        'A named kind of factory cost within one cost component — ingredients, direct labour, maintenance — whose costs add to the component''s.'),
  ('fact',             '',                 'The numbers the plan holds, as the Fact library declares them.'),
  ('fact',             'fact',             'One number the plan holds, as the Fact library declares it.'),
  ('process',          '',                 'The planning processes, each keeping its plans and setting up its roles.'),
  ('process',          'planning process', 'A planning process — integrated business planning, financial planning — that keeps plans and sets up their roles.')
),
acts AS (
  SELECT dimension::TEXT AS dimension, COALESCE(level::TEXT, '') AS level, trim(COALESCE(name::TEXT, '')) AS name, trim(COALESCE(plural::TEXT, '')) AS plural
  FROM bronze.reg_dimension_name
  QUALIFY ROW_NUMBER() OVER (PARTITION BY dimension::TEXT, COALESCE(level::TEXT, '') ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1
),
d AS (SELECT DISTINCT b.dimension, b.dimension_word, NULLIF(a.name, '') AS name, NULLIF(a.plural, '') AS plural
      FROM b LEFT JOIN acts a ON a.dimension = b.dimension AND a.level = ''),
n AS (
  SELECT b.dimension, COALESCE(d.name, b.dimension_word) AS dimension_name, b.dimension_word,
         COALESCE(d.plural, CASE WHEN regexp_matches(COALESCE(d.name, b.dimension_word), '[^aeiouAEIOU]y$') THEN left(COALESCE(d.name, b.dimension_word), length(COALESCE(d.name, b.dimension_word)) - 1) || 'ies' WHEN regexp_matches(COALESCE(d.name, b.dimension_word), '(s|x|ch|sh)$') THEN COALESCE(d.name, b.dimension_word) || 'es' ELSE COALESCE(d.name, b.dimension_word) || 's' END) AS dimension_plural,
         b.level, lower(b.level) = lower(b.dimension_word) AS own_level,
         COALESCE(NULLIF(a.name, ''), CASE WHEN lower(b.level) = lower(b.dimension_word) THEN COALESCE(d.name, b.dimension_word) ELSE b.level END) AS level_name,
         NULLIF(a.name, '') IS NOT NULL AS level_named, d.name IS NOT NULL AS dimension_named, NULLIF(a.plural, '') AS level_plural_set,
         b.ord, b.role_type, b.role_level
  FROM b JOIN d ON d.dimension = b.dimension LEFT JOIN acts a ON a.dimension = b.dimension AND a.level = b.level
)
SELECT n.dimension, n.dimension_name, n.level, n.ord, n.role_type, n.role_level,
       CASE WHEN lower(n.level_name) = lower(n.dimension_name) THEN n.dimension_name ELSE n.dimension_name || ': ' || n.level_name END AS level_words,
       n.dimension_word, n.dimension_plural, n.level_name, COALESCE(n.level_plural_set, CASE WHEN regexp_matches(n.level_name, '[^aeiouAEIOU]y$') THEN left(n.level_name, length(n.level_name) - 1) || 'ies' WHEN regexp_matches(n.level_name, '(s|x|ch|sh)$') THEN n.level_name || 'es' ELSE n.level_name || 's' END) AS level_plural,
       n.own_level, n.dimension_named, n.level_named, ml.says, md.says AS dimension_says
FROM n LEFT JOIN m ml ON ml.dimension = n.dimension AND ml.level = n.level LEFT JOIN m md ON md.dimension = n.dimension AND md.level = ''
