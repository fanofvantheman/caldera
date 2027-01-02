/* Each account's co-op envelope as the agreement reads it: the amount committed for its year, what the events in the
   calendar draw from it in that year with what was already paid from it in the plan's actual periods, and what remains. The money is counted once, at the event (its drawdown is a
   lump sum on the event in the gross-to-net); the envelope itself values nothing. An envelope drawn beyond its amount
   reads negative remaining, and is listed so. */
MODEL (name plan.terms_envelope, kind FULL, grain (version_id, instrument_code, valid_from));
WITH env AS (SELECT * FROM plan.terms WHERE driver_basis = 'lump_sum'),
drawn AS (
  SELECT e.version_id, v.instrument_code, v.valid_from, SUM(e.envelope_drawdown) AS drawn, COUNT(*) AS events,
         STRING_AGG(e.event_id || ' ' || format('{:,.0f}', e.envelope_drawdown), '; ' ORDER BY e.window_start) AS drawn_by
  FROM plan.promo_event e
  JOIN env v ON v.account_code = e.account_code AND e.window_start >= v.valid_from AND (v.valid_to IS NULL OR e.window_start <= v.valid_to)
  WHERE e.envelope_drawdown > 0
  GROUP BY ALL
),
-- what promotions already run drew, from the plan's own copy of its actual periods (ambiguity #479 (d))
paid AS (
  SELECT s.version_id, v.instrument_code, v.valid_from, SUM(s.envelope_drawdown) AS drawn
  FROM plan.version_shipments s JOIN dims.dim_week w ON w.week_id = s.week_id
  JOIN env v ON v.account_code = s.account_code AND w.week_start >= v.valid_from AND (v.valid_to IS NULL OR w.week_start <= v.valid_to)
  WHERE s.envelope_drawdown > 0 GROUP BY ALL
),
versions AS (SELECT version_id FROM dims.ctl_version WHERE version_kind <> 'actual')
SELECT x.version_id, v.instrument_code, v.account_code, v.valid_from, v.valid_to, v.rate AS committed, COALESCE(d.drawn, 0) + COALESCE(p.drawn, 0) AS drawn,
       v.rate - COALESCE(d.drawn, 0) - COALESCE(p.drawn, 0) AS remaining, COALESCE(d.events, 0) AS events,
       NULLIF(CONCAT_WS('; ', CASE WHEN p.drawn > 0 THEN 'already paid ' || format('{:,.0f}', p.drawn) END, d.drawn_by), '') AS drawn_by
FROM env v CROSS JOIN versions x
LEFT JOIN drawn d ON d.version_id = x.version_id AND d.instrument_code = v.instrument_code AND d.valid_from = v.valid_from
LEFT JOIN paid p ON p.version_id = x.version_id AND p.instrument_code = v.instrument_code AND p.valid_from = v.valid_from
