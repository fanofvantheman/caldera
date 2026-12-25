/* GL account (ambiguity #420 (δ)): the company's own chart as loaded — its members are the ledgers' to maintain, never the plan's
   (scope 3). One chart for both entities in this story (Riverbend moved onto Caldera's accounts at acquisition and kept its cost
   centres); where two companies' charts differ the map keys on the company already, and this table does not yet (#420 (ζ)).
   An account reaches a statement line through the map (plan.cost_pool_cell), never by a column here. Its one attribute is the
   cost family, whose values are the plan's (dims.ref_cost_family): an account in a family the list does not hold is refused at
   the load (gl_account_family_known). `is_labour` is the family said twice and is read from it. */
MODEL (name dims.dim_gl_account, kind FULL, grain (account_code), audits (gl_account_family_known));
SELECT account_code::TEXT AS account_code, account_name::TEXT AS account_name, cost_family::TEXT AS cost_family,
       cost_family::TEXT = 'labour' AS is_labour,
       cost_family::TEXT IN (SELECT cost_family FROM dims.ref_cost_family) AS family_known
FROM bronze.dim_gl_account
