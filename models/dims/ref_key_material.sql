/* The key raw materials at the plants that draw them (DEC-20261116-04 point 1): every input the material master marks as
   key (dims.dim_input_material.is_key_material — a purchase is prepared for it every month) at every plant whose bill
   uses it. How each is bought is declared input by input at its plant — contract: a price fixed, or tied to an index, for
   its term; spot: the price in force with its index; campaign intake: bought in the input's campaign window — with the
   cover a proposed purchase keeps (periods of the next period's requirement), the stock on hand when a plan opens and its
   cost against the price in force (periods of requirement for a contract or spot material; a campaign material opens with
   what it needs until its window, 5% over), and the receipts already contracted a period (contract_quantity — through the
   contract's term for a contract material, in each window period for a campaign one). A key material with no declaration
   is bought spot, one period's cover, one period on hand, nothing contracted.
   A material bought only for an alternate bill has no standard requirement to count its opening in periods of, so its
   opening may be declared as a quantity (opening_quantity, its own unit), which stands over the periods (ambiguity #293).
   The stock a plan opens with is in two parts (ambiguity #283): on hand, and in transit — owned, title passed or sent from
   another plant, not yet arrived — declared the same way, in periods of requirement, with the plan period it arrives in
   (1 = the first). An order whose title has not passed is a contracted receipt, not stock in transit.
   Nothing of a contract is declared here (ambiguity #285, #286, #291): the contract a material at a plant is bought under is the
   one whose line names the plant (dims.supply_contract, dims.supply_contract_line) — its price, index and end, the plant's
   scheduled call-off a period (contract_quantity) under a continuous contract, and under a seasonal one the hectares
   contracted for delivery to it: its crop is that area × the contract's yield × the yield assumption in force, over the
   periods of the window.
   Specimen figures: Caldera loads no contracts, no open orders and no stock balance — the opening stock and the contracted
   receipts stand in for the ERP's at the actuals cutoff (DEC-20261120-02 point 1), declared, not a client's values. */
MODEL (name dims.ref_key_material, kind FULL, grain (input_code, plant_code));
WITH declared AS (
  SELECT * FROM (VALUES
    ('TOMATO',    'ECH', 'campaign', 0.0, 3.2, 1.06, NULL, 'grower contracts settled at intake; last season''s pack dearer'),
    ('PEACH',     'LOX', 'campaign', 0.0, 2.2, 0.97, NULL, 'intake January to March'),
    ('PEACH',     'ECH', 'campaign', 0.0, 2.2, 0.97, NULL, 'intake January to March'),
    ('PEAR',      'ECH', 'campaign', 0.0, 3.2, 1.02, NULL, 'intake February to April'),
    ('PEAR',      'LOX', 'campaign', 0.0, 3.2, 1.02, NULL, 'intake February to April'),
    ('SUGAR',     'ECH', 'contract', 1.0, 1.5, 1.01, NULL, 'annual supply contract tied to the sugar index'),
    ('SUGAR',     'LOX', 'contract', 1.0, 1.5, 1.01, NULL, 'annual supply contract tied to the sugar index'),
    ('BEANS_DRY', 'ECH', 'contract', 2.0, 2.5, 1.04, NULL, 'fixed-price contract to December; spot after it'),
    ('CAN_410_E', 'ECH', 'contract', 1.0, 1.0, 1.00, NULL, 'can supply agreement, fixed for the year'),
    ('CAN_410_E', 'LOX', 'contract', 1.0, 1.0, 1.00, NULL, 'can supply agreement, fixed for the year'),
    ('CUP_120',   'LOX', 'spot',     1.5, 1.0, 1.05, NULL, 'imported cups bought spot, with the resin index; a shipment on the water'),
    ('PEACH_FROZ','LOX', 'spot',     0.0, 0.0, 1.00, 120.0, 'bought frozen when a frozen-fruit bill is in use; a stock held'),
    ('PEAR_FROZ', 'LOX', 'spot',     0.0, 0.0, 1.00, 60.0,  'bought frozen when a frozen-fruit bill is in use; a stock held')
  ) AS t (input_code, plant_code, source, cover_periods, opening_periods, opening_cost_factor, opening_quantity, note)
),
contract AS (                                         -- the contract line that names the plant; one a material at a plant is read (ambiguity #291)
  SELECT c.input_code, l.plant_code, c.contract_code, c.price, c.price_index, c.term_through, c.yield_per_hectare, c.yield_assumption, l.call_off_quantity, l.area
  FROM dims.supply_contract c JOIN dims.supply_contract_line l ON l.contract_code = c.contract_code
  QUALIFY ROW_NUMBER() OVER (PARTITION BY c.input_code, l.plant_code ORDER BY c.contract_code) = 1
),
transit AS (                                          -- owned stock on its way to the plant when a plan opens
  SELECT * FROM (VALUES ('CUP_120', 'LOX', 0.5, 1)) AS t (input_code, plant_code, transit_periods, transit_arrives)
),
drawn AS (                                            -- every key material at every plant whose bill uses it
  SELECT DISTINCT b.component_material AS input_code, b.plant_code
  FROM dims.ref_bom b JOIN dims.dim_input_material i ON i.material_code = b.component_material AND i.is_key_material
)
SELECT w.input_code::TEXT AS input_code, w.plant_code::TEXT AS plant_code, COALESCE(d.source, 'spot')::TEXT AS source,
       COALESCE(d.cover_periods, 1.0)::DOUBLE AS cover_periods, c.contract_code::TEXT AS contract_code, c.price::DOUBLE AS contract_price, c.price_index::TEXT AS contract_index,
       c.term_through::TEXT AS contract_through, COALESCE(d.opening_periods, 1.0)::DOUBLE AS opening_periods,
       COALESCE(d.opening_cost_factor, 1.0)::DOUBLE AS opening_cost_factor, d.opening_quantity::DOUBLE AS opening_quantity, c.call_off_quantity::DOUBLE AS contract_quantity,
       c.area::DOUBLE AS contract_area, c.yield_per_hectare::DOUBLE AS contract_yield, c.yield_assumption::TEXT AS yield_assumption,
       COALESCE(x.transit_periods, 0.0)::DOUBLE AS transit_periods, COALESCE(x.transit_arrives, 1)::INT AS transit_arrives,
       COALESCE(d.note, 'no buying declared: spot, one period''s cover')::TEXT AS note
FROM drawn w LEFT JOIN declared d ON d.input_code = w.input_code AND d.plant_code = w.plant_code
LEFT JOIN contract c ON c.input_code = w.input_code AND c.plant_code = w.plant_code
LEFT JOIN transit x ON x.input_code = w.input_code AND x.plant_code = w.plant_code
