AUDIT (name fact_relation_known);
/* blocking: a relation between facts the list does not have, or of a kind that is none of uses, reconciled with, part of and
   valued at (a rate the register does not declare is refused here too); a use that does not say which of the two ways it
   is, or a way said of what is not a use (DEC-20261213-04, ambiguity #374 (a)) */
SELECT fact, relation, other_fact FROM @this_model
WHERE NOT facts_known OR relation NOT IN ('uses', 'reconciled_with', 'part_of', 'valued_at') OR fact = other_fact
   OR (relation = 'uses') <> (way IS NOT NULL) OR way NOT IN ('worked_from', 'decided_in_light_of');

AUDIT (name fact_worked_from_no_loop);
/* blocking: two facts each worked from the other, directly or through others — neither could ever be worked first. A fact
   decided in light of another is entered, not worked: a loop through one is the plan's own cycle, and is not refused */
WITH RECURSIVE reach (fact, other_fact, depth) AS (
  SELECT fact, other_fact, 1 FROM @this_model WHERE way = 'worked_from'
  UNION
  SELECT r.fact, m.other_fact, r.depth + 1 FROM reach r JOIN @this_model m ON m.fact = r.other_fact AND m.way = 'worked_from' WHERE r.depth < 40
)
SELECT DISTINCT fact FROM reach WHERE fact = other_fact;

AUDIT (name planning_one_preparer);
/* blocking: exactly one role type prepares a fact (DEC-20261124-07 point 2) — with two it has two owners, with none nobody answers for it.
   A whole whose members are facts (part_of, ambiguity #373 (e)) may have none yet: each member is still one role's, and who
   answers for the whole is the organisation's to set */
SELECT f.fact, COUNT(m.type_code) AS preparers FROM dims.ref_fact f LEFT JOIN @this_model m ON m.fact = f.fact AND m.level = 'prepare'
GROUP BY f.fact HAVING COUNT(m.type_code) > 1
   OR (COUNT(m.type_code) = 0 AND f.fact NOT IN (SELECT other_fact FROM dims.ref_fact_relation WHERE relation = 'part_of'));

AUDIT (name fact_access_known);
/* blocking: who sees a fact said of a fact the plan does not have, or in a word other than open or controlled (ambiguity #364) */
SELECT fact FROM @this_model WHERE NOT fact_known OR NOT access_known;

AUDIT (name planning_entitlement_known);
/* blocking: an entitlement for a fact or a role type the plan does not have */
SELECT fact, type_code FROM @this_model WHERE NOT fact_known OR NOT type_known;

AUDIT (name planning_role_fits_type);
/* blocking: a role of a type the plan does not have; a second live role of a Single type; or two live roles of a type at the same place */
SELECT role_no FROM @this_model r WHERE live AND (
      NOT type_known
   OR (SELECT COUNT(*) FROM @this_model x WHERE x.live AND x.type_code = r.type_code
         AND COALESCE(x.site, '') = COALESCE(r.site, '') AND COALESCE(x.customer, '') = COALESCE(r.customer, '') AND COALESCE(x.cost_centre, '') = COALESCE(r.cost_centre, '')) > 1);

AUDIT (name planning_assignment_plan_known);
/* blocking: an assignment held for a plan its role's process does not keep (ambiguity #429 (c)) */
SELECT person, role_no, plan FROM @this_model WHERE NOT plan_known;

AUDIT (name fact_one_owner_a_process);
/* blocking: two role types of one planning process owning a fact — it has two owners there (DEC-20261218-01 point 4); or an
   entry that is set-up, not a fact of the plan, owned outside its own process (ambiguity #395 (a)) */
SELECT fact, process FROM @this_model GROUP BY fact, process HAVING COUNT(*) > 1
UNION ALL
SELECT fact, process FROM @this_model WHERE kind = 'administrative' AND NOT own_process;

