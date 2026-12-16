/* The abbreviated bill of materials: finished material → key components, quantity per case, by plant, bill and version.
   Single-level rows; depth is a question for the explosion, not a column. The lines of every bill dims.ref_bill holds: the
   ERP's as it sends them, and a bill planning holds as last saved (bronze.reg_bill_line, the save its header names; version
   PLANNING) — a changed recipe being a new bill with its own code, never a second version under the same one (ambiguity
   #389, #392 (c)). The yield is what was baked into the quantity, said — % of what is drawn that reaches the pack, where one
   is stated; the quantity stays what is drawn. Nothing reads these lines but through the bill in use (calc/bills.py;
   ambiguity #289, #293). */
MODEL (name dims.ref_bom, kind FULL, grain (bom_version, bill_code, plant_code, parent_material, component_material), audits (bom_component_known));
WITH lines AS (
  SELECT b.bom_version::TEXT AS bom_version, b.bill_code::TEXT AS bill_code, b.plant_code::TEXT AS plant_code, b.parent_material::TEXT AS parent_material,
         b.component_material::TEXT AS component_material, b.quantity_per_case::DOUBLE AS quantity_per_case, b.uom::TEXT AS uom,
         TRY_CAST(NULLIF(b.yield_pct::TEXT, '') AS DOUBLE) AS yield_pct,
         b.valid_from::DATE AS valid_from, NULLIF(b.valid_to::TEXT, '')::DATE AS valid_to
  FROM bronze.ref_bom b
  JOIN dims.ref_bill h ON h.state = 'erp' AND h.plant_code = b.plant_code AND h.parent_material = b.parent_material AND h.bill_code = b.bill_code
  UNION ALL
  SELECT 'PLANNING', l.bill_code::TEXT, l.plant_code::TEXT, l.parent_material::TEXT, l.component_material::TEXT, TRY_CAST(l.quantity_per_case AS DOUBLE),
         l.uom::TEXT, TRY_CAST(NULLIF(l.yield_pct::TEXT, '') AS DOUBLE), TRY_CAST(LEFT(h.written_on, 10) AS DATE), NULL::DATE
  FROM bronze.reg_bill_line l
  JOIN dims.ref_bill h ON h.state = 'anticipated' AND h.act_id = l.act_id::TEXT AND h.plant_code = l.plant_code AND h.parent_material = l.parent_material
                      AND h.bill_code = l.bill_code
)
SELECT l.*, i.material_code IS NOT NULL AS component_known
FROM lines l
LEFT JOIN bronze.dim_input_material i ON i.material_code = l.component_material
