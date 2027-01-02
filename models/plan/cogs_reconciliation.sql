/* Planned reported cost of goods, by version × plant × period: at standard, each variance, as reported
   (DEC-20261116-02 point 8, DEC-20261117-01, DEC-20270102-07; ambiguity #475) — one form for an actual period and a planned one.
     plan period    the cases sold at the standard, and what they release of each variance of making the stock retains — material bill,
                    price, usage; labour bill, mix, rate, efficiency (ambiguity #367); variable overhead; a typed component whole
                    (plan.finished_stock_line). A variance is recognised when the case is sold, not when it is made.
                    Fixed overhead not absorbed is the period's, never the stock's, in three parts: as budgeted — the budget's own shape,
                    nil over the year and no variance; spending; volume, on cases made, which where adverse is idle capacity (`idle`,
                    said beside and added nowhere). A fixed component typed over the rate is recognised on the cases made.
                    Cases of a material with no standard — a year with none, a good bought in — at their average whole; such a
                    year's fixed overhead not absorbed, unsplit.
                    As reported = what the cases sold cost out of stock + the fixed overhead not absorbed: the lines come to it, or the
                    run stops.
     actual period  the ledger read through the pools (plan.actual_cost_pool): the standard absorbed on the cases shipped, the variance
                    whole by component in the period it arose, fixed split into spending and volume. As reported = the ledger's
                    cost — the plan's own copy of it, for its own actual periods (ambiguity #417 (xiv)). The two conventions meet at the
                    plan's first period, where the opening stock is held at the standard with nothing retained.
   The cases are the plan's (the demand plan's at each material's plant) or the actual's (shipped); Finance's typed volume moves neither
   the cases sold here nor the cases made. */
