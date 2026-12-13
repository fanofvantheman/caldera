/* The bills that make an intermediate from another material (ambiguity #302, #308 (b)): at a plant, the material taken, the
   material made, the yield (% of what is taken that is made) and the conversion cost a unit made. Apart from the bills of
   products (dims.ref_bill), so no reader of those meets them. Read by the allocation of supply in a planner's own plan;
   an intermediate's cost of making is the cost basis the material taken left its own balance at in the period ÷ the yield
   + the conversion cost, so the value leaving that balance is the value arriving in the intermediate's, plus conversion. The world's rows. */
MODEL (name dims.ref_making_bill, kind FULL, grain (bill_code));
SELECT bill_code::TEXT AS bill_code, bill_name::TEXT AS bill_name, plant_code::TEXT AS plant_code, input_code::TEXT AS input_code,
       output_code::TEXT AS output_code, TRY_CAST(yield_pct::TEXT AS DOUBLE) AS yield_pct, TRY_CAST(NULLIF(conversion_cost::TEXT, '') AS DOUBLE) AS conversion_cost
FROM bronze.ref_making_bill
