/* The state of each review stage, on each plan (ambiguity #377 (f)): open until it is closed. Closing is an act of the
   process, by whoever owns the entry that closes a review of it (dims.ref_process.close_fact); it approves every fact of the
   review as it stands, and is final — nothing of the review is pushed or saved again — until the review is reopened, whole,
   by whoever owns the entry that reopens one, with a reason. Reopening a review reopens every review resting on it: the face
   writes a reopen for each. The latest act on a review in a plan says where it stands. *Ready* is not read in this slice —
   nothing is proposed yet to read it from. */
MODEL (name plan.review_state, kind FULL, grain (version_id, review), audits (review_act_known));
WITH acts AS (
  SELECT act_id::TEXT AS act_id, version_id::TEXT AS version_id, review::TEXT AS review, act::TEXT AS act, COALESCE(reason::TEXT, '') AS reason,
         entered_by::TEXT AS entered_by, entered_at::TEXT AS entered_at, entered_by::TEXT IN (SELECT principal FROM dims.agent) AS by_agent,      -- read from who made it (ambiguity #426 (b))
         source_file, file_row_number
  FROM bronze.reg_review_act WHERE NULLIF(act_id::TEXT, '') IS NOT NULL
),
latest AS (SELECT * FROM acts QUALIFY ROW_NUMBER() OVER (PARTITION BY version_id, review ORDER BY entered_at DESC, source_file DESC, file_row_number DESC) = 1),
last_close AS (SELECT * FROM acts WHERE act = 'close' QUALIFY ROW_NUMBER() OVER (PARTITION BY version_id, review ORDER BY entered_at DESC, source_file DESC, file_row_number DESC) = 1),
last_reopen AS (SELECT * FROM acts WHERE act = 'reopen' QUALIFY ROW_NUMBER() OVER (PARTITION BY version_id, review ORDER BY entered_at DESC, source_file DESC, file_row_number DESC) = 1)
SELECT v.version_id, r.review, r.review_name, r.process, r.ord, r.rests_on,
       CASE WHEN l.act = 'close' THEN 'closed' ELSE 'open' END AS state,
       c.entered_by AS closed_by, c.entered_at AS closed_at, o.entered_by AS reopened_by, o.entered_at AS reopened_at, o.reason AS reopened_why,
       l.act IS NOT NULL AND l.act NOT IN ('close', 'reopen') AS act_unknown
FROM dims.ctl_version v CROSS JOIN dims.ref_review r
LEFT JOIN latest l ON l.version_id = v.version_id AND l.review = r.review
LEFT JOIN last_close c ON c.version_id = v.version_id AND c.review = r.review
LEFT JOIN last_reopen o ON o.version_id = v.version_id AND o.review = r.review
WHERE v.version_kind <> 'actual'
