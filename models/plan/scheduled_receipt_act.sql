/* The orders standing in an IBP plan as their owner pushed them (ambiguity #388 (e)): a push of scheduled receipts from a plan of
   one's own, a plant at a time, is written as the standing-purchasing-<plan>-scheduled_receipts-<plant>-… file of this register —
   every sighting of each order line at that plant the plan held, so how a date moved goes with it — its first row naming the
   plan and the plant alone, so a piece with no order in it still stands. The last piece of a plant stands; what it counts as is
   plan.scheduled_receipt. Each row carries the reference the order came with (`request_ref`) and what its owner said it
   answers (`link`, `link_reason`, `linked_by`, `linked_at`, ambiguity #391 (d)); the link is read across plans by the face,
   not here. */
MODEL (name plan.scheduled_receipt_act, kind FULL, grain (version_id, plant_code, order_no, line_no, seen_on));
WITH a AS (
  SELECT version_id::TEXT AS version_id, plant_code::TEXT AS plant_code, NULLIF(order_no::TEXT, '') AS order_no, NULLIF(line_no::TEXT, '') AS line_no,
         NULLIF(supplier::TEXT, '') AS supplier, NULLIF(source_code::TEXT, '') AS source_code, NULLIF(input_code::TEXT, '') AS input_code,
         TRY_CAST(NULLIF(quantity::TEXT, '') AS DOUBLE) AS quantity, TRY_CAST(NULLIF(ordered_on::TEXT, '') AS DATE) AS ordered_on,
         TRY_CAST(NULLIF(delivered_on::TEXT, '') AS DATE) AS delivered_on, TRY_CAST(NULLIF(delivered_quantity::TEXT, '') AS DOUBLE) AS delivered_quantity,
         TRY_CAST(NULLIF(due_date::TEXT, '') AS DATE) AS due_date, TRY_CAST(NULLIF(seen_on::TEXT, '') AS DATE) AS seen_on,
         NULLIF(request_ref::TEXT, '') AS request_ref, entered_by::TEXT AS entered_by, entered_at::TEXT AS entered_at, source_file
  FROM bronze.reg_scheduled_receipt
  WHERE COALESCE(source_file, '') LIKE 'standing-%'
),
last AS (SELECT version_id, plant_code, MAX(source_file) AS source_file FROM a GROUP BY 1, 2)
SELECT a.version_id, a.plant_code, a.order_no, a.line_no, a.supplier, a.source_code, a.input_code, a.quantity, a.ordered_on, a.delivered_on,
       a.delivered_quantity, a.due_date, a.seen_on, a.request_ref, a.entered_by, a.entered_at
FROM a JOIN last USING (version_id, plant_code, source_file)
