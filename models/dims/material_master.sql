/* Every material once, a finished good and an input alike (ambiguity #408 (d)): the one material dimension's members, read
   from the two masters, which stay as they are beneath — dims.dim_material (the finished goods, with their category, product
   and format) and dims.dim_input_material (what is bought or made to be drawn). `material_type`: 'finished' for the finished
   master's; the input master's own word otherwise (ingredient, packaging, utility). The type is a member's, never a fact's.
   `unit`: a case for a finished good; the input's own unit. `master`: the master that holds it.
   Refused: a code both masters hold. Read by the bills read as one (dims.bill_line; #411). */
MODEL (name dims.material_master, kind FULL, grain (material_code), audits (material_in_one_master));
SELECT material_code, material_name, material_type, unit, master,
       COUNT(*) OVER (PARTITION BY material_code) = 1 AS one_master
FROM (
  SELECT material_code, material_name, 'finished' AS material_type, 'case' AS unit, 'dims.dim_material' AS master FROM dims.dim_material
  UNION ALL
  SELECT material_code, material_name, material_type, base_uom, 'dims.dim_input_material' FROM dims.dim_input_material
  WHERE material_type <> 'bought-in good'                -- a finished good bought in is the finished master's
)
