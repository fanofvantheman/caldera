/* The day it is in the plan's world (ambiguity #451 (a)): one day, supplied as a row, never the machine's. The world declares
   the default in its rows; a story may declare its own and a showing set another when it is started (ambiguity #452), by a row
   placed in the landing — the latest standing, the world's under any other. Who holds a role, whether an entitlement is in
   effect, whether a contract, a contract line or a bill has arrived, are read against it (dims.planning_assignment,
   dims.effective_entitlements, dims.supply_contract, dims.supply_contract_line, dims.ref_bill), and the face reads it through
   one function (face/reads.the_day). A stamp — when an act was made — stays the machine's and only orders.
     declared_by   whose it is: 'world', 'story' or 'showing'
   Refused (the_day_one): no day, or one that is not a date. */
MODEL (name dims.the_day, kind FULL, audits (the_day_one));
SELECT TRY_CAST(NULLIF(trim(day::TEXT), '') AS DATE) AS day, NULLIF(trim(day::TEXT), '') AS day_as_supplied,
       COALESCE(NULLIF(trim(declared_by::TEXT), ''), 'world') AS declared_by,
       NULLIF(set_by::TEXT, '') AS set_by, NULLIF(set_on::TEXT, '') AS set_on
FROM bronze.reg_the_day
WHERE NULLIF(trim(day::TEXT), '') IS NOT NULL
QUALIFY ROW_NUMBER() OVER (ORDER BY NULLIF(set_on::TEXT, '') DESC NULLS LAST, source_file DESC, file_row_number DESC) = 1
