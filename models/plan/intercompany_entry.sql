/* What a transfer between plants of two companies is in each company's books (ambiguity #362): a sale by the company the
   material leaves and a purchase by the one it reaches, at cost — the value the balance moves it at, the sending plant's
   (plan.material_stock: the period's transfer cost; its average cost where the period nets to nothing). Three pairs a
   transfer, each to the same value: the seller's receivable against its intercompany sales, and its cost of those sales
   against its stock; the buyer's stock against what it owes. At cost there is no margin, so nothing is held in the
   buyer's stock that the business has not paid, and the plan's own figures are as they were. A transfer within one company
   has no rows. Not here: a price above cost, settlement of what is owed, and freight. The transfers are those as sent
   (plan.transfer_act). */
MODEL (name plan.intercompany_entry, kind FULL, grain (version_id, input_code, from_plant, to_plant, period, line_no));
WITH moved AS (
  SELECT a.version_id, a.input_code, a.from_plant, a.to_plant, a.period, a.quantity, f.entity_code AS seller, t.entity_code AS buyer,
         a.quantity * COALESCE(s.transfer_cost, s.average_cost, s.opening_cost) AS value
  FROM plan.transfer_act a
  JOIN dims.ref_plant_entity f ON f.plant_code = a.from_plant
  JOIN dims.ref_plant_entity t ON t.plant_code = a.to_plant
  LEFT JOIN plan.material_stock s ON s.version_id = a.version_id AND s.input_code = a.input_code AND s.plant_code = a.from_plant AND s.period = a.period
  WHERE f.entity_code <> t.entity_code
),
lines AS (SELECT * FROM (VALUES
  (1, 'seller', 'Intercompany receivable',     'debit'),
  (2, 'seller', 'Intercompany sales',          'credit'),
  (3, 'seller', 'Cost of intercompany sales',  'debit'),
  (4, 'seller', 'Raw material stock',          'credit'),
  (5, 'buyer',  'Raw material stock',          'debit'),
  (6, 'buyer',  'Intercompany payable',        'credit')
) AS l (line_no, side, line, sign))
SELECT m.version_id, m.input_code, m.from_plant, m.to_plant, m.period, l.line_no,
       CASE l.side WHEN 'seller' THEN m.seller ELSE m.buyer END AS entity_code,
       CASE l.side WHEN 'seller' THEN m.buyer ELSE m.seller END AS counterparty,
       l.side, l.line, m.quantity,
       CASE WHEN l.sign = 'debit' THEN m.value END AS debit,
       CASE WHEN l.sign = 'credit' THEN m.value END AS credit
FROM moved m CROSS JOIN lines l
