/* Delegation, a fact of the administrative kind (ambiguity #343 (e), #324): for each measure, up to how much a planner may
   settle a gap alone and up to how much the function's review may; above that is the business review. Dollars over the
   horizon. The world's rows; entered on no page yet. */
MODEL (name dims.ref_delegation_limit, kind FULL, grain (measure));
SELECT measure::TEXT AS measure, local_up_to::DOUBLE AS local_up_to, function_up_to::DOUBLE AS function_up_to FROM bronze.ref_delegation_limit
