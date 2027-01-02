/* What each thing stored takes (DEC-20261117-03 point 2): its storage class and how many go to a pallet position.
   Finished goods: every Caldera material is ambient, its cases a pallet from its case weight at 800 kg net a position.
   Key raw materials (the only inputs with a stock): by input, a class and units a position — the business's own rows
   (bronze.ref_input_storage, ambiguity #295), specimen figures. The finished goods' rule is the build's declared
   simplification. A campaign crop is used in the period it arrives — packed, canned
   in bulk or made into paste — so what is stored of it is the finished stock, the bulk fruit and the paste, each with its own row. A class with nothing in it is shown empty, not
   hidden — the plants declare cool and frozen rooms Caldera's plan puts nothing in. */
MODEL (name dims.ref_storage_attribute, kind FULL, grain (item_kind, item_code));
SELECT 'finished' AS item_kind, m.material_code AS item_code, 'ambient' AS storage_class,
       GREATEST(1, FLOOR(800.0 / NULLIF(m.case_net_kg, 0)))::DOUBLE AS units_per_pallet, 'cases' AS unit
FROM dims.dim_material m
UNION ALL                                               -- a finished good bought in stands in its plant's stock of materials, and takes what a finished good takes (ambiguity #474 (d))
SELECT 'input', m.material_code, 'ambient', GREATEST(1, FLOOR(800.0 / NULLIF(m.case_net_kg, 0)))::DOUBLE, 'cases'
FROM dims.dim_material m JOIN dims.product_source s ON s.material_code = m.material_code AND s.source = 'bought'
UNION ALL
SELECT 'input', item_code::TEXT, storage_class::TEXT, units_per_pallet::DOUBLE, unit::TEXT
FROM bronze.ref_input_storage
