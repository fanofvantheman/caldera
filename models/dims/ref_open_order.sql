/* The ERP's open orders (ambiguity #298, #303 (e)): a quantity placed with the supplier and not yet shipped — a purchase
   order line — read, typed by nobody. The ERP holds only the due date as it stands, so planning keeps each due date it has
   seen with the day it saw it: a row each. The latest seen stands (stands); its period is the one the due date falls in.
   A line delivered (delivered_on) is history, read by supplier performance and never by a balance; the day it was placed
   (ordered_on) gives the lead time it actually ran (ambiguity #305 (a)). The world's rows
   stand in for the ERP's: Caldera loads none. */
MODEL (name dims.ref_open_order, kind FULL, grain (order_no, line_no, seen_on));
WITH o AS (
  SELECT order_no::TEXT AS order_no, line_no::TEXT AS line_no, NULLIF(supplier::TEXT, '') AS supplier, NULLIF(source_code::TEXT, '') AS source_code,
         input_code::TEXT AS input_code, plant_code::TEXT AS plant_code, TRY_CAST(NULLIF(quantity::TEXT, '') AS DOUBLE) AS quantity,
         TRY_CAST(NULLIF(ordered_on::TEXT, '') AS DATE) AS ordered_on, TRY_CAST(due_date::TEXT AS DATE) AS due_date, TRY_CAST(seen_on::TEXT AS DATE) AS seen_on,
         TRY_CAST(NULLIF(delivered_on::TEXT, '') AS DATE) AS delivered_on, TRY_CAST(NULLIF(delivered_quantity::TEXT, '') AS DOUBLE) AS delivered_quantity
  FROM bronze.ref_open_order
)
SELECT o.*, p.period::TEXT AS period,
       ROW_NUMBER() OVER (PARTITION BY o.order_no, o.line_no ORDER BY o.seen_on DESC) = 1 AS stands,
       FIRST_VALUE(o.due_date) OVER (PARTITION BY o.order_no, o.line_no ORDER BY o.seen_on) AS first_due,
       COUNT(*) OVER (PARTITION BY o.order_no, o.line_no) - 1 AS times_moved
FROM o LEFT JOIN dims.dim_period p ON o.due_date BETWEEN p.period_start AND p.period_end
