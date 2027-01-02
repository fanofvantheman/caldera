/* Facts the register once declared and no longer does, each with what it became (ambiguity #372 (f)). An act typed on one
   — who prepares it, who sees it — stands in the landing, which nobody edits, and is passed over by the models that read
   those acts; the checks that an act names a declared fact go on refusing a fact nobody has heard of. A row is added
   when a fact is split or withdrawn, and never taken away. */
MODEL (name dims.ref_fact_retired, kind FULL, grain (fact));
SELECT * FROM (VALUES
  ('terms', 'terms_on_list, terms_on_invoice, terms_as_amounts'),
  ('promotions', 'promo_volume, promo_funding_per_case, promo_funding_amounts'),
  ('purchasing_quantities', 'purchases_under_contract, purchases_open_market'),
  ('financial_review_close', 'nothing: financial planning has no review (DEC-20270102-02)'),
  ('financial_review_reopen', 'nothing: financial planning has no review (DEC-20270102-02)')
) AS t (fact, became)
