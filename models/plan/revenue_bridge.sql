/* The plan read by cause at the cycle's grain: cases, gross and net by version × layer × period. Net is after the
   rates and the amounts alike (DEC-20270102-09). Reading, never stored by hand. */
MODEL (name plan.revenue_bridge, kind FULL, grain (version_id, layer_no, period));
SELECT version_id, layer_no, layer_name, period, fiscal_year, SUM(cases) AS cases, SUM(tonnes) AS tonnes, SUM(gross_at_list) AS gross_at_list,
       SUM(terms_on_list + temporary_price_reduction) AS on_invoice_deductions, SUM(gross_invoice) AS gross_invoice,
       SUM(terms_on_invoice + scan_funding + returns_and_ullage + claims + terms_as_amounts + promo_funding_amounts) AS off_invoice_deductions,
       SUM(net_sales) AS net_sales
FROM plan.demand_financialised
GROUP BY ALL