AUDIT (name level_total_known);
/* blocking: a level said to total to one the build's list of dimensions does not hold, or to itself (ambiguity #395 (f)) */
SELECT dimension, level, to_dimension, to_level FROM @this_model WHERE NOT levels_known OR (dimension = to_dimension AND level = to_level);

AUDIT (name process_plan_known);
/* blocking: a plan kept by a process the build does not have, or of a kind of version it does not have; or read against a
   plan that is not in the list, or against itself (ambiguity #398 (a), (f)) */
SELECT plan, process, version_kind, read_against FROM @this_model WHERE NOT process_known OR NOT kind_known OR NOT against_known;

AUDIT (name fact_plan_row_known);
/* blocking: how a plan comes by a fact said of a fact or a plan the build does not have, or of an entry that is set-up; in a
   word that is none of taken, worked, allocated and source; in a plan of the fact's own process, anything but taken, source
   or worked — there its category says which unless that plan takes it from another or says the other (ambiguity #424 (b)); a
   source or worked in a plan of another process; a taken fact that does not say whether it is adjusted there or what
   it is taken from, or anything else that does; a fact taken from the plan itself or from one not in the list (ambiguity
   #398 (c)); an allocation naming no basis, one the register does not declare, or itself (#395 (c)); a weight named for a
   fact that is not taken, or a weight this fact does not value (#396 (d)) */
SELECT fact, plan, comes_by FROM @this_model
WHERE NOT fact_known OR NOT plan_known OR kind = 'administrative'
   OR comes_by NOT IN ('taken', 'worked', 'allocated', 'source')
   OR (own_process AND comes_by NOT IN ('taken', 'source', 'worked'))
   OR (NOT own_process AND comes_by = 'source')
   OR (comes_by = 'taken') <> (adjusted IS NOT NULL)
   OR (comes_by = 'taken') <> (taken_from IS NOT NULL) OR NOT from_known OR taken_from = plan
   OR (comes_by = 'allocated') <> (basis_fact IS NOT NULL) OR NOT basis_known OR basis_fact = fact
   OR (weighted_by IS NOT NULL AND comes_by <> 'taken') OR NOT weight_valued;

AUDIT (name fact_plan_dimension_known);
/* blocking: a second grain at a dimension or level the build's list does not hold, or of a plan that does not hold the fact
   by declaration (ambiguity #395 (f)) */
SELECT fact, plan, dimension, level FROM @this_model WHERE NOT dimension_known OR NOT held_known;

AUDIT (name fact_owner_named);
/* blocking: a fact a plan holds, or that its figures rest on, with no role type of the plan's process named as its owner
   (DEC-20261218-01 point 5) — whoever types revenue answers for the volume and the price beneath it, shown or not. Name one:
   a cell of the entitlements for a role type of that process. A whole whose members are facts may have none (ambiguity #373 (e)) */
SELECT fact, plan, process, comes_by, rested_by FROM @this_model WHERE comes_by <> 'not_held' AND owner_type IS NULL AND NOT whole;

AUDIT (name fact_grain_within_components);
/* blocking: a fact calculated in a plan at a grain finer than what it is calculated from there — a level none of its
   components is held at, nor totals to (ambiguity #404 (c)). Finer than its components is an allocation (DEC-20261218-01
   point 7): say a coarser grain for it, or hold a component finer */
SELECT fact, plan, grain, finest_grain FROM @this_model WHERE comes_by = 'worked' AND finest_grain IS NOT NULL AND NOT grain_within;

AUDIT (name fact_taken_totals);
/* blocking: a fact taken at a grain the owner's does not reach — a level no level of the owner's totals to; a dimension left
   out, or taken up a level, whose members do not add (a balance may be taken up a level, read at the end); or a rate with no
   weight to be read by, or one whose members do not add or whose grain does not reach the one asked for (DEC-20261218-01
   point 6: the finer grain is always the owner's, so a load only totals — and a rate is the value over the quantity, ambiguity
   #396 (c), (d)). A weight named where a total would do is refused too. A grain not reached is an allocation (point 7) */
