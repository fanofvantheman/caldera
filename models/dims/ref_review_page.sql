/* Review pages (ambiguity #409 (a), (b), (h)): the build's rows, as the facts are. A page is a screen the face already has, read
   at a cut — a dimension at a level — and, where a condition is named, only at the members of the cut where the condition fact
   reads the condition value; each such member is a copy (dims.review_page_copy). A page belongs to one review, in its order
   there, and brings one thing: a commentary fact of its own (dims.ref_fact), owned and pushed as any fact. Its other facts are
   its screen's, named once in the menu register (face/__init__.py), never listed here. This list is the page dimension, the
   review its upper level; no fact is held by it, so the register of dimensions does not carry it.
     page, page_name      'DR1', 'Demand Summary' — shown 'DR1 – Demand Summary'
     screen               the key of an entry of the menu register
     cut_dimension/level  dims.ref_dimension
     condition_fact/value the copies are the members of the cut where the fact reads the value; both empty: every member
   Refused by the run: a review, a level, a condition fact or a commentary fact the registers do not have; a commentary fact not
   held at its page's cut alone, of another review than its page's, or named by two pages; a condition fact not held by the cut
   alone, or held in each plan; a commentary fact's owner held below the cut — a type of the whole business stands above every
   cut; otherwise its level is the cut's or one the cut totals to (dims.ref_level_total). What the face refuses as it starts —
   the screen and the page's facts — is face/review_pages.py. */
MODEL (name dims.ref_review_page, kind FULL, grain (page), audits (review_page_known));
WITH RECURSIVE t AS (SELECT * FROM (VALUES
  ('DR1', 'Demand Summary', 'demand', 1, 'demand', 'customer', 'account', 'customer_class', 'A', 'demand_summary_commentary')
) AS t (page, page_name, review, ord, screen, cut_dimension, cut_level, condition_fact, condition_value, commentary_fact)),
reach (dimension, level, to_dimension, to_level) AS (
  SELECT dimension, level, dimension, level FROM dims.ref_dimension
  UNION
  SELECT r.dimension, r.level, l.to_dimension, l.to_level FROM reach r JOIN dims.ref_level_total l ON l.dimension = r.to_dimension AND l.level = r.to_level
),
-- the level the commentary fact's owner is held at on the cut's dimension, in the review's process (NULL: a type of the whole business)
owner AS (
  SELECT t.page, o.type_code,
         CASE d.role_type WHEN 'site' THEN y.site_level WHEN 'customer' THEN y.customer_level WHEN 'cost_centre' THEN y.cost_centre_level END AS role_level,
         y.site_level IS NULL AND y.customer_level IS NULL AND y.cost_centre_level IS NULL AS whole
  FROM t JOIN dims.ref_review r ON r.review = t.review
  JOIN dims.fact_owner o ON o.fact = t.commentary_fact AND o.process = r.process
  JOIN dims.planning_role_type y ON y.type_code = o.type_code
  LEFT JOIN (SELECT DISTINCT dimension, role_type FROM dims.ref_dimension) d ON d.dimension = t.cut_dimension
)
SELECT t.*, t.page || ' – ' || t.page_name AS page_label,
       t.review IN (SELECT review FROM dims.ref_review) AS review_known,
       (t.cut_dimension, t.cut_level) IN (SELECT (dimension, level) FROM dims.ref_dimension) AS cut_known,
       t.condition_fact IS NULL OR t.condition_fact IN (SELECT fact FROM dims.ref_fact) AS condition_known,
       t.commentary_fact IN (SELECT fact FROM dims.ref_fact) AS commentary_known,
       -- the commentary fact held at the cut alone, of the page's review, and named by this page only
       (SELECT COUNT(*) FROM dims.ref_fact_dimension d WHERE d.fact = t.commentary_fact) = 1
         AND EXISTS (SELECT 1 FROM dims.ref_fact_dimension d WHERE d.fact = t.commentary_fact AND d.dimension = t.cut_dimension AND d.level = t.cut_level) AS commentary_at_cut,
       COALESCE((SELECT f.review FROM dims.ref_fact f WHERE f.fact = t.commentary_fact) = t.review, FALSE) AS commentary_review,
       COUNT(*) OVER (PARTITION BY t.commentary_fact) = 1 AS commentary_once,
       -- the condition fact held by the cut alone, and one register across every plan
       t.condition_fact IS NULL OR (
         NOT EXISTS (SELECT 1 FROM dims.ref_fact_dimension d WHERE d.fact = t.condition_fact AND (d.dimension <> t.cut_dimension OR d.level <> t.cut_level))
         AND EXISTS (SELECT 1 FROM dims.ref_fact_dimension d WHERE d.fact = t.condition_fact)
         AND COALESCE((SELECT f.no_plan FROM dims.ref_fact f WHERE f.fact = t.condition_fact), FALSE)) AS condition_by_cut,
       (t.condition_fact IS NULL) = (t.condition_value IS NULL) AS condition_whole,
       -- the owner held at the cut or above it
       COALESCE((SELECT o.whole OR EXISTS (SELECT 1 FROM reach x JOIN dims.ref_dimension rd ON rd.dimension = x.to_dimension AND rd.level = x.to_level
                                           WHERE x.dimension = t.cut_dimension AND x.level = t.cut_level AND rd.role_level = o.role_level)
                 FROM owner o WHERE o.page = t.page), FALSE) AS owner_at_cut
FROM t