MODEL (name plan.cogs_reconciliation, kind FULL, grain (version_id, plant_code, period), audits (reconciliation_sums));
WITH versions AS (SELECT version_id, from_period FROM dims.ctl_version WHERE version_kind <> 'actual' AND from_period IS NOT NULL),
stock AS (
  SELECT version_id, plant_code, period, SUM(sold_cases) AS cases, SUM(made_cases) AS cases_made, SUM(sold_value) AS out_of_stock,
         SUM(sold_at_standard) AS at_standard, SUM(CASE WHEN std_cost IS NULL THEN sold_value END) AS no_standard
  FROM plan.finished_stock GROUP BY ALL
),
bought AS (                                            -- a good bought in: its stock is the material balance's, and it leaves at what it cost
  SELECT u.version_id, u.plant_code, u.period, SUM(d.cases) AS cases, SUM(d.cases * u.unit_cost) AS cost
  FROM plan.planned_unit_cost u JOIN versions x ON x.version_id = u.version_id AND u.period > x.from_period
  JOIN (SELECT version_id, material_code, period, SUM(cases) AS cases FROM plan.demand_financialised GROUP BY ALL) d
    ON d.version_id = u.version_id AND d.material_code = u.material_code AND d.period = u.period
  WHERE u.bought AND u.complete GROUP BY ALL
),
rel AS (
  SELECT version_id, plant_code, period, SUM(CASE WHEN line = 'mat_bill' THEN released END) AS mat_bill,
         SUM(CASE WHEN line = 'mat_price' THEN released END) AS mat_price,
         SUM(CASE WHEN line = 'mat_usage' THEN released END) AS mat_usage,
         SUM(CASE WHEN line = 'material_whole' THEN released END) AS material_whole,
         SUM(CASE WHEN line = 'lab_bill' THEN released END) AS lab_bill,
         SUM(CASE WHEN line = 'lab_mix' THEN released END) AS lab_mix,
         SUM(CASE WHEN line = 'lab_rate' THEN released END) AS lab_rate,
         SUM(CASE WHEN line = 'lab_eff' THEN released END) AS lab_eff,
         SUM(CASE WHEN line = 'labour_whole' THEN released END) AS labour_whole,
         SUM(CASE WHEN line = 'var_oh' THEN released END) AS var_oh,
         SUM(CASE WHEN line = 'standard_moved' THEN released END) AS standard_moved
  FROM plan.finished_stock_line GROUP BY ALL
),
typed_fixed AS (
  SELECT v.version_id, v.plant_code, v.period, SUM(c.made * v.fixed_oh) AS fixed_case, ANY_VALUE(v.set_on) AS set_on
  FROM plan.cost_variance v JOIN plan.cases_made c ON c.version_id = v.version_id AND c.material_code = v.material_code AND c.period = v.period GROUP BY ALL
),
fv AS (SELECT version_id, plant_code, period, SUM(as_budgeted) AS as_budgeted, SUM(spending) AS spending, SUM(volume) AS volume, SUM(idle) AS idle FROM plan.fixed_variance GROUP BY ALL),
plan_rows AS (
  SELECT s.version_id, s.plant_code, s.period, 'plan' AS basis, t.set_on, s.cases + COALESCE(b.cases, 0) AS cases, s.cases_made, s.at_standard,
         r.mat_bill, r.mat_price, r.mat_usage, r.material_whole, r.lab_bill, r.lab_mix, r.lab_rate, r.lab_eff, r.labour_whole, r.var_oh, r.standard_moved, t.fixed_case,
         CASE WHEN a.fixed_held THEN f.as_budgeted END AS fixed_as_budgeted, CASE WHEN a.fixed_held THEN f.spending END AS fixed_spending,
         CASE WHEN a.fixed_held THEN f.volume END AS fixed_volume, CASE WHEN a.fixed_held THEN f.idle END AS idle,
         CASE WHEN NOT COALESCE(a.fixed_held, FALSE) THEN a.under_absorbed END AS not_absorbed,
         CASE WHEN s.no_standard IS NOT NULL OR b.cost IS NOT NULL THEN COALESCE(s.no_standard, 0) + COALESCE(b.cost, 0) END AS no_standard,
         s.out_of_stock + COALESCE(b.cost, 0) + COALESCE(t.fixed_case, 0) + COALESCE(a.under_absorbed, 0) AS as_reported
  FROM stock s
  LEFT JOIN rel r ON r.version_id = s.version_id AND r.plant_code = s.plant_code AND r.period = s.period
  LEFT JOIN bought b ON b.version_id = s.version_id AND b.plant_code = s.plant_code AND b.period = s.period
  LEFT JOIN typed_fixed t ON t.version_id = s.version_id AND t.plant_code = s.plant_code AND t.period = s.period
  LEFT JOIN plan.standard_absorption a ON a.version_id = s.version_id AND a.plant_code = s.plant_code AND a.period = s.period
  LEFT JOIN fv f ON f.version_id = s.version_id AND f.plant_code = s.plant_code AND f.period = s.period
),
act AS (
  SELECT version_id, plant_code, period, ANY_VALUE(set_on) AS set_on, ANY_VALUE(cases) AS cases, BOOL_OR(has_standard) AS has_standard,
         SUM(absorbed) AS at_standard,
         SUM(CASE WHEN component = 'material' THEN variance END) AS material_whole,
         SUM(CASE WHEN component = 'labour' THEN variance END) AS labour_whole,
         SUM(CASE WHEN component = 'variable_overhead' THEN variance END) AS var_oh,
         SUM(spending) AS fixed_spending, SUM(volume) AS fixed_volume,
         SUM(CASE WHEN NOT has_standard THEN actual END) AS no_standard, SUM(actual) AS as_reported
  FROM plan.actual_cost_pool WHERE version_id <> 'ACTUAL' GROUP BY ALL
),
act_rows AS (
  SELECT x.version_id, a.plant_code, a.period, 'actual' AS basis, a.set_on, a.cases, NULL::DOUBLE AS cases_made, a.at_standard,
         NULL::DOUBLE AS mat_bill, NULL::DOUBLE AS mat_price, NULL::DOUBLE AS mat_usage, a.material_whole, NULL::DOUBLE AS lab_bill, NULL::DOUBLE AS lab_mix,
         NULL::DOUBLE AS lab_rate, NULL::DOUBLE AS lab_eff, a.labour_whole, a.var_oh, NULL::DOUBLE AS standard_moved, NULL::DOUBLE AS fixed_case,
         NULL::DOUBLE AS fixed_as_budgeted, a.fixed_spending, a.fixed_volume, NULL::DOUBLE AS idle, NULL::DOUBLE AS not_absorbed, a.no_standard, a.as_reported
  FROM act a JOIN versions x ON x.version_id = a.version_id AND a.period <= x.from_period
)
SELECT r.*, p.fiscal_year::INT AS fiscal_year,
       COALESCE(at_standard, 0) + COALESCE(mat_bill, 0) + COALESCE(mat_price, 0) + COALESCE(mat_usage, 0) + COALESCE(material_whole, 0) + COALESCE(lab_bill, 0) + COALESCE(lab_mix, 0) + COALESCE(lab_rate, 0) + COALESCE(lab_eff, 0) + COALESCE(labour_whole, 0) + COALESCE(var_oh, 0) + COALESCE(standard_moved, 0) + COALESCE(fixed_case, 0) + COALESCE(fixed_as_budgeted, 0) + COALESCE(fixed_spending, 0) + COALESCE(fixed_volume, 0) + COALESCE(not_absorbed, 0) + COALESCE(no_standard, 0) AS lines_sum
FROM (SELECT * FROM plan_rows UNION ALL SELECT * FROM act_rows) r JOIN dims.dim_period p ON p.period = r.period
