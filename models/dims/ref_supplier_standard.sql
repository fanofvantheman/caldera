/* What the business holds its suppliers to (ambiguity #330 (c), (e), #335 (a)): in_full_tolerance_pct — an order is in full
   when delivered is not less than ordered less this share; expected_level_pct — the level DIFOT, on time, in full and of
   estimate are expected to reach. The world's rows; the page holds no figure of its own. */
MODEL (name dims.ref_supplier_standard, kind FULL, grain (setting));
SELECT setting::TEXT AS setting, value::DOUBLE AS value FROM bronze.ref_supplier_standard
