/* The planning processes (DEC-20261124-08 point 1): each a planning process with a review cycle of its own. A short
   declared list. The process is set on a planning fact and on a role type; everything else in the role architecture
   inherits it. Each names the entry in the fact register whose owner sets up its planning roles
   (`setup_fact`; ambiguity #324), and the two entries whose owners close a review of the process and reopen one
   (`close_fact`, `reopen_fact`; ambiguity #377 (g)) — one of each a process, not one a review; none where the
   process has no review (ambiguity #468 (f)). Three more are on its main plan whole (ambiguity #469 (c)): who forks it, who goes
   back from a fork, and who closes it into Base (`fork_fact`, `back_fact`, `final_fact`); none where the process has not been
   given them. */
MODEL (name dims.ref_process, kind FULL, grain (process));
SELECT * FROM (VALUES
  ('ibp',       'Integrated business planning', 1, 'ibp_roles_setup',       'ibp_review_close', 'ibp_review_reopen', 'ibp_plan_fork', 'ibp_plan_back', 'ibp_plan_final'),
  ('financial', 'Financial planning',           2, 'financial_roles_setup', NULL, NULL, NULL, NULL, NULL)
) AS t (process, process_name, ord, setup_fact, close_fact, reopen_fact, fork_fact, back_fact, final_fact)
