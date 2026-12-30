/* A supply contract's delivery places (ambiguity #291): one line a contract × plant — what belongs to the place and not to
   the agreement: the plant's scheduled call-off a period under a continuous contract (the stand-in for the ERP's delivery
   schedule), the hectares contracted for delivery to it under a seasonal one. The latest act per contract × plant stands;
   a line withdrawn, or one of a contract withdrawn, is read by nothing. */
MODEL (name dims.supply_contract_line, kind FULL, grain (contract_code, plant_code));
WITH latest AS (
  SELECT * FROM bronze.reg_supply_contract_line
  QUALIFY ROW_NUMBER() OVER (PARTITION BY contract_code, plant_code ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1
),
contract AS (                                  -- a contract the ERP has not yet sent (arrives_on after today) is not held (ambiguity #334 (j))
  SELECT contract_code, status FROM bronze.reg_supply_contract
  WHERE NULLIF(arrives_on::TEXT, '') IS NULL OR TRY_CAST(arrives_on AS DATE) <= (SELECT day FROM dims.the_day)   -- arrived by the day it is (ambiguity #451 (b))
  QUALIFY ROW_NUMBER() OVER (PARTITION BY contract_code ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1
)
SELECT l.contract_code::TEXT AS contract_code, l.plant_code::TEXT AS plant_code, l.call_off_quantity::DOUBLE AS call_off_quantity, l.area::DOUBLE AS area,
       l.set_by::TEXT AS set_by, l.set_on::TEXT AS set_on
FROM latest l JOIN contract c ON c.contract_code = l.contract_code AND COALESCE(NULLIF(c.status::TEXT, ''), 'live') = 'live'
WHERE COALESCE(NULLIF(l.status::TEXT, ''), 'live') = 'live'