SELECT fact, plan, grain, totalled_over FROM @this_model WHERE comes_by = 'taken' AND (NOT grain_totals OR (weighted_by IS NOT NULL AND grain_way IS DISTINCT FROM 'ratio'));

AUDIT (name fact_taken_from_held);
/* blocking: a fact taken from a plan that does not hold it — one that only rests on it, or has nothing of it — or that holds
   it at a second grain of its own, which the grain refusal does not read yet (ambiguity #398 (c)) */
SELECT fact, plan, taken_from FROM @this_model WHERE comes_by = 'taken' AND NOT from_holds;

AUDIT (name fact_has_a_source);
/* blocking: a fact of the plan with no plan of its own process where it is the source or worked — every plan that process
   keeps takes it from another, so nobody owns the number (DEC-20261218-01 point 2; ambiguity #398 (g)) */
SELECT fact FROM @this_model WHERE kind <> 'administrative' GROUP BY fact HAVING COUNT(*) FILTER (WHERE own AND comes_by IN ('source', 'worked')) = 0;

AUDIT (name fact_allocated_based);
/* blocking: an allocation with no grain of its own said, or at a grain the owner's totals to — which is the fact taken, not
   allocated (DEC-20261218-01 point 7) */
SELECT fact, plan, grain FROM @this_model WHERE comes_by = 'allocated' AND (NOT grain_declared OR grain_totals);

AUDIT (name fact_process_known);
/* blocking: a planning fact of no process, or of one the list does not have */
SELECT fact, process FROM @this_model WHERE process IS NULL OR NOT process_known;

AUDIT (name fact_shape_known);
/* blocking: a fact the second list leaves out, one said to be something a fact cannot be, one valued in a measure the
   list of measures does not have, or a kind of gap on a fact that is not for consumption (ambiguity #351, #407) */
SELECT fact FROM @this_model
WHERE NOT shaped OR NOT valued_known OR says IS NULL
   OR (category IS NOT NULL AND category NOT IN ('atomic', 'calculated', 'consumption', 'set_up'))
   OR (gap_kind IS NOT NULL AND category <> 'consumption');

AUDIT (name planning_type_process_known);
/* blocking: a role type of a process the list does not have */
SELECT type_code, process FROM @this_model WHERE NOT process_known;

AUDIT (name planning_type_level_known);
/* blocking: a role type held at a level its dimension does not have in the register of dimensions (ambiguity #408 (a)) — read
   by the word the role types hold for it (dims.ref_dimension.role_level) */
SELECT type_code, site_level, customer_level, cost_centre_level FROM @this_model WHERE NOT level_known;

AUDIT (name planning_type_domain_known);
/* blocking: a role type of a domain its planning process does not list */
SELECT type_code, process, domain FROM @this_model WHERE NOT domain_known;

AUDIT (name response_fact_known);
/* blocking: a response to a gap entering a fact the register does not declare (ambiguity #343 (m)), or naming no kind of lever
   the planning model has (ambiguity #439 (a)) */
SELECT response, fact FROM @this_model WHERE NOT fact_known;

AUDIT (name fact_figure_there);
/* blocking: a reading that is none of physical, financial and text (words — ambiguity #409 (d)), or one said twice of a fact
   (ambiguity #373 (a)). That the table and the columns named are there is asked after the run, when every table is (macros/facts.py) */
SELECT fact, reading FROM @this_model f
WHERE reading NOT IN ('physical', 'financial', 'text')
   OR (SELECT COUNT(*) FROM @this_model x WHERE x.fact = f.fact AND x.reading = f.reading) > 1;

AUDIT (name fact_dimension_known);
/* blocking: a fact held by a dimension or level the build's list does not hold, or members that combine in a way that is
   none of the four, an empty one being not declared (ambiguity #373 (c), #385). That a column named is in the fact's figures is asked after the run (macros/facts.py) */
