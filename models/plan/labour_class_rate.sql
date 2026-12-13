/* The plant's loaded hourly rate by classification, by version × plant × period: the labour model's production positions
   at the plant (plan.labour_line, by role), each classification's pay — wages and on-costs — over its paid hours, and its
   share of the plant's paid hours. The plant's loaded rate (plan.planned_labour) is Σ share × rate; who holds the
   positions moves the shares, an agreement moves the rates — labour mix and labour rate against the standard
   (plan.cost_variance; ambiguity #367 (c), (f)). */
MODEL (name plan.labour_class_rate, kind FULL, grain (version_id, plant_code, period, classification));
WITH x AS (
  SELECT l.version_id, c.plant_code, l.period, l.what AS classification,
         SUM(l.wages + l.on_costs) AS cost, SUM(l.fte * 38 * p.weeks_in_period) AS hours
  FROM plan.labour_line l
  JOIN plan.ref_cost_centre_plant c ON c.entity_code = l.entity_code AND c.cost_centre_code = l.cost_centre_code AND c.role = 'production'
  JOIN dims.dim_period p ON p.period = l.period
  WHERE l.model = 'role' GROUP BY ALL
)
SELECT version_id, plant_code, period, classification, cost, hours, cost / hours AS rate,
       hours / SUM(hours) OVER (PARTITION BY version_id, plant_code, period) AS share
FROM x WHERE hours > 0
