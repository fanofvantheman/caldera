/* The bills of materials a product has at a plant (ambiguity #289, #293): its primary bill — the one it runs on where
   no bill is in use (ambiguity #367 (d)) — and any named alternate Quality
   has approved for use — reference data, approved before planning sees it; planning chooses among approved bills
   (plan.bill_in_use) and never designs one. A bill may add line hours a thousand cases (an alternate input prepared
   before the line), counted with the product's hours on its line. */
MODEL (name dims.ref_bill, kind FULL, grain (plant_code, parent_material, bill_code));
SELECT plant_code::TEXT AS plant_code, parent_material::TEXT AS parent_material, bill_code::TEXT AS bill_code, bill_name::TEXT AS bill_name,
       COALESCE(is_primary::TEXT, '') = 'Y' AS is_primary, COALESCE(approved::TEXT, '') = 'Y' AS approved,
       NULLIF(approved_by::TEXT, '') AS approved_by, NULLIF(approved_on::TEXT, '')::DATE AS approved_on,
       COALESCE(TRY_CAST(NULLIF(added_hours_per_k::TEXT, '') AS DOUBLE), 0) AS added_hours_per_k
FROM bronze.ref_bill
