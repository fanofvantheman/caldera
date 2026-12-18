/* Which level totals to which (ambiguity #395 (f); DEC-20261218-01 point 6): a row where the members of one level each
   belong to one member of another, so that a figure held at the first can be totalled to the second — through the levels
   of one dimension, or through a structure the build holds from one dimension to another. The build's short list, as the
   dimensions are (dims.ref_dimension): a new row is a structure the build has to hold. It is what lets a process take a
   fact at a coarser grain than its owner holds it at, and what refuses one that asks for a grain no totalling reaches —
   which is an allocation, worked from a basis (dims.ref_fact_process). A stocking point that is not a plant belongs to
   no company the build knows, so nothing held by node totals to an entity. */
MODEL (name dims.ref_level_total, kind FULL, grain (dimension, level, to_dimension, to_level), audits (level_total_known));
SELECT t.*, (t.dimension, t.level) IN (SELECT (dimension, level) FROM dims.ref_dimension)
        AND (t.to_dimension, t.to_level) IN (SELECT (dimension, level) FROM dims.ref_dimension) AS levels_known
FROM (VALUES
  ('period', 'day',    'period', 'period',      'the calendar'),
  ('period', 'period', 'period', 'fiscal year', 'the calendar'),
  ('site',   'plant',  'entity', 'entity',      'the company each plant belongs to')
) AS t (dimension, level, to_dimension, to_level, through)
