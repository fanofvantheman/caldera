/* The order the default cut of a shortage runs through (ambiguity #343 (b), (c)): the attributes of a demand line, in order,
   each with its direction. The business's rows, read by the cut and by nothing else yet. */
MODEL (name dims.ref_cut_order, kind FULL, grain (ord));
SELECT ord::INT AS ord, attribute::TEXT AS attribute, direction::TEXT AS direction FROM bronze.ref_cut_order
