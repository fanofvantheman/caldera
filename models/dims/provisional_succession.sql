/* The register of provisional records and their successors (ambiguity #329 (b), #334 (c)): one register for every kind of
   master data that can be in a plan before the ERP holds it. A row a successor: the provisional id, the real record that
   succeeds it and the share of what was planned on the provisional that it takes. The latest act per kind × provisional ×
   successor × plan stands; only those standing as succeeded are read here. Every reader resolves an id through it with
   one function (calc/provisional.py). Sources of supply are the only kind with rows. */
MODEL (name dims.provisional_succession, kind FULL, grain (kind, provisional_id, successor_id));
SELECT kind::TEXT AS kind, provisional_id::TEXT AS provisional_id, successor_id::TEXT AS successor_id, COALESCE(TRY_CAST(share AS DOUBLE), 1.0) AS share,
       set_by::TEXT AS set_by, set_on::TEXT AS set_on
FROM bronze.reg_provisional
QUALIFY ROW_NUMBER() OVER (PARTITION BY kind, provisional_id, successor_id, COALESCE(plan_id::TEXT, '') ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1
    AND state::TEXT = 'succeeded' AND NULLIF(successor_id::TEXT, '') IS NOT NULL
