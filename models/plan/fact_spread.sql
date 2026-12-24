/* A no member's figures spread by a planner (ambiguity #417 (c)): moving a fact's figures out of the no member a change of
   grain left them in, across the members under its parent, is a planning act — saved and owned like any other edit, in an
   open plan only, and only over the plan's own periods; actuals and a closed plan are never spread. An act is every row saved
   for one fact, plan, part (dimension and level) and parent: a row a member and its share of what reads in the no member
   there; `parent` empty where the no member has none (the figures never held the dimension at all). The latest act on a key
   stands, whole; an act with no member takes the spread back. What a spread leaves unshared stays in the no member.
   The figures it moves stay where they were written: the spread is read over them (face/conform.py), never written into them.
   Refused (fact_spread_known): a share outside nothing to the whole, shares over one key adding to more than the whole, a
   member twice in one act, a fact or a part the registers do not hold. */
MODEL (name plan.fact_spread, kind FULL, grain (fact, version_id, dimension, level, parent, member), audits (fact_spread_known));
WITH a AS (
  SELECT act_id::TEXT AS act_id, fact::TEXT AS fact, version_id::TEXT AS version_id, dimension::TEXT AS dimension, level::TEXT AS level,
         COALESCE(parent::TEXT, '') AS parent, NULLIF(member::TEXT, '') AS member, TRY_CAST(NULLIF(share::TEXT, '') AS DOUBLE) AS share,
         set_by::TEXT AS set_by, set_on::TEXT AS set_on, source_file, file_row_number
  FROM bronze.reg_fact_spread
),
latest AS (
  SELECT fact, version_id, dimension, level, parent, act_id FROM a
  QUALIFY ROW_NUMBER() OVER (PARTITION BY fact, version_id, dimension, level, parent ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1
)
SELECT a.fact, a.version_id, a.dimension, a.level, a.parent, a.member, a.share, a.act_id, a.set_by, a.set_on,
       a.fact IN (SELECT fact FROM dims.ref_fact) AND (a.dimension, a.level) IN (SELECT (dimension, level) FROM dims.ref_dimension) AS part_known,
       a.share > 0 AND a.share <= 1 AS share_known,
       SUM(a.share) OVER (PARTITION BY a.fact, a.version_id, a.dimension, a.level, a.parent) <= 1.000001 AS shares_within
FROM a JOIN latest l USING (fact, version_id, dimension, level, parent, act_id)
WHERE a.member IS NOT NULL
