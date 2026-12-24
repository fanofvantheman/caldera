"""After a run: what keeps each behaviour of a dimension is there (ambiguity #419 (d), (e)) — so a row that says the plan refuses
something cannot outlive the refusal. dims.ref_dimension_behaviour names it: `audit:<name>` an audit declared in audits/ and
attached to a model; `check:<file>:<function>` or `code:<file>:<function>` a function defined in that file of the build;
`model:<table>` a table of the warehouse. And each attribute's column (dims.ref_attribute.held_in) is in its table. Asked once
the run has made every table, as facts_tied is. A row whose keeper is missing stops the run and is said."""
from __future__ import annotations

import re
from pathlib import Path

from sqlmesh import macro

def _audits(build) -> set[str]:
    """The audits declared in audits/ that some model lists among its own."""
    declared = {m.group(1) for f in (build / "audits").glob("*.sql") for m in re.finditer(r"AUDIT \(name (\w+)", f.read_text(encoding="utf-8"))}
    attached = set()
    for f in (build / "models").rglob("*.sql"):
        for m in re.finditer(r"audits\s*\(([^)]*)\)", f.read_text(encoding="utf-8")):
            attached |= {x.strip() for x in m.group(1).split(",") if x.strip()}
    return declared & attached


@macro()
def behaviours_kept(evaluator):
    if evaluator.runtime_stage != "after_all" or str(evaluator.this_env) != "prod":
        return None
    fetch = evaluator.engine_adapter.fetchall
    have = {(s + "." + t, c) for s, t, c in fetch("SELECT schema_name, table_name, column_name FROM duckdb_columns() "
                                                     "WHERE database_name = current_database()")}
    tables = {x for x, _ in have}
    build = Path(__file__).resolve().parents[1]         # the build, read here: a module-level path cannot be serialised
    audits, bad = _audits(build), []
    for ord_, kept_by in fetch("SELECT ord, kept_by FROM dims.ref_dimension_behaviour WHERE kept_by IS NOT NULL ORDER BY ord"):
        kind, _, ref = kept_by.partition(":")
        if kind == "audit":
            ok = ref in audits
        elif kind in ("check", "code"):
            path, _, fn = ref.rpartition(":")
            f = build / path
            ok = bool(fn) and f.is_file() and re.search(rf"^\s*def {re.escape(fn)}\(", f.read_text(encoding="utf-8"), re.M) is not None
        elif kind == "model":
            ok = ref in tables
        else:
            ok = False
        if not ok:
            bad.append(f"behaviour {ord_} is kept by {kept_by}, which the build does not have")
    for d, lv, a, held in fetch("SELECT dimension, level, attribute, held_in FROM dims.ref_attribute"):
        t, _, c = held.rpartition(".")
        if (t, c) not in have:
            bad.append(f"the attribute {a} of {d} {lv} is held in {held}, which the build does not have")
    if bad:
        raise RuntimeError("a behaviour of a dimension is told and nothing keeps it: " + "; ".join(bad))
    return None
