/* Delegation, a fact of the administrative kind (ambiguity #343 (e), #383): for each fact a gap is judged on, up to how much
   its owner — the role type that prepares it, at its own place — may settle a gap alone, and up to how much the review the
   fact names may; above that are the reviews after it. No role or place is named on a row: the owner is read from who
   prepares the fact. In money over the horizon, in the measure the fact is valued in. The world's rows; entered on no page. */
MODEL (name dims.ref_delegation_limit, kind FULL, grain (fact), depends_on (dims.ref_fact), audits (delegation_limit_known));
SELECT l.fact::TEXT AS fact, l.owner_up_to::DOUBLE AS owner_up_to, l.review_up_to::DOUBLE AS review_up_to,
       l.fact IN (SELECT fact FROM dims.ref_fact WHERE financial IS DISTINCT FROM 'none' OR valued_in IS NOT NULL) AS fact_known
FROM bronze.ref_delegation_limit l
