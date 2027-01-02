"""The state of what each role owns of each fact, in each plan (ambiguity #377 (b)), read from the register of acts
(plan.fact_act) and the state of the reviews (plan.review_state), and kept nowhere.

A row is a fact at a place: the fact at the member of a role of the type that prepares it — a plant's materials planner, the
fact at that plant; a role of the whole business, the whole of it (place empty). Its state:
  not yet pushed   what stands is what the plan was started with, or the world supplied
  published        its latest act is a push
  approved         its review is closed: the close approves every fact of the review as it stands, one never pushed included
A worked fact — calculated, or for consumption (ambiguity #407) — has no acts: it reads the lowest state of what it is worked
from (`worked_from`, followed up), and one row for the whole of it.

What a movement puts in doubt (ambiguity #378 (g), (h)): when a fact is pushed, every fact *decided in light of* it — or of
anything worked from it, followed down worked from — is in doubt at each place whose own last push is earlier than that
push. The entry stands and nothing is worked again; its owner pushing again clears it. A place never pushed in a plan that
*follows* what it is decided in light of (dims.ref_fact_relation.until_pushed) reads it, so a push moving only that puts it
in no doubt (ambiguity #387 (g), (q)). A use the register of relations says does not mark (dims.ref_fact_relation.marks) puts
nothing in doubt (ambiguity #467). It is read from the times of the acts
and nothing else, at the grain of ownership, never by line; a fact only reconciled with another is never put in doubt.

A push marks only the places the movement can reach (ambiguity #393), read from how each fact's place is declared: the push's
place is a member of the dimension its role's member is declared for (dims.ref_dimension.role_type), at the level the pushed fact
is held by on it (dims.ref_fact_dimension). Down worked from, the place survives a step only into a fact held by that dimension
at that level on one column; otherwise the movement spreads to every place. A fact is marked at its place where the movement has
spread, where the push or the fact is for the whole business, where the two places cannot be compared — another kind of member,
another level, or a fact joining two places — or where the places are the same.

A fact held by no plan (dims.ref_fact.no_plan; ambiguity #386 (e)) is one register across every plan, and its acts carry no
plan: it is read in every plan from the one record — approved where that plan's review is closed; published where it has been
pushed since that plan was named; else not yet pushed, which is what the plan was started with.

A review page's commentary fact (dims.ref_review_page; ambiguity #409 (g)) has a row only at a place that holds a copy of its
page (dims.review_page_copy) — every other fact exists at every place of its owner. Its copies at a place go together, at the
grain of ownership, as any fact's do.

A state in each process that enters the fact (ambiguity #424 (c)). The rows above are the fact's own process's: its one category
and its owner there. A fact also has a row a place in each other planning process one of whose plans, of the plan's kind
(dims.ref_process_plan.version_kind), enters it — is its source, or takes it and adjusts it (dims.fact_in_plan.entered): the owner
is that process's (dims.fact_owner), the place its role's member, the review that process's — its one review, or where it has
several the one the fact's function names. The key carries the process. Each row reads the acts made in its own process
(plan.fact_act.process; empty is the fact's own), so finance's part of a shared fact is pushed and closed by finance without
touching demand's. What puts a fact in doubt is read from pushes in the fact's own process alone: an adjustment in another
process moves no one else's figure. A worked fact reads the lowest state of what it is worked from, over every process's rows."""
from __future__ import annotations

import typing as t
from datetime import datetime

import pandas as pd
from sqlmesh import ExecutionContext, model

COLUMNS = {"version_id": "TEXT", "process": "TEXT", "fact": "TEXT", "fact_name": "TEXT", "review": "TEXT", "review_state": "TEXT", "worked": "TEXT", "place": "TEXT",
           "role_no": "TEXT", "role_name": "TEXT", "type_code": "TEXT", "state": "TEXT", "pushed_by": "TEXT", "pushed_at": "TEXT", "pushes": "INT",
           "doubt_since": "TEXT", "doubt_because": "TEXT", "doubt_by": "TEXT"}
ORDER = {"not yet pushed": 0, "published": 1, "approved": 2}
ACTED = ("atomic",)                          # what a person enters or a load sets; calculated and for consumption are worked (ambiguity #407 (d))


def _records(df: pd.DataFrame) -> list[dict]:
    df = df.astype(object)
    return df.where(df.notna(), None).to_dict("records")


