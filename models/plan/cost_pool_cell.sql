/* Every cell of the plan's cost centre × account that carries a cost — in any plan's schedule, in the ledgers' actuals read
   through the plan's cost centres, or in a plan's own copy of them — resolved to one pool by the most specific rule in force
   naming a pool (plan.cost_pool_map), or to none: a cell with no rule is not silently out, it is the worklist
   plan.worklist_cost_pool_unmapped. The plant is the cost centre's (plan.ref_cost_centre_plant). The pool declares the
   component; the driver is its check: a variable pool whose schedule line is not driven by cases made at the plant, or a fixed
   pool whose line is, is marked (DEC-20261116-03 points 4, 5).
   The statement line (ambiguity #420 (β), (γ)): whether the cell is in cost of goods is asked first and answered by its pool, as
   before — a cell in a pool of a component reaches cost of goods sold through the cost of a case, and is shown under it and not
   added to it (`line_by` 'pool'). A cell the pools put outside cost of goods is asked its line by the most specific rule in force
   naming one (`line_by` 'rule'); with none it is on no statement line (`no_line`) and waits on the same worklist — not in cost
   of goods is no longer a place a cost comes to rest. Worked here, from the map as it stands, and never written onto an actual:
   a rule changed is a reading changed. */
MODEL (name plan.cost_pool_cell, kind FULL, grain (entity_code, cost_centre_code, account_code));
WITH cells AS (
  SELECT entity_code, cost_centre_code, account_code FROM plan.opex_schedule
  UNION SELECT entity_code, cost_centre_code, account_code FROM plan.cost_actual WHERE state = 'mapped'
  UNION SELECT entity_code, cost_centre_code, account_code FROM plan.version_cost_actual WHERE state = 'mapped'
),
resolved AS (
  SELECT c.*, m.pool_code, m.tier, m.entity_code <> '' AS rule_names_entity, m.act_id,
         m.cost_centre_code AS rule_cost_centre, m.account_code AS rule_account
  FROM cells c LEFT JOIN (SELECT * FROM plan.cost_pool_map WHERE pool_code IS NOT NULL) m
    ON (m.entity_code = '' OR m.entity_code = c.entity_code)
   AND (m.cost_centre_code = '' OR m.cost_centre_code = c.cost_centre_code)
   AND (m.account_code = '' OR m.account_code = c.account_code)
   AND (m.cost_centre_code <> '' OR m.account_code <> '')
  QUALIFY ROW_NUMBER() OVER (PARTITION BY c.entity_code, c.cost_centre_code, c.account_code
                             ORDER BY m.tier NULLS LAST, (m.entity_code <> '') DESC) = 1
),
lined AS (
  SELECT c.entity_code, c.cost_centre_code, c.account_code, m.statement_line AS line_rule, m.tier AS line_tier, m.act_id AS line_act_id,
         m.cost_centre_code AS line_rule_cost_centre, m.account_code AS line_rule_account, m.entity_code <> '' AS line_rule_names_entity
  FROM cells c LEFT JOIN (SELECT * FROM plan.cost_pool_map WHERE statement_line IS NOT NULL) m
    ON (m.entity_code = '' OR m.entity_code = c.entity_code)
   AND (m.cost_centre_code = '' OR m.cost_centre_code = c.cost_centre_code)
   AND (m.account_code = '' OR m.account_code = c.account_code)
   AND (m.cost_centre_code <> '' OR m.account_code <> '')
  QUALIFY ROW_NUMBER() OVER (PARTITION BY c.entity_code, c.cost_centre_code, c.account_code
                             ORDER BY m.tier NULLS LAST, (m.entity_code <> '') DESC) = 1
),
drivers AS (
  SELECT entity_code, cost_centre_code, account_code, STRING_AGG(DISTINCT driver, ', ' ORDER BY driver) AS drivers
  FROM plan.opex_schedule GROUP BY ALL
),
worked AS (
  SELECT r.*, p.pool_name, p.component, l.line_rule, l.line_tier, l.line_act_id, l.line_rule_cost_centre, l.line_rule_account, l.line_rule_names_entity,
         CASE WHEN p.component IS NOT NULL THEN 'cost_of_goods_sold' WHEN r.pool_code = 'NOT_COGS' THEN l.line_rule END AS statement_line,
         CASE WHEN p.component IS NOT NULL THEN 'pool' WHEN r.pool_code = 'NOT_COGS' AND l.line_rule IS NOT NULL THEN 'rule' END AS line_by
  FROM resolved r
  LEFT JOIN dims.ref_cost_pool p ON p.pool_code = r.pool_code
  LEFT JOIN lined l ON l.entity_code = r.entity_code AND l.cost_centre_code = r.cost_centre_code AND l.account_code = r.account_code
)
SELECT w.entity_code, w.cost_centre_code, w.account_code, w.pool_code, w.pool_name, w.component, w.tier, w.act_id,
       w.rule_cost_centre, w.rule_account, w.rule_names_entity,
       cp.plant_code, cp.role, d.drivers,
       w.pool_code IS NULL AS unmapped,
       w.component IS NOT NULL AND cp.plant_code IS NULL AS no_plant,
       CASE WHEN w.component = 'variable_overhead' THEN d.drivers IS NOT NULL AND d.drivers IS DISTINCT FROM 'cases_made_' || LOWER(cp.plant_code)
            WHEN w.component = 'fixed_overhead' THEN COALESCE(d.drivers LIKE '%cases_made_' || LOWER(cp.plant_code) || '%', FALSE)
            ELSE FALSE END AS driver_disagrees,
       w.statement_line, s.line_name, s.ord AS line_ord, s.pnl_line, w.line_by,
       w.line_rule, w.line_tier, w.line_act_id, w.line_rule_cost_centre, w.line_rule_account, w.line_rule_names_entity,
       w.pool_code = 'NOT_COGS' AND w.line_rule IS NULL AS no_line
FROM worked w
LEFT JOIN dims.ref_statement_line s ON s.statement_line = w.statement_line
LEFT JOIN plan.ref_cost_centre_plant cp ON cp.entity_code = w.entity_code AND cp.cost_centre_code = w.cost_centre_code
LEFT JOIN drivers d ON d.entity_code = w.entity_code AND d.cost_centre_code = w.cost_centre_code AND d.account_code = w.account_code
