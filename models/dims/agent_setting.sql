/* Whether an agent may do an act (ambiguity #426 (c); plan_workflow.md, CH 2026-12-15: a setting on the act): a row for each act of
   the workflow the build has — pushing a fact, closing a review, reopening one, sending a request to the ERP — the same in every
   role (CH, 2026-12-26). The latest setting on an act stands. As first set, and supplied with the story: push yes, the other three
   no. Proposing is not an act of the build yet; entering a fact in a plan of one's own has no setting — what an agent may enter is
   what its role prepares. No page sets it yet. Refused (agent_setting_known): an act the workflow does not have, a setting
   neither yes nor no, or an act of the four with none. */
MODEL (name dims.agent_setting, kind FULL, grain (act), audits (agent_setting_known));
WITH s AS (
  SELECT act::TEXT AS act, LOWER(COALESCE(may::TEXT, '')) AS may_said, set_by::TEXT AS set_by, set_on::TEXT AS set_on
  FROM bronze.reg_agent_setting
  QUALIFY ROW_NUMBER() OVER (PARTITION BY act::TEXT ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1
),
w (act, ord) AS (VALUES ('push', 1), ('close', 2), ('reopen', 3), ('send', 4))
SELECT COALESCE(s.act, w.act) AS act, s.may_said IN ('true', 'yes', '1') AS may, s.may_said, s.set_by, s.set_on, w.ord,
       w.act IS NOT NULL AS act_known, s.may_said IN ('true', 'yes', '1', 'false', 'no', '0') AS said
FROM s FULL JOIN w ON w.act = s.act
