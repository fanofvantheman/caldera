"""Provisional master data and its successors (ambiguity #329 (b), #334 (c)): one register for every kind of master data that
is in a plan before the ERP holds it, and one function that resolves an id through it. A provisional id that has been
succeeded reads as its successor or successors, each with the share of what was planned on it that it takes; a successor
that has itself been succeeded is followed. An id nothing succeeds reads as itself.

The register is `dims.provisional_succession` (kind, provisional_id, successor_id, share); the warehouse's run and a page
that recalculates as a person types both read it through `succession` and `resolve`. Sources of supply are the only kind
with rows; the next kind adds rows and a way to find a match, and no reader changes."""
from __future__ import annotations


def succession(fetch, T=lambda t: t) -> dict[tuple[str, str], list[tuple[str, float]]]:
    """{(kind, provisional id): [(successor, share), …]} as the register stands; empty where it is not held (a copy or a
    warehouse from before the register)."""
    try:
        rows = fetch(f"select kind, provisional_id, successor_id, share from {T('dims.provisional_succession')}")
    except Exception:            # noqa: BLE001 — any engine's "no such table"
        return {}
    out: dict[tuple[str, str], list[tuple[str, float]]] = {}
    for r in rows:
        out.setdefault((r["kind"], r["provisional_id"]), []).append((r["successor_id"], 1.0 if r.get("share") in (None, "") else float(r["share"])))
    return out


def resolve(table: dict, kind: str, ident: str, _seen: frozenset = frozenset()) -> list[tuple[str, float]]:
    """What an id reads as: [(id, share)] — itself whole where nothing succeeds it, else its successors' resolutions, each
    scaled by its share."""
    nxt = table.get((kind, ident))
    if not nxt or ident in _seen:
        return [(ident, 1.0)]
    out: dict[str, float] = {}
    for succ, share in nxt:
        for x, s in resolve(table, kind, succ, _seen | {ident}):
            out[x] = out.get(x, 0.0) + share * s
    return list(out.items())
