/* The cost families (ambiguity #420 (δ)): the one attribute of a GL account, and its values the plan's — a short declared list.
   A family groups and filters accounts and holds no figure. Two of them a rule reads: material is the bill's and never the
   schedule's, and labour is the labour model's (`read_by`); the rest are for reading only. The value on each account arrives
   with the company's chart (dims.dim_gl_account), and an account in a family the list does not hold is refused when the chart
   is loaded (gl_account_family_known). Another family is a row here: a capability, not a column a chart brings. */
MODEL (name dims.ref_cost_family, kind FULL, grain (cost_family));
SELECT t.*, ROW_NUMBER() OVER () AS ord FROM (VALUES
  ('material',                'Material',                'the bill: material is costed from the bill and never planned on the schedule',
   'What is consumed into what is made — ingredients and packaging.'),
  ('labour',                  'Labour',                  'the labour model: labour lines are planned by role or by name, never typed on the schedule',
   'Wages and salaries, and what is paid on top of them.'),
  ('energy',                  'Energy',                  NULL, 'Power, gas and steam.'),
  ('maintenance',             'Maintenance',             NULL, 'Keeping the plant running — repairs, maintenance, consumables and cleaning.'),
  ('freight and warehousing', 'Freight and warehousing', NULL, 'Moving and holding goods — freight, storage and handling.'),
  ('occupancy',               'Occupancy',               NULL, 'Holding the premises — rent, leases and insurance.'),
  ('depreciation',            'Depreciation',            NULL, 'The cost of assets spread over their lives.'),
  ('other overhead',          'Other overhead',          NULL, 'Everything else — IT, marketing, travel, fees and services.')
) AS t (cost_family, family_name, read_by, says)
