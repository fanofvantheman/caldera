/* Promo groups: the products promoted together as one range, a level of the product dimension (ambiguity #478): every finished
   product is in exactly one, and a group is of one brand. A promotion is on a group or on one product (dims.promo_scope); no group
   is made to say what one promotion is on. Refused (promo_group_every_product_once): a finished product in two groups or in none, a
   group over two brands. */
MODEL (name dims.ref_promo_group, kind FULL, grain (promo_group_code, material_code), depends_on (dims.dim_material), audits (promo_group_every_product_once));
SELECT promo_group_code::TEXT AS promo_group_code, promo_group_name::TEXT AS promo_group_name, material_code::TEXT AS material_code
FROM bronze.ref_promo_group
