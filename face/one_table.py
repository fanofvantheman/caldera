"""A list is one table (build/CLAUDE.md; ambiguity #352): what would have been a heading over a table of its own is a
column of the one table and a filter on it. `BAR` is the filter bar — one control a column, each its own (never a
combined picker) — and `pick` keeps the rows the address chooses. A page puts `BAR` above its table and passes what
`pick` returns."""
from __future__ import annotations

BAR = """<form class="toolbar" method="get">{{ context_fields() }}{% for f in filters %}<label>{{ f.label }}<select name="f_{{ f.key }}" onchange="this.form.submit()"><option value="">all</option>{% for v in f.options %}<option value="{{ v }}" {{ 'selected' if f.on == v }}>{{ v }}</option>{% endfor %}</select></label>{% endfor %}<span class="small muted">{{ shown }} of {{ of_all }}</span></form>"""


def pick(rows: list[dict], columns: list[tuple[str, str]], args) -> dict:
    """The rows the address keeps, and a filter for each column named (key in the row, label): its values in the order
    the rows first give them. Returns `rows`, `filters`, `shown` and `of_all` for the page."""
    filters = []
    for key, label in columns:
        options = list(dict.fromkeys(str(r.get(key)) for r in rows if r.get(key) not in (None, "")))
        on = args.get("f_" + key) or ""                 # prefixed: never a context key (version, customer, …)
        filters.append({"key": key, "label": label, "on": on if on in options else "", "options": options})
    kept = [r for r in rows if all(not f["on"] or str(r.get(f["key"])) == f["on"] for f in filters)]
    return {"rows": kept, "filters": filters, "shown": len(kept), "of_all": len(rows)}
