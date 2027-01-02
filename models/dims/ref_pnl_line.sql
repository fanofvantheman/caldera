/* The lines of the statement a fact carries money into (ambiguity #410 (a)): the build's short list, in the statement's order —
   another line is another row. A line is a trial-balance number (CH, 2026-12-20): a fact whose money is no such number — a lost
   sale, a gap judged, a sale between two of the business's own companies — is on none. A cost that moves in a scenario lands as
   a variance, never restating the standard (#410 (3)): so the variance line stands after cost of goods. Read by dims.ref_fact
   (`pnl_line`) and the Fact library's Measure.
   Since ambiguity #420 (α) the six are the sections the statement lines are laid out in (dims.ref_statement_line, the method's
   line items, each under one): the keys are untouched, and a fact still names one of them. The method declares no balance
   sheet, so that section has no statement line — the story's thinness there is not design. */
MODEL (name dims.ref_pnl_line, kind FULL, grain (pnl_line), audits (revenue_says_which(named := line_name)));
SELECT * FROM (VALUES
  ('revenue',            'Gross revenue',      1),
  ('net_revenue',        'Net revenue',        2),
  ('cost_of_goods',      'Cost of goods',      3),
  ('variance',           'Variances',          4),
  ('below_gross_profit', 'Below gross profit', 5),
  ('balance_sheet',      'Balance sheet',      6)
) AS t (pnl_line, line_name, ord)
