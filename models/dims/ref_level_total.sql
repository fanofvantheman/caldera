/* Which level totals to which (ambiguity #395 (f); DEC-20261218-01 point 6): a row where the members of one level each
   belong to one member of another, so that a figure held at the first can be totalled to the second — through the levels
   of one dimension, or through a structure the build holds from one dimension to another. The build's short list, as the
   dimensions are (dims.ref_dimension): a new row is a structure the build has to hold. It is what lets a process take a
   fact at a coarser grain than its owner holds it at, and what refuses one that asks for a grain no totalling reaches —
   which is an allocation, worked from a basis (dims.ref_fact_plan). A stocking point that is not a plant belongs to
   no company the build knows, so nothing held by node totals to an entity. */
MODEL (name dims.ref_level_total, kind FULL, grain (dimension, level, to_dimension, to_level), audits (level_total_known));
SELECT t.*, (t.dimension, t.level) IN (SELECT (dimension, level) FROM dims.ref_dimension)
        AND (t.to_dimension, t.to_level) IN (SELECT (dimension, level) FROM dims.ref_dimension) AS levels_known
FROM (VALUES
  ('period', 'day',    'period', 'period',      'the calendar'),
  ('period', 'period', 'period', 'fiscal year', 'the calendar'),
  ('site',   'plant',  'entity', 'entity',      'the company each plant belongs to'),
  -- the customer structure (ambiguity #408 (b)): a ship-to belongs to one account, an account to one planning unit
  ('customer', 'ship-to', 'customer', 'account',       'the customer structure'),
  ('customer', 'account', 'customer', 'planning unit', 'the customer structure'),
  -- an account trades in one channel (ambiguity #457 (b)): a roll-up beside the planning unit, neither over the other
  ('customer', 'account', 'customer', 'channel',       'the customer structure'),
  -- an account buys on one price list (ambiguity #462 (c)): where a list price is kept
  ('customer', 'account', 'customer', 'price list',    'the customer structure'),
  -- the finished structure (ambiguity #417): a material belongs to one product and one format, a product to one category; an
  -- input has none of them, and reads in the level's no member when a fact is read at one (a format spans categories)
  ('material', 'material', 'material', 'product',     'the finished structure'),
  ('material', 'material', 'material', 'format',      'the finished structure'),
  ('material', 'product',  'material', 'category',    'the finished structure'),
  -- a material is sold under one brand (ambiguity #457 (b)) — the material, not the product: one product is made under our brand
  -- and as private label; a brand spans categories, as a format does
  ('material', 'material', 'material', 'brand',       'the finished structure'),
  -- a product is in one promo group, and a group is of one brand (ambiguity #478; refused by dims.ref_promo_group)
  ('material', 'material',    'material', 'promo group', 'the promo groups'),
  ('material', 'promo group', 'material', 'brand',       'the promo groups'),
  -- a promotion is one mechanic at one customer, on a promo group or a product of one (ambiguity #477 (b), #478 (b))
  ('promotion', 'promotion',  'promotion', 'mechanic',   'the promotions calendar'),
  ('promotion', 'promotion',  'customer', 'account',     'the promotions calendar'),
  ('promotion', 'promotion',  'material', 'promo group', 'the promotions calendar'),
  -- a cost pool is in exactly one cost component (ambiguity #464 (b))
  ('cost_component', 'cost pool', 'cost_component', 'cost component', 'the cost pools')
) AS t (dimension, level, to_dimension, to_level, through)
