/* Direct labour per case by version × material × period at the material's primary plant: the route's crew ÷ its cases an
   hour ÷ the plant's efficiency assumption (the share of the route's rate achieved; 100 until someone moves it) × the
   loaded hourly rate of the plant's production halls' positions in the period (the labour model: wages and
   on-costs over paid hours, plan.labour_class_rate by classification). Read by the direct labour pool and, through the cases, by what indirect labour is left
   (DEC-20261115-04 point 2: direct or indirect is read from the route). Where an alternate bill is in use for the material
   in the period and adds hours before the line (plan.bill_in_use, dims.ref_bill; ambiguity #289, #293), the crew's hours
   a case carry them too, counted with the product's hours on its line. The two are kept apart beside the whole — the
   route's hours and the hours the bill adds — as the standard reads them apart (ambiguity #367 (f)). */
MODEL (name plan.planned_labour, kind FULL, grain (version_id, material_code, period));
WITH versions AS (SELECT version_id, from_period, plan_through FROM dims.ctl_version WHERE version_kind <> 'actual' AND from_period IS NOT NULL),
route AS (SELECT material_code, plant_code, line_code, rate_cases_per_hour FROM dims.ref_route WHERE is_primary),
mats AS (SELECT DISTINCT d.version_id, d.material_code, d.period FROM plan.demand_financialised d JOIN versions v USING (version_id)
         WHERE d.period > v.from_period AND d.period <= v.plan_through),
rate AS (SELECT version_id, plant_code, period, SUM(cost) / NULLIF(SUM(hours), 0) AS loaded_rate FROM plan.labour_class_rate GROUP BY ALL)
SELECT m.version_id, m.material_code, m.period, r.plant_code,
       cr.crew * (1 / NULLIF(r.rate_cases_per_hour, 0) / (COALESCE(e.value, 100) / 100) + COALESCE(bh.added_hours_per_k, 0) / 1000) AS crew_hours, rt.loaded_rate,
       cr.crew * (1 / NULLIF(r.rate_cases_per_hour, 0) / (COALESCE(e.value, 100) / 100) + COALESCE(bh.added_hours_per_k, 0) / 1000) * rt.loaded_rate AS labour_cost,
       COALESCE(e.value, 100) AS efficiency_pct, COALESCE(bh.added_hours_per_k, 0) AS added_hours_per_k,
       cr.crew / NULLIF(r.rate_cases_per_hour, 0) / (COALESCE(e.value, 100) / 100) AS route_hours,
       cr.crew * COALESCE(bh.added_hours_per_k, 0) / 1000 AS added_hours
FROM mats m JOIN route r USING (material_code) LEFT JOIN dims.ref_line_crew cr ON cr.line_code = r.line_code
LEFT JOIN rate rt ON rt.version_id = m.version_id AND rt.plant_code = r.plant_code AND rt.period = m.period
LEFT JOIN plan.assumption_in_force e ON e.version_id = m.version_id AND e.period = m.period AND e.assumption_code = 'EFFICIENCY_' || r.plant_code
LEFT JOIN plan.bill_in_use bu ON bu.version_id = m.version_id AND bu.plant_code = r.plant_code AND bu.material_code = m.material_code AND bu.period = m.period
LEFT JOIN dims.ref_bill bh ON bh.plant_code = r.plant_code AND bh.parent_material = m.material_code AND bh.bill_code = bu.bill_code
