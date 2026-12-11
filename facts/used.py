"""What a working read (ambiguity #346): a version of an input is kept because a calculation read it, not because it was
updated, and the record is the plan's. Each working of a calculated fact hands over the content it drew on, by key at the
input's own grain; it is held by content (`facts.Store`), so reading the same content again adds nothing, content that
differs is a new version of that key alone, and what two plans read is compared key by key.

Kept beside the warehouse and never in it (`data/used`): the warehouse is made again from the landing on a clean start,
and what a working read cannot be made again. One name a plan and a fact worked: `used/<plan>/<fact worked>`. The record
says when each content was first read by the plan — a later working on unchanged content leaves no trace."""
from __future__ import annotations

from .store import Store

USED_ROOT = "data/used"                         # beside the warehouse and named as it is (config.yaml): from where the build is run
USED_BY = "the calculation"


def _name(plan: str, worked: str) -> str:
    return f"used/{plan}/{worked}"


def record(plan: str, worked: str, contents: dict[str, list[list]], root: str = USED_ROOT) -> list[str]:
    """Keep what one working of `worked` read in `plan`: every key given, whole. Returns the keys whose content differs
    from what the plan's last working read (all of them the first time; none when nothing differs)."""
    return Store(root).commit(_name(plan, worked), contents, USED_BY, worked, {"source": "used", "worked": worked})[1]


def last(plan: str, worked: str, root: str = USED_ROOT) -> dict | None:
    """What the plan's last working of `worked` read: {at, contents: {key: rows}} — `at` when that content was first read
    so. None where no working of it has been kept for the plan."""
    st = Store(root)
    sid = st.ref(_name(plan, worked))
    if not sid:
        return None
    return {"at": st.get(sid)["at"], "contents": {k: st.rows(sid, k) for k in st.facts(sid)}}


def differ(plan: str, other: str, worked: str, root: str = USED_ROOT) -> list[str] | None:
    """The keys two plans' last workings of `worked` read differently — held by one alone, or by both with different
    rows. None where either has no working kept: a plan with no record is not said to agree."""
    st = Store(root)
    a, b = st.ref(_name(plan, worked)), st.ref(_name(other, worked))
    return st.differ(a, b) if a and b else None
