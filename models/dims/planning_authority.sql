/* What follows from the four steps (DEC-20261124-07): for each person, through each live role they are assigned, the
   authority its type has over each fact, in the role's own place. The role is the owner; whoever fills it acts as it. The
   plan the assignment is held for comes with it (ambiguity #429 (c)): NULL for every plan the role's process keeps. */
MODEL (name dims.planning_authority, kind FULL, grain (person, role_no, fact));
SELECT a.person, t.process, a.plan, r.role_no, r.role_name, r.type_code, t.type_name, e.fact, e.level, r.site, r.customer, r.cost_centre
FROM dims.planning_assignment a
JOIN dims.planning_role r ON r.role_no = a.role_no AND r.live
JOIN dims.planning_role_type t ON t.type_code = r.type_code
JOIN dims.planning_entitlement e ON e.type_code = r.type_code
WHERE a.live
