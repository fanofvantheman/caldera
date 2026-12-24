AUDIT (name plan_figure_one_owner);
/* blocking: a key figure has exactly one owning plan (DEC-20261124-05 point 2) — owned by two, it has two numbers */
SELECT key_figure, COUNT(*) AS owners FROM @this_model WHERE relation = 'owns' GROUP BY key_figure HAVING COUNT(*) > 1;

AUDIT (name plan_figure_read_from_owner);
/* blocking: a figure read from a plan kind is read from the kind that owns it; a kind does not read what it owns; a
   figure is read from a plan kind, an IBP stage, the record or the IBP plan's assumption */
SELECT r.plan_kind, r.key_figure, r.read_from FROM @this_model r
WHERE r.relation = 'reads' AND (
      (r.read_from_plan AND NOT EXISTS (SELECT 1 FROM @this_model o WHERE o.relation = 'owns' AND o.plan_kind = r.read_from AND o.key_figure = r.key_figure))
   OR EXISTS (SELECT 1 FROM @this_model o WHERE o.relation = 'owns' AND o.plan_kind = r.plan_kind AND o.key_figure = r.key_figure)
   OR NOT r.read_from_known);

AUDIT (name plan_figure_kind_known);
/* blocking: a row for a plan kind the list does not have, or a relation that is neither */
SELECT plan_kind, key_figure, relation FROM @this_model WHERE NOT kind_known OR relation NOT IN ('owns', 'reads');

AUDIT (name plan_actuals_copied);
/* blocking: every plan holds its own copy of the actuals for each of its actual periods — the periods to its Actual to in
   the fiscal year its horizon starts in (ambiguity #417 (xiv)); a plan without one would read nothing as actual */
WITH h AS (SELECT period, fiscal_year FROM dims.dim_period),
want AS (
  SELECT v.version_id, p.period FROM dims.ctl_version v
  JOIN h s ON s.period = v.horizon_start
  JOIN dims.dim_period p ON p.fiscal_year = s.fiscal_year AND p.period <= v.from_period AND p.period < v.horizon_start AND p.period_state = 'CLOSED'
  WHERE v.version_kind <> 'actual'
)
SELECT w.version_id, w.period FROM want w
WHERE NOT EXISTS (SELECT 1 FROM @this_model c WHERE c.version_id = w.version_id AND c.period = w.period);
