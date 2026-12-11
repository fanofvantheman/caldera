/* The cover the business declares, in periods of use (ambiguity #343 (a)): stock beyond it, at a material at a plant, is
   held above cover — a gap counted in working capital. The world's rows. */
MODEL (name dims.ref_cover_held, kind FULL, grain (input_code, plant_code));
SELECT input_code::TEXT AS input_code, plant_code::TEXT AS plant_code, periods_of_use::DOUBLE AS periods_of_use FROM bronze.ref_cover_held
