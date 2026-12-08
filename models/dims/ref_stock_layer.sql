/* The opening's age (ambiguity #303 (g)): the ERP's batches read as layers of quantity and receipt date, the lot dropped —
   here each layer a share of the opening and its age in periods at the close, since the opening itself is a stand-in
   (dims.ref_key_material). A key material with none opens as one layer received at the close. The world's rows. */
MODEL (name dims.ref_stock_layer, kind FULL, grain (input_code, plant_code, age_periods));
SELECT input_code::TEXT AS input_code, plant_code::TEXT AS plant_code, TRY_CAST(age_periods::TEXT AS DOUBLE)::INT AS age_periods,
       SUM(TRY_CAST(share::TEXT AS DOUBLE)) AS share
FROM bronze.ref_stock_layer
GROUP BY 1, 2, 3
