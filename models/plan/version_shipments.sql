/* A plan's own shipments for its actual periods (ambiguity #417 (xiv)): the actuals copied into it when it was named, at
   the grain they are held — material × ship-to × week, with what each invoiced and what was paid on it beside the invoice; `net_sales` is after both (ambiguity #479 (d)). Every model and page reads a plan's
   actual periods from here, never from history, so a restatement of the actuals after the plan began does not move it;
   the next plan named with a later Actual to copies the actuals as they then stand. A plan named with its base's Actual
   to carries the base's copy. Period and account from the calendar and the customer structure, as history reads them.
   One copy per plan: the latest placed, should a plan ever be given two. */
MODEL (name plan.version_shipments, kind FULL, grain (version_id, material_code, ship_to_code, week_id), depends_on (dims.ctl_version, dims.dim_period),  -- its audit reads the plans and the calendar
       audits (plan_actuals_copied));
WITH copy AS (
  SELECT b.*, DENSE_RANK() OVER (PARTITION BY b.version_id ORDER BY CASE WHEN b.source_file LIKE '20%' THEN b.source_file ELSE '0' END DESC) AS latest
  FROM bronze.version_shipments b
)
SELECT c.version_id::TEXT AS version_id, c.week_id::TEXT AS week_id, w.period, w.fiscal_year, w.fiscal_week, c.material_code::TEXT AS material_code,
       c.ship_to_code::TEXT AS ship_to_code, st.account_code, c.cases::DOUBLE AS cases, c.tonnes::DOUBLE AS tonnes,
       c.gross_sales::DOUBLE AS gross_sales, c.net_sales::DOUBLE - COALESCE(c.fixed_fee::DOUBLE, 0) - COALESCE(c.media_fee::DOUBLE, 0) - COALESCE(c.envelope_drawdown::DOUBLE, 0) AS net_sales,
       c.net_sales::DOUBLE AS invoiced_net, c.fixed_fee::DOUBLE AS fixed_fee, c.media_fee::DOUBLE AS media_fee, c.envelope_drawdown::DOUBLE AS envelope_drawdown, c.is_promo_week::TEXT = 'Y' AS is_promo_week,
       NULLIF(c.copied_from::TEXT, '') AS copied_from, NULLIF(c.copied_on::TEXT, '') AS copied_on
FROM copy c
JOIN dims.dim_week w ON w.week_id = c.week_id
LEFT JOIN dims.dim_ship_to st ON st.ship_to_code = c.ship_to_code
WHERE c.latest = 1
