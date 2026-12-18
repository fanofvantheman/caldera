/* Who owns each fact in each planning process (DEC-20261218-01 point 4; ambiguity #395 (a)): a row a fact, process and role
   type, read from the same register as the entitlements (dims.planning_entitlement) — a cell is of its role type's process.
   In the process that owns the number the owner prepares the fact: enters the original and sends it. In any other the
   owner takes the fact in, adjusts it where it is adjusted there, and answers for it in that process's review; it enters
   nothing in the process that owns the number, and no page that asks who prepares a fact reads it. One type a fact a
   process. An entry that is set-up, not a fact of the plan, is owned in its own process alone. */
MODEL (name dims.fact_owner, kind FULL, grain (fact, process, type_code), audits (fact_one_owner_a_process));
WITH acts AS (
  SELECT fact::TEXT AS fact, type_code::TEXT AS type_code, COALESCE(level::TEXT, '') AS level, set_by::TEXT AS set_by, set_on::TEXT AS set_on,
         source_file, file_row_number
  FROM bronze.reg_planning_entitlement
),
latest AS (SELECT * FROM acts QUALIFY ROW_NUMBER() OVER (PARTITION BY fact, type_code ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1)
SELECT l.fact, t.process, l.type_code, t.type_name, f.process AS owning_process, t.process = f.process AS own_process, f.kind, l.set_by, l.set_on
FROM latest l JOIN dims.ref_fact f ON f.fact = l.fact JOIN dims.planning_role_type t ON t.type_code = l.type_code
WHERE l.level = 'prepare' AND l.fact NOT IN (SELECT fact FROM dims.ref_fact_retired)
