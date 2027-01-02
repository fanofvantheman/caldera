/* Each fact in each plan (DEC-20261218-01; ambiguity #395, #398): a row a fact and plan (dims.ref_process_plan) — how the
   plan comes by the fact, the grain it holds it at, who owns it there, the plan it is taken from and the plan it is read
   against. Read by the Fact library; nothing is entered here.
     comes_by   source     the plan that owns the number, where its owner enters it or it is loaded from outside — atomic
                worked     calculated here by the one rule — in a plan of the process that owns the number, a fact
                           calculated or for consumption (ambiguity #407); in another, declared (dims.ref_fact_plan)
                taken      loaded from the plan named in `taken_from`; `adjusted`: this plan keeps a part of its own
                allocated  a finer reading of a number owned coarser, worked from the amount and `basis_fact`
                rests_on   not held here, and a figure this plan works rests on it (`rested_by`) — worked out, one
                           step: what a fact held and worked here is worked from, and the rate it is valued at. A fact
                           taken is not followed further: it is its owner's number
                not_held   none of these
   `process`: the planning process that keeps the plan; `own`: it is the process that owns the number.
   `grain`: the grain held at here — the owner's, or the one declared for this plan (dims.ref_fact_plan_dimension);
   `grain_totals`: the owner's grain reaches it, through the levels and structures of dims.ref_level_total, and
   `grain_way` says how (ambiguity #396 (c), (d)): *total* — every dimension left out (`totalled_over`) is one whose
   members add, and every one taken up a level is one whose members add or a balance, read at the end; *ratio* — the fact
   is a rate, and is read as the value over the quantity of the fact it values that the row names (`weighted_by`), whose
   members add and whose own grain reaches the one asked for, and every level the rate itself is held at.
   `owner_type`: the role type that owns the fact in the plan's process (dims.fact_owner) — one owner in every plan a
   process keeps; `falls_to`: the type that prepares the process's set-up entry, which answers for a fact the plan
   neither holds nor rests on.
   `read_against`: the plan this one is read against (dims.ref_process_plan), where both hold the fact — and not where
   this plan takes it whole from that plan, which leaves no gap.
   `finest_grain`: for a fact worked from others, the finest grain of what it is worked from in the plan (ambiguity #404 (c))
   — every level any of them is held at there that is not the total of another; one step, each read at the grain said for it
   in the plan. It is the grain of a calculated fact that says none. `grain_within`: every level the fact is held at here is
   one of those or a total of one; `grain_against`: *same* — the finest itself; *twice* — its levels, one held twice; *total*
   — a total of it, over `beyond`, the finest's levels the fact does not hold. NULL for a fact worked from nothing.
   `rested_by_code`: the codes of the facts in `rested_by`.
   `entered`: the plan enters the fact — it is its source, or it takes it and adjusts it (ambiguity #424 (a)). How a plan comes
   by a fact is who moves its number there, and no second word is kept beside it: a plan that enters a fact of another
   process gives that fact a state in the plan's own process (plan.fact_state), owned by the fact's owner there.
   Refused by the run: a fact a plan holds or rests on with no named owner there (point 5); a fact calculated here at a grain finer than what it is calculated from (#404 (c)); a fact taken at a grain its
   owner's does not total to (point 6: the finer grain is the owner's); a fact taken from a plan that does not hold it, or
   that holds it at a second grain of its own; an allocation with no grain of its own, or at a grain totalling reaches —
   which is a fact taken (point 7); a fact with no plan of its own process where it is the source or worked. An entry
   that is set-up has the rows of its own process's plans alone. */
MODEL (name dims.fact_in_plan, kind FULL, grain (fact, plan), depends_on (dims.ref_fact_dimension, dims.ref_dimension),
       audits (fact_owner_named, fact_grain_within_components, fact_taken_totals, fact_taken_from_held, fact_allocated_based, fact_has_a_source));
