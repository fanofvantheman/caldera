/* The ERP's open orders (ambiguity #298, #303 (e)): a quantity placed with the supplier and not yet shipped — a purchase
   order line — read, typed by nobody. The ERP holds only the due date as it stands, so planning keeps each due date it has
   seen with the day it saw it: a row each. The latest seen stands (stands); its period is the one the due date falls in.
   A line delivered (delivered_on) is history, read by supplier performance and never by a balance; the day it was placed
   (ordered_on) gives the lead time it actually ran (ambiguity #305 (a)). The world's rows
   stand in for the ERP's: Caldera loads none. The extract is loaded with the world; what the ERP is seen to hold during the
   cycle arrives as rows of a register the landing feeds (bronze.reg_open_order, ambiguity #388 (d)), the same columns, each
   marked `during_cycle`. What a plan reads of them is plan.scheduled_receipt, never this table. An order seen during the cycle
   may carry the reference of the request to buy it answers (`request_ref`, ambiguity #391 (c)); the extract loaded with the
   world carries none. */
MODEL (name dims.ref_open_order, kind FULL, grain (order_no, line_no, seen_on));
WITH o AS (
  SELECT order_no::TEXT AS order_no, line_no::TEXT AS line_no, NULLIF(supplier::TEXT, '') AS supplier, NULLIF(source_code::TEXT, '') AS source_code,
         input_code::TEXT AS input_code, plant_code::TEXT AS plant_code, TRY_CAST(NULLIF(quantity::TEXT, '') AS DOUBLE) AS quantity,
         TRY_CAST(NULLIF(ordered_on::TEXT, '') AS DATE) AS ordered_on, TRY_CAST(due_date::TEXT AS DATE) AS due_date, TRY_CAST(seen_on::TEXT AS DATE) AS seen_on,
         TRY_CAST(NULLIF(delivered_on::TEXT, '') AS DATE) AS delivered_on, TRY_CAST(NULLIF(delivered_quantity::TEXT, '') AS DOUBLE) AS delivered_quantity
  , FALSE AS during_cycle, NULL::TEXT AS request_ref
  FROM bronze.ref_open_order
  UNION ALL
  SELECT order_no::TEXT, line_no::TEXT, NULLIF(supplier::TEXT, ''), NULLIF(source_code::TEXT, ''), input_code::TEXT, plant_code::TEXT,
         TRY_CAST(NULLIF(quantity::TEXT, '') AS DOUBLE), TRY_CAST(NULLIF(ordered_on::TEXT, '') AS DATE), TRY_CAST(due_date::TEXT AS DATE),
         TRY_CAST(seen_on::TEXT AS DATE), TRY_CAST(NULLIF(delivered_on::TEXT, '') AS DATE), TRY_CAST(NULLIF(delivered_quantity::TEXT, '') AS DOUBLE), TRUE,
         NULLIF(request_ref::TEXT, '')
  FROM bronze.reg_open_order
  WHERE NULLIF(order_no::TEXT, '') IS NOT NULL
)
SELECT o.*, p.period::TEXT AS period,
       ROW_NUMBER() OVER (PARTITION BY o.order_no, o.line_no ORDER BY o.seen_on DESC) = 1 AS stands,
       FIRST_VALUE(o.due_date) OVER (PARTITION BY o.order_no, o.line_no ORDER BY o.seen_on) AS first_due,
       COUNT(*) OVER (PARTITION BY o.order_no, o.line_no) - 1 AS times_moved
FROM o LEFT JOIN dims.dim_period p ON o.due_date BETWEEN p.period_start AND p.period_end
