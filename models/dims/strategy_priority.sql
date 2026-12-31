/* The business's strategy, market share or margin by channel and category (ambiguity #456 (a), (b)): a set-up entry of
   integrated business planning, *Strategy: priority by channel and category* (dims.ref_fact `strategy_priority`), prepared by
   the business review, held as a register of acts (plan/reg_strategy_priority): a cell said — a channel, its sub-channel or
   every one of it (empty), a category, and `share`, `margin` or `not said` — with who and when; a later act on the cell
   replaces the earlier. A cell selects sales and keys nothing: a sale is in the cell of its account's channel and sub-channel
   and its product's category, the more exact cell winning (calc/gaps.py reads it so). A cell never said reads not said, and
   is not here. Its version is its last act. Refused (strategy_cell_known): a cell naming a channel, a sub-channel or a category
   no member has, or a priority other than the three. */
MODEL (name dims.strategy_priority, kind FULL, grain (channel, sub_channel, category_code), audits (strategy_cell_known));
WITH acts AS (
  SELECT act_id::TEXT AS act_id, lower(trim(channel::TEXT)) AS channel, coalesce(lower(trim(sub_channel::TEXT)), '') AS sub_channel,
         trim(category_code::TEXT) AS category_code, lower(trim(priority::TEXT)) AS priority, set_by::TEXT AS set_by, set_at::TEXT AS set_at,
         source_file, file_row_number
  FROM bronze.reg_strategy_priority WHERE NULLIF(channel::TEXT, '') IS NOT NULL
),
cell AS (SELECT * FROM acts QUALIFY ROW_NUMBER() OVER (PARTITION BY channel, sub_channel, category_code ORDER BY set_at DESC, source_file DESC, file_row_number DESC) = 1),
last AS (SELECT MAX(set_at) AS version_at, arg_max(act_id, set_at) AS version_act FROM acts)
SELECT c.channel, c.sub_channel, c.category_code, c.priority, c.set_by, c.set_at, l.version_at, l.version_act,
       c.channel IN (SELECT DISTINCT channel FROM dims.dim_account) AS channel_known,
       c.sub_channel = '' OR (c.channel, c.sub_channel) IN (SELECT DISTINCT (channel, sub_channel) FROM dims.dim_account WHERE sub_channel IS NOT NULL) AS sub_channel_known,
       c.category_code IN (SELECT DISTINCT category_code FROM dims.dim_material) AS category_known
FROM cell c CROSS JOIN last l
WHERE c.priority <> 'not said'