WITH RECURSIVE reach (dimension, level, to_dimension, to_level) AS (
  SELECT dimension, level, dimension, level FROM dims.ref_dimension
  UNION
  SELECT r.dimension, r.level, t.to_dimension, t.to_level FROM reach r JOIN dims.ref_level_total t ON t.dimension = r.to_dimension AND t.level = r.to_level
),
f AS (SELECT fact, fact_name, process AS owning_process, kind, category, grain, ord FROM dims.ref_fact),
rel AS (SELECT fact, relation, way, other_fact FROM dims.ref_fact_relation),
base AS (
  SELECT f.fact, p.plan, p.plan_name, p.ord AS plan_ord, p.process, p.process = f.owning_process AS own, p.read_against, p.read_against_name,
         CASE WHEN d.comes_by IS NOT NULL THEN d.comes_by
              WHEN p.process <> f.owning_process THEN NULL
              WHEN f.kind <> 'administrative' AND (f.category IN ('calculated', 'consumption')      -- worked; atomic is entered (#407 (d))
                   OR (f.category IS NULL AND f.fact IN (SELECT fact FROM rel WHERE way = 'worked_from'))) THEN 'worked'
              ELSE 'source' END AS held_as,
         d.adjusted, d.taken_from, d.basis_fact, d.weighted_by
  FROM f CROSS JOIN dims.ref_process_plan p LEFT JOIN dims.ref_fact_plan d ON d.fact = f.fact AND d.plan = p.plan
  WHERE f.kind <> 'administrative' OR p.process = f.owning_process
),
-- what a plan's figures rest on, one step: what a fact it holds and works is worked from and valued at, and an allocation's basis
rests AS (
  SELECT b.plan, r.other_fact AS fact, b.fact AS rested_by FROM base b JOIN rel r ON r.fact = b.fact
  WHERE b.held_as IN ('source', 'worked') AND (r.way = 'worked_from' OR r.relation = 'valued_at')
  UNION
  SELECT b.plan, b.basis_fact, b.fact FROM base b WHERE b.held_as = 'allocated' AND b.basis_fact IS NOT NULL
),
rested AS (SELECT r.plan, r.fact, string_agg(DISTINCT n.fact_name, ', ' ORDER BY n.fact_name) AS rested_by,
                  string_agg(DISTINCT n.fact, ', ' ORDER BY n.fact) AS rested_by_code FROM rests r JOIN f n ON n.fact = r.rested_by GROUP BY 1, 2),
second AS (SELECT fact, plan, dimension, level, ord FROM dims.ref_fact_plan_dimension),
said AS (SELECT s.fact, s.plan, string_agg(r.level_words, ' × ' ORDER BY s.ord) AS grain      -- the grain in words, as dims.ref_fact words it (#408 (f))
          FROM second s JOIN dims.ref_dimension r ON r.dimension = s.dimension AND r.level = s.level GROUP BY 1, 2),
own_grain AS (SELECT fact, dimension, level, combine FROM dims.ref_fact_dimension),
-- each level asked for, and whether a level the owner holds the fact at is it or totals to it
asked AS (
  SELECT s.fact, s.plan, s.dimension, s.level, COUNT(o.fact) > 0 AS reached
  FROM second s LEFT JOIN (SELECT o.fact, r.to_dimension, r.to_level FROM own_grain o JOIN reach r ON r.dimension = o.dimension AND r.level = o.level) o
    ON o.fact = s.fact AND o.to_dimension = s.dimension AND o.to_level = s.level
  GROUP BY 1, 2, 3, 4
),
kept AS (
  SELECT s.fact, s.plan, o.dimension, o.level, BOOL_AND(o.dimension = s.dimension AND o.level = s.level) AS same, ANY_VALUE(o.combine) AS combine
  FROM second s JOIN own_grain o ON o.fact = s.fact JOIN reach r ON r.dimension = o.dimension AND r.level = o.level AND r.to_dimension = s.dimension AND r.to_level = s.level
  GROUP BY 1, 2, 3, 4
),
-- a dimension taken up a level totals where its members add, or is a balance read at the end (ambiguity #396 (c))
rolled AS (SELECT fact, plan, BOOL_AND(same OR combine IN ('add', 'balance')) AS rolls FROM kept GROUP BY 1, 2),
-- a rate read as a ratio (ambiguity #396 (d)): none of its members add, the weight's all do, and the weight reaches every level asked for
rate AS (
  SELECT b.fact, b.plan,
         (SELECT BOOL_AND(o.combine = 'apart') FROM own_grain o WHERE o.fact = b.fact)
         AND (SELECT BOOL_AND(w.combine IS NOT DISTINCT FROM 'add') FROM own_grain w WHERE w.fact = b.weighted_by)
         AND NOT EXISTS (SELECT 1 FROM second s WHERE s.fact = b.fact AND s.plan = b.plan AND NOT EXISTS (
               SELECT 1 FROM own_grain w JOIN reach r ON r.dimension = w.dimension AND r.level = w.level
               WHERE w.fact = b.weighted_by AND r.to_dimension = s.dimension AND r.to_level = s.level))
         -- and every level the rate is held at, or the quantity finds no rate (ambiguity #462 (o))
         AND NOT EXISTS (SELECT 1 FROM own_grain o WHERE o.fact = b.fact AND NOT EXISTS (
               SELECT 1 FROM own_grain w JOIN reach r ON r.dimension = w.dimension AND r.level = w.level
               WHERE w.fact = b.weighted_by AND r.to_dimension = o.dimension AND r.to_level = o.level)) AS reads
  FROM base b WHERE b.weighted_by IS NOT NULL
),
-- the owner's levels that reach nothing asked for: totalled over, which only members that add allow
left_out AS (
  SELECT g.fact, g.plan, BOOL_AND(o.combine IS NOT DISTINCT FROM 'add') AS adds, string_agg(DISTINCT dw.level_words, ', ' ORDER BY dw.level_words) AS totalled_over
  FROM (SELECT DISTINCT fact, plan FROM second) g JOIN own_grain o ON o.fact = g.fact JOIN dims.ref_dimension dw ON dw.dimension = o.dimension AND dw.level = o.level
  WHERE NOT EXISTS (SELECT 1 FROM kept k WHERE k.fact = g.fact AND k.plan = g.plan AND k.dimension = o.dimension AND k.level = o.level)
  GROUP BY 1, 2
),
totals AS (SELECT fact, plan, BOOL_AND(reached) AS reached FROM asked GROUP BY 1, 2),
-- a calculated fact's grain against what it is calculated from (ambiguity #404 (c)): the levels each fact is held at in each
-- plan — the ones said for the plan, else its own, a level held twice counted twice
comp AS (SELECT DISTINCT fact, other_fact AS component FROM rel WHERE relation = 'uses' AND way = 'worked_from'),
lev AS (
  SELECT fact, plan, dimension, level FROM second
  UNION ALL
  SELECT b.fact, b.plan, o.dimension, o.level FROM base b JOIN own_grain o ON o.fact = b.fact
  LEFT JOIN said sd ON sd.fact = b.fact AND sd.plan = b.plan WHERE sd.fact IS NULL
),
held_any AS (SELECT DISTINCT c.fact, l.plan, l.dimension, l.level FROM comp c JOIN lev l ON l.fact = c.component),
-- of those the finest: the ones that are not the total of another of them
finer AS (
  SELECT a.fact, a.plan, a.dimension, a.level, COUNT(b.fact) AS n_finer FROM held_any a
  LEFT JOIN (SELECT h.fact, h.plan, h.dimension, h.level, r.to_dimension, r.to_level FROM held_any h JOIN reach r ON r.dimension = h.dimension AND r.level = h.level) b
    ON b.fact = a.fact AND b.plan = a.plan AND b.to_dimension = a.dimension AND b.to_level = a.level AND (b.dimension <> a.dimension OR b.level <> a.level)
  GROUP BY 1, 2, 3, 4
),
finest AS (SELECT fact, plan, dimension, level FROM finer WHERE n_finer = 0),
-- everything the components reach: a level the fact is held at must lie within it
within AS (SELECT DISTINCT a.fact, a.plan, r.to_dimension AS dimension, r.to_level AS level FROM held_any a JOIN reach r ON r.dimension = a.dimension AND r.level = a.level),
own_lev AS (
  SELECT l.fact, l.plan, COUNT(*) AS n, COUNT(DISTINCT l.dimension || '|' || l.level) AS n_distinct, BOOL_AND(w.fact IS NOT NULL) AS within_all,
         COUNT(DISTINCT CASE WHEN fi.fact IS NOT NULL THEN l.dimension || '|' || l.level END) AS n_finest_held
  FROM lev l
  LEFT JOIN within w ON w.fact = l.fact AND w.plan = l.plan AND w.dimension = l.dimension AND w.level = l.level
  LEFT JOIN finest fi ON fi.fact = l.fact AND fi.plan = l.plan AND fi.dimension = l.dimension AND fi.level = l.level
  GROUP BY 1, 2
),
fin AS (
  SELECT fi.fact, fi.plan, string_agg(d.level_words, ' × ' ORDER BY d.ord) AS finest_grain, COUNT(*) AS n_finest,
         string_agg(CASE WHEN lv.fact IS NULL THEN d.level_words END, ', ' ORDER BY d.ord) AS beyond
  FROM finest fi LEFT JOIN dims.ref_dimension d ON d.dimension = fi.dimension AND d.level = fi.level
  LEFT JOIN (SELECT DISTINCT fact, plan, dimension, level FROM lev) lv ON lv.fact = fi.fact AND lv.plan = fi.plan AND lv.dimension = fi.dimension AND lv.level = fi.level
  GROUP BY 1, 2
),
against AS (
  SELECT fn.fact, fn.plan, fn.finest_grain, fn.beyond, COALESCE(ol.within_all, TRUE) AS grain_within,
         CASE WHEN ol.n_finest_held = fn.n_finest AND ol.n_distinct = fn.n_finest THEN CASE WHEN ol.n = fn.n_finest THEN 'same' ELSE 'twice' END
              ELSE 'total' END AS grain_against
  FROM fin fn LEFT JOIN own_lev ol ON ol.fact = fn.fact AND ol.plan = fn.plan
),
runs AS (SELECT p.process, o.type_code, o.type_name FROM dims.ref_process p JOIN dims.fact_owner o ON o.fact = p.setup_fact AND o.process = p.process),
cells AS (
  SELECT b.fact, f.fact_name, b.plan, b.plan_name, b.plan_ord, b.process, f.owning_process, b.own, f.kind, f.ord,
         COALESCE(b.held_as, CASE WHEN rs.fact IS NOT NULL THEN 'rests_on' END, 'not_held') AS comes_by,
         b.adjusted, b.taken_from, b.basis_fact, b.weighted_by, wn.fact_name AS weighted_by_name, rs.rested_by, rs.rested_by_code,
         ag.finest_grain, ag.grain_within, ag.grain_against, ag.beyond,
         COALESCE(sd.grain, f.grain, ag.finest_grain) AS grain, sd.grain IS NOT NULL AS grain_declared, sd.grain IS NOT NULL AND sd.grain IS DISTINCT FROM f.grain AS grain_differs,
         COALESCE((t.reached AND COALESCE(lo.adds, TRUE) AND COALESCE(ru.rolls, TRUE)) OR COALESCE(ra.reads, FALSE), TRUE) AS grain_totals,
         CASE WHEN sd.grain IS NULL THEN NULL WHEN t.reached AND COALESCE(lo.adds, TRUE) AND COALESCE(ru.rolls, TRUE) THEN 'total' WHEN ra.reads THEN 'ratio' END AS grain_way,
         lo.totalled_over,
         o.type_code AS owner_type, o.type_name AS owner_name, w.type_code AS falls_to, w.type_name AS falls_to_name,
         b.fact IN (SELECT other_fact FROM rel WHERE relation = 'part_of') AS whole,
         b.read_against AS plan_read_against, b.read_against_name AS plan_read_against_name
  FROM base b JOIN f ON f.fact = b.fact
  LEFT JOIN rested rs ON rs.plan = b.plan AND rs.fact = b.fact
  LEFT JOIN said sd ON sd.fact = b.fact AND sd.plan = b.plan
  LEFT JOIN totals t ON t.fact = b.fact AND t.plan = b.plan
  LEFT JOIN left_out lo ON lo.fact = b.fact AND lo.plan = b.plan
  LEFT JOIN rolled ru ON ru.fact = b.fact AND ru.plan = b.plan
  LEFT JOIN rate ra ON ra.fact = b.fact AND ra.plan = b.plan
  LEFT JOIN f wn ON wn.fact = b.weighted_by
  LEFT JOIN against ag ON ag.fact = b.fact AND ag.plan = b.plan
  LEFT JOIN dims.fact_owner o ON o.fact = b.fact AND o.process = b.process
  LEFT JOIN runs w ON w.process = b.process
)
SELECT c.fact, c.fact_name, c.plan, c.plan_name, c.plan_ord, c.process, c.owning_process, c.own, c.kind, c.ord, c.comes_by,
       c.adjusted, c.taken_from, s.plan_name AS taken_from_name,
       -- the plan it is taken from holds the fact, and at the fact's own grain: the grain refusal reads no other yet
       c.taken_from IS NULL OR (COALESCE(s.comes_by, '') IN ('source', 'worked', 'taken', 'allocated') AND NOT s.grain_declared) AS from_holds,
       c.basis_fact, c.weighted_by, c.weighted_by_name, c.rested_by, c.rested_by_code,
       c.finest_grain, c.grain_within, c.grain_against, c.beyond,
       c.grain, c.grain_declared, c.grain_differs, c.grain_totals, c.grain_way, c.totalled_over,
       c.owner_type, c.owner_name, c.falls_to, c.falls_to_name, c.whole,
       c.comes_by = 'source' OR (c.comes_by = 'taken' AND COALESCE(c.adjusted, FALSE)) AS entered,
       CASE WHEN r.plan IS NOT NULL THEN c.plan_read_against END AS read_against, CASE WHEN r.plan IS NOT NULL THEN c.plan_read_against_name END AS read_against_name
FROM cells c
LEFT JOIN cells s ON s.fact = c.fact AND s.plan = c.taken_from
-- read against the plan's reference where both hold the fact — and not where this plan takes it whole from that plan, which leaves no gap
LEFT JOIN cells r ON r.fact = c.fact AND r.plan = c.plan_read_against AND c.comes_by IN ('source', 'worked', 'taken', 'allocated')
     AND r.comes_by IN ('source', 'worked', 'taken', 'allocated') AND NOT (c.taken_from IS NOT DISTINCT FROM c.plan_read_against AND c.adjusted IS NOT DISTINCT FROM FALSE)
