/* Non-finished materials: ingredients, packaging, utilities — with the campaign window, commodity link and origin
   that decide how their price behaves, and the key material indicator: a purchase is prepared for a key material every
   month, so its stock is planned and valued (dims.ref_key_material); every other input is valued at its price in force — and the
   perishable indicator beside it: taken in fresh, it does not keep — and its useful life once received (ambiguity #303 (g),
   #307, #308 (a), #336 (a)): a number of days (life_days), 0 — used in the period it arrives — or unlimited. Every
   material declares one; a receipt arrives with it, and each layer of stock counts its days of life left down from it.
   A finished good bought in is a bought material where it is received (ambiguity #474): every finished good a source of supply
   names is here beside the inputs, its type *bought-in good*, in cases, planned and valued as a key material is. */
MODEL (name dims.dim_input_material, kind FULL, grain (material_code));
SELECT material_code::TEXT AS material_code, material_name::TEXT AS material_name, material_type::TEXT AS material_type,
       base_uom::TEXT AS base_uom, NULLIF(campaign_window::TEXT, '') AS campaign_window, NULLIF(commodity_link::TEXT, '') AS commodity_link,
       origin::TEXT AS origin, origin = 'IMPORT' AS is_imported, COALESCE(key_material::TEXT, '') = 'Y' AS is_key_material,
       COALESCE(perishable::TEXT, '') = 'Y' AS is_perishable,
       NULLIF(useful_life::TEXT, '') AS useful_life,
       TRY_CAST(NULLIF(useful_life::TEXT, '') AS DOUBLE)::INT AS life_days,                     -- NULL where it is unlimited
       LOWER(COALESCE(useful_life::TEXT, '')) = 'unlimited' AS life_unlimited
FROM bronze.dim_input_material
UNION ALL
SELECT m.material_code, m.material_name, 'bought-in good', 'case', NULL, NULL, 'AU', FALSE, TRUE, FALSE,
       CASE WHEN m.life_unlimited THEN 'unlimited' ELSE m.life_days::TEXT END, m.life_days::INT, m.life_unlimited
FROM dims.dim_material m WHERE m.material_code IN (SELECT input_code::TEXT FROM bronze.reg_supply_contract)
