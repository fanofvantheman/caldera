/* The stages of a planning process, a row a stage with the review that ends it (DEC-20270102-02; ambiguity #468, revising #377
   (a)): closing the review is what ends the stage, and there is no sign-off beside it. A review names its process, its order,
   and the review it rests on — closed only once that one is closed, and reopened with it. Integrated business planning has
   five: innovation, demand, supply, reconciliation, business review. Financial planning has none: what is saved in it stands
   until the plan is closed. A fact of the plan names the review it belongs to (dims.ref_fact.review). Innovation, the
   reconciliation and the business review hold no declared fact yet and close on the reviews before them. */
MODEL (name dims.ref_review, kind FULL, grain (review), audits (review_rests_known));
SELECT t.*, t.process IN (SELECT process FROM dims.ref_process) AS process_known
FROM (VALUES
  ('innovation',     'Innovation',      'Innovation review',          'ibp', 1, NULL),
  ('demand',         'Demand',          'Demand review',              'ibp', 2, 'innovation'),
  ('supply',         'Supply',          'Supply review',              'ibp', 3, 'demand'),
  ('reconciliation', 'Reconciliation',  'Integrated reconciliation',  'ibp', 4, 'supply'),
  ('management',     'Business review', 'Management business review', 'ibp', 5, 'reconciliation')
) AS t (review, stage_name, review_name, process, ord, rests_on)
