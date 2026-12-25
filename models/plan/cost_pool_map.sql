/* The map in force: every rule of cost centre × account, as set and changed on the map's page — the latest act per key stands,
   and a 'remove' takes the key out. A rule may leave the entity, the cost centre or the account blank (any). Specificity, most
   specific first: cost centre × account, then cost centre, then account; within a tier a rule naming the entity beats one that
   does not.
   A rule says the pool a cell is in, the statement line it is on, or both (ambiguity #420 (β)): one map, the cost pools' own,
   widened — never a second register beside it. Each question is answered by the most specific rule that answers it
   (plan.cost_pool_cell), so a rule on an account may say the pool it is in at a factory and the line it is on wherever the pools
   put it outside cost of goods. An act made before the map took statement lines reads as it did: it names a pool and no line.
   Refused (cost_pool_rule_known): a pool or a line the registers do not hold, cost of goods sold named as a line — the pools
   answer for it — or a rule that says neither. */
MODEL (name plan.cost_pool_map, kind FULL, grain (entity_code, cost_centre_code, account_code), audits (cost_pool_rule_known));
WITH acts AS (
  SELECT COALESCE(entity_code, '') AS entity_code, COALESCE(cost_centre_code, '') AS cost_centre_code, COALESCE(account_code, '') AS account_code,
         action, NULLIF(trim(pool_code), '') AS pool_code, NULLIF(trim(statement_line), '') AS statement_line,
         set_by, set_at, reason, act_id, source_file, file_row_number
  FROM bronze.reg_cost_pool_rule
)
SELECT a.entity_code, a.cost_centre_code, a.account_code, a.pool_code, a.statement_line, a.set_by, a.set_at, a.reason, a.act_id,
       CASE WHEN a.cost_centre_code <> '' AND a.account_code <> '' THEN 1 WHEN a.cost_centre_code <> '' THEN 2 ELSE 3 END AS tier,
       a.pool_code IS NULL OR p.pool_code IS NOT NULL AS pool_known,
       a.statement_line IS NULL OR (s.statement_line IS NOT NULL AND s.statement_line <> 'cost_of_goods_sold') AS line_known
FROM acts a
LEFT JOIN dims.ref_cost_pool p ON p.pool_code = a.pool_code
LEFT JOIN dims.ref_statement_line s ON s.statement_line = a.statement_line
QUALIFY ROW_NUMBER() OVER (PARTITION BY a.entity_code, a.cost_centre_code, a.account_code ORDER BY a.set_at::TIMESTAMP DESC, a.source_file DESC, a.file_row_number DESC) = 1
    AND a.action = 'set'
