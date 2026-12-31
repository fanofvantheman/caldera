/* What each fact is held by (ambiguity #373 (c)): a row a fact and dimension — the level it is held at, the column of its
   figures that carries it (dims.ref_fact_figure; empty where no figure is tied, or no column of its figures carries it yet),
   and how its members combine:
     add       summed
     overlap   each member by itself; a case may stand in two, so the total is their union and the overlap a line of its own
     balance   read at the end, never summed (what dims.ref_gap_measure.stock says of a measure)
   apart     the members are read one at a time and never combined; the fact has no total across it — what a rate, a class, a bill
             or a contract's terms is across what it is held by
   Empty: not declared — only lost sales due to material availability across materials, whether a case short of two materials
   is counted once being open. The grain in words is worked from these rows
   (dims.ref_fact), in their order. Refused: a dimension or level the list does not hold; after the run, a column not in the fact's figures (macros/facts.py).
   `role` (ambiguity #408 (e)): said where a fact holds one dimension at one level twice, and nowhere else — the plants *from*
   and *to*; the materials of a bill, *parent* and *component*; of the allocation of supply, *drawn* and *made*; of lost sales
   due to material availability, *short* and *not made*. Material is one dimension, a finished good and an input alike (#408 (c)):
   what the dimension's name once said — product, the material made; material, the one drawn — the role says where both are held.
   Refused: two rows of a fact alike in fact, dimension, level and role; a role on a row held once; none where held twice.
   A grain set (ambiguity #414 (f), #415): whoever sets up the business may set a fact's grain on the Fact library, a register of
   acts (plan/reg_fact_grain) — an act a fact's whole grain, a row a part. A fact's latest act stands in place of the rows below
   for it; `grain_act`, `grain_set_by`, `grain_set_on` say which act stands, empty where the build's rows do. A change of grain
   writes nothing (#417): the figures stay at the grain they were written at (dims.ref_fact_written) and are conformed to the
   grain set when read (face/conform.py).
   The build's row for a fact held beneath the level it is entered at is the level entered, unless the grain written says it is
   set at the level held (dims.ref_fact_written.set_at_held; ambiguity #457 (c)): sales volume and baseline volume, at the ship-to. */
MODEL (name dims.ref_fact_dimension, kind FULL, grain (fact, dimension, level, role), audits (fact_dimension_known, fact_dimension_role_known));
WITH b AS (SELECT fact, dimension, level, column_name, combine, role, ord, held_level, held_column, set_at_held FROM dims.ref_fact_written),      -- the grain written (ambiguity #417)
-- a grain set under Admin (ambiguity #414 (f), #415): the fact's latest act stands in place of the build's rows for it, whole
acts AS (
  SELECT act_id::TEXT AS act_id, fact::TEXT AS fact, dimension::TEXT AS dimension, level::TEXT AS level, NULLIF(role::TEXT, '') AS role,
         TRY_CAST(ord AS DOUBLE) AS part_ord, set_by::TEXT AS set_by, set_on::TEXT AS set_on, source_file, file_row_number
  FROM bronze.reg_fact_grain
  WHERE fact::TEXT NOT IN (SELECT fact FROM dims.ref_fact_retired)      -- an act on a fact since split or withdrawn is passed over (#372)
),
latest AS (SELECT fact, act_id, set_by, set_on FROM acts QUALIFY ROW_NUMBER() OVER (PARTITION BY fact ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1),
n AS (
  -- the build's rows: the level written — or, for a fact set at the level held (ambiguity #457 (c)), the level the plan holds it
  -- at beneath the one entered, and the column that carries that
  SELECT b.fact, b.dimension, CASE WHEN b.set_at_held THEN b.held_level ELSE b.level END AS level, b.role,
         CASE WHEN b.set_at_held THEN b.held_column ELSE b.column_name END AS column_name, b.combine, b.ord::DOUBLE AS ord,
         NULL::TEXT AS grain_act, NULL::TEXT AS grain_set_by, NULL::TEXT AS grain_set_on
  FROM b WHERE b.fact NOT IN (SELECT fact FROM latest)
  UNION ALL
  -- the column that carries a part is the build's where the build writes the fact the same way, empty otherwise; how its
  -- members combine is the fact's across the dimension, carried over from the build's row of the same dimension at whatever
  -- level (ambiguity #417: a ship-to's figures add as an account's do; a price apart at account is apart at ship-to); empty —
  -- not declared — for a dimension the build's rows have none of
  SELECT a.fact, a.dimension, a.level, a.role, k.column_name,
         COALESCE(k.combine, (SELECT MIN(y.combine) FROM b y WHERE y.fact = a.fact AND y.dimension = a.dimension AND y.role IS NOT DISTINCT FROM a.role)) AS combine,
         COALESCE((SELECT MIN(x.ord) FROM b x WHERE x.fact = a.fact), 100000) + COALESCE(a.part_ord, 0) / 100.0 AS ord,
         l.act_id, l.set_by, l.set_on
  FROM acts a JOIN latest l ON l.fact = a.fact AND l.act_id = a.act_id
  LEFT JOIN b k ON k.fact = a.fact AND k.dimension = a.dimension AND k.level = a.level AND k.role IS NOT DISTINCT FROM a.role
  WHERE COALESCE(a.dimension, '') <> ''
)
SELECT n.fact, n.dimension, n.level, n.role, n.column_name, n.combine, n.ord,
       (n.dimension, n.level) IN (SELECT (dimension, level) FROM dims.ref_dimension) AS dimension_known,
       -- a role where, and only where, the fact holds the dimension at the level twice; and no two rows alike in all four
       (COUNT(*) OVER (PARTITION BY n.fact, n.dimension, n.level) > 1) = (n.role IS NOT NULL)
         AND COUNT(*) OVER (PARTITION BY n.fact, n.dimension, n.level, n.role) = 1 AS role_known,
       n.grain_act, n.grain_set_by, n.grain_set_on
FROM n
