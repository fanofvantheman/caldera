/* A cut of an IBP plan (ambiguity #442 (b)): the acts in the plan's register (plan/reg_cut), each kept — a cut announced (its
   moment and a note), moved to another moment, withdrawn, or taken (its number). One stands announced on a plan at a time: the
   latest announcement not since withdrawn or taken, as moved (face/cuts.py reads it, and refuses a second announcement). Acts
   are asked of who prepares the set-up entry *Calling a cut* (dims.ref_fact `ibp_cut`), recorded with who and when. What a cut
   took is kept beside the pieces it took (shared/cuts/), not here. */
MODEL (name plan.cut, kind FULL, grain (act_id));
SELECT act_id::TEXT AS act_id, act::TEXT AS act, version_id::TEXT AS version_id, moment::TEXT AS moment, NULLIF(note::TEXT, '') AS note,
       NULLIF(reason::TEXT, '') AS reason, TRY_CAST(NULLIF(cut_no::TEXT, '') AS INTEGER) AS cut_no, entered_by::TEXT AS entered_by, entered_at::TEXT AS entered_at
FROM bronze.reg_cut WHERE NULLIF(act_id::TEXT, '') IS NOT NULL
