"""After a run: every figure a fact names is there (ambiguity #373 (a), (c)) — the table and the column of each reading in
dims.ref_fact_figure, and each column dims.ref_fact_dimension says carries a dimension, in every table of the fact's
figures. Asked once the run has made every table, as a model's audit cannot be: a table made in the same run is not there
when an earlier model is audited. A figure named that is not there stops the run and is said."""
from sqlmesh import macro


@macro()
def facts_tied(evaluator):
    if evaluator.runtime_stage != "after_all" or str(evaluator.this_env) != "prod":
        return None
    fetch = evaluator.engine_adapter.fetchall
    have = {(s + "." + t, c) for s, t, c in fetch("SELECT schema_name, table_name, column_name FROM duckdb_columns() "
                                                     "WHERE database_name = current_database() AND schema_name IN ('dims', 'plan')")}
    tables = {x for x, _ in have}
    figs = fetch("SELECT fact, reading, held_in, column_name, keyed_by FROM dims.ref_fact_figure")
    bad = [f"{f} ({r}): {t} is not a table of the build" if t not in tables else f"{f} ({r}): {t} has no column {c}"
           for f, r, t, c, k in figs if (t, c) not in have]
    bad += [f"{f} ({r}): {t} has no column {k} to say whose a row is" for f, r, t, c, k in figs if k and t in tables and (t, k) not in have]
    held = {}
    for f, _, t, _, _ in figs:
        held.setdefault(f, set()).add(t)
    bad += [f"{f}: its {lv} is carried by {c}, which {', '.join(sorted(t for t in held.get(f, ()) if (t, c) not in have)) or 'no table of its figures'} does not have"
            for f, lv, c in fetch("SELECT fact, level, column_name FROM dims.ref_fact_dimension WHERE column_name IS NOT NULL")
            if not held.get(f) or any((t, c) not in have for t in held[f])]
    if bad:
        raise RuntimeError("a fact names figures the build does not hold: " + "; ".join(bad))
    return None
