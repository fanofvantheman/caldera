/* The supply contracts key raw materials are bought under (ambiguity #285, #286, #291): a register procurement keeps, one
   contract a row — what was agreed with the supplier. The latest act per contract stands; one withdrawn is read by
   nothing. Two kinds:
     continuous   runs through its term; its cycle is the fiscal year, and each plant it delivers to calls off against it
                  period by period. For each cycle a minimum the business must take, a maximum it may take and, for
                  some, the most it may take in one period; a cycle the term covers part of carries that part
     seasonal     for a crop, and for an area: the hectares contracted for delivery to each plant and the yield expected
                  of a hectare, grown in a region the contract declares (ambiguity #294) — each region's contract names
                  its own yield assumption, so one region's season moves only its crop. The business takes the whole crop, in the material's intake window each year — no
                  minimum, no maximum. The yield as now expected is an assumption of the plan (yield_assumption), a
                  percentage of the yield here, 100 until moved
   The price is the contract's own (fixed, or × its index ÷ 100) or, with none, the price in force when it is received —
   a crop's is settled at intake. What belongs to one delivery place is on the contract's lines
   (dims.supply_contract_line). A contract's position in a plan is read from the balance (calc.contracts).
   It is the register of sources of supply (ambiguity #298, #303 (a)): a source is a continuous contract, a seasonal (crop)
   contract, or the open market for a material (kind market: no supplier, an indicative price — empty, the price in
   force), each in a state — agreed (the ERP's, read only in planning), anticipated (kept in planning by whoever prepares
   the fact, until the ERP's arrives) or market — and with a lead time in whole periods from the act to the arrival. An
   anticipated source succeeded by the agreed one is withdrawn, and its succession is held in the one register of provisional
   records (dims.provisional_succession, ambiguity #329 (b), #334 (c)).
   The ERP always wins (ambiguity #329 (a), #334 (a), (b), (j)): each attribute is the ERP's or planning's as the world declares
   (dims.ref_attribute_holder). An act planning places on an agreed source is marked scope 'planning' and carries planning's
   attributes; each ERP attribute is read from the latest act that is not planning's, each planning attribute from the latest
   act. A row the ERP has not yet sent — its arrives_on after the day the register is read — is not held. */
