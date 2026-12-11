/* Customer class, A to D (ambiguity #343 (d)): a standing fact, one row a customer — the class the default cut of a shortage
   runs through. The world's rows; prepared by one role type (dims.planning_entitlement), entered on no page yet. */
MODEL (name dims.ref_customer_class, kind FULL, grain (account_code));
SELECT account_code::TEXT AS account_code, customer_class::TEXT AS customer_class FROM bronze.ref_customer_class
