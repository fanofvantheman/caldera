"""After a run: every figure a fact names is there (ambiguity #373 (a), (c)) — the table and the column of each reading in
dims.ref_fact_figure, and each column dims.ref_fact_written says carries a dimension — or a level beneath the one entered,
held by a declared spread — in every table of the fact's figures; and that a fact held by no plan is held in tables with no plan, and the other way round (ambiguity #386 (e)). Asked
once the run has made every table, as a model's audit cannot be: a table made in the same run is not there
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
    in_plan = {(f, t) for f, t in fetch("SELECT fact, held_in FROM dims.ref_fact_figure WHERE worked_in_plan")}      # its money, worked in each plan from the one record (#462 (h))
    bad = [f"{f} ({r}): {t} is not a table of the build" if t not in tables else f"{f} ({r}): {t} has no column {c}"
           for f, r, t, c, k in figs if (t, c) not in have]
    bad += [f"{f} ({r}): {t} has no column {k} to say whose a row is" for f, r, t, c, k in figs if k and t in tables and (t, k) not in have]
    held = {}
    for f, _, t, _, _ in figs:
        held.setdefault(f, set()).add(t)
    bad += [f"{f}: its {lv} is carried by {c}, which {', '.join(sorted(t for t in held.get(f, ()) if (t, c) not in have)) or 'no table of its figures'} does not have"
            for f, lv, c in fetch("SELECT fact, level, column_name FROM dims.ref_fact_written WHERE column_name IS NOT NULL")      # the grain written (#417)
            if not held.get(f) or any((t, c) not in have for t in held[f])]
    # a level held at beneath the level entered is carried by a column of every table of the fact's figures (#418 (b))
    bad += [f"{f}: it is held at {lv} by {c}, which {', '.join(sorted(t for t in held.get(f, ()) if (t, c) not in have)) or 'no table of its figures'} does not have"
            for f, lv, c in fetch("SELECT fact, held_level, held_column FROM dims.ref_fact_written WHERE held_column IS NOT NULL")
            if not held.get(f) or any((t, c) not in have for t in held[f])]
    # a fact held by no plan is held in tables with no plan, and one whose tied figures carry no plan anywhere is held by none (#386 (e))
    planned = {t for t, c in have if c == "version_id"}
    for f, no_plan in fetch("SELECT fact, no_plan FROM dims.ref_fact WHERE no_plan IS NOT NULL"):
        ts = held.get(f, set()) & tables
        by_plan = {t for t in ts & planned if (f, t) not in in_plan}
        if no_plan and by_plan:
            bad.append(f"{f} is held by no plan, but {', '.join(sorted(by_plan))} holds it by plan")
        elif not no_plan and ts and not ts & planned:
            bad.append(f"{f} is held in each plan, but {', '.join(sorted(ts))} holds it by none — it is one register across every plan")
    if bad:
        raise RuntimeError("a fact names figures the build does not hold: " + "; ".join(bad))
    return None