SELECT fact, dimension, level, column_name FROM @this_model WHERE NOT dimension_known OR (combine IS NOT NULL AND combine NOT IN ('add', 'overlap', 'balance', 'apart'));

AUDIT (name fact_dimension_role_known);
/* blocking: a fact holding one dimension at one level twice without a role on each, a role on a row held once, or two rows
   alike in fact, dimension, level and role (ambiguity #408 (e)) */
SELECT fact, dimension, level, role FROM @this_model WHERE NOT role_known;

AUDIT (name fact_registers_known);
/* blocking: a figure, a dimension or a relation of a fact the list does not have (ambiguity #373) */
SELECT fact FROM dims.ref_fact_figure WHERE fact NOT IN (SELECT fact FROM @this_model)
UNION ALL SELECT fact FROM dims.ref_fact_dimension WHERE fact NOT IN (SELECT fact FROM @this_model);

AUDIT (name review_rests_known);
/* blocking: a review of a process the list does not have, or resting on a review that is not one of its own process's
   (ambiguity #377 (a)) */
SELECT review FROM @this_model r
WHERE NOT process_known
   OR (rests_on IS NOT NULL AND rests_on NOT IN (SELECT review FROM @this_model x WHERE x.process = r.process));

AUDIT (name fact_review_known);
/* blocking: a fact of a process with reviews (#468 (f)) with no review, or with a review of another process; an administrative entry names none
   (ambiguity #377 (a)) */
SELECT f.fact, f.review FROM @this_model f
WHERE (f.kind <> 'administrative' AND f.process IN (SELECT r.process FROM dims.ref_review r)
       AND (f.review IS NULL OR f.review NOT IN (SELECT r.review FROM dims.ref_review r WHERE r.process = f.process)))
   OR (f.review IS NOT NULL AND f.process NOT IN (SELECT r.process FROM dims.ref_review r))
   OR (f.kind = 'administrative' AND f.review IS NOT NULL);

AUDIT (name fact_no_plan_known);
/* blocking: a fact said to be held by no plan that the list does not have, or one that is not standing — a calculated fact is
   worked in each plan (ambiguity #386 (e)). That its tied figures carry no plan is asked after the run (macros/facts.py) */
SELECT fact FROM @this_model WHERE NOT no_plan_listed_known OR (no_plan AND kind <> 'standing');

AUDIT (name fact_act_known);
/* blocking: an act on a fact the plan does not have, or an act that is none the workflow knows — push, so far (ambiguity #377 (b));
   an act carrying no plan on a fact each plan holds its own of (ambiguity #386 (e)), or made in another process (#424 (c)); an
   act made in a process the list does not have */
SELECT act_id, fact, act FROM @this_model WHERE NOT fact_known OR act NOT IN ('push') OR (version_id = '' AND NOT (fact_no_plan AND own_process))
   OR NOT COALESCE(process_known, FALSE);

AUDIT (name review_act_known);
/* blocking: a review closed or reopened by an act that is neither (ambiguity #377 (f)) */
SELECT version_id, review FROM @this_model WHERE act_unknown;

AUDIT (name delegation_limit_known);
/* blocking: a limit held on a fact the register does not declare, or on one with no reading in money; a review's limit below
   its owner's (ambiguity #383 (a), (d)) */
SELECT fact FROM @this_model WHERE NOT fact_known OR review_up_to < owner_up_to;

AUDIT (name material_in_one_master);
/* blocking: a material code both masters hold — the finished goods' and the inputs' (ambiguity #408 (d)) */
SELECT material_code, master FROM @this_model WHERE NOT one_master;

AUDIT (name bill_line_known);
/* blocking: a bill's parent or component the material master does not hold, or a material that is, followed through the bills
   at a plant, a component of itself (ambiguity #411 (b)) */
SELECT plant_code, bill_code, parent_material, component_material FROM @this_model WHERE NOT materials_known OR NOT acyclic;

