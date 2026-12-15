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

AUDIT (name planning_entitlement_one_process);
/* blocking: an entitlement across a process boundary — a fact of one planning process and a role type of another (DEC-20261124-08 point 5) */
SELECT fact, type_code, process, type_process FROM @this_model WHERE fact_known AND type_known AND process IS DISTINCT FROM type_process;

AUDIT (name fact_process_known);
/* blocking: a planning fact of no process, or of one the list does not have */
SELECT fact, process FROM @this_model WHERE process IS NULL OR NOT process_known;

AUDIT (name fact_shape_known);
/* blocking: a fact the second list leaves out, one said to be something a fact cannot be, one valued in a measure the
   list of measures does not have, or a kind of gap on a fact that is not an outcome (ambiguity #351) */
SELECT fact FROM @this_model
WHERE NOT shaped OR NOT valued_known OR says IS NULL
   OR (fact_role IS NOT NULL AND fact_role NOT IN ('outcome', 'managed', 'step', 'given', 'set_up'))
   OR (gap_kind IS NOT NULL AND fact_role <> 'outcome');

AUDIT (name planning_type_process_known);
/* blocking: a role type of a process the list does not have */
SELECT type_code, process FROM @this_model WHERE NOT process_known;

AUDIT (name planning_type_domain_known);
/* blocking: a role type of a domain its planning process does not list */
SELECT type_code, process, domain FROM @this_model WHERE NOT domain_known;

AUDIT (name response_fact_known);
/* blocking: a response to a gap entering a fact the register does not declare (ambiguity #343 (m)) */
SELECT response, fact FROM @this_model WHERE NOT fact_known;

AUDIT (name fact_figure_there);
/* blocking: a reading that is neither physical nor financial, or one said twice of a fact (ambiguity #373 (a)). That the table
   and the columns named are there is asked after the run, when every table is (macros/facts.py) */
SELECT fact, reading FROM @this_model f
WHERE reading NOT IN ('physical', 'financial')
   OR (SELECT COUNT(*) FROM @this_model x WHERE x.fact = f.fact AND x.reading = f.reading) > 1;

AUDIT (name fact_dimension_known);
/* blocking: a fact held by a dimension or level the build's list does not hold, or members that combine in a way that is
   none of the three (ambiguity #373 (c)). That a column named is in the fact's figures is asked after the run (macros/facts.py) */
SELECT fact, dimension, level, column_name FROM @this_model WHERE NOT dimension_known OR combine NOT IN ('add', 'overlap', 'balance');

AUDIT (name fact_registers_known);
/* blocking: a figure, a dimension or a relation of a fact the list does not have (ambiguity #373) */
SELECT fact FROM dims.ref_fact_figure WHERE fact NOT IN (SELECT fact FROM @this_model)
UNION ALL SELECT fact FROM dims.ref_fact_dimension WHERE fact NOT IN (SELECT fact FROM @this_model);
