/* What a plan opens with of a thing at a stocking point, where the world says it (ambiguity #471 (o)): a finished good or a
   material, a stocking point and the close it stands at — what last season's pack left, for what is packed once a year. A plan
   whose close has a row opens with it (calc.inventory, calc.purchases); where there is none the declared stand-in stands, as it
   did: a product's first week's target less what is on the road, a material's periods of requirement (dims.ref_key_material).
   A finished good's is one layer at full life. Not a stock position with an owner: the world's rows, until one is loaded. */
MODEL (name dims.ref_opening_stock, kind FULL, grain (item_code, node_code, period));
SELECT item_code::TEXT AS item_code, node_code::TEXT AS node_code, period::TEXT AS period, TRY_CAST(quantity::TEXT AS DOUBLE) AS quantity, NULLIF(note::TEXT, '') AS note
FROM bronze.ref_opening_stock WHERE TRY_CAST(quantity::TEXT AS DOUBLE) IS NOT NULL
