/* Storage capacity (DEC-20261117-03 points 1, 6): pallet positions by node × storage class × tier — own, then overflow at
   a rate a pallet a week (capacities.md: the tier's step is the cost of running out of room) — and each node's working
   limit, the share of its own positions past which a store is full enough to hurt, shown as a line, never priced.
   The business's own rows (bronze.ref_storage_capacity, ambiguity #295); specimen figures: Caldera loads no warehouse register. A class a node does not declare holds nothing. */
MODEL (name dims.ref_storage_capacity, kind FULL, grain (node_code, storage_class, tier));
SELECT node_code::TEXT AS node_code, storage_class::TEXT AS storage_class, tier::TEXT AS tier, TRY_CAST(NULLIF(pallets::TEXT, '') AS DOUBLE)::INT AS pallets,
       TRY_CAST(NULLIF(rate_per_pallet_week::TEXT, '') AS DOUBLE) AS rate_per_pallet_week, TRY_CAST(NULLIF(working_limit::TEXT, '') AS DOUBLE) AS working_limit
FROM bronze.ref_storage_capacity
