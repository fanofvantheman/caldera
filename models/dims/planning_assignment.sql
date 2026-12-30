/* Assignments (DEC-20261124-07 point 5): a role given to a person, with dates. People change; the role does not — cover
   and handover are another assignment to the same role, so a role may be held by several and a person may hold several.
   The latest row per person and role stands; ending one writes its last day. Deleting one (DEC-20261124-09) writes it
   ending the day before it begins — it never held, and it stands no longer. An assignment may be held for one plan
   (ambiguity #429 (c)): one of the plans its role's process keeps (dims.ref_process_plan), empty for every one — who fills
   the role in that plan, not a second role. Refused at the run: a plan its role's process does not keep. */
MODEL (name dims.planning_assignment, kind FULL, grain (person, role_no), audits (planning_assignment_plan_known));
WITH acts AS (
  SELECT person::TEXT AS person, role_no::TEXT AS role_no, NULLIF(valid_from::TEXT, '')::DATE AS valid_from, NULLIF(valid_to::TEXT, '')::DATE AS valid_to,
         NULLIF(plan::TEXT, '') AS plan, set_by::TEXT AS set_by, set_on::TEXT AS set_on, source_file, file_row_number
  FROM bronze.reg_planning_assignment
),
latest AS (SELECT * FROM acts QUALIFY ROW_NUMBER() OVER (PARTITION BY person, role_no ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1)
SELECT l.person, l.role_no, l.valid_from, l.valid_to, l.plan, l.set_by, l.set_on,
       (l.valid_from IS NULL OR l.valid_from <= (SELECT day FROM dims.the_day)) AND (l.valid_to IS NULL OR l.valid_to >= (SELECT day FROM dims.the_day)) AS live,   -- the day it is (ambiguity #451 (b))
       l.plan IS NULL OR l.plan IN (SELECT pp.plan FROM dims.ref_process_plan pp JOIN dims.planning_role r ON r.role_no = l.role_no
                                    WHERE pp.process = r.process) AS plan_known
FROM latest l
WHERE l.valid_to IS NULL OR l.valid_from IS NULL OR l.valid_to >= l.valid_from
