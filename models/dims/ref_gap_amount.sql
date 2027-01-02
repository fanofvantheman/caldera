/* The statement lines each amount a gap is figured in stands on (ambiguity #425 (c)), declared as data where the amounts are
   declared (calc/gaps.py, plan.gap): a row an amount, part and line. A line here is where the money would have landed — the
   fact is still on none, and no fact is placed on a line by this. A sale lost is two amounts, held apart as Finance's plan
   holds them (plan.finance_plan: net revenue, cost of goods at standard): its cost on cost of goods sold, and its net revenue on
   gross revenue and the three lines taken off it — one figure over the four, because the plan the gap reads holds them as
   one. Stock above cover is a balance, on no line, and has no row. Each part is held as its effect on profit (a cost below
   zero), so a definition taking in every line of a part counts it whole. */
MODEL (name dims.ref_gap_amount, kind FULL, grain (amount, part, statement_line), audits (gap_amount_line_known));
SELECT t.*, t.statement_line IN (SELECT statement_line FROM dims.ref_statement_line) AS line_known FROM (VALUES
  ('sale_lost',        'net_sales', 'the net revenue of a sale lost',     'gross_revenue',                  1),
  ('sale_lost',        'net_sales', 'the net revenue of a sale lost',     'returns_and_allowances',         1),
  ('sale_lost',        'net_sales', 'the net revenue of a sale lost',     'trade_discounts',                1),
  ('sale_lost',        'net_sales', 'the net revenue of a sale lost',     'trade_promotions_and_spend',     1),
  ('sale_lost',        'cost',      'the cost of a sale lost',          'cost_of_goods_sold',             2),
  -- a write-off: excess material, finished stock past its life
  ('write_off',        'amount',    'a write-off',                      'inventory_and_cost_adjustments', 3),
  ('transfer_freight', 'amount',    'the freight on a transfer',        'freight_and_transportation',     4),
  ('depreciation',     'amount',    'depreciation',                     'depreciation_ppe',               5)
) AS t (amount, part, part_name, statement_line, ord)
