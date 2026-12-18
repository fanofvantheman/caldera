/* Entitlements (DEC-20261124-07 point 2): the authority a role type has over a planning fact — prepare (it owns the fact:
   enters it and sends it), and nothing else: a fact carries its owner (ambiguity #363). Review and read are not levels here
   (ambiguity #355 to #357, #363): one role owns a fact, and seeing a screen without entering on it is a right of the screen
   (read.screen.<screen>), held as rights are; a review or a read cell standing in the register counts as none. Set on the type, never on a role. Exactly one type prepares a fact. The latest cell per fact and type stands; an empty
   one clears it. Here an entitlement joins a fact and a role type of the fact's own process — the process that owns the number
   (DEC-20261124-08 point 5; DEC-20261218-01 point 2): whoever prepares the fact enters the original and sends it. A cell
   naming a type of another process is that process's owner of the fact (DEC-20261218-01 point 4; ambiguity #395 (a)): it is
   not here, so nothing that asks who prepares a fact reads it, and is read in dims.fact_owner, an owner a fact a process.
   An act on a fact since split or withdrawn (dims.ref_fact_retired) is passed over (ambiguity #372). */
MODEL (name dims.planning_entitlement, kind FULL, grain (fact, type_code), depends_on (dims.ref_fact_relation),  -- its audit reads which facts are wholes
       audits (planning_one_preparer, planning_entitlement_known));
WITH acts AS (
  SELECT fact::TEXT AS fact, type_code::TEXT AS type_code, COALESCE(level::TEXT, '') AS level, set_by::TEXT AS set_by, set_on::TEXT AS set_on,
         source_file, file_row_number
  FROM bronze.reg_planning_entitlement
),
latest AS (SELECT * FROM acts QUALIFY ROW_NUMBER() OVER (PARTITION BY fact, type_code ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1)
SELECT l.fact, l.type_code, l.level, l.set_by, l.set_on,
       l.fact IN (SELECT fact FROM dims.ref_fact) AS fact_known,
       l.type_code IN (SELECT type_code FROM dims.planning_role_type) AS type_known,
       f.process AS process, t.process AS type_process
FROM latest l LEFT JOIN dims.ref_fact f ON f.fact = l.fact LEFT JOIN dims.planning_role_type t ON t.type_code = l.type_code WHERE l.level = 'prepare'
  AND l.fact NOT IN (SELECT fact FROM dims.ref_fact_retired)
  AND (f.process IS NULL OR t.process IS NULL OR f.process = t.process)      -- a fact or a type the plan does not have stays, to be refused
