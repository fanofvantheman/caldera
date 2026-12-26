/* The business's definitions of profit, and the one it steers by (ambiguity #425; DEC-20261225-02 point 3): a set-up entry of
   the library, *Profit steered by*, of financial planning (dims.ref_fact `profit_steered_by`), held as a register of acts
   (plan/reg_profit_definition) — each act a definition declared whole (`declare`: its name and the statement lines it takes
   in) or the one steered by named (`steer`). The latest act on a definition stands; the latest naming stands. Acts are asked
   of who prepares the entry, recorded with who and when; a reason where the profit steered by changes.
   A definition is the statement lines it takes in (dims.ref_statement_line) and nothing more: its figure is those lines, each
   by its normal balance — a credit line added, a debit line taken off. No weight, no part of a line, no definition written
   from another. A row a definition and line; a definition taking in no line a row with no line, to be refused.
   It stands for the business, not for a plan: every open plan reads what stands; a closed plan reads what it was closed
   with (calc/held.py writes every dims table at the close). Refused (profit_definition_known): a definition taking in no
   line; a line the plan does not hold; a name another definition has; once any is declared, other than exactly one steered
   by; one named steered by that is not declared. */
MODEL (name dims.profit_definition, kind FULL, grain (definition, statement_line), audits (profit_definition_known));
WITH acts AS (
  SELECT act_id::TEXT AS act_id, act::TEXT AS act, definition::TEXT AS definition, NULLIF(trim(definition_name::TEXT), '') AS definition_name,
         COALESCE(statement_lines::TEXT, '') AS statement_lines, COALESCE(reason::TEXT, '') AS reason, set_by::TEXT AS set_by, set_at::TEXT AS set_at,
         source_file, file_row_number
  FROM bronze.reg_profit_definition WHERE NULLIF(definition::TEXT, '') IS NOT NULL
),
declared AS (SELECT * FROM acts WHERE act = 'declare' QUALIFY ROW_NUMBER() OVER (PARTITION BY definition ORDER BY set_at DESC, source_file DESC, file_row_number DESC) = 1),
steer AS (SELECT * FROM acts WHERE act = 'steer' QUALIFY ROW_NUMBER() OVER (ORDER BY set_at DESC, source_file DESC, file_row_number DESC) = 1),
lines AS (
  SELECT d.definition, NULLIF(trim(x.line), '') AS statement_line
  FROM declared d, unnest(string_split(d.statement_lines, ';')) AS x(line)
),
each AS (
  SELECT d.definition, l.statement_line FROM declared d LEFT JOIN (SELECT * FROM lines WHERE statement_line IS NOT NULL) l USING (definition)
)
SELECT e.definition, d.definition_name, e.statement_line, s.line_name, s.normal_balance, s.ord AS line_ord,
       d.definition = (SELECT definition FROM steer) AS steered,
       d.set_by AS declared_by, d.set_at AS declared_at, d.reason AS declared_why,
       (SELECT COUNT(*) FROM declared x WHERE x.definition_name = d.definition_name) = 1 AS name_unique,
       e.statement_line IS NULL OR s.statement_line IS NOT NULL AS line_known,
       (SELECT COUNT(*) FROM steer) AS n_steer_acts,
       (SELECT definition FROM steer) IN (SELECT definition FROM declared) OR (SELECT COUNT(*) FROM steer) = 0 AS steer_declared
FROM each e JOIN declared d USING (definition) LEFT JOIN dims.ref_statement_line s ON s.statement_line = e.statement_line
