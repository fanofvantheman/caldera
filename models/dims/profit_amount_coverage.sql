/* Each amount a gap is figured in against each definition of profit (ambiguity #425 (d), DEC-20261225-02 point 2): an amount
   held as one figure over several lines is *counted* in a definition that takes in all of them and *left out* of one that
   takes in none. A definition taking in some and not others cuts where the plan holds nothing apart: the amount is *too
   coarse* for it — it may be declared, the page names the amount, and it is refused as the one steered by
   (profit_steered_not_coarse). */
MODEL (name dims.profit_amount_coverage, kind FULL, grain (definition, amount, part), audits (profit_steered_not_coarse));
WITH defs AS (SELECT DISTINCT definition, definition_name, steered FROM dims.profit_definition),
parts AS (SELECT amount, part, ANY_VALUE(part_name) AS part_name, MIN(ord) AS ord, COUNT(*) AS n_lines FROM dims.ref_gap_amount GROUP BY 1, 2),
taken AS (
  SELECT d.definition, a.amount, a.part, COUNT(*) AS n_taken
  FROM defs d JOIN dims.ref_gap_amount a ON a.statement_line IN (SELECT statement_line FROM dims.profit_definition p WHERE p.definition = d.definition)
  GROUP BY 1, 2, 3
)
SELECT d.definition, d.definition_name, d.steered, p.amount, p.part, p.part_name, p.ord, p.n_lines, COALESCE(t.n_taken, 0) AS n_taken,
       CASE WHEN COALESCE(t.n_taken, 0) = p.n_lines THEN 'counted' WHEN COALESCE(t.n_taken, 0) = 0 THEN 'left out' ELSE 'too coarse' END AS reading
FROM defs d CROSS JOIN parts p LEFT JOIN taken t ON t.definition = d.definition AND t.amount = p.amount AND t.part = p.part
