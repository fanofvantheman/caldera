AUDIT (name layer_entry_version_known);
/* blocking: an entry on a version the plan does not have is a number nobody will ever sum */
SELECT entry_id, version_id FROM @this_model WHERE NOT version_known;

AUDIT (name layer_entry_scope_resolves);
/* blocking: a slice that resolves to no leaf spreads nowhere */
SELECT entry_id, scope_material, scope_customer FROM @this_model WHERE NOT material_scope_resolves OR NOT customer_scope_resolves;

AUDIT (name layer_entry_by_owner);
/* blocking: only the layer's owner enters it — an override is a layer, never an edit of someone else's */
SELECT entry_id, layer_no, entered_by FROM @this_model WHERE NOT entered_by_owner;

AUDIT (name layer_entry_withdraw_by_owner);
/* blocking: a withdrawal is the owner's act too — a row that tries to take out someone else's entry is refused, and
   the entry stands */
SELECT entry_id, layer_no, withdrawn_by FROM @this_model WHERE withdrawn AND NOT withdrawn_by_owner;

AUDIT (name layer_entry_reason_known, blocking false);
/* warn: a reason the vocabulary does not have cannot be read for bias */
SELECT entry_id, reason_code FROM @this_model WHERE NOT reason_known;

AUDIT (name layer_entry_after_submission, blocking false);
/* verdict: the layer was submitted at a scope covering this entry before it was made — held out until a reopen */
SELECT entry_id, layer_no, scope_customer, entered_on FROM @this_model WHERE after_submission AND NOT (withdrawn AND withdrawn_by_owner);

AUDIT (name layer_entry_vocabulary);
SELECT entry_id FROM @this_model
WHERE layer_no NOT BETWEEN 1 AND 9 OR value_kind NOT IN ('cases', 'rate_on_baseline')
   OR spread_rule NOT IN ('baseline_shape', 'history_shape', 'catchment') OR effect_type NOT IN ('primary', 'cannibalisation', 'timing_shift')
   OR NOT window_ordered;

AUDIT (name layer_entry_window_in_horizon, blocking false);
/* warn: an entry outside the version's horizon is kept but contributes nothing the version reads */
SELECT entry_id, version_id, period_from, period_to FROM @this_model WHERE version_known AND NOT window_in_horizon;

AUDIT (name promo_event_valid);
SELECT event_id FROM @this_model WHERE NOT event_known;

