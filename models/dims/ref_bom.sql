/* The abbreviated bill of materials: finished material → key components, quantity per case, by plant, bill and version.
   Single-level rows; depth is a question for the explosion, not a column. A product at a plant has its standard bill and
   may have approved alternates (dims.ref_bill); each line names its bill. The yield is what was baked into the quantity,
   said — % of what is drawn that reaches the pack, where one is stated; the quantity stays what is drawn. Nothing reads
   these lines but through the bill in use (calc/bills.py; ambiguity #289, #293). */
MODEL (name dims.ref_bom, kind FULL, grain (bom_version, bill_code, plant_code, parent_material, component_material), audits (bom_component_known));
SELECT b.bom_version::TEXT AS bom_version, b.bill_code::TEXT AS bill_code, b.plant_code::TEXT AS plant_code, b.parent_material::TEXT AS parent_material,
       b.component_material::TEXT AS component_material, b.quantity_per_case::DOUBLE AS quantity_per_case, b.uom::TEXT AS uom,
       TRY_CAST(NULLIF(b.yield_pct::TEXT, '') AS DOUBLE) AS yield_pct,
       b.valid_from::DATE AS valid_from, NULLIF(b.valid_to::TEXT, '')::DATE AS valid_to,
       i.material_code IS NOT NULL AS component_known
FROM bronze.ref_bom b
LEFT JOIN bronze.dim_input_material i ON i.material_code = b.component_material