@model(
    name="plan.fact_state",
    kind="FULL",
    grain=["version_id", "fact", "place", "process"],
    depends_on=["dims.fact_in_plan", "dims.fact_owner", "dims.ref_process_plan", "dims.ref_review", "dims.ref_fact", "dims.ref_fact_relation", "dims.ref_fact_dimension", "dims.ref_dimension", "dims.planning_entitlement", "dims.planning_role", "dims.ctl_version",
                "plan.fact_act", "plan.review_state", "plan.version_act", "plan.version_state", "dims.review_page_copy", "dims.ref_review_page"],
    columns=COLUMNS,
    description="What each role owns of each fact, in each plan: not yet pushed, published or approved; and in doubt since a fact it rests on moved.",
)
def execute(context: ExecutionContext, start: datetime, end: datetime, execution_time: datetime, **kwargs: t.Any) -> t.Iterator[pd.DataFrame]:
    T = context.resolve_table
    facts = _records(context.fetchdf(f"select fact, fact_name, kind, category, review, process, function from {T('dims.ref_fact')} where kind <> 'administrative'"))
    # the other processes whose plans enter a fact, by the kind of plan (#424 (c)), with the fact's owner in each
    entered_in: dict[str, list[tuple[str, str]]] = {}
    for r in _records(context.fetchdf(f"""select distinct i.fact, i.process, p.version_kind from {T('dims.fact_in_plan')} i
                                           join {T('dims.ref_process_plan')} p on p.plan = i.plan where i.entered and not i.own""")):
        entered_in.setdefault(r["fact"], []).append((r["process"], r["version_kind"]))
    owner_in = {(r["fact"], r["process"]): r["type_code"] for r in _records(context.fetchdf(f"select fact, process, type_code from {T('dims.fact_owner')}"))}
    reviews_of: dict[str, list[str]] = {}
    for r in _records(context.fetchdf(f"select review, process from {T('dims.ref_review')} order by ord")):
        reviews_of.setdefault(r["process"], []).append(r["review"])
    BY_FUNCTION = {"Demand": "demand", "Distribution": "supply", "Supply": "supply", "Materials": "supply"}     # as dims.ref_fact reads a review from a function

    def review_in(f: dict, process: str) -> str | None:
        """The review a fact answers to in a process: the process's one review, or the one its function names."""
        revs = reviews_of.get(process) or []
        return revs[0] if len(revs) == 1 else (BY_FUNCTION.get(f.get("function") or "") if BY_FUNCTION.get(f.get("function") or "") in revs else None)
    rel = _records(context.fetchdf(f"select fact, way, other_fact, until_pushed, marks from {T('dims.ref_fact_relation')} where relation = 'uses'"))
    prep = {r["fact"]: r["type_code"] for r in _records(context.fetchdf(f"select fact, type_code from {T('dims.planning_entitlement')} where level = 'prepare'"))}
    roles = _records(context.fetchdf(f"select role_no, role_name, type_code, site, customer, cost_centre from {T('dims.planning_role')} where live"))
    # when each plan was named: its naming act where the build named it, else the day the business named it
    named = {r["version_id"]: r["named_at"] for r in _records(context.fetchdf(
        f"""select v.version_id, coalesce((select min(a.entered_on) from {T('plan.version_act')} a where a.version_id = v.version_id and a.act = 'name'),
                                         strftime(v.named_on, '%Y-%m-%d'), '') as named_at
            from {T('dims.ctl_version')} v where v.version_kind <> 'actual'"""))}
    # a fork stands where the plan it was forked from stood (ambiguity #469 (a)): named, for what no plan holds, when that was
    for r in _records(context.fetchdf(f"select version_id, named_first from {T('plan.version_state')} where forked_from is not null")):
        named[r["version_id"]] = named.get(r["named_first"], named.get(r["version_id"]))
    kind_of_plan = {r["version_id"]: r["version_kind"] for r in _records(context.fetchdf(f"select version_id, version_kind from {T('dims.ctl_version')}"))}
    versions = list(named)
    acts = _records(context.fetchdf(f"select version_id, fact, place, process, act, entered_by, entered_at from {T('plan.fact_act')} where act = 'push' order by entered_at"))
    own_of = {f["fact"]: f["process"] for f in facts}
    # how each fact is held, a dimension at a time (#393): the levels it is held at, one entry a column
    held: dict[str, dict[str, list[str]]] = {}
    for r in _records(context.fetchdf(f"select fact, dimension, level from {T('dims.ref_fact_dimension')}")):
        held.setdefault(r["fact"], {}).setdefault(r["dimension"], []).append(r["level"])
    kinds = {r["role_type"]: r["dimension"] for r in _records(context.fetchdf(
        f"select distinct role_type, dimension from {T('dims.ref_dimension')} where role_type is not null"))}
    reviews = {(r["version_id"], r["review"]): r["state"] for r in _records(context.fetchdf(f"select version_id, review, state from {T('plan.review_state')}"))}
    # a review page's commentary fact exists only where its page has a copy (ambiguity #409 (g)): the roles that produce one
    copied: dict[str, set] = {}
    for r in _records(context.fetchdf(f"select p.commentary_fact, c.role_no from {T('dims.review_page_copy')} c join {T('dims.ref_review_page')} p using (page) where p.commentary_fact is not null")):
        copied.setdefault(r["commentary_fact"], set()).add(r["role_no"])
    commentary = {r["commentary_fact"] for r in _records(context.fetchdf(f"select commentary_fact from {T('dims.ref_review_page')} where commentary_fact is not null"))}

    worked_from: dict[str, set[str]] = {}
    in_light_of: dict[str, set[str]] = {}
    follows: set[tuple[str, str]] = set()                 # (fact, what it reads at a place until first pushed there)
    for r in rel:
        if r["way"] == "decided_in_light_of" and not r["marks"]:
            continue                                     # a use that does not mark (#467)
        (worked_from if r["way"] == "worked_from" else in_light_of).setdefault(r["fact"], set()).add(r["other_fact"])
        if r.get("until_pushed") == "follows":
            follows.add((r["fact"], r["other_fact"]))
    feeds: dict[str, set[str]] = {}                       # the facts worked from each fact, one step down
    for f, ins in worked_from.items():
        for i in ins:
            feeds.setdefault(i, set()).add(f)
    name = {f["fact"]: f["fact_name"] for f in facts}
    acted = {f["fact"] for f in facts if f["category"] in ACTED or (f["category"] is None and not worked_from.get(f["fact"]))}

    def kind_of(r: dict | None) -> str | None:
        """The dimension a role's member is a member of: its site, customer or cost centre's (#393 (a))."""
        return next((kinds.get(k) for k in ("site", "customer", "cost_centre") if r and r.get(k)), None)

    member_kind = {(r["type_code"], r["site"] or r["customer"] or r["cost_centre"]): kind_of(r) for r in roles}

    def at(fact: str, dim: str | None) -> str | None:
        """The one level a fact is held at on a dimension, or None: not held by it, or held by it twice (two ends)."""
        lv = (held.get(fact) or {}).get(dim or "") or []
        return lv[0] if len(lv) == 1 else None

    def reach(a: dict) -> dict[str, tuple | None]:
        """Each fact worked from the pushed one, followed down, with the place the movement reaches it at — (dimension, level,
        member) — or None where it has spread to every place (#393 (b))."""
        place = a["place"] or ""
        dim = member_kind.get((prep.get(a["fact"]), place)) if place else None
        lvl = at(a["fact"], dim) if dim else None
        start = (dim, lvl, place) if dim and lvl else None
        got: dict[str, set] = {a["fact"]: {start}}
        todo = [(a["fact"], start)]
        while todo:
            x, st = todo.pop()
            for g in feeds.get(x, ()):
                nxt = st if st and at(g, st[0]) == st[1] else None
                if nxt not in got.setdefault(g, set()):
                    got[g].add(nxt); todo.append((g, nxt))
        return {g: (None if None in s else next(iter(s))) for g, s in got.items()}

    def reaches(where: tuple | None, fact: str, r: dict | None, place: str) -> bool:
        """Whether a movement reaching what a fact is decided in light of at `where` reaches the fact at its place (#393 (c))."""
        if where is None or not place:
            return True                                    # spread, or the fact is held for the whole business
        dim, lvl, member = where
        if kind_of(r) != dim or at(fact, dim) != lvl:
            return True                                    # places that cannot be compared, or a fact joining two of them
        return place == member

    def below(f: str) -> set[str]:
        """The fact and everything worked from it, followed down."""
        seen, todo = {f}, [f]
        while todo:
            for g in feeds.get(todo.pop(), ()):
                if g not in seen:
                    seen.add(g); todo.append(g)
        return seen

    out = []
    for v in versions:
        # a plan's own pushes, and those of a fact held by no plan made since the plan was named (#386 (e))
        pushes = [a for a in acts if a["version_id"] == v or (a["version_id"] == "" and str(a["entered_at"] or "") >= str(named[v] or ""))]
        last: dict[tuple, dict] = {}
        count: dict[tuple, int] = {}
        for a in pushes:
            k = (a["fact"], a["place"] or "", a["process"] or own_of.get(a["fact"]))
            last[k] = a; count[k] = count.get(k, 0) + 1
        # a push of one fact puts in doubt what is decided in light of it or of anything worked from it — a push in the fact's
        # own process: an adjustment in another moves no one else's figure (#424 (c))
        moved_by: dict[str, list[tuple[dict, str, tuple | None]]] = {}   # each push, what it moved that the fact is decided in light of, and where
        for a in pushes:
            if (a["process"] or own_of.get(a["fact"])) != own_of.get(a["fact"]):
                continue
            for d, where in reach(a).items():
                for f, lights in in_light_of.items():
                    if d in lights:
                        moved_by.setdefault(f, []).append((a, d, where))
        state_of: dict[str, list[str]] = {}
        rows_v = []
        for f in facts:
            fact = f["fact"]
            if fact not in acted:
                continue
            # the fact's own process, then each other process one of whose plans of this kind enters it (#424 (c))
            where = [(f["process"], prep.get(fact), f["review"])] + [(pr, owner_in.get((fact, pr)), review_in(f, pr)) for pr, k in entered_in.get(fact, [])
                                                                      if k == kind_of_plan.get(v)]
            for process, owner, review in where:
                closed = reviews.get((v, review)) == "closed"
                mine = [r for r in roles if r["type_code"] == owner] or [None]
                if fact in commentary:                       # a commentary fact: a row only at a place that holds a copy (#409 (g))
                    mine = [r for r in mine if r and r["role_no"] in copied.get(fact, set())]
                for r in mine:
                    place = (r and (r["site"] or r["customer"] or r["cost_centre"])) or ""
                    a = last.get((fact, place, process))
                    st = "approved" if closed else "published" if a else "not yet pushed"
                    state_of.setdefault(fact, []).append(st)
                    own = a["entered_at"] if a else ""
                    later = [m for m, d, wh in moved_by.get(fact, []) if m["entered_at"] > own and m["fact"] != fact
                             and not (a is None and (fact, d) in follows)          # never pushed here, it follows: nothing to doubt
                             and reaches(wh, fact, r, place)]                      # the movement reaches this place (#393)
                    later = list({id(m): m for m in later}.values())
                    rows_v.append({"version_id": v, "process": process, "fact": fact, "fact_name": f["fact_name"], "review": review, "review_state": "closed" if closed else "open",
                                   "worked": "pushed", "place": place, "role_no": r["role_no"] if r else None, "role_name": r["role_name"] if r else None,
                                   "type_code": owner, "state": st, "pushed_by": a["entered_by"] if a else None, "pushed_at": own or None,
                                   "pushes": count.get((fact, place, process), 0),
                                   "doubt_since": min(m["entered_at"] for m in later) if later and not closed else None,
                                   "doubt_because": ", ".join(sorted({name.get(m["fact"], m["fact"]) for m in later})) if later and not closed else None,
                                   "doubt_by": ", ".join(sorted({m["entered_by"] for m in later})) if later and not closed else None})

        def lowest(fact: str, seen: frozenset = frozenset()) -> str:
            if fact in state_of:
                return min(state_of[fact], key=ORDER.get)
            ins = [i for i in worked_from.get(fact, ()) if i not in seen]
            got = [lowest(i, seen | {fact}) for i in ins]
            return min(got, key=ORDER.get) if got else "not yet pushed"

        for f in facts:
            fact = f["fact"]
            if fact in acted:
                continue
            closed = reviews.get((v, f["review"])) == "closed"
            st = "approved" if closed else lowest(fact)
            rows_v.append({"version_id": v, "process": f["process"], "fact": fact, "fact_name": f["fact_name"], "review": f["review"], "review_state": "closed" if closed else "open",
                           "worked": "calculated", "place": "", "role_no": None, "role_name": None, "type_code": prep.get(fact), "state": st,
                           "pushed_by": None, "pushed_at": None, "pushes": 0, "doubt_since": None, "doubt_because": None, "doubt_by": None})
        out += rows_v
    if out:
        yield pd.DataFrame(out, columns=list(COLUMNS))
    else:                                       # nothing to hold: an empty table, not an empty frame
        yield from ()
