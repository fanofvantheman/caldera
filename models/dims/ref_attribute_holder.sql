/* Which of a kind of master data's attributes the ERP holds and which planning keeps (ambiguity #329 (a), #334 (a)): the
   world's rows, a business's ERP holding what it holds. Where the ERP holds a figure, its figure stands; planning's stay
   editable by whoever prepares the fact. */
MODEL (name dims.ref_attribute_holder, kind FULL, grain (kind, attribute));
SELECT kind::TEXT AS kind, attribute::TEXT AS attribute, held_by::TEXT AS held_by FROM bronze.ref_attribute_holder