AUDIT (name fact_pnl_line_known);
/* blocking: a fact placed on a line of the statement the register of lines does not have (ambiguity #410 (b)) */
SELECT fact, pnl_line FROM @this_model WHERE NOT pnl_line_known;

AUDIT (name revenue_says_which);
/* blocking: a figure named Revenue alone, which is two figures — gross and net (ambiguity #461 (f)): no fact, no section of the
   statement and no measure of a grid is. `named` is the column that holds the figure's name. */
SELECT @named AS figure FROM @this_model WHERE LOWER(TRIM(@named)) = 'revenue';

AUDIT (name review_page_known);
/* blocking: a page naming a process, a review, a level, a condition fact or a commentary fact the registers do not have; a page
   of no review in a process that has them, or of another process than its review's (ambiguity #472 (c)); a commentary fact on a
   page read whole or of no review, not held at its page's cut alone, of another review than its page's, or named by two pages; a condition fact
   not held by the cut alone, or held in each plan, or a condition without its value; a commentary fact whose owner is held
   below the cut, or that has no owner (ambiguity #409 (h)) */
SELECT page FROM @this_model
WHERE NOT (process_known AND review_known AND cut_known AND condition_known AND commentary_known AND commentary_at_cut AND commentary_review AND commentary_once
           AND condition_by_cut AND condition_whole AND owner_at_cut);

AUDIT (name dimension_name_known);
/* blocking: a name set on a dimension or a level the list does not hold, a name carrying a colon, a multiplication sign or a
   bracket — the grain's words are read by them — or a name another dimension has, or another level of the same dimension
   (ambiguity #414 (d)); or a dimension or level named with the word or the name of a level of another dimension (#420 (δ)) */
