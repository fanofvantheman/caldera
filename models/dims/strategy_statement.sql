/* The business's strategy, its statements (ambiguity #456 (a)): short statements in its own words — a set-up entry of
   integrated business planning, *Strategy: statements* (dims.ref_fact `strategy_statements`), prepared by the business
   review, held as a register of acts (plan/reg_strategy_statement), none rewritten: a statement added (`add`, at a position),
   reworded (`reword`), withdrawn with why (`withdraw`), or moved (`order`, to a position). The latest wording stands; a
   statement withdrawn stands no more; its place is its latest position, and the place means nothing but the order the
   statements are read in (#456 (g)). Its version is its last act. Read by an agent with the cells of the gaps it was asked
   from; nothing is refused by it. Refused (strategy_statement_known): a statement with no words; an act on a statement never
   added. */
MODEL (name dims.strategy_statement, kind FULL, grain (statement_id), audits (strategy_statement_known));
WITH acts AS (
  SELECT act_id::TEXT AS act_id, act::TEXT AS act, statement_id::TEXT AS statement_id, NULLIF(trim(statement::TEXT), '') AS statement,
         position::INTEGER AS position, set_by::TEXT AS set_by, set_at::TEXT AS set_at, source_file, file_row_number
  FROM bronze.reg_strategy_statement WHERE NULLIF(statement_id::TEXT, '') IS NOT NULL
),
worded AS (SELECT * FROM acts WHERE act IN ('add', 'reword') QUALIFY ROW_NUMBER() OVER (PARTITION BY statement_id ORDER BY set_at DESC, source_file DESC, file_row_number DESC) = 1),
placed AS (SELECT * FROM acts WHERE act IN ('add', 'order') AND position IS NOT NULL QUALIFY ROW_NUMBER() OVER (PARTITION BY statement_id ORDER BY set_at DESC, source_file DESC, file_row_number DESC) = 1),
gone AS (SELECT DISTINCT statement_id FROM acts WHERE act = 'withdraw'),
added AS (SELECT statement_id, MIN(set_at) AS added_at FROM acts WHERE act = 'add' GROUP BY 1),
last AS (SELECT MAX(set_at) AS version_at, arg_max(act_id, set_at) AS version_act FROM acts)
SELECT w.statement_id, w.statement,
       ROW_NUMBER() OVER (ORDER BY p.position, p.set_at DESC, a.added_at) AS ord,
       w.set_by AS worded_by, w.set_at AS worded_at, a.added_at, l.version_at, l.version_act,
       w.statement IS NOT NULL AND a.added_at IS NOT NULL AS statement_known
FROM worded w LEFT JOIN placed p USING (statement_id) LEFT JOIN added a USING (statement_id) CROSS JOIN last l
WHERE w.statement_id NOT IN (SELECT statement_id FROM gone)
