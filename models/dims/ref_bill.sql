/* The bills of materials a product has at a plant (ambiguity #289, #293, #389, #392): one list, read the same by every reader,
   of where each bill lives. `state`:
     erp          the ERP holds it — the extract as the ERP sends it (bronze.ref_bill); a bill the ERP sends later
                  (`arrives_on`) is not held before that day
     anticipated  planning holds it before the ERP does — written by whoever prepares the fact Bills of materials, held by no
                  plan (bronze.reg_bill, the latest act per bill; `act_id` names the save its lines were placed with), until a
                  person matches it to the ERP's bill (dims.provisional_succession, kind `bill`, ids plant|product|code) or the
                  ERP comes to hold its code for the product at the plant: from then the ERP's stands and this is not read
   A product at a plant has one primary — the bill it runs on where no other is in use (ambiguity #367 (d)): until the match,
   an anticipated primary stands, and an ERP primary arrived for the same product reads as another bill of it (#392 (d)).
   `primary_in_erp` keeps the ERP's own word, as a match reads it (primary for primary). Any other bill may be put in use (plan.bill_in_use). The approval loaded is the source's word, kept and shown, and stops
   nothing (#390). A bill may add line hours a thousand cases, counted with the product's hours on its line. */
MODEL (name dims.ref_bill, kind FULL, grain (plant_code, parent_material, bill_code), depends_on (dims.provisional_succession));
WITH erp AS (
  SELECT plant_code::TEXT AS plant_code, parent_material::TEXT AS parent_material, bill_code::TEXT AS bill_code, bill_name::TEXT AS bill_name,
         COALESCE(is_primary::TEXT, '') = 'Y' AS is_primary, COALESCE(approved::TEXT, '') = 'Y' AS approved,
         NULLIF(approved_by::TEXT, '') AS approved_by, NULLIF(approved_on::TEXT, '')::DATE AS approved_on,
         COALESCE(TRY_CAST(NULLIF(added_hours_per_k::TEXT, '') AS DOUBLE), 0) AS added_hours_per_k,
         COALESCE(is_primary::TEXT, '') = 'Y' AS primary_in_erp, 'erp' AS state, TRY_CAST(NULLIF(arrives_on::TEXT, '') AS DATE) AS arrived_on, NULL::TEXT AS written_by, NULL::TEXT AS written_on,
         NULL::TEXT AS act_id
  FROM bronze.ref_bill
  WHERE NULLIF(arrives_on::TEXT, '') IS NULL OR TRY_CAST(arrives_on AS DATE) <= (SELECT day FROM dims.the_day)   -- arrived by the day it is (ambiguity #451 (b))
),
acts AS (
  SELECT * FROM bronze.reg_bill WHERE NULLIF(plant_code::TEXT, '') IS NOT NULL
  QUALIFY ROW_NUMBER() OVER (PARTITION BY plant_code, parent_material, bill_code ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1
),
planned AS (
  SELECT a.plant_code::TEXT AS plant_code, a.parent_material::TEXT AS parent_material, a.bill_code::TEXT AS bill_code, a.bill_name::TEXT AS bill_name,
         COALESCE(a.is_primary::TEXT, '') = 'Y' AS is_primary, COALESCE(a.approved::TEXT, '') = 'Y' AS approved,
         NULLIF(a.approved_by::TEXT, '') AS approved_by, TRY_CAST(NULLIF(a.approved_on::TEXT, '') AS DATE) AS approved_on,
         COALESCE(TRY_CAST(NULLIF(a.added_hours_per_k::TEXT, '') AS DOUBLE), 0) AS added_hours_per_k,
         NULL::BOOLEAN AS primary_in_erp, 'anticipated' AS state, NULL::DATE AS arrived_on, a.set_by::TEXT AS written_by, a.set_on::TEXT AS written_on, a.act_id::TEXT AS act_id
  FROM acts a
  WHERE COALESCE(NULLIF(a.status::TEXT, ''), 'live') = 'live'
    AND NOT EXISTS (SELECT 1 FROM erp e WHERE e.plant_code = a.plant_code AND e.parent_material = a.parent_material AND e.bill_code = a.bill_code)
    AND a.plant_code || '|' || a.parent_material || '|' || a.bill_code NOT IN (SELECT provisional_id FROM dims.provisional_succession WHERE kind = 'bill')
)
SELECT e.* REPLACE (e.is_primary AND NOT EXISTS (SELECT 1 FROM planned p WHERE p.plant_code = e.plant_code AND p.parent_material = e.parent_material
                                                  AND p.is_primary) AS is_primary)
FROM erp e
UNION ALL BY NAME
SELECT * FROM planned
