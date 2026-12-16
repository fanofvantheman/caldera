/* The planned requirement (ambiguity #387): what production is planned to draw of each key raw material at each plant in each
   period, as its owner holds it — a fact beside the calculated requirement (plan.material_requirement), never worked again as
   that moves. Its owner fills it from their own plan's calculation, adjusts it there with a reason, and pushes it whole, a plant
   at a time: the push is written as the standing-purchasing-<plan>-planned_requirement-<plant>-… file of this register, its
   first row naming the plan and the plant alone, so an empty piece still stands; the last piece of a plant stands.
   In a plan where nothing has been pushed at a plant, the planned requirement there is the calculation, and reads not yet
   pushed (#387 (g)): a plan nobody has touched is as it was. From the first push it is what was pushed — a cell not in the
   piece is nothing — and it moves only by the next. `calculated` is the requirement as worked now, beside it; `adjusted` and
   `reason` are as the owner pushed them. Read by the material balance, which is worked from it (plan.material_stock). */
MODEL (name plan.planned_requirement, kind FULL, grain (version_id, input_code, plant_code, period));
WITH acts AS (
  SELECT version_id::TEXT AS version_id, NULLIF(input_code::TEXT, '') AS input_code, plant_code::TEXT AS plant_code, NULLIF(period::TEXT, '') AS period,
         TRY_CAST(NULLIF(quantity::TEXT, '') AS DOUBLE) AS quantity, LOWER(COALESCE(adjusted::TEXT, '')) IN ('true', '1', 'y') AS adjusted,
         NULLIF(reason::TEXT, '') AS reason, entered_by::TEXT AS entered_by, entered_at::TEXT AS entered_at, source_file
  FROM bronze.reg_planned_requirement
  WHERE COALESCE(source_file, '') LIKE 'standing-%'
),
pieces AS (                                             -- the piece standing at each plant: the last file placed for it
  SELECT version_id, plant_code, MAX(source_file) AS source_file, MAX(entered_at) AS pushed_at FROM acts WHERE input_code IS NULL GROUP BY 1, 2
),
pushed AS (
  SELECT a.* FROM acts a JOIN pieces p USING (version_id, plant_code, source_file) WHERE a.input_code IS NOT NULL
),
calc AS (SELECT version_id, input_code, plant_code, period, quantity FROM plan.material_requirement),
cells AS (SELECT version_id, input_code, plant_code, period FROM calc UNION SELECT version_id, input_code, plant_code, period FROM pushed)
SELECT k.version_id, k.input_code, k.plant_code, k.period,
       CASE WHEN p.plant_code IS NOT NULL THEN COALESCE(a.quantity, 0.0) ELSE COALESCE(c.quantity, 0.0) END AS quantity,
       COALESCE(c.quantity, 0.0) AS calculated,
       p.plant_code IS NOT NULL AS pushed, COALESCE(a.adjusted, FALSE) AS adjusted, a.reason, p.pushed_at
FROM cells k
LEFT JOIN calc c USING (version_id, input_code, plant_code, period)
LEFT JOIN pieces p USING (version_id, plant_code)
LEFT JOIN pushed a USING (version_id, input_code, plant_code, period)
