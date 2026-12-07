/* The lanes between the plants (ambiguity #288, #292): one a direction, by road, with what it can carry in a period, in
   tonnes. A declared assumption — no loads, carriers or bookings are held — read on the Transfers page against the
   transfers planned on it. Specimen figures. The lane register (dims.ref_lane) carries the lanes out to the DCs and
   customers and no capacity. */
MODEL (name dims.ref_plant_lane, kind FULL, grain (from_plant, to_plant));
SELECT * FROM (VALUES
  ('ECH', 'LOX', 'road', 450.0, 'two B-double loads a week, contracted carrier'),
  ('LOX', 'ECH', 'road', 450.0, 'two B-double loads a week, contracted carrier')
) AS t (from_plant, to_plant, mode, capacity_tonnes, note)
