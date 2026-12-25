/* The map's queue: a cell of the plan's cost centre × account that carries a cost and that the map leaves unanswered — in no
   cost pool, so the cost of a case cannot say whether it holds it (DEC-20261116-03 point 4); or put outside cost of goods by the
   pools and on no statement line, so a reading by line can only show it apart (ambiguity #420 (β), (γ)). `waiting_for` says
   which. Decided by setting a rule on the map's page; routed to whoever keeps the map. */
MODEL (name plan.worklist_cost_pool_unmapped, kind FULL, grain (entity_code, cost_centre_code, account_code));
SELECT c.entity_code, c.cost_centre_code, c.account_code, cc.cost_centre_name, a.account_name, c.drivers,
       CASE WHEN c.unmapped THEN 'pool' ELSE 'statement_line' END AS waiting_for,
       (SELECT STRING_AGG(DISTINCT x.principal, ', ' ORDER BY x.principal) FROM dims.effective_entitlements x WHERE x.action = 'register.cost_centre_map.maintain') AS whose,
       c.cost_centre_code || ' ' || cc.cost_centre_name || ' × ' || c.account_code || ' ' || a.account_name || ' (' || c.entity_code || ')'
         || CASE WHEN c.unmapped THEN ' is in no cost pool' ELSE ' is on no statement line' END AS item
FROM plan.cost_pool_cell c
LEFT JOIN plan.planning_cost_centre cc ON cc.cost_centre_code = c.cost_centre_code
LEFT JOIN dims.dim_gl_account a ON a.account_code = c.account_code
WHERE c.unmapped OR c.no_line
