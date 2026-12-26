/* The register of acts on a fact (ambiguity #377 (b)): what a role owns of a fact, in a plan — the fact at the role's member
   (`place`: a plant, a planning unit, a cost centre; empty for a role that holds the whole of it) — and the act done to it,
   who did it, when, and whether an agent did it. This slice writes one act, push: the owner's figures put into the main
   plan, replacing whole what stood there for that fact at that place. Proposing, approving, returning and the request for a
   return are written here in their slices. A fact's state is read from these acts and kept nowhere (plan.fact_state). An act
   on a fact since split or withdrawn (dims.ref_fact_retired) is passed over, as on the entitlements.
   An act on a fact held by no plan — one register across every plan (dims.ref_fact.no_plan; ambiguity #386 (e)) — carries
   none (`version_id` empty); one recorded before against the plan then in context is read as carrying none too.
   `process` (ambiguity #424 (c)): the planning process the act is made in — a fact has a state in each process one of whose
   plans enters it, owned there by that process's owner. Empty is read as the fact's own process, so what is on file reads as it
   did. A fact held by no plan is so in its own process only: an act on it in another process is that process's plan's, and
   carries the plan. */
MODEL (name plan.fact_act, kind FULL, grain (act_id), audits (fact_act_known));
WITH a AS (
  SELECT x.*, COALESCE(NULLIF(x.process::TEXT, ''), f.process) AS act_process, f.process AS owning_process
  FROM bronze.reg_fact_act x LEFT JOIN dims.ref_fact f ON f.fact = x.fact::TEXT
)
SELECT act_id::TEXT AS act_id,
       CASE WHEN fact::TEXT IN (SELECT fact FROM dims.ref_fact WHERE no_plan) AND act_process IS NOT DISTINCT FROM owning_process THEN ''
            ELSE COALESCE(version_id::TEXT, '') END AS version_id, fact::TEXT AS fact, COALESCE(place::TEXT, '') AS place, act::TEXT AS act,
       COALESCE(reason::TEXT, '') AS reason, entered_by::TEXT AS entered_by, entered_at::TEXT AS entered_at,
       entered_by::TEXT IN (SELECT principal FROM dims.agent) AS by_agent,      -- read from who made it, never passed (ambiguity #426 (b))
       fact::TEXT IN (SELECT fact FROM dims.ref_fact) AS fact_known,
       COALESCE(fact::TEXT IN (SELECT fact FROM dims.ref_fact WHERE no_plan), FALSE) AS fact_no_plan,
       act_process AS process, act_process IS NOT DISTINCT FROM owning_process AS own_process,
       act_process IN (SELECT process FROM dims.ref_process) AS process_known
FROM a
WHERE NULLIF(act_id::TEXT, '') IS NOT NULL AND fact::TEXT NOT IN (SELECT fact FROM dims.ref_fact_retired)
