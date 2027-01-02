/* The value of every stock a plan holds, by version × material × plant × period (ambiguity #475 (j)): a material bought or made to be
   drawn, and a good bought in, at the weighted average of the plant's stock of it (plan.material_stock); a finished good made at the plant
   at its weighted average, read as its cases at the standard and the variances of making retained beside (plan.finished_stock). One row a
   stock, the master it is of (dims.material_master) naming it. */
MODEL (name plan.inventory_valuation, kind FULL, grain (version_id, material_code, plant_code, period));
SELECT version_id, input_code AS material_code, plant_code, period, 'material' AS stock, closing_quantity AS quantity, NULL::DOUBLE AS at_standard, NULL::DOUBLE AS retained, closing_value
FROM plan.material_stock
UNION ALL
SELECT version_id, material_code, plant_code, period, 'finished', closing_cases, closing_at_standard, retained, closing_value
FROM plan.finished_stock
