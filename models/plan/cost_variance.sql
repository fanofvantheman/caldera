/* The planned unit cost against the standard, by version × material × period, each line calculated and never entered
   (DEC-20261116-02 point 5; ambiguity #367). A variance is planned − standard: positive is adverse, negative favourable.
   The standard is what was expected when it was set, the bills expected included, so only a departure from it reads.
   Material, input by input (an input either side lacks has nil quantity there; every input an approved bill takes has a
   standard price, plan.standard_input):
     material bill    (the quantity the bill in use takes before the plant's usage assumption − the standard's) × the
                      standard price — the bill run other than as the standard expected
     material usage   (the planned quantity − the bill in use's) less the standard's own allowance over its bill, × the
                      standard price — what the plant takes against the bill it ran
     material price   (planned price − standard price) × planned quantity
   Labour, a case (hours a case; the standard's route hours and the hours its bills add are kept apart):
     labour bill      (the hours the bill in use adds − the standard's added hours) × the standard rate
     labour efficiency (the route's hours − the standard's route hours) × the standard rate — measured against the line
                      the case ran on
     labour mix       Σ classifications (planned share of paid hours − standard share) × standard rate, on the planned
                      hours; a classification the standard has not is mix at its planned rate (plan.labour_class_rate,
                      plan.standard_labour)
     labour rate      Σ classifications (planned rate − standard rate) × planned share, on the planned hours
   The bill's two parts are one figure for the choice of bill: var_bill.
     variable overhead planned − standard, the sum of its pools
     fixed overhead   planned − standard per case: nil where the rate is held from the business plan of the year
   The lines sum to the planned unit cost less the standard on every cell, refused by the build where they do not
   (audit cost_variance_lines_sum). A period of a year with no standard for the material reads none. Fixed overhead's
   spending and volume are a plant's money, not a case's: plan.fixed_variance.
   A component typed over its drivers (DEC-20261116-02 point 7) has no lines to split: its variance is read whole —
   material or labour planned − standard, the split lines empty. */
