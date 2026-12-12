"""Where things are in the face: every page the menu lists with the file and line that answers it, the routes beside
them, and the modules that hold what pages share. Read from the app as it stands, so it is never out of date.

    .venv/bin/python -m face.where                  the whole map
    .venv/bin/python -m face.where reads            one module's functions, each with its line and what it says it does
    .venv/bin/python -m face.where calc.purchases   (face. is assumed; calc., facts., ingest. are named in full)

Read only: nothing is opened but the source.
"""
from __future__ import annotations

import ast
import inspect
import sys
from pathlib import Path

BUILD = Path(__file__).resolve().parents[1]

HOW = """HOW THE FACE IS PUT TOGETHER
- One blueprint, `plan` (face/__main__.py). Every page is a route on it; an endpoint is `plan.<function>`.
- face/__main__.py holds the oldest pages itself (demand, Finance's grid, events, mapping, forecast, terms, price
  lists, the run). Every other page is its own module with a `register(bp, page, who_fn, ctx_fn, busy, …)` that
  declares its routes; the calls are at the foot of face/__main__.py. A new page is a module and one line there.
- A page's template is a string in its own module (PAGE, …), drawn through `page(body, **ctx)`. There is no
  templates folder. The shell, the menu, the session and the stylesheet are the chassis's (99_core_clones/).
- The menu is PROCESSES in face/__init__.py: process > area > entry > tab, each naming an endpoint and the facts it
  works on (`facts(...)`: listed to whoever prepares one) with the screen's own right beside them (`seen(...)`: listed
  to whoever holds it, view only), or, working on none, the rights that show it.
  The context block's choices (version, year, customer, …) are CONTEXT in the same file.
- A page reads the warehouse only through face/reads.py, read only: what it shows is what the last run said.
- An act writes a file to the landing through the chassis's writer and leaves a receipt; the run takes it in.
  The landing tables' columns are the …_COLUMNS lists in face/__init__.py. No page writes the warehouse.
- calc/ holds each calculation once, called by the run's model (models/) and by the page that recalculates as a
  person types. facts/ is the store a purchasing plan's copies are held in.
- After a change: `.venv/bin/python -m tests.pages_open` opens every page, read only.
"""


def _rel(path: str) -> str:
    try:
        return Path(path).resolve().relative_to(BUILD).as_posix()
    except ValueError:
        return Path(path).name


def _at(fn) -> str:
    fn = inspect.unwrap(fn)
    return f"{_rel(inspect.getsourcefile(fn))}:{fn.__code__.co_firstlineno}"


def _says(path: Path) -> str:
    doc = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))) or ""
    first = " ".join(doc.split("\n\n")[0].split())
    return first if len(first) <= 200 else first[:197] + "…"


def whole() -> None:
    from flask import Flask
    from face import PROCESSES, SHELL
    from face import __main__ as M

    app = Flask("where")
    app.register_blueprint(M.plan)
    rules: dict[str, list] = {}
    for r in app.url_map.iter_rules():
        if r.endpoint != "static":
            rules.setdefault(r.endpoint, []).append(r)

    def url(endpoint: str) -> str:
        return min((r.rule for r in rules.get(endpoint, [])), key=len, default="?")

    def where(endpoint: str) -> str:
        return _at(app.view_functions[endpoint]) if endpoint in app.view_functions else "no such endpoint"

    print(HOW)
    print("PAGES, AS THE MENU LISTS THEM")
    listed, rows = set(), []
    for p in PROCESSES:
        for a in p.areas:
            for s in a.sections:
                for label, e in [(f"{s.label} › {t.label}", t.endpoint) for t in s.tabs] or [(s.label, s.endpoint)]:
                    listed.add(e)
                    rows.append((f"{p.label} › {a.label} › {label}" if a.label != p.label else f"{p.label} › {label}", url(e), where(e)))
    for label, e in SHELL.links:
        listed.add(e)
        rows.append((f"(top bar) {label}", url(e), where(e)))
    w0, w1 = max(len(r[0]) for r in rows), max(len(r[1]) for r in rows)
    for r in rows:
        print(f"  {r[0]:<{w0}}  {r[1]:<{w1}}  {r[2]}")

    print("\nOTHER ROUTES, BY FILE — acts, and pages reached from another page")
    by_file: dict[str, list[str]] = {}
    for e, rs in rules.items():
        if e in listed:
            continue
        f, _, line = where(e).rpartition(":")
        for r in rs:
            verb = "POST" if "POST" in r.methods else "GET"
            by_file.setdefault(f, []).append((int(line), f"{verb} {r.rule} :{line}"))
    for f in sorted(by_file):
        print(f"  {f}")
        for _, text in sorted(by_file[f]):
            print(f"      {text}")

    with_routes = {where(e).rpartition(":")[0] for e in rules}
    print("\nMODULES WITH NO PAGE OF THEIR OWN — what pages share (`-m face.where <name>` lists a module's functions)")
    for folder in ("face", "calc", "facts", "ingest"):
        for path in sorted((BUILD / folder).glob("*.py")):
            rel = path.relative_to(BUILD).as_posix()
            if rel in with_routes or path.name in ("__main__.py", "where.py") or path.stat().st_size < 200:
                continue
            lines = sum(1 for _ in path.open(encoding="utf-8"))
            print(f"  {rel} ({lines} lines) — {_says(path)}")
    print("  models/ — the run: SQLMesh models, by schema (dims, history, plan, worklists)")


def outline(name: str) -> None:
    rel = name.replace(".", "/") + ".py"
    path = BUILD / rel if (BUILD / rel).exists() else BUILD / "face" / rel
    if not path.exists():
        sys.exit(f"no such module: {name}")
    tree = ast.parse(path.read_text(encoding="utf-8"))
    print(f"{path.relative_to(BUILD).as_posix()} — {_says(path)}\n")

    def line(node, indent: str) -> None:
        doc = " ".join((ast.get_docstring(node) or "").split("\n\n")[0].split())
        kind = "class " if isinstance(node, ast.ClassDef) else ""
        print(f"{node.lineno:>5}  {indent}{kind}{node.name}" + (f" — {doc[:150]}" if doc else ""))

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            line(node, "")
            for sub in node.body:                       # a class's methods; a register()'s routes
                if isinstance(sub, ast.FunctionDef):
                    line(sub, "    ")
        elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id.isupper():
            print(f"{node.lineno:>5}  {node.targets[0].id} =")


if __name__ == "__main__":
    outline(sys.argv[1]) if len(sys.argv) > 1 else whole()
