/* The plans the planning processes keep (ambiguity #398; DEC-20261218-01 point 2: "one plan is the explicit owner of a
   number"): a row a plan — the IBP plan, and financial planning's two, the forecast and the budget (CH: "Finance takes
   demand from IBP for budget. It's really the same relationship for forecast."). A plan here is not a version: a
   version is one issue of a plan.
     process        the planning process that keeps it (dims.ref_process): its role types own the plan's cells, and its
                    review answers for them
     version_kind   the kind of version that is an issue of it (dims.ref_version_kind)
     read_against   the plan it is read against — the gap is between the two — as a version names its reference
                    (dims.ctl_version.reference_version)
   It is the one list that ties the processes to the kinds of plan. Each fact in each plan — how the plan comes by it,
   at what grain, who owns it there, what it is taken from — is dims.fact_in_plan. The rows are the build's: the plans
   this business keeps, which a business would set. Refused: a process or a kind the build does not have; a plan read
   against one that is not in the list, or against itself. */
MODEL (name dims.ref_process_plan, kind FULL, grain (plan), audits (process_plan_known));
WITH t AS (SELECT * FROM (VALUES
  ('ibp',      'IBP',      1, 'ibp',       'latest_view',   'budget'),
  ('forecast', 'Forecast', 2, 'financial', 'latest_view',   'budget'),
  ('budget',   'Budget',   3, 'financial', 'business_plan', NULL)
) AS t (plan, plan_name, ord, process, version_kind, read_against))
SELECT t.plan, t.plan_name, t.ord, t.process, t.version_kind, t.read_against::TEXT AS read_against, a.plan_name AS read_against_name,
       t.process IN (SELECT process FROM dims.ref_process) AS process_known,
       t.version_kind IN (SELECT version_kind FROM dims.ref_version_kind) AS kind_known,
       t.read_against IS NULL OR (a.plan IS NOT NULL AND a.plan <> t.plan) AS against_known
FROM t LEFT JOIN t a ON a.plan = t.read_against
