/* The freight on transfers between plants as last published on a Plan (ambiguity #288, #292): logistics' amount for each
   transfer, carried with it in the published-purchasing-<plan>-… file of the register as the transfer's third row
   (freight, at the plant it leaves, the amount in the price column). Booked as a cost of the period it moves in, on 6510
   Freight between plants in the logistics cost centre (entity CF): the opex schedule fills that line from here. The
   transfer's value and the receiving plant's cost basis are untouched. */
MODEL (name plan.transfer_freight, kind FULL, grain (version_id, input_code, from_plant, to_plant, period));
WITH rows AS (
  SELECT regexp_replace(act_id::TEXT, '-[OIF]$', '') AS act_id, action::TEXT AS action, version_id::TEXT AS version_id, input_code::TEXT AS input_code,
         plant_code::TEXT AS plant_code, period::TEXT AS period, TRY_CAST(NULLIF(price::TEXT, '') AS DOUBLE) AS amount,
         entered_by::TEXT AS entered_by, entered_at::TEXT AS entered_at
  FROM bronze.reg_purchase_act
  WHERE COALESCE(source_file, '') LIKE 'published-%' AND action::TEXT IN ('freight', 'move_in')
)
SELECT f.act_id, f.version_id, f.input_code, f.plant_code AS from_plant, i.plant_code AS to_plant, f.period, f.amount,
       'CF' AS entity_code, 'CC_LOG' AS cost_centre_code, '6510' AS account_code, f.entered_by, f.entered_at
FROM rows f JOIN rows i ON i.act_id = f.act_id AND i.version_id = f.version_id AND i.action = 'move_in'
WHERE f.action = 'freight' AND f.amount IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY f.version_id, f.input_code, f.plant_code, i.plant_code, f.period ORDER BY f.entered_at DESC, f.act_id DESC) = 1
