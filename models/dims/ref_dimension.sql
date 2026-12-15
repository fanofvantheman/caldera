/* The dimensions a fact can be held by (ambiguity #373 (c)): the build's short list, each with the levels it is held at.
   Site, customer, product, material, period, cost centre and source, and the few one fact alone has. `role_type` — for the
   three a role type is told apart by, the column of dims.planning_role that places a role on it: so an entitlement can be
   read against a fact's dimensions from here. The build's list, not the business's: a new dimension is a capability. */
MODEL (name dims.ref_dimension, kind FULL, grain (dimension, level));
SELECT * FROM (VALUES
  ('site',             'Site',             'plant',             1,  'site'),
  ('site',             'Site',             'node',              2,  'site'),
  ('customer',         'Customer',         'customer',          3,  'customer'),
  ('product',          'Product',          'product',           4,  NULL),
  ('material',         'Material',         'material',          5,  NULL),
  ('period',           'Period',           'period',            6,  NULL),
  ('period',           'Period',           'fiscal year',       7,  NULL),
  ('period',           'Period',           'day',               8,  NULL),
  ('cost_centre',      'Cost centre',      'cost centre',       9,  'cost_centre'),
  ('source',           'Source',           'contract',          10, NULL),
  ('source',           'Source',           'source',            11, NULL),
  -- the few one fact alone has
  ('entity',           'Entity',           'entity',            12, NULL),
  ('storage_class',    'Storage class',    'storage class',     13, NULL),
  ('role',             'Role',             'role',              14, NULL),
  ('agreement',        'Agreement',        'agreement',         15, NULL),
  ('line',             'Line',             'line',              16, NULL),
  ('bill',             'Bill',             'bill',              17, NULL),
  ('contract_element', 'Contract element', 'contract element',  18, NULL),
  ('reason',           'Reason',           'reason',            19, NULL),
  ('fact',             'Fact',             'fact',              20, NULL),
  ('process',          'Planning process', 'planning process',  21, NULL)
) AS t (dimension, dimension_name, level, ord, role_type)
