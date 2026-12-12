/* The company each plant belongs to — the world's, supplied (ambiguity #362). Read where a movement between plants has to
   be known as one within a company or one between two: a transfer between plants of two companies is a sale at cost. */
MODEL (name dims.ref_plant_entity, kind FULL, grain (plant_code));
SELECT plant_code::TEXT AS plant_code, entity_code::TEXT AS entity_code FROM bronze.ref_plant_entity
