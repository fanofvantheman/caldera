"""What a permission is called where a person reads it: receipts, refusals and hints say what the right lets someone do,
never its code. The codes stay the keys of the role register; this is how they are said."""
from __future__ import annotations

import re

SAID = {
    "overlay.finance.enter": "the right to type Finance's figures",
    "schedule.line.enter": "the right to type a cost centre's months on the opex schedule",
    "register.cost_input.maintain": "the right to set a schedule line's driver and rate",
    "register.terms.maintain": "the right to amend the terms register",
    "register.price_list.maintain": "the right to change the price lists",
    "register.promo_calendar.maintain": "the right to keep the promotions calendar",
    "register.assumptions.maintain": "the right to change the assumptions",
    "register.dimensions.maintain": "the right to set up the business's dimensions and the grain of its facts",
    "mapping.accept": "the right to accept a proposed mapping",
    "mapping.alter": "the right to alter a mapping",
    "run.plan": "the right to run the plan",
    "read.pay": "the right to read individual pay",
    "version.name": "the right to name a plan or a scenario",
    "version.freeze": "the right to close and reopen a plan",
    "version.declare_reference": "the right to declare a plan's reference",
    "scenario.create": "the right to create a scenario",
    "scenario.promote": "the right to make a scenario the latest view",
    "forecast.take_in": "the right to take in a forecasting run",
    "submission.submit": "the right to submit a unit's plan",
}


def said(verb: str | None) -> str:
    """The right a permission code gives, in words."""
    if not verb:
        return "no right"
    if verb in SAID:
        return SAID[verb]
    bits = verb.split(".")
    if bits[:2] == ["read", "screen"] and len(bits) == 3:         # a screen's own right: seen, never entered on (ambiguity #357)
        return f"the right to see the {bits[2].replace('_', ' ')} screen without entering on it"
    if bits[0] == "layer" and len(bits) == 3:
        return f"the right to {bits[2]} on layer {bits[1]}"
    if bits[0] == "register" and len(bits) == 3:
        return f"the right to {bits[2]} the {bits[1].replace('_', ' ')} register"
    if len(bits) >= 2:
        return f"the right to {bits[-1].replace('_', ' ')} {' '.join(b.replace('_', ' ') for b in bits[:-1])}"
    return f"the right to {verb.replace('_', ' ')}"


# ── a dimension, or a level of it, in the business's name (ambiguity #414 (d), (e)) ─────────────────────────────────────
# The name set on the Dimensions page under Admin, or the build's word where none is: read from the register of dimensions
# (dims.ref_dimension), as the last run left it, so a heading and the grain beside it change together. What names a dimension
# or a level as what a column, a filter, a choice of the context block or a role type's level is reads it; a page's or a menu
# entry's name, a fact's name and the sentences of hints and receipts keep the build's words.
_BUILD = {"site": "Site", "customer": "Customer", "material": "Material", "period": "Period", "cost_centre": "Cost centre",
          "gl_account": "GL account", "source": "Source", "entity": "Entity", "storage_class": "Storage class", "role": "Role", "agreement": "Agreement",
          "line": "Line", "bill": "Bill", "contract_element": "Contract element", "reason": "Reason", "fact": "Fact",
          "process": "Planning process", "item": "Capital item"}


def _register() -> dict:
    """The register's names, read once a request: {(dimension, level or ''): (name, plural)}."""
    from flask import g, has_request_context
    if has_request_context() and "dim_names" in g:
        return g.dim_names
    from . import steady_q
    out: dict = {}
    try:
        rows = steady_q("select dimension, level, dimension_name, dimension_plural, level_name, level_plural from dims.ref_dimension")
    except Exception:                                   # noqa: BLE001 — a warehouse not yet built with the names: the build's words
        try:
            rows = [{**r, "dimension_plural": None, "level_name": None, "level_plural": None}
                    for r in steady_q("select dimension, level, dimension_name from dims.ref_dimension")]
        except Exception:                               # noqa: BLE001 — no warehouse at all
            rows = []
    for r in rows:
        out[(r["dimension"], "")] = (r["dimension_name"], r.get("dimension_plural") or plural(r["dimension_name"]))
        own = r["level"].lower() == (r["dimension_name"] or "").lower()
        name = r.get("level_name") or (r["dimension_name"] if own else r["level"])
        out[(r["dimension"], r["level"])] = (name, r.get("level_plural") or plural(name))
    if has_request_context():
        g.dim_names = out
    return out


def plural(s: str) -> str:
    """The name made plural where none is set — as dims.ref_dimension makes it."""
    if re.search(r"[^aeiouAEIOU]y$", s):
        return s[:-1] + "ies"
    return s + ("es" if re.search(r"(s|x|ch|sh)$", s) else "s")


_plural_of = plural                                   # `dim` takes a flag named plural, which hides the function inside it


def _heading(s: str) -> str:
    return s[:1].upper() + s[1:]


def dim(dimension: str, level: str | None = None, plural: bool = False) -> str:
    """A dimension's name, or a level's, as a heading: `dim('material')` → Material; `dim('site', 'plant')` → Plant;
    `dim('customer', 'account', plural=True)` → Accounts — the name the business set, or the build's word."""
    reg = _register()
    hit = reg.get((dimension, level or "")) or reg.get((dimension, ""))
    if hit is None:
        word = level or _BUILD.get(dimension, dimension.replace("_", " "))
        hit = (word, _plural_of(word))
    return _heading(hit[1] if plural else hit[0])
