/* The handovers between owners a plan is worked through, in order (DEC-20261118-04 point 1, as DEC-20270102-02 leaves it): each
   names what it hands over, the right whose holder prepares it, and the fact it hands over, where one is declared. A handover
   stands under the stage of the process whose review its fact belongs to (dims.ref_fact.review, dims.ref_review), and under
   none where its fact names no review. The stages of integrated business planning are the reviews' (dims.ref_review), not
   these eight. Supply is three handovers: the inventory planner hands to production, production to materials. Storage is a
   reading on the inventory and production pages, not a handover. */
MODEL (name dims.ref_stage, kind FULL, grain stage);
SELECT t.*, t.fact IS NULL OR t.fact IN (SELECT fact FROM dims.ref_fact) AS fact_known,
       (SELECT f.review FROM dims.ref_fact f WHERE f.fact = t.fact) AS review
FROM (VALUES
  (1, 'demand',     'Demand',             'the demand plan',                                      'demand.plan.submit',               'demand_forecast'),
  (2, 'valuation',  'Demand valuation',   'net revenue — the demand plan''s cases valued',          'register.terms.maintain',          'revenue'),
  (3, 'inventory',  'Inventory',          'the requirement on each plant, by material and period', 'register.service_level.maintain',  'inventory_targets'),
  (4, 'production', 'Production',         'cases to make',                                        'delta.supply.enter',               'production_quantities'),
  (5, 'materials',  'Materials',          'material purchases, with the stock and average cost they make', 'register.supply_plan.maintain', 'purchases_under_contract'),
  (6, 'cost',       'Cost',               'planned unit cost, absorption, variances',             'standard.derive',                  'standard_cost'),
  (7, 'finance',    'Finance''s forecast', 'the profit and loss',                                 'overlay.finance.enter',            NULL),
  (8, 'statements', 'Statements',         'the reading layer',                                    'register.timing_policy.maintain',  NULL)
) AS t (ord, stage, stage_name, hands_over, verb, fact)
