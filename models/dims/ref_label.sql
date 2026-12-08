/* The world's words for the build's own (ambiguity #304 (b)): what an element of a crop contract is called at this business —
   a field, a block, a farm. Read by the face; the build's own word is element. */
MODEL (name dims.ref_label, kind FULL, grain (term));
SELECT term::TEXT AS term, label::TEXT AS label FROM bronze.ref_label
