/* What each promotion is paid as an amount, where it falls (ambiguity #479 (a)): its fixed fee, its media money and its draw on the
   account's co-op envelope, spread over the cases in its window of everything it is on at the account, by those cases. The one
   spreading there is: net revenue takes it (plan.demand_financialised), the gross to net and the lines by fact read it. `fact`: a
   draw is the envelope's, a term as an amount, named by the account's own (`term`); the rest is the promotion's funding.
   The envelope itself is not money here: only what promotions draw from it is, so it is counted once. */
MODEL (name plan.lump_sum_share, kind FULL, grain (version_id, event_id, funding_type, layer_no, line_source, effect_type, material_code, ship_to_code, week_id));
WITH lump AS (
  SELECT e.version_id, e.event_id, e.account_code, e.window_start, t.funding_type, t.event_column,
         CASE t.event_column WHEN 'fixed_fee' THEN e.fixed_fee WHEN 'media_fee' THEN e.media_fee WHEN 'envelope_drawdown' THEN e.envelope_drawdown END AS amount
  FROM plan.promo_event e CROSS JOIN dims.ref_funding_type t
  WHERE e.event_known AND t.priced AND t.driver_basis = 'lump_sum'
),
envelope AS (SELECT account_code, term, valid_from, valid_to FROM plan.terms WHERE driver_basis = 'lump_sum'),
named AS (
  SELECT l.version_id, l.event_id, l.funding_type, l.amount, CASE WHEN l.event_column = 'envelope_drawdown' THEN 'terms_as_amounts' ELSE 'promo_funding_amounts' END AS fact,
         MIN(v.term) AS term
  FROM lump l LEFT JOIN envelope v ON l.event_column = 'envelope_drawdown' AND v.account_code = l.account_code AND l.window_start >= v.valid_from AND (v.valid_to IS NULL OR l.window_start <= v.valid_to)
  WHERE l.amount > 0 GROUP BY ALL
),
scope AS (
  SELECT r.version_id, r.event_id, s.layer_no, s.line_source, s.effect_type, s.material_code, s.ship_to_code, s.account_code, s.week_id, s.period, s.cases * r.in_window AS in_window_cases
  FROM plan.promo_rate_in_window r
  JOIN plan.demand_stack s ON s.version_id = r.version_id AND s.material_code = r.material_code AND s.account_code = r.account_code AND s.week_id = r.week_id
  WHERE s.cases > 0 AND r.in_window > 0
)
SELECT s.version_id, s.event_id, n.funding_type, n.fact, n.term, s.layer_no, s.line_source, s.effect_type, s.material_code, s.ship_to_code, s.account_code, s.week_id, s.period,
       n.amount * s.in_window_cases / SUM(s.in_window_cases) OVER (PARTITION BY s.version_id, s.event_id, n.funding_type) AS amount
FROM scope s JOIN named n ON n.version_id = s.version_id AND n.event_id = s.event_id
