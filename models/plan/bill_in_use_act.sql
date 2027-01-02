/* The bills in use a Plan takes as fixed (ambiguity #289, #293): each a product at a plant from one period to another
   on another bill of the product — the central materials planner's choice, made in a purchasing plan of their own and
   carried into the Plan by a push, written as the standing-purchasing-<plan>-bills_in_use-<place>-… file of this register,
   a piece a place (ambiguity #377 (c)); a file of the older form, standing-purchasing-<plan>-…, is the whole. Every file
   standing is read: a bill in use absent from its piece is gone. None is typed in a Plan itself.
   A plan may arrive holding bills in use, as the world's register says (reg_bill_in_use.csv) — the business plan's,
   the bills it expects in its year, an alternate among them, which the standard is then worked over (ambiguity #367):
   that is the plan's standing copy until a standing file of its own replaces it. A plan may
   arrive holding bills in use, as the world's register says (ambiguity #471): they stand at a plant until a push there. */
MODEL (name plan.bill_in_use_act, kind FULL, grain (act_id));
SELECT act_id::TEXT AS act_id, version_id::TEXT AS version_id, material_code::TEXT AS material_code, plant_code::TEXT AS plant_code,
       from_period::TEXT AS from_period, to_period::TEXT AS to_period, bill_code::TEXT AS bill_code, COALESCE(reason::TEXT, '') AS reason,
       entered_by::TEXT AS entered_by, entered_at::TEXT AS entered_at
FROM bronze.reg_bill_in_use
WHERE NULLIF(material_code::TEXT, '') IS NOT NULL
  AND (COALESCE(source_file, '') LIKE 'standing-%'
       OR NOT EXISTS (SELECT 1 FROM bronze.reg_bill_in_use s WHERE COALESCE(s.source_file, '') LIKE 'standing-%' AND s.version_id = bronze.reg_bill_in_use.version_id
                        AND COALESCE(s.plant_code, '') IN ('', bronze.reg_bill_in_use.plant_code)))
