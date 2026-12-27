"""After a run: what keeps each behaviour of a dimension is there (ambiguity #419 (d), (e)) — so a row that says the plan refuses
something cannot outlive the refusal. dims.ref_dimension_behaviour names it: `audit:<name>` an audit declared in audits/ and
attached to a model; `check:<file>:<function>` or `code:<file>:<function>` a function defined in that file of the build;
`model:<table>` a table of the warehouse. And each attribute's column (dims.ref_attribute.held_in) is in its table. Asked once
the run has made every table, as facts_tied is. A row whose keeper is missing stops the run and is said.

And the list of what is the model's and what is the business's is whole (ambiguity #427 (d); `whose_kept`): every register of dims
is named by a thing — a register being a model that takes in rows of its own, supplied, loaded or written in it, and not one that
only reads other models — every table a thing names is there, every thing set on a page is on one the face's menu names, and what
is said to keep a choice within bounds is there, by the same check as the behaviours'."""
from __future__ import annotations

import re
import sys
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


def _there(kept_by: str, build, audits: set[str], tables: set[str]) -> bool:
    """Whether what is said to keep a sentence is in the build."""
    kind, _, ref = kept_by.partition(":")
    if kind == "audit":
        return ref in audits
    if kind in ("check", "code"):
        path, _, fn = ref.rpartition(":")
        f = build / path
        return bool(fn) and f.is_file() and re.search(rf"^\s*def {re.escape(fn)}\(", f.read_text(encoding="utf-8"), re.M) is not None
    return kind == "model" and ref in tables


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
        if not _there(kept_by, build, audits, tables):
            bad.append(f"behaviour {ord_} is kept by {kept_by}, which the build does not have")
    for d, lv, a, held in fetch("SELECT dimension, level, attribute, held_in FROM dims.ref_attribute"):
        t, _, c = held.rpartition(".")
        if (t, c) not in have:
            bad.append(f"the attribute {a} of {d} {lv} is held in {held}, which the build does not have")
    if bad:
        raise RuntimeError("a behaviour of a dimension is told and nothing keeps it: " + "; ".join(bad))
    return None


def _registers(build) -> set[str]:
    """The registers of dims: each model that takes in rows of its own — loaded (bronze) or written in it (VALUES). A model that
    only reads other models is a reading of them, and says nothing of its own."""
    out = set()
    for f in (build / "models" / "dims").iterdir():
        if f.suffix not in (".sql", ".py"):
            continue
        text = f.read_text(encoding="utf-8")
        text = re.sub(r"/\*.*?\*/|--[^\n]*", " ", text, flags=re.S) if f.suffix == ".sql" else text
        if re.search(r"\bbronze\.\w|\bVALUES\b", text):
            out.add("dims." + f.stem)
    return out


@macro()
def whose_kept(evaluator):
    if evaluator.runtime_stage != "after_all" or str(evaluator.this_env) != "prod":
        return None
    fetch = evaluator.engine_adapter.fetchall
    tables = {s + "." + t for s, t in fetch("SELECT table_schema, table_name FROM information_schema.tables WHERE table_catalog = current_database()")}
    build = Path(__file__).resolve().parents[1]
    if str(build) not in sys.path:
        sys.path.insert(0, str(build))
    from face import _entries                           # the menu, as the face declares it: which page names an entry or a right
    named, bad = {v for _, e in _entries() for v in e.verbs or []}, []
    held = set()
    for thing, how, entry, held_in in fetch("SELECT thing, how, entry, held_in FROM dims.ref_whose ORDER BY ord"):
        held |= set(held_in.split(";"))
        bad += [f"{thing} is held in {t}, which the build does not have" for t in held_in.split(";") if t not in tables]
        if how == "page":
            bad += [f"{thing} is set on a page by {e}, which no page of the menu names" for e in entry.split(";") if e.removeprefix("right:") not in named]
    bad += [f"{t} is a register no thing of the list names" for t in sorted(_registers(build) - held)]
    audits = _audits(build)
    bad += [f"what {thing} must respect is kept by {k}, which the build does not have"
            for thing, k in fetch("SELECT thing, kept_by FROM dims.ref_must_respect WHERE kept_by IS NOT NULL ORDER BY ord") if not _there(k, build, audits, tables)]
    if bad:
        raise RuntimeError("the list of what is the model's and what is the business's is not true of the build: " + "; ".join(bad))
    return None
