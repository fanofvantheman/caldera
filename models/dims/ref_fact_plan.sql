/* How a plan comes by a fact, where it is not the plan that owns the number (DEC-20261218-01; ambiguity #395 (c), #398):
   a row a fact and plan (dims.ref_process_plan).
     taken      loaded from the plan named in `taken_from`, before anything is done to it — and then either adjusted
                there (`adjusted`: the plan keeps a part of its own, and its total is the original plus the adjustment)
                or used whole. A fact whose members add is taken at a coarser grain as a total; a rate, whose members
                do not, as a ratio — the value over the quantity of a fact it values, named in `weighted_by`
                (ambiguity #396 (c), (d)): a price by brand is the revenue over the cases
     worked     calculated there by the one rule, from what that plan holds: a worked fact is never loaded
     allocated  a finer reading of a number owned coarser, worked from the amount and a basis — `basis_fact`, a fact with
                an owner of its own; it adds back to the amount and takes no adjustment
   In a plan of the process that owns the number a fact has no row: there it is the source, or worked where it is a step
   or an outcome — unless that plan takes it from another plan of the same process, which is a row (the standard is the
   budget's, and the forecast takes it), or says the other of the two (ambiguity #424 (b)): *source* where the fact's
   category would have it worked — revenue typed in a budget — or *worked* where it would have it entered. The fact's
   category (dims.ref_fact) is what it is in a plan of its own process that says nothing else. No row in a plan of another process: that plan does not hold the fact — though
   its figures may rest on it, which is worked out and not declared (dims.fact_in_plan). The grain a plan takes a fact
   at, where it is not the owner's, is dims.ref_fact_plan_dimension. The rows are the build's: how the plans are joined in
   this build, which a business would set. Refused: a fact or a plan the build does not have; an entry that is set-up; a
   word that is none of these; in a plan of the fact's own process, anything but taken, source or worked; a taken fact that does not
   say whether it is adjusted or what it is taken from, or anything else that does; a fact taken from the plan itself or
   from one not in the list; an allocation naming no basis, or a basis the register does not declare; a weight named for
   a fact not taken, or one the register does not declare, or one this fact does not value. */
MODEL (name dims.ref_fact_plan, kind FULL, grain (fact, plan), depends_on (dims.ref_fact_relation), audits (fact_plan_row_known));
SELECT t.fact, t.plan, t.comes_by, t.adjusted::BOOLEAN AS adjusted, t.taken_from::TEXT AS taken_from, t.basis_fact::TEXT AS basis_fact, t.weighted_by::TEXT AS weighted_by,
       t.weighted_by IS NULL OR (t.weighted_by, t.fact) IN (SELECT (fact, other_fact) FROM dims.ref_fact_relation WHERE relation = 'valued_at') AS weight_valued,
       f.fact IS NOT NULL AS fact_known, p.plan IS NOT NULL AS plan_known, p.process, f.process AS owning_process, p.process = f.process AS own_process, f.kind,
       t.taken_from IS NULL OR t.taken_from IN (SELECT plan FROM dims.ref_process_plan) AS from_known,
       t.basis_fact IS NULL OR t.basis_fact IN (SELECT fact FROM dims.ref_fact) AS basis_known
FROM (VALUES
  -- CH's case (DEC-20261218-01): volume and price are the IBP plan's, and the two figures financial planning types over the
  -- demand plan (plan.finance_edit; ambiguity #396 (a), (b)) — in the budget as in the forecast (CH: "Finance takes demand
  -- from IBP for budget. It's really the same relationship for forecast."); revenue is worked in each
  ('demand_forecast',          'forecast', 'taken',  TRUE,  'ibp',    NULL, NULL),
  ('demand_forecast',          'budget',   'taken',  TRUE,  'ibp',    NULL, NULL),
  ('sales_prices',             'forecast', 'taken',  TRUE,  'ibp',    NULL, 'demand_forecast'),
  ('sales_prices',             'budget',   'taken',  TRUE,  'ibp',    NULL, 'demand_forecast'),
  -- no net price in any plan (CH, 2027-01-01; ambiguity #462 (e)): what promotional funding and terms take are taken beside the list price, each
  -- adjusted there as a figure of its own
  ('terms_on_list',             'forecast', 'taken',  TRUE,  'ibp',    NULL, NULL),
  ('terms_on_invoice',          'forecast', 'taken',  TRUE,  'ibp',    NULL, NULL),
  ('terms_as_amounts',          'forecast', 'taken',  TRUE,  'ibp',    NULL, NULL),
  ('terms_on_list',             'budget',   'taken',  TRUE,  'ibp',    NULL, NULL),
  ('terms_on_invoice',          'budget',   'taken',  TRUE,  'ibp',    NULL, NULL),
  ('terms_as_amounts',          'budget',   'taken',  TRUE,  'ibp',    NULL, NULL),
  ('promo_volume',              'forecast', 'taken',  TRUE,  'ibp',    NULL, NULL),
  ('promo_funding_per_case',    'forecast', 'taken',  TRUE,  'ibp',    NULL, NULL),
  ('promo_funding_amounts',     'forecast', 'taken',  TRUE,  'ibp',    NULL, NULL),
  ('promo_volume',              'budget',   'taken',  TRUE,  'ibp',    NULL, NULL),
  ('promo_funding_per_case',    'budget',   'taken',  TRUE,  'ibp',    NULL, NULL),
  ('promo_funding_amounts',     'budget',   'taken',  TRUE,  'ibp',    NULL, NULL),
  ('revenue',                  'ibp',      'worked', NULL,  NULL,     NULL, NULL),
  ('gross_revenue',            'ibp',      'worked', NULL,  NULL,     NULL, NULL),
  ('revenue',                  'forecast', 'worked', NULL,  NULL,     NULL, NULL),
  ('revenue',                  'budget',   'worked', NULL,  NULL,     NULL, NULL),
  ('gross_revenue',            'forecast', 'worked', NULL,  NULL,     NULL, NULL),
  ('gross_revenue',            'budget',   'worked', NULL,  NULL,     NULL, NULL),
  -- finance takes the purchases exactly as given, the sources summed (DEC-20261116-04 point 5)
  ('purchases_under_contract', 'forecast', 'taken',  FALSE, 'ibp',    NULL, NULL),
  ('purchases_under_contract', 'budget',   'taken',  FALSE, 'ibp',    NULL, NULL),
  ('purchases_open_market',    'forecast', 'taken',  FALSE, 'ibp',    NULL, NULL),
  ('purchases_open_market',    'budget',   'taken',  FALSE, 'ibp',    NULL, NULL),
  -- what a case is expected to cost is set on the business plan of the year and read by every plan of the year (ambiguity
  -- #371; DEC-20261116-02): the budget's number, taken whole by the forecast and by the IBP plan
  ('standard_cost',            'forecast', 'taken',  FALSE, 'budget', NULL, NULL),
  ('standard_cost',            'ibp',      'taken',  FALSE, 'budget', NULL, NULL),
  -- the bills the standard and the planned cost are rolled up through
  ('bills_of_materials',       'forecast', 'taken',  FALSE, 'ibp',    NULL, NULL),
  ('bills_of_materials',       'budget',   'taken',  FALSE, 'ibp',    NULL, NULL)
) AS t (fact, plan, comes_by, adjusted, taken_from, basis_fact, weighted_by)
LEFT JOIN dims.ref_fact f ON f.fact = t.fact
LEFT JOIN dims.ref_process_plan p ON p.plan = t.plan
