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
   The build's list, not the business's: a new dimension is a capability.
   Names (ambiguity #414 (d), #415): the business may call a dimension or a level by a name of its own — `banner` for account,
   `SKU` for material — set on the Dimensions page under Admin, a register of acts (plan/reg_dimension_name): the latest act on
   a dimension, or on a level of it, standing; an empty name gives the build's word back. `dimension_name` and `level_name` are
   the name set or the build's word, and `level_words` is worked from the two, so every reader of the words follows; a level
   that is its dimension's own (material, period, cost centre) takes the dimension's name unless it is given one. `*_plural`:
   the plural set, or the name made plural (-y after a consonant to -ies, -s, -x, -ch, -sh with -es, else -s). `dimension_word` and `level` stay the build's: the keys are never touched — the facts'
   rows, the role types, the totals and every check read them. Refused (dimension_name_known): an act on a dimension or level
   the list does not hold; a name another dimension has, or another level of the same dimension; a name carrying a colon, a
   multiplication sign or a bracket, which the grain's words are read by. */
MODEL (name dims.ref_dimension, kind FULL, grain (dimension, level), audits (dimension_name_known));
WITH b AS (SELECT t.* FROM (VALUES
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
) AS t (dimension, dimension_word, level, ord, role_type, role_level)),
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
       n.own_level, n.dimension_named, n.level_named
FROM n
