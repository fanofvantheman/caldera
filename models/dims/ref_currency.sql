/* Each currency a source's price may be quoted in (ambiguity #306 (e)): the rate assumption in force that converts it to the
   business's own, and how that rate is quoted — foreign_per_home (units of the currency a home unit: the price ÷ the rate)
   or home_per_foreign (the price × the rate). The world's rows. */
MODEL (name dims.ref_currency, kind FULL, grain (currency));
SELECT currency::TEXT AS currency, rate_assumption::TEXT AS rate_assumption, quoted::TEXT AS quoted FROM bronze.ref_currency
