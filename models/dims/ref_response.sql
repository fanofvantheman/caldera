/* The responses to a gap (ambiguity #343 (m)): each an act the build already has that moves the gap's balance, declared once —
   its name, the fact it enters, the kinds of gap it answers, the measure what it commits falls in and where that is read
   (`freight` — the freight kept on a transfer; `figure` — already in the gap's own figure), and where what it commits is read
   apart from the gap's own figure, the fact it commits money in (`commits`), whose limits judge it (ambiguity #383 (d)). Offered in `ord`: the alternate
   bill first. Planned: a row of its fact standing in the plan presenting for the gap's material and plant in the horizon
   (face/gaps.py, which refuses a response it cannot read). */
MODEL (name dims.ref_response, kind FULL, grain (response), audits (response_fact_known));
WITH t AS (SELECT * FROM (VALUES
  ('alternate_bill', 'Put an alternate bill in use',          'bills_in_use',          'short',             'gross_profit',    'figure',  1, NULL),
  -- buying is two responses, each entering its own fact (ambiguity #372): the planner's call-off of what is agreed, and the buy beyond it
  ('call_off',       'Call off more under a contract',        'purchases_under_contract', 'short',          'working_capital', 'figure',  2, NULL),
  ('buy',            'Buy on the open market',                'purchases_open_market', 'short',             'working_capital', 'figure',  3, NULL),
  ('transfer_in',    'Transfer from another plant',           'material_transfers',    'short',             'opex',            'freight', 4, 'transfer_freight'),
  ('shares',         'Enter the shares of the shortage',      'supply_allocation',     'short',             'gross_profit',    'figure',  5, NULL),
  ('make',           'Make an intermediate',                  'supply_allocation',     'excess',            'working_capital', 'figure',  6, NULL),
  ('pack',           'Pack more',                             'supply_allocation',     'excess',            'working_capital', 'figure',  7, NULL),
  ('sell',           'Sell',                                  'supply_allocation',     'excess,above_cover','gross_profit',    'figure',  8, NULL),
  ('transfer_out',   'Transfer to another plant',             'material_transfers',    'above_cover',       'opex',            'freight', 9, 'transfer_freight')
) AS t (response, response_name, fact, answers, measure, cost_read, ord, commits))
SELECT t.*, t.fact IN (SELECT fact FROM dims.ref_fact) AND (t.commits IS NULL OR t.commits IN (SELECT fact FROM dims.ref_fact)) AS fact_known FROM t
