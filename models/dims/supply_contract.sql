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
   anticipated source matched to the agreed one is withdrawn naming it (matched_to, dims.supply_source_match). */
MODEL (name dims.supply_contract, kind FULL, grain (contract_code));
WITH latest AS (
  SELECT * FROM bronze.reg_supply_contract
  QUALIFY ROW_NUMBER() OVER (PARTITION BY contract_code ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1
)
SELECT c.contract_code::TEXT AS contract_code, c.contract_name::TEXT AS contract_name, NULLIF(c.supplier::TEXT, '') AS supplier, c.input_code::TEXT AS input_code,
       (SELECT string_agg(l.plant_code, ',' ORDER BY l.plant_code) FROM dims.supply_contract_line l WHERE l.contract_code = c.contract_code) AS plants,
       c.kind::TEXT AS kind, NULLIF(c.region::TEXT, '') AS region, i.campaign_window::TEXT AS season, NULLIF(c.term_from::TEXT, '') AS term_from, NULLIF(c.term_through::TEXT, '') AS term_through,
       c.minimum_quantity::DOUBLE AS minimum_quantity, c.maximum_quantity::DOUBLE AS maximum_quantity, c.period_limit::DOUBLE AS period_limit,
       c.yield_per_hectare::DOUBLE AS yield_per_hectare, NULLIF(c.yield_assumption::TEXT, '') AS yield_assumption,
       c.price::DOUBLE AS price, NULLIF(c.price_index::TEXT, '') AS price_index,
       COALESCE(NULLIF(c.state::TEXT, ''), CASE WHEN c.kind::TEXT = 'market' THEN 'market' ELSE 'agreed' END) AS state,
       TRY_CAST(NULLIF(c.lead_periods::TEXT, '') AS DOUBLE)::INT AS lead_periods,
       -- the terms beyond the band and the currency of the price (ambiguity #300, #306)
       TRY_CAST(NULLIF(c.option_notice_periods::TEXT, '') AS DOUBLE)::INT AS option_notice_periods, TRY_CAST(NULLIF(c.option_last_period::TEXT, '') AS DOUBLE)::INT AS option_last_period,
       TRY_CAST(NULLIF(c.option_price::TEXT, '') AS DOUBLE) AS option_price, NULLIF(c.option_condition::TEXT, '') AS option_condition,
       TRY_CAST(NULLIF(c.shortfall_charge::TEXT, '') AS DOUBLE) AS shortfall_charge, TRY_CAST(NULLIF(c.over_max_price::TEXT, '') AS DOUBLE) AS over_max_price,
       COALESCE(c.carry_shortfall::TEXT, '') = 'Y' AS carry_shortfall, COALESCE(c.carry_unused::TEXT, '') = 'Y' AS carry_unused,
       NULLIF(c.currency::TEXT, '') AS currency, NULLIF(c.note::TEXT, '') AS note, c.set_by::TEXT AS set_by, c.set_on::TEXT AS set_on
FROM latest c JOIN dims.dim_input_material i ON i.material_code = c.input_code
WHERE COALESCE(NULLIF(c.status::TEXT, ''), 'live') = 'live'
