/* Finance's figures as typed: one row per figure — a node of the customer structure at account or above × a node of the
   material structure × a period, a volume, a list price, a rate the terms or the promotional funding are on, or an amount, the value, and the demand plan at that node when it was typed. A save
   is the figures typed together under one reason; a later row naming a save releases it, and its figures return to the
   source; a later row naming one figure withdraws that figure alone, and the figures beneath it stand again where it
   had written over them. A figure stands when it is typed by a holder of Finance's verb on a known version, for a known reason, at nodes
   both structures have, in a period the version plans — after its last actual one and inside its horizon, months then quarters. 
   A net price typed before Finance's plan listed its components apart does not carry over: it says nothing of which it meant (ambiguity
   #462 (e)). Never in the demand stack: plan.finance_plan applies these over the demand plan valued. */
MODEL (name plan.finance_edit, kind FULL, grain (edit_id));
WITH rows_ AS (SELECT * FROM bronze.reg_finance_overlay),
entered AS (SELECT * FROM rows_ WHERE action = 'enter'),
released AS (SELECT withdraws AS named, ANY_VALUE(entered_by) AS released_by, ANY_VALUE(entered_on) AS released_on FROM rows_ WHERE action = 'release' GROUP BY 1),
holders AS (SELECT DISTINCT principal FROM dims.effective_entitlements WHERE action = 'overlay.finance.enter'),
cust AS (SELECT descendant_code AS code, ANY_VALUE(descendant_level) AS lvl FROM dims.dim_customer_hierarchy GROUP BY 1),
mat AS (SELECT descendant_code AS code, ANY_VALUE(descendant_level) AS lvl FROM dims.dim_material_hierarchy GROUP BY 1)
SELECT e.edit_id::TEXT AS edit_id, e.save_id::TEXT AS save_id, e.version_id::TEXT AS version_id,
       e.scope_customer::TEXT AS scope_customer, c.lvl AS customer_level, e.scope_material::TEXT AS scope_material, m.lvl AS material_level,
       e.period::TEXT AS period, p.fiscal_year, e.measure::TEXT AS measure, e.value::DOUBLE AS value, e.source_at_entry::DOUBLE AS source_at_entry,
       e.reason_code::TEXT AS reason_code, r.description AS reason, e.entered_by::TEXT AS entered_by, e.entered_on::TEXT AS entered_on,
       NULLIF(e.note::TEXT, '') AS note, NULLIF(e.copied_from::TEXT, '') AS copied_from, c.lvl = 'account' AND m.lvl = 'material' AS at_grain,
       COALESCE(w.released_by, wf.released_by) AS released_by, COALESCE(w.released_on, wf.released_on) AS released_on,
       CASE WHEN w.named IS NOT NULL THEN 'released'
            WHEN wf.named IS NOT NULL THEN 'withdrawn'
            WHEN h.principal IS NULL THEN 'refused: not typed by a holder of Finance''s verb'
            WHEN v.version_id IS NULL THEN 'refused: no such version'
            WHEN r.reason_code IS NULL THEN 'refused: a reason the vocabulary does not have'
            WHEN c.lvl IS NULL OR c.lvl = 'ship_to' THEN 'refused: the customer is not a node at account or above'
            WHEN m.lvl IS NULL THEN 'refused: the material is not a node of the material structure'
            WHEN p.period IS NULL THEN 'refused: no such period'
            WHEN e.period <= v.from_period THEN 'refused: an actual period of the version — nothing is typed there'
            WHEN e.period > v.plan_through AND (COALESCE(json_extract_string(to_json(e), '$.span'), '') = '' OR e.period > COALESCE(v.quarters_through, v.plan_through))
                 THEN 'refused: past the version''s horizon'   -- a period past the months takes a figure only as its quarter's share (span; read through the row, absent until a quarter is saved)
            WHEN e.measure = 'price' THEN 'not carried over: a net price, which is no longer typed'
            WHEN e.measure IN ('promo_rate', 'terms_rate') THEN 'not carried over: promotions and terms are typed on their own bases now'
            WHEN e.measure NOT IN ('volume', 'list_price', 'terms_list_rate', 'funding_case', 'terms_invoice_rate', 'terms_as_amounts', 'funding_amounts') THEN 'refused: a figure is a volume, a list price, or what terms or promotional funding are on their own basis'
            WHEN e.value IS NULL OR e.value::DOUBLE < 0 OR (e.measure = 'list_price' AND e.value::DOUBLE = 0) OR (e.measure IN ('terms_list_rate', 'terms_invoice_rate') AND e.value::DOUBLE >= 1)
                 THEN 'refused: a volume of zero or more, a list price above zero, a share from nothing to less than the whole, a figure a case or an amount of zero or more'
            ELSE 'in_force' END AS state
FROM entered e
LEFT JOIN released w ON w.named = e.save_id
LEFT JOIN released wf ON wf.named = e.edit_id
LEFT JOIN holders h ON h.principal = e.entered_by
LEFT JOIN dims.ctl_version v ON v.version_id = e.version_id
LEFT JOIN plan.ref_overlay_reason r ON r.reason_code = e.reason_code
LEFT JOIN cust c ON c.code = e.scope_customer
LEFT JOIN mat m ON m.code = e.scope_material
LEFT JOIN dims.dim_period p ON p.period = e.period
