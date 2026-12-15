/* The production requirement (DEC-20261117-02 point 4): each plant's cases to make by material × period — its
   replenishment of the DCs it supplies, less its own finished stock, on its own order-up-to target (plan.inventory_flow)
   — not sequenced against the lines: whether they can make it is the capacity reading's question. `proposed` is what the
   flow asks; `quantity` what stands, a typed figure where the supply plan's owner typed one (plan.production_act).
   The allocation of supply standing in the plan (plan.allocation_act, ambiguity #302 (e)) is a demand on production: a
   product packed beyond demand adds its cases to what the flow proposes, and a product's share in a shortage takes the
   proposal's place; a typed figure stands over both, as over any proposal — production stays its preparer's fact, as it
   does in a purchasing plan of one's own (face/purchasing_plan.py). `allocated` is what the allocation asks, where it asks;
   `before_allocation` what would stand without it — what a purchasing plan's copy applies its own allocation over.
   What packed beyond demand adds is not carried into the finished stock (#302 (g), not built).
   What the materials stage and storage read. */
MODEL (name plan.production_requirement, kind FULL, grain (version_id, material_code, plant_code, period));
WITH al AS (
  SELECT version_id, "use" AS material_code, plant_code, period,
         SUM(cases) FILTER (WHERE use_kind = 'share') AS share_cases, SUM(cases) FILTER (WHERE use_kind = 'pack') AS pack_cases
  FROM plan.allocation_act WHERE use_kind IN ('pack', 'share') AND cases IS NOT NULL
  GROUP BY 1, 2, 3, 4
)
SELECT f.version_id, f.material_code, f.node_code AS plant_code, f.period, f.fiscal_year,
       COALESCE(al.share_cases, f.proposed + COALESCE(al.pack_cases, 0)) AS proposed,
       CASE WHEN f.typed THEN f.receipt ELSE COALESCE(al.share_cases, f.receipt + COALESCE(al.pack_cases, 0)) END AS quantity, f.typed,
       f.demand AS shipped_to_dcs, f.closing AS finished_stock, f.safety_stock, a.act_id, a.reason, a.entered_by,
       COALESCE(al.share_cases, al.pack_cases) AS allocated, f.receipt AS before_allocation
FROM plan.inventory_flow f
LEFT JOIN plan.production_act a ON a.version_id = f.version_id AND a.material_code = f.material_code AND a.plant_code = f.node_code AND a.period = f.period
LEFT JOIN al ON al.version_id = f.version_id AND al.material_code = f.material_code AND al.plant_code = f.node_code AND al.period = f.period
WHERE f.node_kind = 'plant'
