/* Non-finished materials: ingredients, packaging, utilities — with the campaign window, commodity link and origin
   that decide how their price behaves, and the key material indicator: a purchase is prepared for a key material every
   month, so its stock is planned and valued (dims.ref_key_material); every other input is valued at its price in force — and the
   perishable indicator beside it: taken in fresh, it does not keep — and how long it keeps once received, in periods
   (shelf_life_periods; none: it keeps), which gives each of its age layers a use-by (ambiguity #303 (g)). */
MODEL (name dims.dim_input_material, kind FULL, grain (material_code));
SELECT material_code::TEXT AS material_code, material_name::TEXT AS material_name, material_type::TEXT AS material_type,
       base_uom::TEXT AS base_uom, NULLIF(campaign_window::TEXT, '') AS campaign_window, NULLIF(commodity_link::TEXT, '') AS commodity_link,
       origin::TEXT AS origin, origin = 'IMPORT' AS is_imported, COALESCE(key_material::TEXT, '') = 'Y' AS is_key_material,
       COALESCE(perishable::TEXT, '') = 'Y' AS is_perishable,
       TRY_CAST(NULLIF(shelf_life_periods::TEXT, '') AS DOUBLE)::INT AS shelf_life_periods
FROM bronze.dim_input_material
