/* What takes gross revenue to net, by the fact whose money it is (ambiguity #462, #463): each line of the gross to net whose source
   is the terms or the promotions, and the promotions' cases on top of the baseline, at material × ship-to × week. A line is one
   fact's alone: an event's draw on a co-op envelope is the envelope's, under the terms. `term` is the kind of instrument as the
   terms register names it, empty on a promotion's line. `cases` are the promotions' — the uplift, the dip after and what an event
   takes from a neighbour — and empty on a line of money. Returns and claims are of neither. Worked from the gross to net as it
   stands for each plan, so a closed plan's lines are the ones it was closed with. */
MODEL (name plan.trade_line, kind FULL, grain (version_id, fact, line, term, material_code, ship_to_code, week_id));
WITH kind (measure, term) AS (VALUES      -- a line of the gross to net → the instrument of the register it is worked from
  ('standing_discount', 'standing_discount'), ('retro_rebate', 'retro_rebate'), ('volume_rebate_accrual', 'volume_rebate'),
  ('warehouse_allowance', 'warehouse_allowance'), ('settlement_discount', 'settlement_discount'), ('coop_envelope_drawdown', 'coop_envelope')
)
SELECT g.version_id, g.source AS fact, g.measure AS line, k.term, g.material_code, g.ship_to_code, g.account_code, g.week_id, g.period,
       NULL::DOUBLE AS cases, SUM(g.amount) AS amount
FROM plan.gross_to_net g LEFT JOIN kind k ON k.measure = g.measure AND g.source = 'terms'
WHERE g.source IN ('terms', 'promotions')
GROUP BY ALL
UNION ALL
SELECT p.version_id, 'promotions', p.effect_type, NULL, p.material_code, p.ship_to_code, p.account_code, p.week_id, w.period, SUM(p.cases), NULL
FROM plan.promo_line p JOIN dims.dim_week w ON w.week_id = p.week_id
WHERE p.cases <> 0
GROUP BY ALL
