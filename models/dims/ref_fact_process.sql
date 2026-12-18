/* How a planning process other than the one that owns the number comes by a fact (DEC-20261218-01; ambiguity #395 (c)):
   a row a fact and process.
     taken      loaded from the process that owns the number, before anything is done to it — and then either adjusted
                there (`adjusted`: the process keeps a part of its own, and its total is the original plus the adjustment)
                or used whole
     worked     calculated there by the one rule, from what that process holds: a worked fact is never loaded
     allocated  a finer reading of a number owned coarser, worked from the amount and a basis — `basis_fact`, a fact with
                an owner of its own; it adds back to the amount and takes no adjustment
   In the process that owns the number a fact has no row: there it is the source, or worked where it is a step or an
   outcome. No row in another process: that process does not hold the fact — though its figures may rest on it, which is
   worked out and not declared (dims.fact_in_process). The grain a process takes a fact at, where it is not the owner's,
   is dims.ref_fact_process_dimension. The rows are the build's: how the two processes are joined in this build, which a
   business would set. Refused: a fact or a process the plan does not have; the fact's own process; an entry that is
   set-up; a word that is none of the three; a taken fact that does not say whether it is adjusted, or anything else that
   does; an allocation naming no basis, or a basis the register does not declare. */
MODEL (name dims.ref_fact_process, kind FULL, grain (fact, process), audits (fact_process_row_known));
SELECT t.fact, t.process, t.comes_by, t.adjusted::BOOLEAN AS adjusted, t.basis_fact::TEXT AS basis_fact, f.fact IS NOT NULL AS fact_known, t.process IN (SELECT process FROM dims.ref_process) AS process_known,
       f.process AS owning_process, f.kind,
       t.basis_fact IS NULL OR t.basis_fact IN (SELECT fact FROM dims.ref_fact) AS basis_known
FROM (VALUES
  -- CH's case (DEC-20261218-01): volume is integrated business planning's, the price financial planning's, revenue worked in both
  ('demand_forecast',          'financial', 'taken',  TRUE,  NULL),
  ('sales_prices',             'ibp',       'taken',  FALSE, NULL),
  ('revenue',                  'ibp',       'worked', NULL,  NULL),
  -- finance takes the purchases exactly as given, the sources summed (DEC-20261116-04 point 5)
  ('purchases_under_contract', 'financial', 'taken',  FALSE, NULL),
  ('purchases_open_market',    'financial', 'taken',  FALSE, NULL),
  -- what a case is expected to cost, read by every plan of the year (ambiguity #371); the bills the standard is rolled up through
  ('standard_cost',            'ibp',       'taken',  FALSE, NULL),
  ('bills_of_materials',       'financial', 'taken',  FALSE, NULL)
) AS t (fact, process, comes_by, adjusted, basis_fact)
LEFT JOIN dims.ref_fact f ON f.fact = t.fact
