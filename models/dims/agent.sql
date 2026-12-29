/* The register of agents (ambiguity #426 (a); DEC-20261212-01): a principal with a name, set as roles are. A principal it lists is
   an agent and every other a person — nothing else tells them apart, on the fact or on the role. It is assigned a role by the
   planning assignments as a person is, and is never who a page is opened as: it holds no right, so the face never offers it.
   An act is an agent's when the principal that made it is here (plan.fact_act, plan.review_state): the mark is read, never passed.
   The rows are the world's (charter rule 10). What answers for an agent is supplied on its row (ambiguity #434 (a)): the model,
   none meaning the script; the effort; the ceiling of a question — responses, acts in a response, minutes, cost as counted in
   the currency named; the prices it is counted at, a million tokens in and out; whether another model may answer where the one
   named declines; the share demand is read above and below plan at on a question's review, a fraction (ambiguity #438 (g));
   whether each call carries the provider's automatic caching, and the prices a million tokens written to the cache and read
   from it are counted at, the input price where none is given.
   Refused (agent_known): a principal listed twice, or with no name; a model named with an effort the provider does not have, a
   ceiling not above nothing, or no price to count at; a share not above nothing and below the whole. */
MODEL (name dims.agent, kind FULL, grain (principal), audits (agent_known));
SELECT principal::TEXT AS principal, NULLIF(trim(agent_name::TEXT), '') AS agent_name,
       NULLIF(trim(model::TEXT), '') AS model, LOWER(NULLIF(trim(effort::TEXT), '')) AS effort,
       most_responses::INTEGER AS most_responses, most_acts::INTEGER AS most_acts, most_minutes::DOUBLE AS most_minutes,
       most_cost::DOUBLE AS most_cost, NULLIF(trim(cost_currency::TEXT), '') AS cost_currency,
       price_in_per_million::DOUBLE AS price_in_per_million, price_out_per_million::DOUBLE AS price_out_per_million,
       LOWER(COALESCE(may_fall_back::TEXT, '')) IN ('true', 'yes', '1') AS may_fall_back,
       demand_share::DOUBLE AS demand_share,
       LOWER(COALESCE(cache::TEXT, '')) IN ('true', 'yes', '1') AS cache,
       price_cache_write_per_million::DOUBLE AS price_cache_write_per_million, price_cache_read_per_million::DOUBLE AS price_cache_read_per_million,
       set_by::TEXT AS set_by, set_on::TEXT AS set_on,
       COUNT(*) OVER (PARTITION BY principal::TEXT) AS n_listed
FROM bronze.reg_agent WHERE NULLIF(principal::TEXT, '') IS NOT NULL
