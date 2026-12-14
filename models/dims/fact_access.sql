/* Who sees a fact (ambiguity #364): open — everyone, in the main plan, to look at — or controlled — kept to those let in.
   A row a fact: open until an act says otherwise, the latest act standing. Set on the Fact library by whoever sets up the
   roles of the fact's planning process; the world supplies none. A screen that shows a controlled fact is closed to all but
   whoever prepares one of its facts or holds the screen's own right (face/__init__.py). An act naming a fact the register
   does not declare, or a word other than the two, is refused. */
MODEL (name dims.fact_access, kind FULL, grain (fact), audits (fact_access_known));
WITH acts AS (
  SELECT fact::TEXT AS fact, COALESCE(access::TEXT, '') AS access, set_by::TEXT AS set_by, set_on::TEXT AS set_on, source_file, file_row_number
  FROM bronze.reg_fact_access
  WHERE fact::TEXT NOT IN (SELECT fact FROM dims.ref_fact_retired)      -- an act on a fact since split or withdrawn is passed over (ambiguity #372)
),
latest AS (SELECT * FROM acts QUALIFY ROW_NUMBER() OVER (PARTITION BY fact ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1)
SELECT fact, CASE WHEN l.access = 'controlled' THEN 'controlled' ELSE 'open' END AS access, l.set_by, l.set_on,
       f.fact_name IS NOT NULL AS fact_known, COALESCE(l.access, 'open') IN ('open', 'controlled') AS access_known
FROM dims.ref_fact f FULL JOIN latest l USING (fact)
