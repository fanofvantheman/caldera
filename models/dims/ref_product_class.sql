/* Product class, A to D (ambiguity #343 (d)): a standing fact, one row a product — declared, not worked from volume, and not
   the class the service levels read (plan.service_class). The world's rows; entered on no page yet. */
MODEL (name dims.ref_product_class, kind FULL, grain (material_code));
SELECT material_code::TEXT AS material_code, product_class::TEXT AS product_class FROM bronze.ref_product_class
