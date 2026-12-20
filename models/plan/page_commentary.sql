/* What is written on a review page (ambiguity #409 (f)): the latest words standing at each page, member and plan, from the
   register the face alone writes (plan/reg_page_commentary — the plan, the page, the member, the words, who and when). Each plan
   has its own, and a plan begins with none. `fact`: the page's commentary fact (dims.ref_review_page), so the words are that
   fact's figure (dims.ref_fact_figure, reading text). Written on the page's screen opened at a member that has a copy; its save
   is the commentary fact's push (plan.fact_act). Words left empty take the commentary away. */
MODEL (name plan.page_commentary, kind FULL, grain (version_id, page, member));
WITH acts AS (
  SELECT act_id::TEXT AS act_id, version_id::TEXT AS version_id, page::TEXT AS page, member::TEXT AS member, COALESCE(words::TEXT, '') AS words,
         entered_by::TEXT AS entered_by, entered_at::TEXT AS entered_at, source_file, file_row_number
  FROM bronze.reg_page_commentary
  WHERE NULLIF(act_id::TEXT, '') IS NOT NULL
),
latest AS (SELECT * FROM acts QUALIFY ROW_NUMBER() OVER (PARTITION BY version_id, page, member ORDER BY entered_at DESC, source_file DESC, file_row_number DESC) = 1)
SELECT l.version_id, l.page, l.member, p.commentary_fact AS fact, l.words, l.entered_by, l.entered_at
FROM latest l JOIN dims.ref_review_page p ON p.page = l.page
WHERE l.words <> ''
