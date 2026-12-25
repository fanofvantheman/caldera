/* The statement lines (ambiguity #420 (α)): where behaviour lands, and so the plan's and not the business's — a closed set. They
   are the line items of the method's canonical statement for a manufacturer and distributor, each with its normal balance, its
   statement and its sentence of meaning as the method gives them; the method's sections and subtotals are left out, because a
   subtotal — a margin, an EBITDA — is the business's to define over these lines, and a line called *below gross profit* has taken
   one into the plan. A line is a trial-balance number: a ledger cell reaches one through the map (plan.cost_pool_cell); a figure
   the plan works from operations reaches its line by what it is and carries no GL account.
   `pnl_line` — the section of the build's short list (dims.ref_pnl_line, #410) the line is laid out under, each line under one:
   the six keep their keys and are what a fact still names. `method_section` — the section the method places the line in, kept
   so the two layouts can be read side by side. The method declares no balance sheet, so that statement has no line here and
   stays the one section #410 gave it.
   Refused (statement_line_known): a line laid out under a section the short list does not hold, a normal balance that is neither
   debit nor credit, a line with no sentence. */
MODEL (name dims.ref_statement_line, kind FULL, grain (statement_line), audits (statement_line_known));
SELECT t.*, ROW_NUMBER() OVER () AS ord, 'Profit and loss' AS statement,
       t.pnl_line IN (SELECT pnl_line FROM dims.ref_pnl_line) AS section_known
FROM (VALUES
  ('gross_revenue',                   'Gross revenue',                   'credit', 'revenue',            'revenue',
   'Total billed sales before any deductions.'),
  ('returns_and_allowances',          'Returns and allowances',          'debit',  'revenue',            'net_revenue',
   'Customer returns, credit memos, and price adjustments against billed revenue.'),
  ('trade_discounts',                 'Trade discounts',                 'debit',  'revenue',            'net_revenue',
   'Volume rebates, prompt-pay discounts, and contractual trade terms.'),
  ('trade_promotions_and_spend',      'Trade promotions and spend',      'debit',  'revenue',            'net_revenue',
   'Channel-facing promotional investment — listing fees, promotional rebates, co-op advertising, volume incentives directed at retailers, distributors and wholesalers; a deduction from revenue, not an operating expense.'),
  ('cost_of_goods_sold',              'Cost of goods sold',              'debit',  NULL,                 'cost_of_goods',
   'The cost of what was sold at standard — materials, labour, overhead, inbound freight and duty — one line; how the standard is made up is the costing''s, and the variance lines carry the cost side''s story.'),
  ('material_variances',              'Material variances',              'debit',  'variances',          'variance',
   'Price and usage variances on raw materials and components.'),
  ('labour_variances',                'Labour variances',                'debit',  'variances',          'variance',
   'Rate and efficiency variances on direct production labour.'),
  ('overhead_variances',              'Overhead variances',              'debit',  'variances',          'variance',
   'Overhead incurred against the standard overhead absorbed.'),
  ('production_volume_variances',     'Production volume variances',     'debit',  'variances',          'variance',
   'What production volume away from the volume the standard overhead rates were set on does.'),
  ('inventory_and_cost_adjustments',  'Inventory and cost adjustments',  'debit',  'variances',          'variance',
   'Write-downs, obsolescence provisions, costing corrections and other adjustments to the value stock is carried at.'),
  ('freight_and_transportation',      'Freight and transportation',      'debit',  'logistics',          'below_gross_profit',
   'Carrier costs to move finished goods to customers or distribution points.'),
  ('warehousing_and_storage',         'Warehousing and storage',         'debit',  'logistics',          'below_gross_profit',
   'The cost of holding finished goods — own warehouse or outsourced.'),
  ('handling_and_fulfilment',         'Handling and fulfilment',         'debit',  'logistics',          'below_gross_profit',
   'Pick, pack and despatch.'),
  ('distribution_packaging',          'Distribution packaging',          'debit',  'logistics',          'below_gross_profit',
   'Secondary and tertiary packaging used for shipment.'),
  ('returns_and_reverse_logistics',   'Returns and reverse logistics',   'debit',  'logistics',          'below_gross_profit',
   'The cost of handling customer returns and product flowing back.'),
  ('personnel_costs',                 'Personnel costs',                 'debit',  'operating_expenses', 'below_gross_profit',
   'Salaries, wages, bonuses, benefits and social charges for all non-production headcount.'),
  ('premises_and_occupancy',          'Premises and occupancy',          'debit',  'operating_expenses', 'below_gross_profit',
   'Rent, rates, utilities and building maintenance for non-production locations.'),
  ('it_and_communications',           'IT and communications',           'debit',  'operating_expenses', 'below_gross_profit',
   'Software licences, hardware, telecoms and managed services.'),
  ('travel_and_entertainment',        'Travel and entertainment',        'debit',  'operating_expenses', 'below_gross_profit',
   'Business travel, accommodation, subsistence, and client and internal entertainment.'),
  ('motor_vehicle_expenses',          'Motor vehicle expenses',          'debit',  'operating_expenses', 'below_gross_profit',
   'Running costs of the sales and commercial fleet.'),
  ('advertising_and_brand_marketing', 'Advertising and brand marketing', 'debit',  'operating_expenses', 'below_gross_profit',
   'Consumer and brand-facing advertising, media and marketing spend.'),
  ('research_and_development',        'Research and development',        'debit',  'operating_expenses', 'below_gross_profit',
   'Product development, formulation and process improvement.'),
  ('professional_and_legal_fees',     'Professional and legal fees',     'debit',  'operating_expenses', 'below_gross_profit',
   'Audit, legal, consulting and advisory fees.'),
  ('insurance',                       'Insurance',                       'debit',  'operating_expenses', 'below_gross_profit',
   'General liability, property, and directors and officers premiums.'),
  ('other_operating_expenses',        'Other operating expenses',        'debit',  'operating_expenses', 'below_gross_profit',
   'What no other operating line takes.'),
  ('depreciation_ppe',                'Depreciation of property, plant and equipment', 'debit', 'depreciation_and_amortisation', 'below_gross_profit',
   'Straight-line or declining-balance depreciation of plant, property and equipment.'),
  ('amortisation_intangibles',        'Amortisation of intangibles',     'debit',  'depreciation_and_amortisation', 'below_gross_profit',
   'Amortisation of acquired or internally capitalised intangible assets.'),
  ('interest_expense',                'Interest expense',                'debit',  'non_operating',      'below_gross_profit',
   'Interest on debt facilities, finance leases and related charges.'),
  ('interest_income',                 'Interest income',                 'credit', 'non_operating',      'below_gross_profit',
   'Interest earned on cash deposits and receivables.'),
  ('other_non_operating',             'Other income and expense',        'credit', 'non_operating',      'below_gross_profit',
   'Exchange gains and losses, gains and losses on disposing of assets, and other non-recurring items outside operations.'),
  ('current_tax',                     'Current tax',                     'debit',  'income_tax',         'below_gross_profit',
   'Tax payable on the period''s taxable income.'),
  ('deferred_tax',                    'Deferred tax',                    'debit',  'income_tax',         'below_gross_profit',
   'The movement in deferred tax: more tax expense, or a benefit.')
) AS t (statement_line, line_name, normal_balance, method_section, pnl_line, says)
