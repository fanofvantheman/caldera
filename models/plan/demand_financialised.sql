/* Every stack line valued: cases × the list in force on the account's price list (export converted at the version's FX
   assumption), then what is agreed with the customer taken by its basis (ambiguity #476) — terms on list price and the promotion's
   price reduction on the invoice; terms on what is invoiced (the volume rebate at its accrual rate) and scan funding after it;
   returns and claims as history rates — and the amounts, what promotions are paid and what they draw on a co-op envelope, where
   plan.lump_sum_share puts them. Net revenue (`net_sales`) is after all of it (DEC-20270102-09); `net_before_amounts` is what the
   rates alone leave. Each layer sells at the same list and terms, so the bridge by layer is a bridge by cause; a promotion's
   reduction and funding fall on every case in the window and are read under promotion. By term: plan.gross_to_net. */
MODEL (name plan.demand_financialised, kind FULL, grain (version_id, layer_no, line_source, effect_type, material_code, ship_to_code, week_id),
       audits (every_cell_priced, gross_to_net_identity));
WITH fx_version AS (                -- the version's own value: a period outside its horizon (a closed one) reads it
  SELECT version_id, MAX(CASE WHEN assumption_code = 'FX_AUDUSD' THEN value END) AS aud_usd,
         MAX(CASE WHEN assumption_code = 'RETURNS_RATE' THEN value END) AS returns_rate,
         MAX(CASE WHEN assumption_code = 'CLAIMS_RATE' THEN value END) AS claims_rate
  FROM dims.reg_assumption WHERE period = 'ALL' GROUP BY version_id
),
fx_period AS (                       -- in force in the period, amendments included (plan.assumption_in_force)
  SELECT version_id, period, MAX(CASE WHEN assumption_code = 'FX_AUDUSD' THEN value END) AS aud_usd,
         MAX(CASE WHEN assumption_code = 'RETURNS_RATE' THEN value END) AS returns_rate,
         MAX(CASE WHEN assumption_code = 'CLAIMS_RATE' THEN value END) AS claims_rate
  FROM plan.assumption_in_force GROUP BY version_id, period
),
terms AS (
  SELECT t.account_code, w.week_id,                 -- within a basis the rates add, whatever the business names its terms
         SUM(CASE WHEN driver_basis = 'pct_of_list' THEN rate ELSE 0 END) AS on_list_rate,
         SUM(CASE WHEN driver_basis = 'pct_of_invoice' THEN rate ELSE 0 END) AS on_invoice_rate
  FROM plan.terms t JOIN dims.dim_week w ON t.valid_from <= w.week_start AND (t.valid_to IS NULL OR t.valid_to >= w.week_start)
  WHERE t.account_known GROUP BY ALL
),
promo AS (
  SELECT version_id, material_code, account_code, week_id, SUM(tpr_per_case * in_window) AS tpr_per_case, SUM(scan_funding_per_case * in_window) AS scan_per_case,
         STRING_AGG(event_id, ',' ORDER BY event_id) AS event_ids
  FROM plan.promo_rate_in_window GROUP BY ALL
),
amounts AS (
  SELECT version_id, layer_no, line_source, effect_type, material_code, ship_to_code, week_id,
         SUM(CASE WHEN fact = 'terms_as_amounts' THEN amount ELSE 0 END) AS terms_as_amounts, SUM(CASE WHEN fact = 'promo_funding_amounts' THEN amount ELSE 0 END) AS promo_funding_amounts
  FROM plan.lump_sum_share GROUP BY ALL
),
valued AS (
  SELECT s.*, a.price_list, p.currency, p.price_event,
         CASE p.currency WHEN 'USD' THEN p.price_per_case / NULLIF(COALESCE(fp.aud_usd, f.aud_usd), 0) ELSE p.price_per_case END AS list_price,
         COALESCE(t.on_list_rate, 0) AS on_list_rate, COALESCE(t.on_invoice_rate, 0) AS on_invoice_rate,
         COALESCE(ls.terms_as_amounts, 0) AS terms_as_amounts, COALESCE(ls.promo_funding_amounts, 0) AS promo_funding_amounts,
         COALESCE(pr.tpr_per_case, 0) AS tpr_per_case, COALESCE(pr.scan_per_case, 0) * a.supplies_scan_data::INT AS scan_per_case, pr.event_ids,
         COALESCE(fp.returns_rate, f.returns_rate, 0) AS returns_rate, COALESCE(fp.claims_rate, f.claims_rate, 0) AS claims_rate
  FROM plan.demand_stack s
  JOIN dims.dim_account a ON a.account_code = s.account_code
  LEFT JOIN fx_version f ON f.version_id = s.version_id
  LEFT JOIN fx_period fp ON fp.version_id = s.version_id AND fp.period = s.period
  LEFT JOIN plan.price_in_force p ON p.price_list = a.price_list AND p.material_code = s.material_code AND p.week_id = s.week_id
  LEFT JOIN terms t ON t.account_code = s.account_code AND t.week_id = s.week_id
  LEFT JOIN amounts ls ON ls.version_id = s.version_id AND ls.layer_no = s.layer_no AND ls.line_source IS NOT DISTINCT FROM s.line_source AND ls.effect_type IS NOT DISTINCT FROM s.effect_type
       AND ls.material_code = s.material_code AND ls.ship_to_code = s.ship_to_code AND ls.week_id = s.week_id
  LEFT JOIN promo pr ON pr.version_id = s.version_id AND pr.material_code = s.material_code AND pr.account_code = s.account_code AND pr.week_id = s.week_id
),
money AS (
  SELECT *, list_price IS NOT NULL AS priced,
         cases * list_price AS gross_at_list,
         cases * list_price * on_list_rate AS terms_on_list,
         cases * tpr_per_case AS temporary_price_reduction
  FROM valued
),
invoice AS (
  SELECT *, gross_at_list - terms_on_list - temporary_price_reduction AS gross_invoice FROM money
),
taken AS (
  SELECT *, gross_invoice * on_invoice_rate AS terms_on_invoice, cases * scan_per_case AS scan_funding,
         gross_invoice * returns_rate AS returns_and_ullage, gross_invoice * claims_rate AS claims,
         gross_invoice * (1 - on_invoice_rate - returns_rate - claims_rate) - cases * scan_per_case AS net_before_amounts
  FROM invoice
)
SELECT version_id, layer_no, layer_name, owner_role, line_source, effect_type, reason_code, material_code, standard_material, ship_to_code, account_code,
       week_id, period, fiscal_year, cases, tonnes, price_list, currency, list_price, price_event, event_ids, priced,
       gross_at_list, terms_on_list, temporary_price_reduction, gross_invoice, terms_on_invoice, scan_funding, returns_and_ullage, claims,
       net_before_amounts, terms_as_amounts, promo_funding_amounts, net_before_amounts - terms_as_amounts - promo_funding_amounts AS net_sales
FROM taken
