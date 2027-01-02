/* What a promotion, or a neighbour of one, may be on (ambiguity #478 (b)): a promo group, or one product of it — a member of Material
   at either level — with the products each comes to. `promo_group_code`: the group, the product's own where the scope is a product. */
MODEL (name dims.promo_scope, kind FULL, grain (scope_code, material_code));
SELECT promo_group_code AS scope_code, 'promo group' AS scope_level, promo_group_name AS scope_name, promo_group_code, promo_group_name, material_code FROM dims.ref_promo_group
UNION ALL
SELECT g.material_code, 'material', m.material_name, g.promo_group_code, g.promo_group_name, g.material_code
FROM dims.ref_promo_group g JOIN dims.dim_material m ON m.material_code = g.material_code AND m.material_code = m.standard_material