WITH a AS (SELECT dimension::TEXT AS dimension, COALESCE(level::TEXT, '') AS level, COALESCE(name::TEXT, '') AS name FROM bronze.reg_dimension_name
           QUALIFY ROW_NUMBER() OVER (PARTITION BY dimension::TEXT, COALESCE(level::TEXT, '') ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1)
SELECT dimension, level, name FROM a
WHERE (level = '' AND dimension NOT IN (SELECT dimension FROM @this_model))
   OR (level <> '' AND (dimension, level) NOT IN (SELECT (dimension, level) FROM @this_model))
   OR regexp_matches(name, '[:×()\[\]]')
UNION ALL
SELECT DISTINCT x.dimension, '', x.dimension_name FROM @this_model x JOIN @this_model y ON y.dimension <> x.dimension AND lower(y.dimension_name) = lower(x.dimension_name)
UNION ALL
SELECT x.dimension, x.level, x.level_name FROM @this_model x JOIN @this_model y ON y.dimension = x.dimension AND y.level <> x.level AND lower(y.level_name) = lower(x.level_name)
UNION ALL
-- nor the word or the name of a level of another dimension (ambiguity #420 (δ)): a grain would read 'account × account'
SELECT x.dimension, x.level, x.level_name FROM @this_model x JOIN @this_model y ON y.dimension <> x.dimension
   AND (lower(y.level_name) = lower(x.level_name) OR lower(y.level) = lower(x.level_name))
UNION ALL
SELECT DISTINCT x.dimension, '', x.dimension_name FROM @this_model x JOIN @this_model y ON y.dimension <> x.dimension
   AND (lower(y.level_name) = lower(x.dimension_name) OR lower(y.level) = lower(x.dimension_name));

AUDIT (name fact_spread_known);
/* blocking: a spread of a no member on a fact or a part the registers do not hold, a share outside nothing to the whole, shares
   under one parent adding to more than the whole, or a member twice in one act (ambiguity #417 (c)) */
SELECT fact, version_id, dimension, level, parent, member FROM @this_model f
WHERE NOT part_known OR NOT share_known OR NOT shares_within
   OR (SELECT COUNT(*) FROM @this_model x WHERE x.fact = f.fact AND x.version_id = f.version_id AND x.dimension = f.dimension AND x.level = f.level
       AND x.parent = f.parent AND x.member = f.member) > 1;

AUDIT (name fact_written_spread_known);
/* blocking: a fact said to be held at a level beneath the one it is entered at (ambiguity #418 (b)) where no structure the build
   holds takes that level up to the level entered — a spread with nothing to spread from; or a level held at said without the
   column that carries it and the rule that spreads it; or a fact said to be set at the level held that has none (ambiguity #457 (c)) */
SELECT fact, dimension, level, held_level FROM @this_model
WHERE NOT held_beneath
   OR (set_at_held AND held_level IS NULL)
   OR ((held_level IS NOT NULL OR held_column IS NOT NULL OR spread_by IS NOT NULL)
       AND (held_level IS NULL OR held_column IS NULL OR spread_by IS NULL OR role IS NOT NULL));

AUDIT (name dimension_meaning_said);
/* blocking: a dimension or a level with no sentence of what a member of it is (ambiguity #419 (c)) — a dimension that cannot
   say what it means is not ready to be listed */
SELECT dimension, level FROM @this_model WHERE says IS NULL OR trim(says) = '' OR dimension_says IS NULL OR trim(dimension_says) = '';

AUDIT (name attribute_known);
/* blocking: an attribute of a level the register of dimensions does not hold, one named as a level of its own dimension — a
   reader of the levels would take it for one — or one with no sentence of meaning (ambiguity #419 (a), (b)) */
SELECT dimension, level, attribute FROM @this_model WHERE NOT level_known OR named_as_level OR says IS NULL OR trim(says) = '';

AUDIT (name behaviour_known);
/* blocking: a behaviour of a dimension, level or attribute the registers do not hold; a kept that is neither refused nor done,
   or one said without what keeps it, or the other way round; a sentence empty (ambiguity #419 (d)). That what keeps it is
   there is asked after the run (macros/behaviours.py) */
SELECT ord, dimension, level FROM @this_model
WHERE NOT known OR (kept IS NULL) <> (kept_by IS NULL) OR kept NOT IN ('refused', 'done') OR says IS NULL OR trim(says) = '';

AUDIT (name profit_definition_known);
/* blocking: a definition of profit taking in no line, or a line the plan does not hold; a name another definition has; once
   any is declared, other than exactly one steered by, or one named steered by that is not declared (ambiguity #425 (a), (b)) */
SELECT definition, statement_line FROM @this_model
WHERE statement_line IS NULL OR NOT line_known OR NOT name_unique OR NOT steer_declared
   OR (SELECT COUNT(DISTINCT definition) FROM @this_model WHERE steered) <> 1;

AUDIT (name gap_amount_line_known);
/* blocking: an amount a gap is figured in standing on a line the plan does not hold (ambiguity #425 (c)) */
SELECT amount, part, statement_line FROM @this_model WHERE NOT line_known;

AUDIT (name profit_steered_not_coarse);
/* blocking: the profit steered by cutting an amount the plan holds as one figure — it takes in some of its lines and not
   others (ambiguity #425 (d)). Name another, or let the definition take in all of the amount's lines or none */
SELECT definition, amount, part FROM @this_model WHERE steered AND reading = 'too coarse';

AUDIT (name agent_known);
/* blocking: a principal listed as an agent twice, or with no name (ambiguity #426 (a)); a model named with an effort the
   provider does not have, a ceiling not above nothing, or no price to count its calls at (ambiguity #434 (a)); a share of demand
   to read either side of plan that is not above nothing and below the whole (ambiguity #438 (g)) */
SELECT principal FROM @this_model WHERE n_listed > 1 OR agent_name IS NULL OR COALESCE(demand_share, 0) <= 0 OR demand_share >= 1
   OR (model IS NOT NULL AND (COALESCE(effort, '') NOT IN ('low', 'medium', 'high', 'xhigh', 'max')
       OR COALESCE(most_responses, 0) < 1 OR COALESCE(most_acts, 0) < 1 OR COALESCE(most_minutes, 0) <= 0 OR COALESCE(most_cost, 0) <= 0
       OR cost_currency IS NULL OR price_in_per_million IS NULL OR price_out_per_million IS NULL));

AUDIT (name agent_setting_known);
/* blocking: a setting on an act the workflow does not have, one neither yes nor no, or an act of the workflow with none
   (ambiguity #426 (c)) */
SELECT act FROM @this_model WHERE NOT act_known OR NOT COALESCE(said, FALSE);

AUDIT (name whose_known);
/* blocking: a thing said twice or with no sentence, of a kind that is none of the nine, or whose it is in a word other than the
   model's or the business's; a business's thing with no word for how it is set, or a model's with one or with an entry; a thing set
   on a page with no entry; an entry the library of facts or the rights do not hold; a set-up entry of the library that no thing
   names (ambiguity #427 (d)). The registers and the pages are asked after the run (macros/behaviours.py) */
WITH e AS (SELECT thing, UNNEST(string_split(entry, ';')) AS entry FROM @this_model WHERE entry IS NOT NULL)
SELECT thing, 'the row' AS what FROM @this_model
WHERE says IS NULL OR trim(says) = '' OR whose NOT IN ('model', 'business') OR (whose = 'model') <> (how IS NULL)
   OR (whose = 'model' AND entry IS NOT NULL) OR how NOT IN ('page', 'supplied', 'loaded') OR (how = 'page' AND entry IS NULL)
   OR held_in IS NULL OR kind NOT IN ('Dimensions', 'Facts', 'The graph', 'Rules', 'Roles', 'Workflow', 'Change log', 'Manifestations', 'Integrations')
UNION ALL
SELECT thing, 'said twice' FROM @this_model GROUP BY thing HAVING COUNT(*) > 1
UNION ALL
SELECT thing, entry FROM e
WHERE NOT ((starts_with(entry, 'fact:') AND substr(entry, 6) IN (SELECT fact FROM dims.ref_fact))
        OR (starts_with(entry, 'right:') AND substr(entry, 7) IN (SELECT verb FROM dims.ref_verb)))
UNION ALL
SELECT fact, 'a set-up entry no thing names' FROM dims.ref_fact WHERE category = 'set_up' AND 'fact:' || fact NOT IN (SELECT entry FROM e);

AUDIT (name must_respect_known);
/* blocking: what a choice must respect said of a thing the list does not hold or that is the model's; a sentence of its own beside
   a behaviour named, or neither; opening words that begin no behaviour of a dimension, or more than one; a kept other than refused,
   or one said without what keeps it, or the other way round (ambiguity #427 (c)) */
SELECT ord, thing FROM @this_model
WHERE NOT of_the_business OR own_sentence = (behaviour IS NOT NULL) OR (behaviour IS NOT NULL AND behaviours <> 1)
   OR says IS NULL OR trim(says) = '' OR (kept IS NULL) <> (kept_by IS NULL) OR kept <> 'refused';

AUDIT (name response_guide_known);
/* blocking: a statement of the guide for a response with no words, or acted on and never added (ambiguity #440 (b)) */
SELECT process, statement_id FROM @this_model WHERE NOT statement_known;

AUDIT (name strategy_statement_known);
/* blocking: a statement of the business's strategy with no words, or acted on and never added (ambiguity #456 (a)) */
SELECT statement_id FROM @this_model WHERE NOT statement_known;

AUDIT (name strategy_cell_known);
/* blocking: a cell of the business's priority naming a channel, a sub-channel or a category that no member has, or a priority
   other than share or margin (ambiguity #456 (b)) */
SELECT channel, sub_channel, category_code FROM @this_model
WHERE NOT channel_known OR NOT sub_channel_known OR NOT category_known OR priority NOT IN ('share', 'margin');
