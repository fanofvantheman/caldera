/* Freight typed by logistics against a transfer standing in the main plan (ambiguity #375 (d), #377 (c)): one amount for the
   whole transfer — a material, from, to, a period — on a plan, the latest standing; an emptied cell (no amount) takes it
   away, and the worked amount stands again. Typed where the transfers stand, on the Transfers page, by whoever prepares the
   fact `transfer_freight`; each save is its push. A planner's own plan no longer keeps freight. Amounts kept in a plan of
   one's own before are carried once onto the main plan's transfers they match, as acts of this register. */
MODEL (name plan.transfer_freight_act, kind FULL, grain (version_id, input_code, from_plant, to_plant, period));
SELECT act_id::TEXT AS act_id, version_id::TEXT AS version_id, input_code::TEXT AS input_code, from_plant::TEXT AS from_plant, to_plant::TEXT AS to_plant,
       period::TEXT AS period, TRY_CAST(NULLIF(amount::TEXT, '') AS DOUBLE) AS amount, entered_by::TEXT AS entered_by, entered_at::TEXT AS entered_at
FROM bronze.reg_transfer_freight
WHERE NULLIF(act_id::TEXT, '') IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY version_id, input_code, from_plant, to_plant, period ORDER BY entered_at DESC, source_file DESC, file_row_number DESC) = 1