MODEL (name dims.supply_contract, kind FULL, grain (contract_code));
WITH arrived AS (
  SELECT * FROM bronze.reg_supply_contract
  WHERE NULLIF(arrives_on::TEXT, '') IS NULL OR TRY_CAST(arrives_on AS DATE) <= (SELECT day FROM dims.the_day)   -- arrived by the day it is (ambiguity #451 (b))
),
latest AS (
  SELECT * FROM arrived
  QUALIFY ROW_NUMBER() OVER (PARTITION BY contract_code ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1
),
erp AS (                                        -- the latest act that is not planning's: what the ERP (or the source's keeper) last said
  SELECT * FROM arrived WHERE COALESCE(scope::TEXT, '') <> 'planning'
  QUALIFY ROW_NUMBER() OVER (PARTITION BY contract_code ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1
),
erp_held AS (SELECT attribute FROM dims.ref_attribute_holder WHERE kind = 'source' AND held_by = 'erp'),
c AS (
  SELECT l.contract_code, l.status, l.state, l.set_by, l.set_on,
         CASE WHEN 'contract_name' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.contract_name::TEXT ELSE l.contract_name::TEXT END AS contract_name,
         CASE WHEN 'supplier' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.supplier::TEXT ELSE l.supplier::TEXT END AS supplier,
         CASE WHEN 'input_code' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.input_code::TEXT ELSE l.input_code::TEXT END AS input_code,
         CASE WHEN 'kind' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.kind::TEXT ELSE l.kind::TEXT END AS kind,
         CASE WHEN 'region' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.region::TEXT ELSE l.region::TEXT END AS region,
         CASE WHEN 'term_from' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.term_from::TEXT ELSE l.term_from::TEXT END AS term_from,
         CASE WHEN 'term_through' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.term_through::TEXT ELSE l.term_through::TEXT END AS term_through,
         CASE WHEN 'minimum_quantity' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.minimum_quantity::TEXT ELSE l.minimum_quantity::TEXT END AS minimum_quantity,
         CASE WHEN 'maximum_quantity' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.maximum_quantity::TEXT ELSE l.maximum_quantity::TEXT END AS maximum_quantity,
         CASE WHEN 'period_limit' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.period_limit::TEXT ELSE l.period_limit::TEXT END AS period_limit,
         CASE WHEN 'yield_per_hectare' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.yield_per_hectare::TEXT ELSE l.yield_per_hectare::TEXT END AS yield_per_hectare,
         CASE WHEN 'yield_assumption' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.yield_assumption::TEXT ELSE l.yield_assumption::TEXT END AS yield_assumption,
         CASE WHEN 'price' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.price::TEXT ELSE l.price::TEXT END AS price,
         CASE WHEN 'price_index' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.price_index::TEXT ELSE l.price_index::TEXT END AS price_index,
         CASE WHEN 'lead_periods' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.lead_periods::TEXT ELSE l.lead_periods::TEXT END AS lead_periods,
         CASE WHEN 'option_notice_periods' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.option_notice_periods::TEXT ELSE l.option_notice_periods::TEXT END AS option_notice_periods,
         CASE WHEN 'option_last_period' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.option_last_period::TEXT ELSE l.option_last_period::TEXT END AS option_last_period,
         CASE WHEN 'option_price' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.option_price::TEXT ELSE l.option_price::TEXT END AS option_price,
         CASE WHEN 'option_condition' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.option_condition::TEXT ELSE l.option_condition::TEXT END AS option_condition,
         CASE WHEN 'shortfall_charge' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.shortfall_charge::TEXT ELSE l.shortfall_charge::TEXT END AS shortfall_charge,
         CASE WHEN 'over_max_price' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.over_max_price::TEXT ELSE l.over_max_price::TEXT END AS over_max_price,
         CASE WHEN 'carry_shortfall' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.carry_shortfall::TEXT ELSE l.carry_shortfall::TEXT END AS carry_shortfall,
         CASE WHEN 'carry_unused' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.carry_unused::TEXT ELSE l.carry_unused::TEXT END AS carry_unused,
         CASE WHEN 'currency' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.currency::TEXT ELSE l.currency::TEXT END AS currency,
         CASE WHEN 'note' IN (SELECT attribute FROM erp_held) AND e.contract_code IS NOT NULL THEN e.note::TEXT ELSE l.note::TEXT END AS note
  FROM latest l LEFT JOIN erp e ON e.contract_code = l.contract_code
)
SELECT c.contract_code::TEXT AS contract_code, c.contract_name::TEXT AS contract_name, NULLIF(c.supplier::TEXT, '') AS supplier, c.input_code::TEXT AS input_code,
       (SELECT string_agg(l.plant_code, ',' ORDER BY l.plant_code) FROM dims.supply_contract_line l WHERE l.contract_code = c.contract_code) AS plants,
       c.kind::TEXT AS kind, NULLIF(c.region::TEXT, '') AS region, i.campaign_window::TEXT AS season, NULLIF(c.term_from::TEXT, '') AS term_from, NULLIF(c.term_through::TEXT, '') AS term_through,
       TRY_CAST(NULLIF(c.minimum_quantity, '') AS DOUBLE) AS minimum_quantity, TRY_CAST(NULLIF(c.maximum_quantity, '') AS DOUBLE) AS maximum_quantity,
       TRY_CAST(NULLIF(c.period_limit, '') AS DOUBLE) AS period_limit,
       TRY_CAST(NULLIF(c.yield_per_hectare, '') AS DOUBLE) AS yield_per_hectare, NULLIF(c.yield_assumption::TEXT, '') AS yield_assumption,
       TRY_CAST(NULLIF(c.price, '') AS DOUBLE) AS price, NULLIF(c.price_index::TEXT, '') AS price_index,
       COALESCE(NULLIF(c.state::TEXT, ''), CASE WHEN c.kind::TEXT = 'market' THEN 'market' ELSE 'agreed' END) AS state,
       TRY_CAST(NULLIF(c.lead_periods::TEXT, '') AS DOUBLE)::INT AS lead_periods,
       -- the terms beyond the band and the currency of the price (ambiguity #300, #306)
       TRY_CAST(NULLIF(c.option_notice_periods::TEXT, '') AS DOUBLE)::INT AS option_notice_periods, TRY_CAST(NULLIF(c.option_last_period::TEXT, '') AS DOUBLE)::INT AS option_last_period,
       TRY_CAST(NULLIF(c.option_price::TEXT, '') AS DOUBLE) AS option_price, NULLIF(c.option_condition::TEXT, '') AS option_condition,
       TRY_CAST(NULLIF(c.shortfall_charge::TEXT, '') AS DOUBLE) AS shortfall_charge, TRY_CAST(NULLIF(c.over_max_price::TEXT, '') AS DOUBLE) AS over_max_price,
       COALESCE(c.carry_shortfall::TEXT, '') = 'Y' AS carry_shortfall, COALESCE(c.carry_unused::TEXT, '') = 'Y' AS carry_unused,
       NULLIF(c.currency::TEXT, '') AS currency, NULLIF(c.note::TEXT, '') AS note, c.set_by::TEXT AS set_by, c.set_on::TEXT AS set_on
FROM c JOIN dims.dim_input_material i ON i.material_code = c.input_code
WHERE COALESCE(NULLIF(c.status::TEXT, ''), 'live') = 'live'
