/* The transfers between plants as last published on a Plan (DEC-20261123-01 points 12–13; ambiguity #282): the two rows
   a transfer in the published-purchasing-<plan>-… file of the register, replaced whole at the next publication. The stages
   after supply read these and not the transfers as sent (plan.transfer_act). */
MODEL (name plan.transfer_published, kind FULL, grain (version_id, input_code, from_plant, to_plant, period));
WITH sides AS (
  SELECT regexp_replace(act_id::TEXT, '-[OI]$', '') AS act_id, action::TEXT AS action, version_id::TEXT AS version_id, input_code::TEXT AS input_code,
         plant_code::TEXT AS plant_code, period::TEXT AS period, TRY_CAST(NULLIF(quantity::TEXT, '') AS DOUBLE) AS quantity,
         reason::TEXT AS reason, entered_by::TEXT AS entered_by, entered_at::TEXT AS entered_at
  FROM bronze.reg_purchase_act
  WHERE COALESCE(source_file, '') LIKE 'published-%' AND action::TEXT IN ('move_out', 'move_in')
)
SELECT o.act_id, o.version_id, o.input_code, o.plant_code AS from_plant, i.plant_code AS to_plant, o.period, o.quantity, o.reason, o.entered_by, o.entered_at
FROM sides o JOIN sides i ON i.act_id = o.act_id AND i.version_id = o.version_id AND i.action = 'move_in'
WHERE o.action = 'move_out' AND o.quantity > 0
QUALIFY ROW_NUMBER() OVER (PARTITION BY o.version_id, o.input_code, o.plant_code, i.plant_code, o.period ORDER BY o.entered_at DESC, o.act_id DESC) = 1
