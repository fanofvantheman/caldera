/* The receipts a Plan takes as fixed (DEC-20261116-04 point 3, DEC-20261121-01 points 7–10): a key material × plant ×
   period on a plan, a quantity and a price.
   What stands for purchasing in a Plan is kept a piece a fact and place (ambiguity #377 (c)): each push writes one file of
   the register, standing-purchasing-<plan>-<fact>-<place>-…, its marker row naming the fact (in source_code) and the place
   (in plant_code, empty for the whole) so an empty piece still stands; the receipts are every piece's, and over a piece what
   was typed in the Plan since it was placed (DEC-20261121-03 (a)): an act of the register entered after the marker of the
   piece its cell falls in — its fact, by its source, and its plant. A receipt absent from its piece and not typed since is
   gone. A copy of the older form — one file for the whole of purchasing, its marker naming no fact — covers every cell. On a Plan with none, the register as a log: the latest act per cell stands; a withdrawal names an act
   and takes it out, and the one before it stands again.
   These are the receipts as sent — what the plans feeding supply work from. The stages after supply read the receipts
   as last published (plan.purchase_published, DEC-20261123-01 point 13); a published-… file is not read here.
   A planned purchase names its source of supply (ambiguity #298 (b), #303 (b)): the cell is material × plant × source ×
   period, the quantity alone typed; an act written before sources names none and is read as the open market at its price. */
MODEL (name plan.purchase_act, kind FULL, grain (version_id, input_code, plant_code, source_code, period));
WITH acts AS (
  SELECT act_id::TEXT AS act_id, action::TEXT AS action, NULLIF(withdraws::TEXT, '') AS withdraws, version_id::TEXT AS version_id,
         input_code::TEXT AS input_code, plant_code::TEXT AS plant_code, COALESCE(source_code::TEXT, '') AS source_code, period::TEXT AS period,
         TRY_CAST(NULLIF(quantity::TEXT, '') AS DOUBLE) AS quantity, TRY_CAST(NULLIF(price::TEXT, '') AS DOUBLE) AS price,
         reason::TEXT AS reason, entered_by::TEXT AS entered_by, entered_at::TEXT AS entered_at, source_file, file_row_number,
         COALESCE(source_file, '') LIKE 'standing-%' AS standing
  FROM bronze.reg_purchase_act
  WHERE COALESCE(source_file, '') NOT LIKE 'published-%'
),
marks AS (SELECT version_id, COALESCE(NULLIF(source_code, ''), '') AS fact, COALESCE(plant_code, '') AS place, entered_at AS stood_at
           FROM acts WHERE standing AND action = 'stand'),
typed AS (                                              -- each act's fact: an open-market source, or none, is the open market (#372 (b))
  SELECT a.*, CASE WHEN a.source_code = '' OR c.kind = 'market' THEN 'purchases_open_market' ELSE 'purchases_under_contract' END AS fact
  FROM acts a LEFT JOIN (SELECT contract_code, ANY_VALUE(kind) AS kind FROM dims.supply_contract GROUP BY contract_code) c ON c.contract_code = a.source_code
)
SELECT a.act_id, a.version_id, a.input_code, a.plant_code, a.source_code, a.period, a.quantity, a.price, a.reason, a.entered_by, a.entered_at
FROM typed a
WHERE a.action = 'set' AND a.act_id NOT IN (SELECT withdraws FROM acts WHERE action = 'withdraw' AND withdraws IS NOT NULL)
  AND (a.standing
       OR a.entered_at > COALESCE((SELECT MAX(m.stood_at) FROM marks m WHERE m.version_id = a.version_id AND m.fact IN ('', a.fact)
                                   AND m.place IN ('', a.plant_code)), ''))
QUALIFY ROW_NUMBER() OVER (PARTITION BY a.version_id, a.input_code, a.plant_code, a.source_code, a.period ORDER BY a.entered_at DESC, a.source_file DESC, a.file_row_number DESC) = 1
