/* The business's guide for a response (ambiguity #440 (b)): short statements in plain words, in an order, no weights — a set-up
   entry of integrated business planning, *Guide for a response* (dims.ref_fact `ibp_response_guide`), held as a register of
   acts (plan/reg_response_guide), none rewritten: a statement added (`add`, at a position), reworded (`reword`), withdrawn
   (`withdraw`), or moved (`order`, to a position). The latest wording of a statement stands; a statement withdrawn stands no
   more; its place is its latest position, the later act first where two ask for the same. Acts are asked of who prepares the
   entry, recorded with who and when. The guide's version is its last act (`version_at`, `version_act`). It is read by an
   agent, held loosely: nothing is refused by it. Refused (response_guide_known): a statement with no words; an act on a
   statement never added. */
MODEL (name dims.response_guide, kind FULL, grain (process, statement_id), audits (response_guide_known));
WITH acts AS (
  SELECT act_id::TEXT AS act_id, act::TEXT AS act, process::TEXT AS process, statement_id::TEXT AS statement_id,
         NULLIF(trim(statement::TEXT), '') AS statement, position::INTEGER AS position, set_by::TEXT AS set_by, set_at::TEXT AS set_at,
         source_file, file_row_number
  FROM bronze.reg_response_guide WHERE NULLIF(statement_id::TEXT, '') IS NOT NULL
),
worded AS (SELECT * FROM acts WHERE act IN ('add', 'reword') QUALIFY ROW_NUMBER() OVER (PARTITION BY process, statement_id ORDER BY set_at DESC, source_file DESC, file_row_number DESC) = 1),
placed AS (SELECT * FROM acts WHERE act IN ('add', 'order') AND position IS NOT NULL QUALIFY ROW_NUMBER() OVER (PARTITION BY process, statement_id ORDER BY set_at DESC, source_file DESC, file_row_number DESC) = 1),
gone AS (SELECT DISTINCT process, statement_id FROM acts WHERE act = 'withdraw'),
added AS (SELECT process, statement_id, MIN(set_at) AS added_at FROM acts WHERE act = 'add' GROUP BY 1, 2),
last AS (SELECT process, MAX(set_at) AS version_at, arg_max(act_id, set_at) AS version_act FROM acts GROUP BY 1)
SELECT w.process, w.statement_id, w.statement,
       ROW_NUMBER() OVER (PARTITION BY w.process ORDER BY p.position, p.set_at DESC, a.added_at) AS ord,
       w.set_by AS worded_by, w.set_at AS worded_at, a.added_at, l.version_at, l.version_act,
       w.statement IS NOT NULL AND a.added_at IS NOT NULL AS statement_known
FROM worded w LEFT JOIN placed p USING (process, statement_id) LEFT JOIN added a USING (process, statement_id) JOIN last l USING (process)
WHERE (w.process, w.statement_id) NOT IN (SELECT process, statement_id FROM gone)
