/* Supply expected against contract (ambiguity #299 (d), #304 (d); DEC-20261208-02): for a contract element, an estimate
   recorded on a day — the quantity now expected and a shift of its intake earlier (below zero) or later than its variety's
   window, in periods. Each revision is a new row; none is rewritten; the latest recorded stands (stands). It is a fact about
   the crop, read by every plan; a person's own plan reads its own revisions over it. Prepared by exactly one role type
   (dims.ref_fact: expected_supply). What arrives at the gate; the conversion yield on a bill line is not this. */
MODEL (name plan.supply_estimate, kind FULL, grain (act_id));
SELECT act_id::TEXT AS act_id, element_code::TEXT AS element_code, TRY_CAST(recorded_on::TEXT AS DATE) AS recorded_on,
       TRY_CAST(NULLIF(quantity::TEXT, '') AS DOUBLE) AS quantity, COALESCE(TRY_CAST(NULLIF(shift_periods::TEXT, '') AS DOUBLE), 0)::INT AS shift_periods,
       NULLIF(reason::TEXT, '') AS reason, entered_by::TEXT AS entered_by, entered_at::TEXT AS entered_at,
       ROW_NUMBER() OVER (PARTITION BY element_code ORDER BY recorded_on::TEXT DESC, entered_at::TEXT DESC, source_file DESC, file_row_number DESC) = 1 AS stands
FROM bronze.reg_supply_estimate
