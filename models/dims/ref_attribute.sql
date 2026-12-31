/* The attributes the plan reads (ambiguity #419 (a), (b)): a column of a member that selects figures and never holds them —
   a reading may be filtered or grouped by it where a page offers that, a spread may weigh by it, the plan may route by it; no
   fact's grain is set at it, no planning role is held at it, and it has no no member: a member without the value is not set.
   An attribute that groups members and has a parent of its own is still an attribute; it becomes a level, or a dimension of
   its own, only where a fact keys on it without going through the member, or it has an owner and a life of its own — a
   capability asked for, as a new dimension is.
   The build's list, as the levels are (dims.ref_dimension): the attributes a page, an entry, a spread or the routing reads,
   never every column of a master. Each says which level it is an attribute of, the column of the level's master that holds
   it, and one sentence of meaning. Held apart from the levels so that no reader of the levels — the grain picker above all —
   takes one for a level. Refused (attribute_known): an attribute of a level the register does not hold, one named as a level
   of its own dimension, or one with no sentence. */
MODEL (name dims.ref_attribute, kind FULL, grain (dimension, level, attribute), audits (attribute_known));
WITH a AS (SELECT t.*, ROW_NUMBER() OVER () AS ord FROM (VALUES
  ('customer',    'account',     'channel',      'dims.dim_account.channel',
   'Our channel the account trades in — grocery, discount, foodservice and the rest; an account rarely changes channel.'),
  ('customer',    'account',     'sub-channel',  'dims.dim_account.sub_channel',
   'The part of its channel the account trades in — for grocery, the major chains or the independents; the business''s strategy says its priority by it.'),
  ('customer',    'ship-to',     'stores served', 'dims.dim_ship_to.stores_served',
   'How many stores the ship-to serves — its catchment; what a new listing with no history reaches each ship-to by.'),
  ('customer',    'ship-to',     'serving node', 'dims.dim_ship_to.serving_node',
   'Which of our stocking points serves the ship-to; the plan routes its demand there, and does not group by it.'),
  ('material',    'material',    'material type', 'dims.material_master.material_type',
   'Finished, or the kind of input — ingredient, packaging, utility; it says which master the material is held in.'),
  ('site',        'node',        'node kind',    'dims.dim_node.node_kind',
   'A plant, our own distribution centre or a third party''s; what the node may do — make, store, ship — follows from it.'),
  ('cost_centre', 'cost centre', 'labour model', 'dims.dim_cost_centre.labour_model',
   'How the cost centre''s labour lines are planned — by role, priced through the agreement, or by name.'),
  ('gl_account',  'GL account',  'cost family',  'dims.dim_gl_account.cost_family',
   'The kind of cost the account books — material, labour, energy and the rest, from the plan''s short list; it arrives with the chart.')
) AS t (dimension, level, attribute, held_in, says))
SELECT a.dimension, a.level, a.attribute, a.ord, a.held_in, a.says,
       (a.dimension, a.level) IN (SELECT (dimension, level) FROM dims.ref_dimension) AS level_known,
       (a.dimension, a.attribute) IN (SELECT (dimension, level) FROM dims.ref_dimension) AS named_as_level
FROM a
