/* Varieties (ambiguity #299 (c)): each of one material — the material stays the crop — and the window of the year its fruit
   comes in, as months ('Jan-Feb'), inside the material's season. The world's rows. */
MODEL (name dims.ref_variety, kind FULL, grain (variety));
SELECT variety::TEXT AS variety, variety_name::TEXT AS variety_name, material_code::TEXT AS material_code, "window"::TEXT AS "window"
FROM bronze.ref_variety
