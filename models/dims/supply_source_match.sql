/* An anticipated source of supply matched to the agreed one when the ERP's contract arrived (ambiguity #298 (a), #303 (a)):
   the anticipated is withdrawn naming the agreed (matched_to), and every planned purchase naming it is read as naming the
   agreed — the plans' own files are not rewritten. The latest act per source stands. */
MODEL (name dims.supply_source_match, kind FULL, grain (contract_code));
SELECT contract_code::TEXT AS contract_code, matched_to::TEXT AS matched_to
FROM bronze.reg_supply_contract
QUALIFY ROW_NUMBER() OVER (PARTITION BY contract_code ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1
    AND NULLIF(matched_to::TEXT, '') IS NOT NULL
