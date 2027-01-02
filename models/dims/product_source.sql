/* Whether a finished good is made or bought, and at which plant the stocking points are supplied from unless a rule says
   otherwise (DEC-20261106-14 point 4, DEC-20270101-02; ambiguity #474 (e)). Read from what is declared there and never said a
   second time: `made` — the material's primary route at the plant; `bought` — a source of supply that delivers the good to the
   plant. A plant where it is planned with neither a bill nor a source, or with both, is refused (plan.plant_demand): a good made
   and bought is two plants in a stocking point's rule, each with its share. */
MODEL (name dims.product_source, kind FULL, grain (material_code, plant_code));
WITH made AS (SELECT material_code, plant_code FROM dims.ref_route WHERE is_primary),
bought AS (
  SELECT DISTINCT c.input_code AS material_code, l.plant_code
  FROM dims.supply_contract c JOIN dims.supply_contract_line l ON l.contract_code = c.contract_code JOIN dims.dim_material m ON m.material_code = c.input_code
)
SELECT material_code, plant_code, 'made' AS source FROM made
UNION ALL
SELECT b.material_code, b.plant_code, 'bought' FROM bought b
QUALIFY ROW_NUMBER() OVER (PARTITION BY b.material_code ORDER BY b.plant_code) = 1 AND NOT EXISTS (SELECT 1 FROM made x WHERE x.material_code = b.material_code)
