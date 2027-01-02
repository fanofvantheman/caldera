/* The waterfall in long form: one row per line per measure, each carrying the fact whose money it is and, under a fact, the
   business's own instance — the term, or the kind of funding — with the attributes that decide it: band (presentation), flow
   position, basis, conditionality, source. A term's line is its basis at the line × its own rate; an amount's, its share where
   plan.lump_sum_share puts it. Gross revenue less every line is net revenue, and the lines of a fact come to the one figure the valued plan
   holds for it. What an actual period was paid beside the invoice is not here: it is the shipments'. */
MODEL (name plan.gross_to_net, kind FULL, grain (version_id, layer_no, line_source, effect_type, material_code, ship_to_code, week_id, measure),
       audits (long_form_ties_to_wide));
WITH f AS (SELECT * FROM plan.demand_financialised),
named AS (      -- each account's terms in force in the week; the few of one name add
  SELECT t.account_code, w.week_id, t.term, t.fact, SUM(t.rate) AS rate
  FROM plan.terms t JOIN dims.dim_week w ON t.valid_from <= w.week_start AND (t.valid_to IS NULL OR t.valid_to >= w.week_start)
  WHERE t.account_known AND t.driver_basis IN ('pct_of_list', 'pct_of_invoice') GROUP BY ALL
),
funding AS (SELECT event_column, funding_type, driver_basis FROM dims.ref_funding_type WHERE priced),
rows_ AS (
  SELECT version_id, layer_no, line_source, effect_type, material_code, ship_to_code, account_code, week_id, period, measure, NULL AS fact, NULL AS term, NULL AS funding_type, amount, 'derived' AS value_state
  FROM f UNPIVOT (amount FOR measure IN (gross_at_list, returns_and_ullage, claims, net_sales))
  UNION ALL
  SELECT f.version_id, f.layer_no, f.line_source, f.effect_type, f.material_code, f.ship_to_code, f.account_code, f.week_id, f.period, n.term, n.fact, n.term, NULL,
         n.rate * CASE n.fact WHEN 'terms_on_list' THEN f.gross_at_list ELSE f.gross_invoice END, 'derived'
  FROM f JOIN named n ON n.account_code = f.account_code AND n.week_id = f.week_id
  UNION ALL
  SELECT u.version_id, u.layer_no, u.line_source, u.effect_type, u.material_code, u.ship_to_code, u.account_code, u.week_id, u.period, p.funding_type, 'promo_funding_per_case', NULL, p.funding_type, u.amount, 'derived'
  FROM (SELECT * FROM (SELECT * RENAME (scan_funding AS scan_funding_per_case, temporary_price_reduction AS tpr_per_case) FROM f) UNPIVOT (amount FOR event_column IN (tpr_per_case, scan_funding_per_case))) u
  JOIN funding p ON p.event_column = u.event_column
  UNION ALL
  SELECT version_id, layer_no, line_source, effect_type, material_code, ship_to_code, account_code, week_id, period, COALESCE(term, funding_type), fact, term,
         CASE WHEN fact = 'promo_funding_amounts' THEN funding_type END, SUM(amount), 'allocated'
  FROM plan.lump_sum_share GROUP BY ALL
),
said AS (      -- the words of each line: the plan's own four, the business's terms, the business's kinds of funding
  SELECT * FROM (VALUES ('gross_at_list', 'Gross revenue', 'gross', NULL, 'per_case', NULL, 'price_list', 0), ('net_sales', 'Net revenue', 'net', NULL, NULL, NULL, 'derived', 0),
                        ('returns_and_ullage', 'Returns', 'compliance', 'off_invoice', 'pct_of_invoice', 'compliance', 'history', -1),
                        ('claims', 'Claims', 'compliance', 'off_invoice', 'pct_of_invoice', 'compliance', 'history', -1))
    AS t (measure, measure_name, band, flow_position, driver_basis, conditionality, source, sign)
  UNION ALL SELECT term, term_name, band, flow_position, driver_basis, conditionality, 'terms', -1 FROM dims.ref_term
  UNION ALL SELECT funding_type, funding_type_name, 'promotion', CASE event_column WHEN 'tpr_per_case' THEN 'on_invoice' ELSE 'off_invoice' END, driver_basis, 'event', 'promotions', -1 FROM dims.ref_funding_type WHERE priced
)
SELECT r.*, m.measure_name, m.band, m.flow_position, m.driver_basis, m.conditionality, m.source, m.sign
FROM rows_ r JOIN said m ON m.measure = r.measure
WHERE r.amount <> 0
