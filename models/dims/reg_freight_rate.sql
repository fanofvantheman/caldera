/* The freight rate on each lane between the plants (ambiguity #375 (a)): $ a pallet, from a period — dated, as a material
   purchase price is. The rate the lane opens with is supplied with the world; a change is an act on the Transfers page, by
   whoever prepares the fact `freight_rates`, written to the landing. The latest act per lane and period stands. The rate
   in force in a period is the one from the latest period at or before it. */
MODEL (name dims.reg_freight_rate, kind FULL, grain (from_plant, to_plant, rate_from), audits (freight_rate_on_a_lane));
SELECT from_plant::TEXT AS from_plant, to_plant::TEXT AS to_plant, rate_from::TEXT AS rate_from, rate_per_pallet::DOUBLE AS rate_per_pallet,
       set_by::TEXT AS set_by, set_on::TEXT AS set_on,
       (from_plant::TEXT, to_plant::TEXT) IN (SELECT (from_plant, to_plant) FROM dims.ref_plant_lane) AS lane_known
FROM bronze.reg_freight_rate
QUALIFY ROW_NUMBER() OVER (PARTITION BY from_plant, to_plant, rate_from ORDER BY set_on DESC, source_file DESC, file_row_number DESC) = 1
