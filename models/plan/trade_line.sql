/* What takes gross revenue to net, by the fact whose money it is (ambiguity #462, #463, #476), and the promotions' cases on top of the
   baseline, at material × ship-to × week: a row is one fact's alone. The terms' facts carry the `term`; the promotions' carry the
   promotion itself (`promotion`, its identifier; ambiguity #477) with its mechanic, and the two of funding its `funding_type`. An event's draw on a co-op envelope
   is the envelope's, under the terms. `cases` are the promotions' — the uplift, the dip after and what an event takes from a neighbour
   (`line` says which) — and empty on a line of money. Returns and claims are of none. Worked from the valued plan as it stands, and comes
   to it by fact (refused otherwise); a closed plan's lines are the ones it was closed with. */
MODEL (name plan.trade_line, kind FULL, grain (version_id, fact, line, promotion, term, funding_type, material_code, ship_to_code, week_id), depends_on (plan.demand_financialised), audits (trade_lines_come_to_the_plan));
WITH e AS (SELECT version_id, event_id, mechanic FROM plan.promo_event),
given AS (      -- the rates a case, promotion by promotion: each falls on every case sold in its window
  SELECT r.version_id, r.event_id, t.funding_type, s.material_code, s.ship_to_code, s.account_code, s.week_id, s.period,
         SUM(s.cases * r.in_window * CASE t.event_column WHEN 'tpr_per_case' THEN r.tpr_per_case ELSE r.scan_funding_per_case * a.supplies_scan_data::INT END) AS amount
  FROM plan.promo_rate_in_window r
  JOIN plan.demand_stack s ON s.version_id = r.version_id AND s.material_code = r.material_code AND s.account_code = r.account_code AND s.week_id = r.week_id
  JOIN dims.dim_account a ON a.account_code = r.account_code
  CROSS JOIN dims.ref_funding_type t WHERE t.priced AND t.event_column IN ('tpr_per_case', 'scan_funding_per_case')
  GROUP BY ALL
)
SELECT version_id, fact, measure AS line, NULL AS promotion, NULL AS mechanic, term, NULL AS funding_type, material_code, ship_to_code, account_code, week_id, period, NULL::DOUBLE AS cases, SUM(amount) AS amount
FROM plan.gross_to_net WHERE source = 'terms' GROUP BY ALL
UNION ALL
SELECT g.version_id, 'promo_funding_per_case', g.funding_type, g.event_id, e.mechanic, NULL, g.funding_type, g.material_code, g.ship_to_code, g.account_code, g.week_id, g.period, NULL, g.amount
FROM given g JOIN e ON e.version_id = g.version_id AND e.event_id = g.event_id WHERE g.amount <> 0
UNION ALL
SELECT l.version_id, l.fact, l.funding_type, l.event_id, e.mechanic, NULL, l.funding_type, l.material_code, l.ship_to_code, l.account_code, l.week_id, l.period, NULL, SUM(l.amount)
FROM plan.lump_sum_share l JOIN e ON e.version_id = l.version_id AND e.event_id = l.event_id WHERE l.fact = 'promo_funding_amounts' GROUP BY ALL
UNION ALL
SELECT p.version_id, 'promo_volume', p.effect_type, p.event_id, e.mechanic, NULL, NULL, p.material_code, p.ship_to_code, p.account_code, p.week_id, w.period, SUM(p.cases), NULL
FROM plan.promo_line p JOIN dims.dim_week w ON w.week_id = p.week_id JOIN e ON e.version_id = p.version_id AND e.event_id = p.event_id
WHERE p.cases <> 0
GROUP BY ALL
