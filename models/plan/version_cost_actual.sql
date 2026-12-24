/* A plan's own ledger actuals for its actual periods (ambiguity #417 (xiv)): copied into it when it was named, at the grain
   the ledgers hold — entity × the ledger's cost centre × account × period — and read at the plan's cost centre through
   the mapping in force, as plan.cost_actual reads the ledgers' own. A restatement after the plan began does not move it.
   One copy per plan: the latest placed. */
MODEL (name plan.version_cost_actual, kind FULL, grain (version_id, entity_code, ledger_cost_centre, account_code, period));
WITH copy AS (
  SELECT b.*, DENSE_RANK() OVER (PARTITION BY b.version_id ORDER BY CASE WHEN b.source_file LIKE '20%' THEN b.source_file ELSE '0' END DESC) AS latest
  FROM bronze.version_cost_actual b
),
a AS (
  SELECT version_id::TEXT AS version_id, entity_code::TEXT AS entity_code, ledger_cost_centre::TEXT AS ledger_cost_centre,
         account_code::TEXT AS account_code, period::TEXT AS period, SUM(amount::DOUBLE) AS amount,
         ANY_VALUE(NULLIF(copied_from::TEXT, '')) AS copied_from, ANY_VALUE(NULLIF(copied_on::TEXT, '')) AS copied_on
  FROM copy WHERE latest = 1 GROUP BY ALL
)
SELECT a.version_id, a.entity_code, a.ledger_cost_centre, l.ledger_name, a.account_code, g.account_name, g.cost_family, g.is_labour,
       a.period, p.fiscal_year, p.fiscal_period, a.amount,
       m.cost_centre_code, pc.cost_centre_name, pc.is_factory,
       CASE WHEN m.ledger_cost_centre IS NULL THEN 'unmapped' WHEN m.cost_centre_code IS NULL THEN 'left_out' ELSE 'mapped' END AS state,
       a.copied_from, a.copied_on
FROM a
JOIN dims.dim_period p ON p.period = a.period
LEFT JOIN dims.dim_ledger_cost_centre l ON l.entity_code = a.entity_code AND l.ledger_cost_centre = a.ledger_cost_centre
LEFT JOIN dims.dim_gl_account g ON g.account_code = a.account_code
LEFT JOIN plan.cost_centre_map m ON m.entity_code = a.entity_code AND m.ledger_cost_centre = a.ledger_cost_centre
      AND p.period_start >= m.valid_from AND (m.valid_to IS NULL OR p.period_start <= m.valid_to)
LEFT JOIN plan.planning_cost_centre pc ON pc.cost_centre_code = m.cost_centre_code
