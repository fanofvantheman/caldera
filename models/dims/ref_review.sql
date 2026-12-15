/* The review stages of each planning process (ambiguity #377 (a)): the build's short list. A review names its process, its
   order, and the review it rests on — closed only once that one is closed, and reopened with it. Integrated business
   planning reviews demand, then supply, then reconciles them, then holds the management review; financial planning has one,
   finance's review. A fact of the plan names the review it belongs to (dims.ref_fact.review). The reconciliation and the
   management review hold no declared fact yet and close on the reviews before them. */
MODEL (name dims.ref_review, kind FULL, grain (review), audits (review_rests_known));
SELECT t.*, t.process IN (SELECT process FROM dims.ref_process) AS process_known
FROM (VALUES
  ('demand',         'Demand review',             'ibp',       1, NULL),
  ('supply',         'Supply review',             'ibp',       2, 'demand'),
  ('reconciliation', 'Integrated reconciliation', 'ibp',       3, 'supply'),
  ('management',     'Management business review', 'ibp',     4, 'reconciliation'),
  ('finance',        'Finance review',            'financial', 1, NULL)
) AS t (review, review_name, process, ord, rests_on)
