/* The planning processes (DEC-20261124-08 point 1): each a planning process with a review cycle of its own. A short
   declared list. The process is set on a planning fact and on a role type; everything else in the role architecture
   inherits it. Each names the entry in the fact register whose owner sets up its planning roles
   (`setup_fact`; ambiguity #324). */
MODEL (name dims.ref_process, kind FULL, grain (process));
SELECT * FROM (VALUES
  ('ibp',       'Integrated business planning', 1, 'ibp_roles_setup'),
  ('financial', 'Financial planning',           2, 'financial_roles_setup')
) AS t (process, process_name, ord, setup_fact)
