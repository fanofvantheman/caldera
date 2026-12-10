/* The opening's days of life left (ambiguity #303 (g), #336 (b)): the ERP's batches read as layers of quantity and days of
   life left at the close, the lot dropped — here each layer a share of the opening, since the opening itself is a stand-in
   (dims.ref_key_material). A key material with none opens as one layer at its full life. The world's rows. */
MODEL (name dims.ref_stock_layer, kind FULL, grain (input_code, plant_code, days_left));
SELECT input_code::TEXT AS input_code, plant_code::TEXT AS plant_code, TRY_CAST(days_left::TEXT AS DOUBLE)::INT AS days_left,
       SUM(TRY_CAST(share::TEXT AS DOUBLE)) AS share
FROM bronze.ref_stock_layer
GROUP BY 1, 2, 3
