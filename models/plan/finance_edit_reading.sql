/* Each of Finance's figures read against the plan after the last run: what stands at its node now, what the demand plan
   is there now and what it was when the figure was typed. A figure was spread to the cells beneath its node when it was
   typed and is not held at the node: it reads as typed until a later figure reaches some of those cells — a later volume
   where the scopes meet moves a volume; a later volume moves a list price, which at a node is gross revenue ÷ volume,
   and a later volume, price or rate moves a rate read over it, which at a node is its money ÷ what it is on — and so does a source whose mix
   beneath the node has moved (`mix moved`), though every cell beneath stands as typed. A
   figure whose source has moved since it was typed is marked. A volume is kept as its difference from the demand plan
   when it was typed (plan.ref_grid_measure.kept), so it stands at what was typed plus what the demand plan has moved
   since (`value_now`); a list price or a share stands at the value typed. */
MODEL (name plan.finance_edit_reading, kind FULL, grain (edit_id), depends_on (plan.finance_edit_cell, plan.finance_plan), audits (finance_figure_holds, finance_revenue_is_its_components, finance_volume_is_original_plus_adjustment));
WITH e AS (SELECT * FROM plan.finance_edit),
node AS (
  SELECT e.edit_id, COUNT(*) AS n_cells, COUNT(f.source_cases) AS n_fed,
         SUM(f.cases) AS cases, SUM(f.gross_sales) AS gross_sales, SUM(f.terms_on_list) AS terms_on_list, SUM(f.funding_per_case) AS funding_per_case,
         SUM(f.invoiced) AS invoiced, SUM(f.terms_on_invoice) AS terms_on_invoice, SUM(f.terms_as_amounts) AS terms_as_amounts, SUM(f.funding_amounts) AS funding_amounts,
         SUM(f.source_cases) AS source_cases, SUM(f.source_gross_sales) AS source_gross_sales, SUM(f.source_terms_on_list) AS source_terms_on_list,
         SUM(f.source_funding_per_case) AS source_funding_per_case, SUM(f.source_invoiced) AS source_invoiced, SUM(f.source_terms_on_invoice) AS source_terms_on_invoice,
         SUM(f.source_terms_as_amounts) AS source_terms_as_amounts, SUM(f.source_funding_amounts) AS source_funding_amounts
  FROM e
  JOIN dims.dim_customer_hierarchy c ON c.ancestor_code = e.scope_customer AND c.descendant_level = 'account'
  JOIN dims.dim_material_hierarchy m ON m.ancestor_code = e.scope_material AND m.descendant_level = 'material'
  JOIN plan.finance_plan f ON f.version_id = e.version_id AND f.period = e.period AND f.account_code = c.descendant_code AND f.material_code = m.descendant_code
  WHERE e.state = 'in_force'
  GROUP BY 1
),
overwritten AS (
  SELECT a.edit_id, ARG_MIN(b.edit_id, b.entered_on || b.edit_id) AS overwritten_by
  FROM e a JOIN e b ON b.version_id = a.version_id AND b.period = a.period AND (b.measure = a.measure OR (a.measure NOT IN ('volume', 'terms_as_amounts', 'funding_amounts') AND b.measure = 'volume')
       OR (a.measure IN ('terms_list_rate', 'terms_invoice_rate') AND b.measure = 'list_price') OR (a.measure = 'terms_invoice_rate' AND b.measure IN ('terms_list_rate', 'funding_case'))) AND a.state = 'in_force' AND b.state = 'in_force'
       AND (b.entered_on > a.entered_on OR (b.entered_on = a.entered_on AND b.edit_id > a.edit_id))
       AND EXISTS (SELECT 1 FROM dims.dim_customer_hierarchy h WHERE (h.ancestor_code = a.scope_customer AND h.descendant_code = b.scope_customer)
                                                               OR (h.ancestor_code = b.scope_customer AND h.descendant_code = a.scope_customer))
       AND EXISTS (SELECT 1 FROM dims.dim_material_hierarchy h WHERE (h.ancestor_code = a.scope_material AND h.descendant_code = b.scope_material)
                                                               OR (h.ancestor_code = b.scope_material AND h.descendant_code = a.scope_material))
  GROUP BY 1
),
r AS (
  SELECT e.*, n.n_cells, n.n_fed, n.cases, n.gross_sales, n.source_cases, n.source_gross_sales, o.overwritten_by,
         CASE e.measure WHEN 'volume' THEN n.cases WHEN 'list_price' THEN n.gross_sales / NULLIF(n.cases, 0)
                        WHEN 'terms_list_rate' THEN n.terms_on_list / NULLIF(n.gross_sales, 0) WHEN 'funding_case' THEN n.funding_per_case / NULLIF(n.cases, 0)
                        WHEN 'terms_invoice_rate' THEN n.terms_on_invoice / NULLIF(n.invoiced, 0) WHEN 'terms_as_amounts' THEN n.terms_as_amounts ELSE n.funding_amounts END AS now_at_node,
         CASE WHEN COALESCE(n.n_fed, 0) = 0 THEN NULL
              WHEN e.measure = 'volume' THEN n.source_cases WHEN e.measure = 'list_price' THEN n.source_gross_sales / NULLIF(n.source_cases, 0)
              WHEN e.measure = 'terms_list_rate' THEN n.source_terms_on_list / NULLIF(n.source_gross_sales, 0) WHEN e.measure = 'funding_case' THEN n.source_funding_per_case / NULLIF(n.source_cases, 0)
              WHEN e.measure = 'terms_invoice_rate' THEN n.source_terms_on_invoice / NULLIF(n.source_invoiced, 0) WHEN e.measure = 'terms_as_amounts' THEN n.source_terms_as_amounts ELSE n.source_funding_amounts END AS source_now,
         g.kept
  FROM e LEFT JOIN node n ON n.edit_id = e.edit_id LEFT JOIN overwritten o ON o.edit_id = e.edit_id
  LEFT JOIN plan.ref_grid_measure g ON g.grid = 'finance' AND g.measure = e.measure
),
x AS (
  SELECT *, value + CASE WHEN kept = 'difference' AND source_at_entry IS NOT NULL AND source_now IS NOT NULL THEN source_now - source_at_entry ELSE 0 END AS value_now
  FROM r
)
SELECT *,
       CASE WHEN state <> 'in_force' THEN state
            WHEN COALESCE(n_cells, 0) = 0 THEN 'unplaced: nothing at this node in this period'
            WHEN now_at_node IS NULL OR ABS(now_at_node - value_now) <= CASE WHEN measure IN ('volume', 'terms_as_amounts', 'funding_amounts') THEN 0.01 ELSE 0.000001 * GREATEST(value, 0.001) END THEN 'held'
            WHEN overwritten_by IS NOT NULL THEN 'overwritten'
            WHEN measure <> 'volume' AND NOT at_grain AND source_at_entry IS NOT NULL AND ABS(COALESCE(source_now, 0) - source_at_entry) > 0.000001 * source_at_entry THEN 'mix moved'
            ELSE 'drifted' END AS standing,
       state = 'in_force' AND source_at_entry IS NOT NULL
         AND ABS(COALESCE(source_now, 0) - source_at_entry) > CASE measure WHEN 'volume' THEN 0.5 WHEN 'list_price' THEN 0.005 WHEN 'funding_case' THEN 0.005 WHEN 'terms_as_amounts' THEN 0.5 WHEN 'funding_amounts' THEN 0.5 ELSE 0.00005 END AS source_moved
FROM x
