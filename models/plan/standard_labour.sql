/* The standard's labour, classification by classification: material × plant × fiscal year × classification, set on the
   business plan of the year beside the standard's inputs (plan.standard_input; ambiguity #367 (c), (f)) — each
   classification's standard share of the plant's paid hours and its standard loaded rate, read from the business plan's
   labour model at the plant (plan.labour_class_rate) over its year, weighted as the standard rate is: by the material's
   hours on the business plan's own cases in each period. So the classifications at their standard shares and rates make
   the standard rate (Σ share × rate = plan.standard_cost.std_rate), and the planned loaded rate less the standard's
   splits into mix and rate with nothing over. A year with no business plan, or a material it plans no cases of, has none. */
MODEL (name plan.standard_labour, kind FULL, grain (material_code, plant_code, fiscal_year, classification));
WITH bp AS (
  SELECT fiscal_year::INT AS fiscal_year, version_id AS bp_version FROM dims.ctl_version
  WHERE version_kind = 'business_plan' AND base_version IS NULL
  QUALIFY ROW_NUMBER() OVER (PARTITION BY fiscal_year ORDER BY named_on, version_id) = 1
),
cases AS (SELECT version_id, material_code, period, weight AS cases FROM plan.cases_made),    -- as the standard's other averages: on the cases made (ambiguity #475)
w AS (                                                -- the weight of each of the business plan's periods: the material's hours on its cases
  SELECT l.material_code, l.plant_code, b.fiscal_year, b.bp_version, l.version_id, l.period, l.crew_hours * c.cases AS w
  FROM plan.planned_labour l JOIN dims.dim_period p ON p.period = l.period
  JOIN bp b ON b.bp_version = l.version_id AND b.fiscal_year = p.fiscal_year::INT
  JOIN cases c ON c.version_id = l.version_id AND c.material_code = l.material_code AND c.period = l.period
  WHERE c.cases > 0
)
SELECT w.material_code, w.plant_code, w.fiscal_year, k.classification, ANY_VALUE(w.bp_version) AS set_on,
       SUM(w.w * k.share) / NULLIF(ANY_VALUE(t.w), 0) AS std_share,
       SUM(w.w * k.share * k.rate) / NULLIF(SUM(w.w * k.share), 0) AS std_rate
FROM w
JOIN plan.labour_class_rate k ON k.version_id = w.version_id AND k.plant_code = w.plant_code AND k.period = w.period
JOIN (SELECT material_code, plant_code, fiscal_year, SUM(w) AS w FROM w GROUP BY ALL) t
  ON t.material_code = w.material_code AND t.plant_code = w.plant_code AND t.fiscal_year = w.fiscal_year
GROUP BY w.material_code, w.plant_code, w.fiscal_year, k.classification
HAVING SUM(w.w * k.share) > 0
