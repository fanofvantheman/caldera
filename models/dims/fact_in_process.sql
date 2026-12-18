/* Each fact in each planning process (DEC-20261218-01; ambiguity #395): a row a fact and process — how the process comes
   by the fact, the grain it holds it at, and who owns it there. Read by the Fact library; nothing is entered here.
     comes_by   source     the process that owns the number, where its owner enters it or it is loaded from outside
                worked     calculated here by the one rule — in the process that owns the number, a step or an outcome;
                           in another, declared (dims.ref_fact_process)
                taken      loaded from the process that owns the number; `adjusted`: this process keeps a part of its own
                allocated  a finer reading of a number owned coarser, worked from the amount and `basis_fact`
                rests_on   not held here, and a figure this process works rests on it (`rested_by`) — worked out, one
                           step: what a fact held and worked here is worked from, and the rate it is valued at. A fact
                           taken is not followed further: it is its owner's number
                not_held   none of these
   `grain`: the grain held at here — the owner's, or the one declared for this process (dims.ref_fact_process_dimension);
   `grain_totals`: the owner's grain totals to it, through the levels and structures of dims.ref_level_total, every
   dimension left out being one whose members add (`totalled_over`).
   `owner_type`: the role type that owns the fact in this process (dims.fact_owner); `falls_to`: the type that prepares
   the process's set-up entry, which answers for a fact the process neither holds nor rests on.
   Refused by the run: a fact a process holds or rests on with no named owner there (point 5); a fact taken at a grain
   its owner's does not total to (point 6: the finer grain is the owner's); an allocation with no grain of its own, or at
   a grain totalling reaches — which is a fact taken (point 7). An entry that is set-up has its own process's row alone. */
MODEL (name dims.fact_in_process, kind FULL, grain (fact, process), depends_on (dims.ref_fact_dimension),
       audits (fact_owner_named, fact_taken_totals, fact_allocated_based));
WITH RECURSIVE reach (dimension, level, to_dimension, to_level) AS (
  SELECT dimension, level, dimension, level FROM dims.ref_dimension
  UNION
  SELECT r.dimension, r.level, t.to_dimension, t.to_level FROM reach r JOIN dims.ref_level_total t ON t.dimension = r.to_dimension AND t.level = r.to_level
),
f AS (SELECT fact, fact_name, process AS owning_process, kind, fact_role, grain, ord FROM dims.ref_fact),
rel AS (SELECT fact, relation, way, other_fact FROM dims.ref_fact_relation),
base AS (
  SELECT f.fact, p.process, p.process = f.owning_process AS own,
         CASE WHEN p.process <> f.owning_process THEN d.comes_by
              WHEN f.kind <> 'administrative' AND (f.fact_role IN ('step', 'outcome')
                   OR (f.fact_role IS NULL AND f.fact IN (SELECT fact FROM rel WHERE way = 'worked_from'))) THEN 'worked'
              ELSE 'source' END AS held_as,
         d.adjusted, d.basis_fact
  FROM f CROSS JOIN dims.ref_process p LEFT JOIN dims.ref_fact_process d ON d.fact = f.fact AND d.process = p.process
  WHERE f.kind <> 'administrative' OR p.process = f.owning_process
),
-- what a process's figures rest on, one step: what a fact it holds and works is worked from and valued at, and an allocation's basis
rests AS (
  SELECT b.process, r.other_fact AS fact, b.fact AS rested_by FROM base b JOIN rel r ON r.fact = b.fact
  WHERE b.held_as IN ('source', 'worked') AND (r.way = 'worked_from' OR r.relation = 'valued_at')
  UNION
  SELECT b.process, b.basis_fact, b.fact FROM base b WHERE b.held_as = 'allocated' AND b.basis_fact IS NOT NULL
),
rested AS (SELECT r.process, r.fact, string_agg(DISTINCT n.fact_name, ', ' ORDER BY n.fact_name) AS rested_by FROM rests r JOIN f n ON n.fact = r.rested_by GROUP BY 1, 2),
second AS (SELECT fact, process, dimension, level, ord FROM dims.ref_fact_process_dimension),
said AS (SELECT fact, process, string_agg(level, ' × ' ORDER BY ord) AS grain FROM second GROUP BY 1, 2),
own_grain AS (SELECT fact, dimension, level, combine FROM dims.ref_fact_dimension),
-- each level asked for, and whether a level the owner holds the fact at is it or totals to it
asked AS (
  SELECT s.fact, s.process, s.dimension, s.level, COUNT(o.fact) > 0 AS reached
  FROM second s LEFT JOIN (SELECT o.fact, r.to_dimension, r.to_level FROM own_grain o JOIN reach r ON r.dimension = o.dimension AND r.level = o.level) o
    ON o.fact = s.fact AND o.to_dimension = s.dimension AND o.to_level = s.level
  GROUP BY 1, 2, 3, 4
),
kept AS (
  SELECT DISTINCT s.fact, s.process, o.dimension, o.level
  FROM second s JOIN own_grain o ON o.fact = s.fact JOIN reach r ON r.dimension = o.dimension AND r.level = o.level AND r.to_dimension = s.dimension AND r.to_level = s.level
),
-- the owner's levels that reach nothing asked for: totalled over, which only members that add allow
left_out AS (
  SELECT g.fact, g.process, BOOL_AND(o.combine IS NOT DISTINCT FROM 'add') AS adds, string_agg(DISTINCT o.level, ', ' ORDER BY o.level) AS totalled_over
  FROM (SELECT DISTINCT fact, process FROM second) g JOIN own_grain o ON o.fact = g.fact
  WHERE NOT EXISTS (SELECT 1 FROM kept k WHERE k.fact = g.fact AND k.process = g.process AND k.dimension = o.dimension AND k.level = o.level)
  GROUP BY 1, 2
),
totals AS (SELECT fact, process, BOOL_AND(reached) AS reached FROM asked GROUP BY 1, 2),
runs AS (SELECT p.process, o.type_code, o.type_name FROM dims.ref_process p JOIN dims.fact_owner o ON o.fact = p.setup_fact AND o.process = p.process)
SELECT b.fact, f.fact_name, b.process, f.owning_process, b.own, f.kind, f.ord,
       COALESCE(b.held_as, CASE WHEN rs.fact IS NOT NULL THEN 'rests_on' END, 'not_held') AS comes_by,
       b.adjusted, b.basis_fact, rs.rested_by,
       COALESCE(sd.grain, f.grain) AS grain, sd.grain IS NOT NULL AS grain_declared, sd.grain IS NOT NULL AND sd.grain IS DISTINCT FROM f.grain AS grain_differs,
       COALESCE(t.reached AND COALESCE(lo.adds, TRUE), TRUE) AS grain_totals, lo.totalled_over,
       o.type_code AS owner_type, o.type_name AS owner_name, w.type_code AS falls_to, w.type_name AS falls_to_name,
       b.fact IN (SELECT other_fact FROM rel WHERE relation = 'part_of') AS whole
FROM base b JOIN f ON f.fact = b.fact
LEFT JOIN rested rs ON rs.process = b.process AND rs.fact = b.fact
LEFT JOIN said sd ON sd.fact = b.fact AND sd.process = b.process
LEFT JOIN totals t ON t.fact = b.fact AND t.process = b.process
LEFT JOIN left_out lo ON lo.fact = b.fact AND lo.process = b.process
LEFT JOIN dims.fact_owner o ON o.fact = b.fact AND o.process = b.process
LEFT JOIN runs w ON w.process = b.process
