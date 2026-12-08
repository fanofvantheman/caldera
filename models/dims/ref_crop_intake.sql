/* Intake delivered by each contract element in a season (ambiguity #305 (b)): what supplier performance reads a grower's
   estimates against. The world's rows stand in for the ERP's goods receipts by field; Caldera loads none. */
MODEL (name dims.ref_crop_intake, kind FULL, grain (element_code, fiscal_year));
SELECT element_code::TEXT AS element_code, TRY_CAST(fiscal_year::TEXT AS DOUBLE)::INT AS fiscal_year, SUM(TRY_CAST(delivered_quantity::TEXT AS DOUBLE)) AS delivered_quantity
FROM bronze.ref_crop_intake GROUP BY 1, 2