AUDIT (name terms_vocabulary);
SELECT instrument_code FROM @this_model
WHERE NOT account_known
   OR fact IS NULL      -- a term the business has not named, or one on a basis no fact holds (ambiguity #476 (a))
   OR NOT window_ordered;

AUDIT (name term_basis_has_fact);
/* blocking: a term is an instance of one fact, by its basis; and it says where it lands, what it hangs on and when it settles in the platform's words */
SELECT term, driver_basis FROM @this_model
WHERE fact IS NULL OR flow_position NOT IN ('on_invoice', 'off_invoice') OR (flow_position = 'on_invoice') <> (driver_basis = 'pct_of_list')
   OR conditionality NOT IN ('unconditional', 'volume', 'growth', 'event', 'compliance', 'payment')
   OR settlement_timing NOT IN ('in_period', 'quarterly', 'annual_retro');

AUDIT (name promo_group_every_product_once);
/* blocking: every finished product is in exactly one promo group, and a group is of one brand — what makes it a level (ambiguity #478 (a)) */
SELECT m.material_code AS item, COUNT(g.promo_group_code) AS n FROM dims.dim_material m LEFT JOIN @this_model g ON g.material_code = m.material_code
GROUP BY 1 HAVING COUNT(g.promo_group_code) <> 1
UNION ALL
SELECT g.promo_group_code, COUNT(DISTINCT m.brand) FROM @this_model g LEFT JOIN dims.dim_material m ON m.material_code = g.material_code
GROUP BY 1 HAVING COUNT(DISTINCT m.brand) <> 1 OR COUNT(*) FILTER (WHERE m.material_code IS NULL) > 0;

AUDIT (name trade_lines_come_to_the_plan);
/* blocking: gross revenue less the money of the five facts, less returns and claims, is net revenue (ambiguity #479 (c)) — the lines by fact
   and the valued plan are one figure, by plan, period and account. A plan closed before the facts were split is not asked */
WITH l AS (SELECT version_id, period, account_code, SUM(amount) AS taken FROM @this_model GROUP BY ALL),
f AS (SELECT version_id, period, account_code, SUM(gross_at_list - returns_and_ullage - claims - net_sales) AS taken, BOOL_OR(net_before_amounts IS NOT NULL) AS split FROM plan.demand_financialised GROUP BY ALL)
SELECT f.version_id, f.period, f.account_code, f.taken, l.taken AS by_fact FROM f LEFT JOIN l USING (version_id, period, account_code)
WHERE f.split AND ABS(f.taken - COALESCE(l.taken, 0)) > 0.05;

AUDIT (name stack_cells_non_negative, blocking false);
/* warn: a cell whose layers sum below zero — an exit or dip larger than what was there */
SELECT version_id, material_code, ship_to_code, week_id, SUM(cases) AS cases FROM @this_model
GROUP BY ALL HAVING SUM(cases) < -0.5;

AUDIT (name every_cell_priced);
/* blocking: a case with no list price in force is volume the P&L cannot see */
SELECT DISTINCT version_id, material_code, account_code, price_list FROM @this_model WHERE NOT priced;

AUDIT (name gross_to_net_identity);
/* blocking: gross at list less every deduction is net sales, to the cent, on every line */
SELECT version_id, line_source, material_code, ship_to_code, week_id FROM @this_model
WHERE ABS(gross_at_list - terms_on_list - temporary_price_reduction - terms_on_invoice - scan_funding - returns_and_ullage - claims
          - terms_as_amounts - promo_funding_amounts - net_sales) > 0.005;

AUDIT (name long_form_ties_to_wide);
/* blocking: the long form carries exactly the wide form's money */
WITH long AS (
  SELECT version_id, SUM(CASE WHEN measure = 'gross_at_list' THEN amount END) AS gross, SUM(CASE WHEN measure = 'net_sales' THEN amount END) AS net
  FROM @this_model GROUP BY version_id
),
wide AS (SELECT version_id, SUM(gross_at_list) AS gross, SUM(net_sales) AS net FROM plan.demand_financialised GROUP BY version_id)
SELECT l.version_id, l.gross - w.gross AS gross_diff, l.net - w.net AS net_diff
FROM long l JOIN wide w ON w.version_id = l.version_id
WHERE ABS(l.gross - w.gross) > 0.01 OR ABS(l.net - w.net) > 0.01;

AUDIT (name promo_event_one_door);
/* blocking: an event in the calendar came in through the door its account's promotions are mastered at — the sender's
   for TPM, the plan's for PLAN — so no promotion is counted through both */
SELECT event_id, source, account_code, promotions_master FROM @this_model
WHERE (source = 'sender' AND promotions_master <> 'TPM') OR (source = 'plan' AND promotions_master <> 'PLAN');

AUDIT (name promo_mapping_vocabulary);
SELECT sender, subject, local_code FROM @this_model
WHERE subject NOT IN ('mechanic', 'funding_type', 'status', 'customer', 'material')
   OR origin NOT IN ('first_pass', 'person') OR review_state NOT IN ('proposed', 'accepted', 'altered')
   OR (confidence IS NOT NULL AND confidence NOT IN ('high', 'medium', 'low'));

AUDIT (name promo_mapping_target_known);
/* blocking: a mapping in force lands on a member of our list — the reviewer alters within it, never invents */
SELECT sender, subject, local_code, target_code FROM @this_model WHERE review_state IN ('accepted', 'altered') AND NOT target_known;

AUDIT (name mechanic_family_known);
SELECT mechanic, family FROM @this_model
WHERE family NOT IN ('price', 'feature_and_display', 'pack', 'theme_and_seasonal', 'trial_and_experience', 'loyalty_and_personalised', 'clearance', 'unclassified');

AUDIT (name funding_type_priced_has_column);
SELECT funding_type FROM @this_model
WHERE priced AND COALESCE(event_column, '') NOT IN ('tpr_per_case', 'scan_funding_per_case', 'fixed_fee', 'media_fee', 'envelope_drawdown');

AUDIT (name account_promotions_master_known);
SELECT account_code, promotions_master FROM @this_model WHERE promotions_master NOT IN ('TPM', 'PLAN');

AUDIT (name account_promo_week_known);
SELECT account_code, promo_week_start FROM @this_model
WHERE promo_week_start IS NOT NULL AND promo_week_start NOT IN ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday');

AUDIT (name promo_neighbour_valid);
/* blocking: a neighbour line names a scope of ours that resolves, an effect we know, and a sign that fits it —
   cannibalisation takes (a negative rate), halo lends (a positive one) */
SELECT version_id, event_id, scope_material, effect_type, rate FROM @this_model
WHERE NOT scope_resolves OR effect_type NOT IN ('cannibalisation', 'halo') OR NOT sign_fits;

AUDIT (name account_baseline_source_known);
SELECT account_code, baseline_source FROM @this_model WHERE baseline_source NOT IN ('FORECAST', 'PLAN');

AUDIT (name forecast_run_baseline_only);
/* blocking: a run with promotions left in would have every event counted twice — it is refused at the door, and stops here if it got past */
SELECT run_id, content FROM @this_model WHERE in_force AND content <> 'baseline_only';

AUDIT (name door_act_vocabulary);
/* blocking: every act at a door is a decision its kind allows (the reference table), or a proposal; a proposal is never in force */
SELECT a.door, a.kind, a.item_code, a.resolution, a.state FROM @this_model a
LEFT JOIN plan.ref_door_resolution r ON r.door = a.door AND r.kind = a.kind AND r.resolution = a.resolution
WHERE a.state NOT IN ('proposed', 'decided') OR a.origin NOT IN ('first_pass', 'person')
   OR (a.state = 'decided' AND r.resolution IS NULL) OR (a.state = 'proposed' AND (a.resolution <> 'propose' OR a.in_force));

AUDIT (name forecast_resolution_target_known);
SELECT resolution_id, resolution, target_code FROM @this_model WHERE NOT target_known;

AUDIT (name finance_figure_holds);
/* blocking: every figure Finance typed that is in force reads, at its node, what it stands at — a volume what was typed plus
   what the demand plan has moved since, a list price or a share what was typed — or names the later figure that has since
   reached its cells, or that the mix beneath its node has moved with the demand plan */
SELECT edit_id, measure, value, now_at_node FROM @this_model WHERE standing = 'drifted';

AUDIT (name finance_volume_is_original_plus_adjustment);
/* blocking: in Finance's plan the volume of a cell the demand plan feeds is the demand plan's volume there now plus Finance's
   adjustment — the difference the last volume in force to reach the cell was typed at, from the demand plan as it stood then
   (DEC-20261218-01 points 2 and 3; ambiguity #397) — and the plan carries that adjustment as a figure of its own. So a
   cell no figure has reached is the demand plan's exactly: with no adjustment the two plans agree */
WITH last AS (
  SELECT version_id, account_code, material_code, period, value, source_at_entry
  FROM plan.finance_edit_cell WHERE measure = 'volume'
  QUALIFY ROW_NUMBER() OVER (PARTITION BY version_id, account_code, material_code, period ORDER BY entered_on DESC, typed DESC, edit_id DESC) = 1
)
SELECT p.version_id, p.account_code, p.material_code, p.period, p.source_cases, p.cases, p.cases_adjustment, l.value AS typed, l.source_at_entry
FROM plan.finance_plan p LEFT JOIN last l USING (version_id, account_code, material_code, period)
WHERE p.source = 'fed'
  AND (ABS(p.cases - CASE WHEN l.value IS NULL THEN COALESCE(p.source_cases, 0) WHEN l.source_at_entry IS NULL THEN l.value
                          ELSE COALESCE(p.source_cases, 0) + l.value - l.source_at_entry END) > 0.01
       OR ABS(COALESCE(p.cases_adjustment, 0) - (p.cases - COALESCE(p.source_cases, 0))) > 0.01);

AUDIT (name finance_revenue_is_its_components);
/* blocking: in Finance's plan gross revenue is volume × the list price at the grain, and net revenue is gross revenue less what
   the three kinds of terms, the two of promotional funding, and returns and claims take — no net price anywhere (ambiguity #462 (e)). A plan closed before its
   components were listed apart holds none, and is not asked */
SELECT version_id, account_code, material_code, period, cases, list_price, gross_sales, net_sales FROM plan.finance_plan
WHERE (list_price IS NOT NULL AND ABS(gross_sales - cases * list_price) > 0.01)
   OR (gross_sales IS NOT NULL AND ABS(net_sales - (gross_sales - terms_on_list - funding_per_case - terms_on_invoice - terms_as_amounts - funding_amounts - returns_claims)) > 0.01);

AUDIT (name cost_centre_map_one_target);
/* blocking: a ledger cost centre maps to one planning cost centre at a time (many to one, never one to many), and a
   mapping names one of ours — an organisation cost centre, or one opened for it from the queue */
SELECT a.entity_code, a.ledger_cost_centre, a.valid_from FROM @this_model a
JOIN @this_model b ON a.entity_code = b.entity_code AND a.ledger_cost_centre = b.ledger_cost_centre AND a.valid_from < b.valid_from
     AND (a.valid_to IS NULL OR a.valid_to >= b.valid_from)
UNION ALL
SELECT entity_code, ledger_cost_centre, valid_from FROM @this_model
WHERE NOT target_known;

AUDIT (name schedule_edit_valid);
/* blocking: an act on the schedule is one it knows, an act on a month names its period, a driver is one the schedule
   knows */
SELECT edit_id, action, period, driver FROM @this_model
WHERE action NOT IN ('driver', 'rate', 'month', 'adjust', 'lock', 'unlock', 'reset', 'withdraw')
   OR (action = 'withdraw' AND withdraws IS NULL)
   OR (action IN ('month', 'lock', 'adjust') AND (period IS NULL OR value IS NULL))
   OR (action = 'unlock' AND period IS NULL)
   OR (action = 'driver' AND driver NOT IN ('cases_made_ech', 'cases_made_lox', 'cases_shipped', 'net_sales', 'none', 'last_year'));

AUDIT (name labour_model_declared);
/* blocking: one model per cost centre — a line from the other model than the one declared is not taken, and a cost
   centre never carries both */
SELECT version_id, cost_centre_code, period FROM @this_model GROUP BY ALL HAVING COUNT(DISTINCT model) > 1;

AUDIT (name one_value_per_period);
/* blocking: an assumption has one value in a period on a version — two would value the same plan two ways */
SELECT version_id, assumption_code, period FROM @this_model GROUP BY ALL HAVING COUNT(*) > 1;

AUDIT (name entitlement_kind_known);
/* blocking: an entitlement is a row under a kind the labour model has — a clause that fits none is an item to resolve,
   never a row of a made-up kind */
SELECT entitlement_id, kind FROM @this_model WHERE NOT kind_known;

AUDIT (name cost_variance_lines_sum);
/* blocking: the lines against the standard sum to the planned unit cost less the standard on every cell — each
   component's lines to the component (a typed component whole), the components to the whole */
SELECT version_id, material_code, period, var_total FROM @this_model
WHERE var_total IS NULL
   OR ABS(var_total - (COALESCE(var_material, 0) + COALESCE(var_labour, 0) + COALESCE(var_oh, 0) + COALESCE(fixed_oh, 0))) > 1e-6
   OR (NOT typed_material AND (var_material IS NULL OR ABS(var_material - (COALESCE(mat_bill, 0) + COALESCE(mat_price, 0) + COALESCE(mat_usage, 0))) > 1e-6))
   OR (NOT typed_labour AND (var_labour IS NULL OR ABS(var_labour - (COALESCE(lab_bill, 0) + COALESCE(lab_mix, 0) + COALESCE(lab_rate, 0) + COALESCE(lab_eff, 0))) > 1e-6));

AUDIT (name gl_account_family_known);
/* blocking: a GL account in a cost family the plan's list does not hold (ambiguity #420 (δ)) — the family is an attribute the plan
   reads, so its values are the plan's and arrive with the chart; one outside the list is refused at the load */
SELECT account_code, cost_family FROM @this_model WHERE NOT family_known;

AUDIT (name statement_line_known);
/* blocking: a statement line laid out under a section the short list does not hold, a normal balance that is neither debit nor
   credit, or a line with no sentence of meaning (ambiguity #420 (α)) */
SELECT statement_line FROM @this_model WHERE NOT section_known OR normal_balance NOT IN ('debit', 'credit') OR says IS NULL OR trim(says) = '';

AUDIT (name cost_pool_rule_known);
/* blocking: a rule of the map in force that names a pool or a statement line the registers do not hold, that names cost of goods
   sold as its line — a cell in cost of goods is answered by its pool and reaches the line through the cost of a case — or that
   says neither (ambiguity #420 (β)) */
SELECT entity_code, cost_centre_code, account_code, pool_code, statement_line FROM @this_model
WHERE NOT pool_known OR NOT line_known OR (pool_code IS NULL AND statement_line IS NULL);

-- a finished good planned at a plant has one way to come there: a bill it is made on, or a source it is bought from — never
-- neither, never both (ambiguity #474 (e)). A good made and bought is two plants in a stocking point's rule
AUDIT (name product_made_or_bought);
SELECT d.version_id, d.plant_code, d.material_code, b.parent_material IS NOT NULL AS made, s.material_code IS NOT NULL AS bought
FROM (SELECT DISTINCT version_id, plant_code, material_code FROM @this_model) d
LEFT JOIN (SELECT DISTINCT plant_code, parent_material FROM dims.ref_bill) b ON b.plant_code = d.plant_code AND b.parent_material = d.material_code
LEFT JOIN (SELECT DISTINCT l.plant_code, c.input_code AS material_code FROM dims.supply_contract c JOIN dims.supply_contract_line l USING (contract_code)) s
  ON s.plant_code = d.plant_code AND s.material_code = d.material_code
WHERE (b.parent_material IS NULL) = (s.material_code IS NULL);

-- a finished good's stock said two ways agrees: its value at the weighted average, and its cases at the standard with what is retained
-- beside (ambiguity #475 (b))
AUDIT (name finished_stock_agrees);
SELECT version_id, plant_code, material_code, period, closing_value, closing_at_standard + retained AS held FROM @this_model
WHERE std_cost IS NOT NULL AND ABS(closing_value - closing_at_standard - retained) > 0.01 + 1e-6 * ABS(closing_value);

-- the reconciliation's lines come to what is reported: what the cases sold cost out of stock, and the fixed overhead not absorbed
AUDIT (name reconciliation_sums);
SELECT version_id, plant_code, period, lines_sum, as_reported FROM @this_model WHERE ABS(lines_sum - as_reported) > 1 + 1e-6 * ABS(as_reported);
