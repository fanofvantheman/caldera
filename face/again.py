"""The upstream change mark (ambiguity #394; what is read is #378 (g), (h) and #393): a fact at its place whose owner set it having read
another fact, and that other fact has been pushed since the owner last pushed theirs. The figure stands and nothing is
worked again; the owner pushing it again, changed or not, takes the mark away.

One mark everywhere — `mark(says)`, its look in the one stylesheet (`.again`) — beside the name of what holds the fact at
its place: a row of the Material balance, a piece on My plans, a row on Reviews, an object of the planning graph, an
entry of the Fact library. Never on a period's cell. What moved and when is its note, shown on hover and on keyboard focus.

Which fact a row or an object holds is read from what the build declares — the facts' figures (dims.ref_fact_figure) and
the objects' facts (graph.INCLUDES) — never named here."""
from __future__ import annotations

import datetime as dt

from chassis.warehouse import Busy, q
from markupsafe import Markup, escape


def _day(at) -> str:
    try:
        from . import reads
        return reads.shown_at(dt.datetime.fromisoformat(str(at))).strftime("%a %-d %b")
    except (TypeError, ValueError):
        return str(at or "")[:10]


def _joined(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def says(r: dict) -> str:
    """What moved and when, in plain words, from a row of plan.fact_state."""
    what = [x.strip() for x in str(r.get("doubt_because") or "").split(",") if x.strip()] or ["something upstream"]
    when = _day(r.get("doubt_since"))
    moved = f"{_joined(what)} pushed on {when}" if len(what) == 1 else f"{_joined(what)} pushed since {when}"
    return moved + (", after this was last pushed" if r.get("pushed_at") else "; this has not been pushed since")


def says_many(names: list[str]) -> str:
    """Where one holder carries several marked figures: how many, and of which facts — not each figure."""
    each = {}
    for n in names:
        each[n] = each.get(n, 0) + 1
    of = _joined([f"{n} ({c})" if len(each) > 1 else n for n, c in sorted(each.items())])
    return f"{len(names)} figures, of {of}, have changed since they were last pushed"


def mark(note: str) -> Markup:
    """The one mark: a ring with a point, its note on hover and on focus, its label for a screen reader."""
    n = escape(note)
    return Markup(f'<span class="again" tabindex="0" role="img" aria-label="Upstream change: {n}" data-says="Upstream change: {n}"></span>')


def marks(version: str | None) -> dict[tuple[str, str], dict]:
    """Every fact at its place marked in a plan: (fact, place) → the fact_state row, with `says` and `mark`. Empty for no plan
    or a warehouse not yet built with the reviews."""
    if not version:
        return {}
    try:
        rows = q("""select s.* from plan.fact_state s left join dims.ref_fact f using (fact) where s.version_id = ? and s.doubt_since is not null
                    order by s.process is not distinct from f.process""", version)      # a fact's own process last: it is the mark shown (#424 (c))
    except Busy:
        raise
    except Exception:                                   # noqa: BLE001 — a warehouse not yet built with the reviews
        return {}
    out = {}
    for r in rows:
        s = says(r)
        out[(r["fact"], r["place"] or "")] = {**r, "says": s, "mark": mark(s)}
    return out


def at(m: dict, fact: str | None, place: str) -> dict | None:
    """A fact's mark at a place: its own place, else the whole business where the fact is held for the whole."""
    return (m.get((fact, place)) or m.get((fact, ""))) if fact else None


def row_facts(table: str) -> dict[str, str]:
    """The fact each column of a table holds, as the facts' figures declare it (dims.ref_fact_figure)."""
    try:
        return {r["column_name"]: r["fact"] for r in q("select fact, column_name from dims.ref_fact_figure where held_in = ?", table)}
    except Busy:
        raise
    except Exception:                                   # noqa: BLE001
        return {}


def main_of(p: dict) -> str | None:
    """The main plan a plan of one's own stands against: the open plan it was last pushed into, else the one its first
    consumption is copied from, else the plan everyone works in — as My plans chooses where a push goes."""
    from . import purchasing_plan as W, reads
    open_ids = [v["version_id"] for v in W.sources() if v["status"] == "open"]
    last = (W.sent(p["id"]) or {}).get("version")
    first = next((c["source"] for c in W.reads_of(p)["consumption"].values() if c), None)
    return next((x for x in (last, first, reads.default_version()) if x in open_ids), open_ids[0] if open_ids else None)
