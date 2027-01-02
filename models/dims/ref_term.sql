/* The business's own terms (ambiguity #476 (b); DEC-20270102-08): each named once, with its basis and what else the business says of it —
   where it lands on the invoice, what it is conditional on, when it settles; the band is presentation. The bases are the platform's,
   a short fixed list, and each is a fact of its own: a term is an instance of that fact, and within it the terms share a basis and
   add. A rate a case is declared the day a term needs it. Refused (term_basis_has_fact): a term on a basis no fact holds, or an
   attribute none of the words below. */
MODEL (name dims.ref_term, kind FULL, grain (term), audits (term_basis_has_fact));
SELECT t.term::TEXT AS term, t.term_name::TEXT AS term_name, t.driver_basis::TEXT AS driver_basis, b.fact, b.basis_says, t.flow_position::TEXT AS flow_position,
       t.conditionality::TEXT AS conditionality, t.settlement_timing::TEXT AS settlement_timing, t.band::TEXT AS band, t.ord::INT AS ord
FROM bronze.ref_term t
LEFT JOIN (VALUES ('pct_of_list', 'terms_on_list', '% of list price'), ('pct_of_invoice', 'terms_on_invoice', '% of invoiced value'),
                  ('lump_sum', 'terms_as_amounts', 'an amount')) AS b (driver_basis, fact, basis_says) ON b.driver_basis = t.driver_basis
