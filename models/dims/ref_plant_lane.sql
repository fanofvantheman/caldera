/* The lanes between the plants (ambiguity #288, #292, #375 (c)): one a direction, by road, with what it can carry in a
   period, in tonnes — the business's own rows, supplied (bronze.ref_plant_lane; the supply check states they must be). A
   declared assumption — no loads, carriers or bookings are held — read on the Transfers page against the transfers
   planned on it. The freight rate on each is a fact of its own, dated (dims.reg_freight_rate). The lane register
   (dims.ref_lane) carries the lanes out to the DCs and customers and no capacity. */
MODEL (name dims.ref_plant_lane, kind FULL, grain (from_plant, to_plant), audits (plant_lane_known));
SELECT from_plant::TEXT AS from_plant, to_plant::TEXT AS to_plant, mode::TEXT AS mode, capacity_tonnes::DOUBLE AS capacity_tonnes, note::TEXT AS note,
       from_plant::TEXT IN (SELECT node_code FROM dims.dim_node) AND to_plant::TEXT IN (SELECT node_code FROM dims.dim_node) AND from_plant <> to_plant AS ends_known
FROM bronze.ref_plant_lane
