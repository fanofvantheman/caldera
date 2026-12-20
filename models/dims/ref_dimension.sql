/* The dimensions a fact can be held by (ambiguity #373 (c), #408): the build's short list, each with the levels it is held at.
   Site, customer, material, period, cost centre and source, and the few one fact alone has. `role_type` — for the three a role
   type is told apart by, the column of dims.planning_role that places a role on it: so an entitlement can be read against a
   fact's dimensions from here. `role_level` — the word the role types hold for the level (dims.planning_role_type's
   site_level, customer_level, cost_centre_level): a level is named once, in the register's words, with the role types' word
   beside it, so neither list is rewritten (#408 (a)). `level_words` — a part of a grain in words: 'Dimension: level', the
   level left out where it is named as its dimension; the one place the grain's words are worked (#408 (f)), read by
   dims.ref_fact and dims.fact_in_plan, a role added after it in brackets where a fact holds the level twice.
   Material is one dimension, a finished good and an input alike (#408 (c)): `material` is every member; category, product and
   format are the finished structure's, which an input has none of. Customer has its structure's levels (#408 (b)).
   The build's list, not the business's: a new dimension is a capability. */
MODEL (name dims.ref_dimension, kind FULL, grain (dimension, level));
SELECT t.*,
       CASE WHEN lower(t.level) = lower(t.dimension_name) THEN t.dimension_name ELSE t.dimension_name || ': ' || t.level END AS level_words
FROM (VALUES
  ('site',             'Site',             'plant',             1,  'site',        'plant'),
  ('site',             'Site',             'node',              2,  'site',        'site'),
  ('customer',         'Customer',         'planning unit',     3,  'customer',    'planning_unit'),
  ('customer',         'Customer',         'account',           4,  'customer',    'account'),
  ('customer',         'Customer',         'ship-to',           5,  'customer',    NULL),
  ('material',         'Material',         'category',          6,  NULL,          NULL),
  ('material',         'Material',         'product',           7,  NULL,          NULL),
  ('material',         'Material',         'format',            8,  NULL,          NULL),
  ('material',         'Material',         'material',          9,  NULL,          NULL),
  ('period',           'Period',           'period',            10, NULL,          NULL),
  ('period',           'Period',           'fiscal year',       11, NULL,          NULL),
  ('period',           'Period',           'day',               12, NULL,          NULL),
  ('cost_centre',      'Cost centre',      'function',          13, 'cost_centre', 'function'),
  ('cost_centre',      'Cost centre',      'cost centre',       14, 'cost_centre', 'cost_centre'),
  ('source',           'Source',           'contract',          15, NULL,          NULL),
  ('source',           'Source',           'source',            16, NULL,          NULL),
  -- the few one fact alone has
  ('entity',           'Entity',           'entity',            17, NULL,          NULL),
  ('storage_class',    'Storage class',    'storage class',     18, NULL,          NULL),
  ('role',             'Role',             'role',              19, NULL,          NULL),
  ('agreement',        'Agreement',        'agreement',         20, NULL,          NULL),
  ('line',             'Line',             'line',              21, NULL,          NULL),
  ('bill',             'Bill',             'bill',              22, NULL,          NULL),
  ('contract_element', 'Contract element', 'contract element',  23, NULL,          NULL),
  ('reason',           'Reason',           'reason',            24, NULL,          NULL),
  ('fact',             'Fact',             'fact',              25, NULL,          NULL),
  ('process',          'Planning process', 'planning process',  26, NULL,          NULL)
) AS t (dimension, dimension_name, level, ord, role_type, role_level)
