/* The bands stock is read in by days of life left (ambiguity #336 (e)): each band's upper bound in days — the last none — and
   its words, in order. The world's rows; the bands Caldera holds are Claude's proposal, not ruled. */
MODEL (name dims.ref_life_band, kind FULL, grain (ord));
SELECT ord::INT AS ord, TRY_CAST(NULLIF(upper_days::TEXT, '') AS DOUBLE) AS upper_days, label::TEXT AS label FROM bronze.ref_life_band
