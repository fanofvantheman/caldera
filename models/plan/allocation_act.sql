/* The allocation of supply standing in an IBP plan (ambiguity #302 (e), #308 (d)): what a key material at a plant in a period
   is made into (`make`, a making bill), packed as beyond demand (`pack`, a product), given in a shortage (`share`, a
   product) or sold (`sell`) — the central materials planner's, entered in a purchasing plan of their own and carried into
   the plan by a push, written as the standing-purchasing-<plan>-supply_allocation-<place>-… file of this register, a piece
   a place (#377 (c)); every file standing is read, and an allocation absent from its piece is gone. A piece's first row
   names only the plan, so an empty piece stands. A plan may arrive holding an allocation, as the world's register says — the season's
   pack, its owner's, pushed before the cycle opened (ambiguity #453 (a), #471): it stands at a plant until a piece pushed there replaces it. `cases` is what a pack or a share is in the product's cases, worked when it
   was entered. Read by the material balance (making, sales) and by the production requirement (packs and shares). */
MODEL (name plan.allocation_act, kind FULL, grain (act_id));
SELECT act_id::TEXT AS act_id, version_id::TEXT AS version_id, input_code::TEXT AS input_code, plant_code::TEXT AS plant_code, period::TEXT AS period,
       use_kind::TEXT AS use_kind, "use"::TEXT AS "use", TRY_CAST(NULLIF(quantity::TEXT, '') AS DOUBLE) AS quantity,
       TRY_CAST(NULLIF(cases::TEXT, '') AS DOUBLE) AS cases, entered_by::TEXT AS entered_by, entered_at::TEXT AS entered_at
FROM bronze.reg_allocation
WHERE NULLIF(use_kind::TEXT, '') IS NOT NULL
  AND (COALESCE(source_file, '') LIKE 'standing-%'
       OR NOT EXISTS (SELECT 1 FROM bronze.reg_allocation s WHERE COALESCE(s.source_file, '') LIKE 'standing-%' AND s.version_id = bronze.reg_allocation.version_id
                        AND COALESCE(s.plant_code, '') IN ('', bronze.reg_allocation.plant_code)))
