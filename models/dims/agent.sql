/* The register of agents (ambiguity #426 (a); DEC-20261212-01): a principal with a name, set as roles are. A principal it lists is
   an agent and every other a person — nothing else tells them apart, on the fact or on the role. It is assigned a role by the
   planning assignments as a person is, and is never who a page is opened as: it holds no right, so the face never offers it.
   An act is an agent's when the principal that made it is here (plan.fact_act, plan.review_state): the mark is read, never passed.
   The rows are the world's (charter rule 10). Refused (agent_known): a principal listed twice, or with no name. */
MODEL (name dims.agent, kind FULL, grain (principal), audits (agent_known));
SELECT principal::TEXT AS principal, NULLIF(trim(agent_name::TEXT), '') AS agent_name, set_by::TEXT AS set_by, set_on::TEXT AS set_on,
       COUNT(*) OVER (PARTITION BY principal::TEXT) AS n_listed
FROM bronze.reg_agent WHERE NULLIF(principal::TEXT, '') IS NOT NULL
