/* One reading of every bill (ambiguity #411 (b)): a line a bill and component at a plant — the material made (parent), the
   material taken (component), what a unit of the parent takes of the component, the yield and the list that holds the line.
   The two lists stay as they are beneath, as the materials' two masters do (#408 (d)), so no reader of a product's bills
   meets a bill that makes one material from another (#308 (b)):
     dims.ref_bom          a product's bill, as the ERP sends it or as planning holds it — a case the unit
     dims.ref_making_bill  a bill that makes one material from another — one line, a unit made taking 1 ÷ its yield of the
                           material taken
   Read top to bottom by following a component that is itself made at the plant into its own bill: a finished good is read down
   to what is bought. Nothing is worked through the levels — the requirement and the standard cost go on reading one bill
   (#302 (a), #411 (a)). Refused: a parent or a component the material master does not hold (dims.material_master); a material
   that is, followed through these lines at a plant, a component of itself. */
MODEL (name dims.bill_line, kind FULL, grain (plant_code, bill_code, parent_material, component_material), audits (bill_line_known));
WITH RECURSIVE l AS (
  SELECT plant_code, bill_code, parent_material, component_material, quantity_per_case AS quantity_per_unit, yield_pct, uom, 'dims.ref_bom' AS held_in
  FROM dims.ref_bom
  UNION ALL
  SELECT plant_code, bill_code, output_code, input_code, 100.0 / NULLIF(yield_pct, 0), yield_pct, NULL, 'dims.ref_making_bill'
  FROM dims.ref_making_bill
),
-- every material each material at a plant takes, followed down through the bills made at that plant
down (plant_code, top, component_material, depth) AS (
  SELECT plant_code, parent_material, component_material, 1 FROM l
  UNION
  SELECT d.plant_code, d.top, l.component_material, d.depth + 1 FROM down d
  JOIN l ON l.plant_code = d.plant_code AND l.parent_material = d.component_material AND d.top <> d.component_material
  WHERE d.depth < 20
)
SELECT l.plant_code, l.bill_code, l.parent_material, l.component_material, l.quantity_per_unit, l.yield_pct, l.uom, l.held_in,
       l.parent_material IN (SELECT material_code FROM dims.material_master) AND l.component_material IN (SELECT material_code FROM dims.material_master) AS materials_known,
       NOT EXISTS (SELECT 1 FROM down d WHERE d.plant_code = l.plant_code AND d.top = l.parent_material AND d.component_material = l.parent_material) AS acyclic
FROM l
