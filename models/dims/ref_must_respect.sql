/* What a business's choice must respect (ambiguity #427 (c)), the second list of dims.ref_whose: a row a sentence, of a thing that
   is the business's, with what keeps it. `kept` 'refused' — the plan stops a choice that would make it false, `kept_by` naming what does,
   as the behaviours of a dimension do: audit:<name> or check:<file>:<function> — or empty: stated only, nothing checks it, and the
   page says so. Where a behaviour of a dimension already says it (dims.ref_dimension_behaviour), `behaviour` gives the opening
   words of that sentence and the row writes none: the sentence and what keeps it are read from there.
   Refused (must_respect_known): a thing the list lacks or that is the model's; a sentence beside a behaviour, or neither; opening
   words that begin no behaviour or more than one; a kept that is not 'refused', or one said without what keeps it, or the other way
   round. That what keeps it is there is asked after the run by the macro that asks it of the behaviours. */
MODEL (name dims.ref_must_respect, kind FULL, grain (ord), audits (must_respect_known));
WITH r AS (SELECT t.*, ROW_NUMBER() OVER () AS ord FROM (VALUES
  ('dimension_name', NULL, NULL, NULL, 'No dimension or level takes the word'),
  ('dimension_name', 'A name carries no colon, multiplication sign or bracket: a grain''s words are read by them.', 'refused', 'audit:dimension_name_known', NULL),
  ('dimension_name', 'A name says the same thing as the meaning beside it: a level renamed to something it is not is still what it was.', NULL, NULL, NULL),
  ('materials', 'Every finished material belongs to a product that declares a useful life.', 'refused', 'audit:material_life_declared', NULL),
  ('materials', NULL, NULL, NULL, 'Every material is held in one master'),
  ('materials', 'Every category, product and material reaches the top of the structure, so no volume is left out of a total.', 'refused', 'audit:hierarchy_every_member_reaches_root', NULL),
  ('customers', NULL, NULL, NULL, 'Each ship-to belongs to one account'),
  ('customers', NULL, NULL, NULL, 'Every ship-to is served by a stocking point'),
  ('sites', 'A line stands in an area of a plant.', 'refused', 'audit:line_area_exists', NULL),
  ('companies', NULL, NULL, NULL, 'A figure held by plant totals to the plant''s company'),
  ('chart_of_accounts', NULL, NULL, NULL, 'Every GL account is in one cost family'),
  ('cost_centres', 'Every cost centre reaches the top of the organisation.', 'refused', 'audit:hierarchy_every_member_reaches_root', NULL),
  ('calendar', NULL, NULL, NULL, 'Every week is in exactly one period'),
  ('calendar', 'One period is open, and only one.', 'refused', 'audit:period_single_open', NULL),
  ('fact_grain', NULL, NULL, NULL, 'No figure is held by an attribute'),
  ('fact_grain', NULL, NULL, NULL, 'A fact is not made coarser over a dimension'),
  ('fact_grain', 'A fact worked from others is not held finer than what it is worked from.', 'refused', 'audit:fact_grain_within_components', NULL),
  ('fact_grain', 'A fact another plan takes is held here at a level that totals to the one it is held at there.', 'refused', 'audit:fact_taken_totals', NULL),
  ('freight_rate', NULL, NULL, NULL, 'Freight between plants is planned only on a lane'),
  ('supply_source', 'A source''s figures are numbers, none below zero, and what the ERP holds of it is not changed here.', 'refused', 'check:face/contracts.py:contract_save', NULL),
  ('bill_planning', NULL, NULL, NULL, 'A bill''s parent and components are materials'),
  ('bill_planning', 'A bill has a code no other bill of the product has, and at least one line.', 'refused', 'check:face/bill_register.py:bill_save', NULL),
  ('machine_capacity', 'Hours are given for a line the plants have.', 'refused', 'audit:capacity_line_exists', NULL),
  ('profit_definition', 'A definition takes in at least one line, each a line the plan holds, under a name no other definition has.', 'refused', 'audit:profit_definition_known', NULL),
  ('profit_definition', 'A definition is one the business reports: the plan does not check that it agrees with the accounts.', NULL, NULL, NULL),
  ('steered_by', 'Once any definition is declared, one is steered by, and only one.', 'refused', 'audit:profit_definition_known', NULL),
  ('steered_by', 'The profit steered by takes in all of the lines an amount is held over, or none.', 'refused', 'audit:profit_steered_not_coarse', NULL),
  ('steered_by', 'A change to it says why.', 'refused', 'check:face/profit.py:profit_act', NULL),
  ('term', 'A term is on one of the bases the plan can work: a share of the list price, a share of what is invoiced, or an amount.', 'refused', 'audit:term_basis_has_fact', NULL),
  ('promo_group', 'Every finished product is in exactly one promo group, and a group is of one brand.', 'refused', 'audit:promo_group_every_product_once', NULL),
  ('mechanic', 'A mechanic belongs to a family of mechanics the plan has.', 'refused', 'audit:mechanic_family_known', NULL),
  ('assumption', 'It is changed in an open plan, from a period not yet closed, to a value it can be, and says why.', 'refused', 'check:face/assumptions.py:assumption_amend', NULL),
  ('agreement', 'Each entitlement is of a kind the plan has; a clause that fits none waits to be resolved.', 'refused', 'audit:entitlement_kind_known', NULL),
  ('cost_map', NULL, NULL, NULL, 'A rule of the map names a pool'),
  ('cost_centre_map', NULL, NULL, NULL, 'A ledger cost centre maps to one planning cost centre'),
  ('plant_lane', 'A lane joins two sites of the network.', 'refused', 'audit:plant_lane_known', NULL),
  ('role_type', 'It belongs to a planning process and to a domain of that process.', 'refused', 'audit:planning_type_domain_known', NULL),
  ('role_type', 'What tells its roles apart is a level the plan lets a role be held at.', 'refused', 'audit:planning_type_level_known', NULL),
  ('role_type', NULL, NULL, NULL, 'No planning role is held at a ship-to'),
  ('entitlement', 'One role type prepares each fact, never two; only a fact made up of other facts may have none.', 'refused', 'audit:planning_one_preparer', NULL),
  ('entitlement', 'Within one process a fact never has two owners.', 'refused', 'audit:fact_one_owner_a_process', NULL),
  ('fact_access', 'A fact is open or controlled, and nothing between.', 'refused', 'audit:fact_access_known', NULL),
  ('role', 'No two roles of a type are at the same place, and a type held once has one role.', 'refused', 'audit:planning_role_fits_type', NULL),
  ('assignment', 'The role is one that is defined, and an ending is not before its beginning.', 'refused', 'check:face/planning_roles.py:_assign', NULL),
  ('role_composed', 'It grants only rights the plan has.', 'refused', 'audit:role_action_registered', NULL),
  ('role_composed', 'It does not take the place of a role the plan comes with.', 'refused', 'check:face/rights.py:role_compose_do', NULL),
  ('role_holder', 'The place it reaches is one the structure has.', 'refused', 'audit:role_scope_is_a_node', NULL),
  ('agent', 'It has a name, and is listed once.', 'refused', 'audit:agent_known', NULL),
  ('agent_setting', 'Every act of the workflow has a setting, yes or no.', 'refused', 'audit:agent_setting_known', NULL),
  ('plan_named', 'Its last actual period is closed, and it plans no further than the plan is worked.', 'refused', 'audit:version_from_point', NULL),
  ('review_close', 'A review closes only once the review it rests on is closed.', 'refused', 'check:face/reviews.py:review_act', NULL),
  ('delegation_limit', 'A limit is on a fact with a reading in money, and the review''s is not below the owner''s.', 'refused', 'audit:delegation_limit_known', NULL),
  ('delegation_limit', 'A limit is in the profit the business steers by: naming another profit leaves the figure and changes what it is a limit on.', NULL, NULL, NULL),
  ('lane', 'Each end of a lane is a site or a ship-to the plan has.', 'refused', 'audit:lane_endpoints_known', NULL),
  ('erp_bill', 'A bill''s components are inputs the plan has.', 'refused', 'audit:bom_component_known', NULL),
  ('erp_bill', 'A route names a material and a line the plan has.', 'refused', 'audit:route_line_exists', NULL)
) AS t (thing, own_says, own_kept, own_kept_by, behaviour)),
b AS (SELECT r.ord, COUNT(b.ord) AS n, ANY_VALUE(b.says) AS says, ANY_VALUE(b.kept) AS kept, ANY_VALUE(b.kept_by) AS kept_by
      FROM r JOIN dims.ref_dimension_behaviour b ON starts_with(b.says, r.behaviour) GROUP BY r.ord)
SELECT r.ord, r.thing, COALESCE(r.own_says, b.says) AS says, COALESCE(r.own_kept, b.kept) AS kept, COALESCE(r.own_kept_by, b.kept_by) AS kept_by,
       r.behaviour, r.own_says IS NOT NULL AS own_sentence, COALESCE(b.n, 0) AS behaviours,
       r.thing IN (SELECT thing FROM dims.ref_whose WHERE whose = 'business') AS of_the_business
FROM r LEFT JOIN b ON b.ord = r.ord