MODEL (name plan.cost_variance, kind FULL, grain (version_id, material_code, period), audits (cost_variance_lines_sum));
WITH u AS (
  SELECT u.*, p.fiscal_year::INT AS fiscal_year, l.route_hours, l.added_hours
  FROM plan.planned_unit_cost u JOIN dims.dim_period p ON p.period = u.period
  LEFT JOIN plan.planned_labour l ON l.version_id = u.version_id AND l.material_code = u.material_code AND l.period = u.period
),
s AS (SELECT * FROM plan.standard_cost),
pin AS (SELECT version_id, material_code, period, input_code, quantity, bill_quantity, price FROM plan.planned_material_input),
sin AS (                                              -- the standard's inputs laid on every cell of its material and year
  SELECT u.version_id, u.material_code, u.period, si.input_code, si.std_quantity, si.std_bill_quantity, si.std_price
  FROM u JOIN plan.standard_input si ON si.material_code = u.material_code AND si.plant_code = u.plant_code AND si.fiscal_year = u.fiscal_year
),
inputs AS (
  SELECT version_id, material_code, period,
         SUM((qb - sqb) * sp) AS mat_bill,
         SUM(((qp - qb) - (sq - sqb)) * sp) AS mat_usage,
         SUM((pp - sp) * qp) AS mat_price
  FROM (
    SELECT COALESCE(pin.version_id, sin.version_id) AS version_id, COALESCE(pin.material_code, sin.material_code) AS material_code,
           COALESCE(pin.period, sin.period) AS period,
           COALESCE(pin.quantity, 0) AS qp, COALESCE(pin.bill_quantity, 0) AS qb, COALESCE(pin.price, 0) AS pp,
           COALESCE(sin.std_quantity, 0) AS sq, COALESCE(sin.std_bill_quantity, 0) AS sqb,
           COALESCE(sin.std_price, pin.price, 0) AS sp
    FROM pin FULL JOIN sin ON sin.version_id = pin.version_id AND sin.material_code = pin.material_code AND sin.period = pin.period AND sin.input_code = pin.input_code
  ) x GROUP BY ALL
),
pcl AS (                                              -- the planned shares and rates by classification laid on every cell
  SELECT u.version_id, u.material_code, u.period, k.classification, k.share, k.rate
  FROM u JOIN plan.labour_class_rate k ON k.version_id = u.version_id AND k.plant_code = u.plant_code AND k.period = u.period
),
scl AS (                                              -- the standard's, on every cell of its material and year
  SELECT u.version_id, u.material_code, u.period, k.classification, k.std_share, k.std_rate
  FROM u JOIN plan.standard_labour k ON k.material_code = u.material_code AND k.plant_code = u.plant_code AND k.fiscal_year = u.fiscal_year
),
classes AS (                                          -- mix and rate an hour
  SELECT COALESCE(pcl.version_id, scl.version_id) AS version_id, COALESCE(pcl.material_code, scl.material_code) AS material_code,
         COALESCE(pcl.period, scl.period) AS period,
         SUM(CASE WHEN scl.std_rate IS NULL THEN pcl.share * pcl.rate
                  WHEN pcl.share IS NULL THEN -scl.std_share * scl.std_rate
                  ELSE (pcl.share - scl.std_share) * scl.std_rate END) AS mix_an_hour,
         SUM(CASE WHEN scl.std_rate IS NOT NULL AND pcl.share IS NOT NULL THEN (pcl.rate - scl.std_rate) * pcl.share ELSE 0 END) AS rate_an_hour
  FROM pcl FULL JOIN scl ON scl.version_id = pcl.version_id AND scl.material_code = pcl.material_code AND scl.period = pcl.period AND scl.classification = pcl.classification
  GROUP BY ALL
),
lines AS (
  SELECT u.version_id, u.material_code, u.period,
         CASE WHEN NOT u.typed_material THEN COALESCE(i.mat_bill, 0) END AS mat_bill,
         CASE WHEN NOT u.typed_material THEN COALESCE(i.mat_price, 0) END AS mat_price,
         CASE WHEN NOT u.typed_material THEN COALESCE(i.mat_usage, 0) END AS mat_usage,
         CASE WHEN NOT u.typed_labour THEN (u.added_hours - COALESCE(s.std_added_hours, 0)) * s.std_rate END AS lab_bill,
         CASE WHEN NOT u.typed_labour THEN (u.route_hours - (s.std_hours - COALESCE(s.std_added_hours, 0))) * s.std_rate END AS lab_eff,
         CASE WHEN NOT u.typed_labour THEN c.mix_an_hour * u.crew_hours END AS lab_mix,
         CASE WHEN NOT u.typed_labour THEN c.rate_an_hour * u.crew_hours END AS lab_rate
  FROM u JOIN s ON s.material_code = u.material_code AND s.plant_code = u.plant_code AND s.fiscal_year = u.fiscal_year
  LEFT JOIN inputs i ON i.version_id = u.version_id AND i.material_code = u.material_code AND i.period = u.period
  LEFT JOIN classes c ON c.version_id = u.version_id AND c.material_code = u.material_code AND c.period = u.period
)
SELECT u.version_id, u.material_code, u.plant_code, u.period, u.fiscal_year, s.set_on,
       u.unit_cost, s.std_cost, s.std_material, s.std_labour, s.std_variable, s.std_fixed,
       u.crew_hours AS planned_hours, u.loaded_rate AS planned_rate, s.std_hours, s.std_rate,
       u.route_hours AS planned_route_hours, u.added_hours AS planned_added_hours, s.std_hours - COALESCE(s.std_added_hours, 0) AS std_route_hours,
       COALESCE(s.std_added_hours, 0) AS std_added_hours,
       x.mat_bill, x.mat_price, x.mat_usage, x.lab_bill, x.lab_mix, x.lab_rate, x.lab_eff,
       CASE WHEN NOT u.typed_material OR NOT u.typed_labour THEN COALESCE(x.mat_bill, 0) + COALESCE(x.lab_bill, 0) END AS var_bill,
       CASE WHEN u.typed_material THEN u.material_cost - s.std_material ELSE x.mat_bill + x.mat_price + x.mat_usage END AS var_material,
       CASE WHEN u.typed_labour THEN u.labour_cost - s.std_labour ELSE x.lab_bill + x.lab_mix + x.lab_rate + x.lab_eff END AS var_labour,
       u.variable_overhead - s.std_variable AS var_oh,
       u.fixed_overhead - s.std_fixed AS fixed_oh,
       u.unit_cost - s.std_cost AS var_total,
       u.typed_material, u.typed_labour, u.typed_variable, u.typed_fixed
FROM u JOIN s ON s.material_code = u.material_code AND s.plant_code = u.plant_code AND s.fiscal_year = u.fiscal_year
JOIN lines x ON x.version_id = u.version_id AND x.material_code = u.material_code AND x.period = u.period
WHERE u.complete
