/* A crop contract's elements (ambiguity #299 (a), #304 (a)): each a piece of ground — its area, variety, growing region and
   the plant it delivers to — under one live seasonal contract. Region, supplier, plant, variety and crop are all sums over
   elements. The window its fruit comes in is its variety's, else the material's season. What it was contracted to yield
   is its area × the contract's yield a hectare. A seasonal contract with no element is read as one element a line (its
   plant's hectares), so a business holding none needs nothing new. The latest act per element stands. */
MODEL (name dims.contract_element, kind FULL, grain (element_code));
WITH latest AS (
  SELECT * FROM bronze.reg_contract_element
  QUALIFY ROW_NUMBER() OVER (PARTITION BY element_code ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1
),
held AS (
  SELECT e.contract_code::TEXT AS contract_code, e.element_code::TEXT AS element_code, e.element_name::TEXT AS element_name, e.area::DOUBLE AS area,
         NULLIF(e.variety::TEXT, '') AS variety, NULLIF(e.region::TEXT, '') AS region, e.plant_code::TEXT AS plant_code
  FROM latest e WHERE COALESCE(NULLIF(e.status::TEXT, ''), 'live') = 'live'
),
pooled AS (                                           -- a seasonal contract holding no element: one a line
  SELECT l.contract_code, l.contract_code || '~' || l.plant_code AS element_code, c.contract_name AS element_name, l.area, NULL AS variety, c.region, l.plant_code
  FROM dims.supply_contract_line l JOIN dims.supply_contract c ON c.contract_code = l.contract_code
  WHERE c.kind = 'seasonal' AND l.area IS NOT NULL AND l.contract_code NOT IN (SELECT contract_code FROM held)
)
SELECT x.contract_code, x.element_code, x.element_name, x.area, x.variety, v.variety_name, x.region, x.plant_code, c.input_code, c.supplier,
       c.yield_per_hectare, x.area * c.yield_per_hectare AS contracted_quantity, COALESCE(v."window", i.campaign_window) AS intake_window
FROM (SELECT * FROM held UNION ALL SELECT * FROM pooled) x
JOIN dims.supply_contract c ON c.contract_code = x.contract_code AND c.kind = 'seasonal'
JOIN dims.dim_input_material i ON i.material_code = c.input_code
LEFT JOIN dims.ref_variety v ON v.variety = x.variety
