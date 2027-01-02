"""How a fact's figures read at the grain set (ambiguity #417): a change of grain writes nothing. Every figure stays at the grain
it was written at (dims.ref_fact_written) and is conformed to the grain set (dims.ref_fact_dimension) when it is read:

    held          the grain holds the dimension at the level the figure was written at: read as written
    spread        the grain holds a level beneath the one the figure is entered at, where the build holds it there by a spread
                  the method declares (dims.ref_fact_written's held_level, #418): read there as the plan's own figure, said to
                  be spread from the level entered by the rule named — never a no member
    total         the figure was written finer, and a structure the build holds takes its members up to the grain's level
                  (dims.ref_level_total): added up by the fact's combine — a balance read at its last member
    no member     the grain holds a level the figure was not written at: it reads in that level's no member, under the
                  deepest parent the figure holds (`under`), or under none where the figure never held the dimension at all
    added away    the figure holds a dimension the grain does not: added up over it by the fact's combine

A fact whose members stand apart (a rate, a class, a bill), or whose combine is not declared, has no total across that
dimension: made coarser over it, it cannot be read, and the save refuses the grain (#417 (b)).

A no member is structural, never a row of a master: shown, filtered and cut like any member. Nothing enters one by entry or
load (#417 (c)): an act entering a fact whose grain is finer than the figures the build writes is refused (`check_entry`). An
open plan's figures leave it only by a planner's spread (`spreads`, plan/reg_fact_spread) — a share of what reads in the no
member under a parent given to each member under it, over the plan's own periods; actuals and a closed plan are never spread.
A spread is read over the figures, never written into them, and is shown as a spread.

A level the build already holds by a declared spread (#418) is none of this: the figures read there as the plan's own, no
entry or load into it reads in a no member, and no planner's spread is offered there — another split is entered where demand
is entered, as an adjustment on that slice, so the stack and everything worked from it follow. Where no spread is declared,
none is supplied."""
from __future__ import annotations

import csv
import datetime as dt

from chassis import CONFIG
from chassis.landing import LogLanding
from chassis.warehouse import Busy, q

from . import reads

SPREAD = LogLanding("plan", "reg_fact_spread", ["act_id", "fact", "version_id", "dimension", "level", "parent", "member", "share", "set_by", "set_on"])
GRAIN = LogLanding("plan", "reg_fact_grain", ["act_id", "fact", "dimension", "level", "role", "ord", "set_by", "set_on"])

# a step of a structure the build holds, as members: each row a member of the first level and the member of the second it
# belongs to — one for each row of dims.ref_level_total; a step with none here cannot be read through
MAPS = {
    ("customer", "ship-to", "customer", "account"): "select ship_to_code::text f, account_code::text t from dims.dim_ship_to",
    ("customer", "account", "customer", "planning unit"): "select account_code::text f, planning_unit::text t from dims.dim_account",
    ("customer", "account", "customer", "channel"): "select account_code::text f, channel::text t from dims.dim_account",
    ("customer", "account", "customer", "price list"): "select account_code::text f, price_list::text t from dims.dim_account",
    ("cost_component", "cost pool", "cost_component", "cost component"): "select pool_code::text f, component::text t from dims.ref_cost_pool where component is not null",
    ("period", "period", "period", "fiscal year"): "select period::text f, fiscal_year::text t from dims.dim_period",
    ("site", "plant", "entity", "entity"): "select plant_code::text f, entity_code::text t from dims.ref_plant_entity",
    ("material", "material", "material", "product"): "select material_code::text f, product_code::text t from dims.dim_material",
    ("material", "material", "material", "format"): "select material_code::text f, format_code::text t from dims.dim_material",
    ("material", "material", "material", "brand"): "select material_code::text f, brand::text t from dims.dim_material",
    ("material", "material", "material", "promo group"): "select material_code::text f, promo_group_code::text t from dims.ref_promo_group",
    ("material", "promo group", "material", "brand"): "select g.promo_group_code::text f, any_value(m.brand)::text t from dims.ref_promo_group g join dims.dim_material m using (material_code) group by 1",
    # a promotion's mechanic, customer and scope are its header's; where two plans hold one promotion differently, the later plan's
    ("promotion", "promotion", "promotion", "mechanic"): "select event_id::text f, arg_max(mechanic, version_id)::text t from plan.promo_event group by 1",
    ("promotion", "promotion", "customer", "account"): "select event_id::text f, arg_max(account_code, version_id)::text t from plan.promo_event group by 1",
    ("promotion", "promotion", "material", "promo group"): "select e.event_id::text f, arg_max(s.promo_group_code, e.version_id)::text t from plan.promo_event e join dims.promo_scope s on s.scope_code = e.promo_group_code group by 1",
    ("material", "product", "material", "category"): "select distinct product_code::text f, category_code::text t from dims.dim_material",
}
# the members of a level, where the build lists them: what a no member with no parent may be spread across
MEMBERS = {
    ("customer", "ship-to"): "select ship_to_code::text m from dims.dim_ship_to",
    ("customer", "account"): "select account_code::text m from dims.dim_account",
    ("customer", "planning unit"): "select distinct planning_unit::text m from dims.dim_account where planning_unit is not null",
    ("customer", "channel"): "select distinct channel::text m from dims.dim_account where channel is not null",
    ("customer", "price list"): "select distinct price_list::text m from dims.dim_account where price_list is not null",
    ("term", "term"): "select term::text m from dims.ref_term",
    ("cost_component", "cost component"): "select distinct component::text m from dims.ref_cost_pool where component is not null",
    ("cost_component", "cost pool"): "select pool_code::text m from dims.ref_cost_pool where component is not null",
    ("period", "period"): "select period::text m from dims.dim_period",
    ("period", "fiscal year"): "select distinct fiscal_year::text m from dims.dim_period",
    ("site", "plant"): "select plant_code::text m from dims.ref_plant_entity",
    ("entity", "entity"): "select entity_code::text m from dims.dim_entity",
    ("material", "material"): "select material_code::text m from dims.dim_material union select material_code::text from dims.dim_input_material",
    ("material", "product"): "select distinct product_code::text m from dims.dim_material",
    ("material", "format"): "select distinct format_code::text m from dims.dim_material",
    ("material", "brand"): "select distinct brand::text m from dims.dim_material where brand is not null",
    ("material", "promo group"): "select distinct promo_group_code::text m from dims.ref_promo_group",
    ("promotion", "promotion"): "select distinct event_id::text m from plan.promo_event",
    ("promotion", "mechanic"): "select mechanic::text m from dims.ref_mechanic",
    ("funding_type", "funding type"): "select funding_type::text m from dims.ref_funding_type where priced",
    ("material", "category"): "select distinct category_code::text m from dims.dim_material",
}
SPLITS = ("add", "balance")                     # the combines whose figures a share can split: a quantity or a balance, not a rate


def _steps() -> dict:
    out: dict = {}
    for t in q("select dimension, level, to_dimension, to_level from dims.ref_level_total"):
        out.setdefault((t["dimension"], t["level"]), []).append((t["to_dimension"], t["to_level"]))
    return out


def path(a: tuple, b: tuple, steps: dict | None = None) -> list[tuple] | None:
    """The steps from level `a` up to level `b` through the build's structures, shortest first; [] where they are one level,
    None where `a` does not reach `b`."""
    if a == b:
        return []
    steps = steps if steps is not None else _steps()
    todo, seen = [(a, [])], {a}
    while todo:
        cur, way = todo.pop(0)
        for n in steps.get(cur, ()):
            if n in seen:
                continue
            w = way + [cur + n]
            if n == b:
                return w
            seen.add(n); todo.append((n, w))
    return None


def _map_sql(way: list[tuple]) -> str | None:
    """A structure's steps as one table of members (f, t); None where a step is not listed."""
    if any(s not in MAPS for s in way):
        return None
    sql = f"({MAPS[way[0]]})"
    for i, s in enumerate(way[1:], start=1):
        sql = f"(select a.f, b.t from {sql} a join ({MAPS[s]}) b on b.f = a.t)"
    return sql


def written(fact: str) -> list[dict]:
    """The grain a fact's figures are written at, a row a part; where a part is entered at one level and held beneath it by a
    declared spread (#418), `held_level`, `held_column` and `spread_by` say so."""
    try:
        return q("select dimension, level, role, column_name, combine, held_level, held_column, spread_by from dims.ref_fact_written where fact = ? order by ord", fact)
    except Busy:
        raise
    except Exception:                                   # noqa: BLE001 — a warehouse not yet run with the spread declared
        return [{**r, "held_level": None, "held_column": None, "spread_by": None}
                for r in q("select dimension, level, role, column_name, combine from dims.ref_fact_written where fact = ? order by ord", fact)]


def _held(w: dict) -> dict | None:
    """A part written at one level as it is held beneath it by a declared spread: the level held at and the column that carries
    it in place of the level entered; None where no spread is declared."""
    if not w.get("held_level"):
        return None
    return {**w, "level": w["held_level"], "column_name": w["held_column"], "entered": w["level"]}


def grain_set(fact: str) -> list[dict]:
    return q("select dimension, level, role from dims.ref_fact_dimension where fact = ? order by ord", fact)


def plan(fact: str, parts: list[dict] | None = None, steps: dict | None = None, wrote: list[dict] | None = None) -> dict:
    """How the figures written read at a grain — the grain set, or `parts`: a row a part of the grain, saying how it is read
    from the figures; the parts of the figures added away; and what refuses the read, said."""
    steps = steps if steps is not None else _steps()
    wrote = wrote if wrote is not None else written(fact)
    parts = parts if parts is not None else grain_set(fact)
    used, out = set(), []
    for s in parts:
        sk, role = (s["dimension"], s["level"]), s.get("role") or None
        cand = [(i, w) for i, w in enumerate(wrote) if (w["role"] or None) == role]
        hit = next(((i, w, "held", []) for i, w in cand if (w["dimension"], w["level"]) == sk), None)
        if not hit:                                  # entered coarser and held at this level by a declared spread (#418 (c))
            hit = next(((i, h, "spread", []) for i, w in cand if (h := _held(w)) and (h["dimension"], h["level"]) == sk), None)
        if not hit:                                  # written finer, a structure taking it up to the grain's level
            ways = sorted(((len(p), i, w, p) for i, w in cand if (p := path((w["dimension"], w["level"]), sk, steps)) is not None), key=lambda x: x[0])
            hit = (ways[0][1], ways[0][2], "total", ways[0][3]) if ways else None
        if not hit:                                  # written coarser: the no member under the deepest parent the figure holds —
            #                                          the level held at, where a declared spread holds it beneath the level entered
            ways = sorted(((len(p), i, v, p) for i, w in cand for v in ([_held(w)] if _held(w) else []) + [w]
                           if (p := path(sk, (v["dimension"], v["level"]), steps)) is not None), key=lambda x: x[0])
            hit = (ways[0][1], ways[0][2], "under", ways[0][3]) if ways else None
        if hit:
            used.add(hit[0])
            out.append({**s, "role": role, "how": hit[2], "from": hit[1], "way": hit[3]})
        else:
            out.append({**s, "role": role, "how": "none", "from": None, "way": []})
    added = [w for i, w in enumerate(wrote) if i not in used]
    refused, unread = [], []
    for w in added:
        if w["combine"] not in SPLITS:
            refused.append(w)
    for p in out:
        if p["how"] == "total" and p["from"]["combine"] not in SPLITS:
            refused.append(p["from"])
        if p["how"] == "total" and _map_sql(p["way"]) is None:
            unread.append(p)
    lacking = [w for w in [p["from"] for p in out if p["from"]] + added if not w["column_name"]]
    return {"parts": out, "added": added, "refused": refused, "unread": unread, "lacking": lacking, "written": wrote,
            "finer": any(p["how"] in ("under", "none") for p in out),
            "spread": [p for p in out if p["how"] == "spread"],
            "splits": all((w["combine"] in SPLITS) for w in wrote)}


def _by_plan(table: str) -> bool:
    schema, name = table.split(".", 1)
    return bool(q("select 1 from information_schema.columns where table_schema = ? and table_name = ? and column_name = 'version_id' limit 1", schema, name))


def readings(fact: str) -> list[dict]:
    """Where a fact's figures are held, a row a reading — words left out: they are shown, never totalled or split."""
    return [g for g in q("select * from dims.ref_fact_figure where fact = ? order by reading desc", fact) if g["reading"] != "text"]


def frame(fact: str, g: dict, version: str | None, p: dict, spreads: list[dict] | None = None) -> tuple[str, list]:
    """One reading of a fact read at a grain, as SQL: a row a member of each part — k<i> the member (empty in a no member), n<i>
    whether it is a no member, u<i> the parent it is under — with `per` the period it was written at, `sp` whether a spread
    put it there, and `v` the figure. `p` is `plan(...)`; it must be readable (no refusal, nothing lacking)."""
    t, col = g["held_in"], g["column_name"]
    where, args = [], []
    if _by_plan(t):
        where.append("x.version_id = ?"); args.append(version)
    if g.get("keyed_by"):
        where.append(f"x.{g['keyed_by']} = ?"); args.append(fact)
    v = reads.version(version) if version else None
    is_open = bool(v) and v.get("status") == "open" and v.get("version_kind") != "actual"
    per_w = next((w for w in p["written"] if w["dimension"] == "period" and w["column_name"]), None)
    per = f"x.{per_w['column_name']}::text" if per_w else "null"
    own = f"({per} >= ?)" if per_w and per_w["level"] == "period" and is_open else ("true" if is_open else "false")
    own_args = [v["horizon_start"]] if per_w and per_w["level"] == "period" and is_open else []
    joins, sel, keep = [], [], []
    for i, s in enumerate(p["parts"]):
        w = s["from"]
        if s["how"] in ("held", "spread"):
            sel.append(f"x.{w['column_name']}::text k{i}, false n{i}, null::text u{i}")
        elif s["how"] == "total":
            joins.append(f"left join {_map_sql(s['way'])} m{i} on m{i}.f = x.{w['column_name']}::text")
            sel.append(f"m{i}.t k{i}, m{i}.t is null n{i}, null::text u{i}")
            if w["combine"] == "balance":              # a balance read at its last member within each member of the grain
                keep.append((f"x.{w['column_name']}::text", f"m{i}.t"))
        elif s["how"] == "under":
            sel.append(f"null::text k{i}, true n{i}, x.{w['column_name']}::text u{i}")
        else:
            sel.append(f"null::text k{i}, true n{i}, null::text u{i}")
    for w in p["added"]:
        if w["combine"] == "balance":                  # added away over a balance: read at its last member
            keep.append((f"x.{w['column_name']}::text", "1"))
    inner = f"select {', '.join(sel) + ', ' if sel else ''}{per} per, {own} own, x.{col}::double v" + \
            "".join(f", {a} bal{j}, max({a}) over (partition by {b}) last{j}" for j, (a, b) in enumerate(keep)) + \
            f" from {t} x {' '.join(joins)}" + (" where " + " and ".join(where) if where else "")
    keys = [f"k{i}, n{i}, u{i}" for i in range(len(p["parts"]))]
    kl = ", ".join(keys)
    cond = " and ".join(f"bal{j} = last{j}" for j in range(len(keep))) or "true"
    sql = f"select {kl + ', ' if kl else ''}per, own, false sp, sum(v) v from ({inner}) z where {cond} group by all"
    args = own_args + args
    # a planner's spreads, a part at a time: a share of each no member under a parent to each member under it, in the plan's
    # own periods; what is not shared stays in the no member
    for i, s in enumerate(p["parts"]):
        mine = [x for x in (spreads or []) if (x["dimension"], x["level"]) == (s["dimension"], s["level"])] if s["how"] in ("under", "none") else []
        if not mine:
            continue
        vals = ", ".join("(?, ?, ?::double)" for _ in mine)
        sargs = [a for x in mine for a in (x["parent"] or "", x["member"], float(x["share"]))]
        other = ", ".join(f"f.k{j}, f.n{j}, f.u{j}" for j in range(len(p["parts"])) if j != i)
        pick = lambda k, n, vv: ", ".join((f"{k} k{j}, {n} n{j}, f.u{j} u{j}" if j == i else f"f.k{j}, f.n{j}, f.u{j}") for j in range(len(p["parts"]))) + f", f.per, f.own, {vv}"
        sql = (f"with f as ({sql}), s(parent, member, part) as (values {vals}), st as (select parent, sum(part) part from s group by 1) "
               f"select {pick('s.member', 'false', 'true sp, f.v * s.part v')} from f join s on f.n{i} and f.own and coalesce(f.u{i}, '') = s.parent "
               f"union all select {pick(f'f.k{i}', f'f.n{i}', 'f.sp, f.v * (1 - coalesce(st.part, 0)) v')} from f left join st on f.n{i} and f.own and coalesce(f.u{i}, '') = st.parent")
        args = args + sargs
    return sql, args


def spreads(fact: str, version: str | None) -> list[dict]:
    """The spreads standing on a fact in a plan, read from the register as it stands (a spread shows at once): the latest act
    on each part and parent, whole; an act with no member takes the spread back."""
    if not version:
        return []
    rows = []
    master = CONFIG.root / "data" / "generated" / SPREAD.group / f"{SPREAD.table}.csv"
    if master.exists():
        with master.open(newline="", encoding="utf-8") as f:
            rows += list(csv.DictReader(f))
    rows += SPREAD.rows()
    rows = [r for r in rows if r.get("fact") == fact and r.get("version_id") == version]
    last: dict = {}
    for r in rows:                                   # the files in order, a later act on a key standing
        k = (r["dimension"], r["level"], r.get("parent") or "")
        if k not in last or (r.get("set_on") or "", r["act_id"]) >= (last[k][0], last[k][1]):
            last[k] = (r.get("set_on") or "", r["act_id"])
    return [{**r, "parent": r.get("parent") or "", "share": float(r["share"])} for r in rows
            if (r.get("member") or "") and last.get((r["dimension"], r["level"], r.get("parent") or "")) == (r.get("set_on") or "", r["act_id"])]


def readable(p: dict) -> str | None:
    """Why a fact cannot be read at a grain, said; None where it can."""
    words = lambda w: f"{w['dimension'].replace('_', ' ')}: {w['level']}"
    if p["refused"]:
        return "its members are not added across " + ", ".join(dict.fromkeys(words(w) for w in p["refused"])) + \
               " — they stand apart, or how they combine is not declared — so it has no total there and cannot be made coarser over it"
    if p["lacking"]:
        return ", ".join(dict.fromkeys(words(w) for w in p["lacking"])) + " is carried by no column of its figures yet"
    if p["unread"]:
        return "no structure the build lists takes its members to " + ", ".join(s["level"] for s in p["unread"])
    return None


def _end(p: dict, skip: int | None = None) -> str:
    """Where a part held as written is a balance, the figure is read at its last member, never summed over it."""
    return "".join(f" and k{j} = (select max(k{j}) from y)" for j, s in enumerate(p["parts"])
                   if j != skip and s["how"] in ("held", "spread", "total") and s["from"]["combine"] == "balance")


def summary(fact: str, version: str | None, parts: list[dict] | None = None, with_spreads: bool = True) -> list[dict]:
    """A fact read at a grain, a row a reading: its total where its members add, what reads in a no member and over which
    periods, and how many figures; or why it cannot be read. Read for the plan given where its figures are held by plan."""
    p = plan(fact, parts)
    why = readable(p)
    sp = spreads(fact, version) if with_spreads else []
    out = []
    for g in readings(fact):
        r = {"reading": g["reading"], "unit": g["unit"], "why": why, "plan": p}
        if not why:
            try:
                sql, args = frame(fact, g, version, p, sp)
            except Busy:
                raise
            nm = " or ".join(f"n{i}" for i in range(len(p["parts"]))) or "false"
            x = q(f"with y as ({sql}) select sum(v) total, sum(case when {nm} then v end) in_none, count(*) n, count(case when {nm} then 1 end) n_none, "
                  f"sum(case when sp then v end) spread, min(case when {nm} then per end) first_p, max(case when {nm} then per end) last_p, "
                  f"count(distinct case when {nm} then per end) periods from y where v <> 0{_end(p)}", *args)[0]
            r.update(x)
            r["adds"] = p["splits"]
            r["share"] = (float(x["in_none"] or 0) / float(x["total"])) if p["splits"] and x["total"] else ((x["n_none"] or 0) / x["n"] if x["n"] else 0.0)
        out.append(r)
    return out


def split(fact: str, g: dict, version: str | None, i: int, p: dict | None = None) -> list[dict]:
    """A reading split by one part of the grain: a row a member, a no member a row of its own under each parent."""
    p = p or plan(fact)
    sql, args = frame(fact, g, version, p, spreads(fact, version))
    return q(f"with y as ({sql}) select k{i} m, n{i} is_none, u{i} under, bool_or(sp) spread, sum(v) v from y where true{_end(p, i)} group by 1, 2, 3 having sum(v) <> 0", *args)


def no_members(fact: str, version: str | None, p: dict | None = None) -> list[dict]:
    """What reads in each no member of the grain in a plan's own periods, a row a part and parent: what a planner may spread —
    `v0` before the spreads standing, `v` after them (a parent spread whole stays listed, so its spread can be taken back)."""
    p = p or plan(fact)
    gs = readings(fact)
    if readable(p) or not gs:
        return []
    g = gs[0]
    before, b_args = frame(fact, g, version, p, [])
    after, a_args = frame(fact, g, version, p, spreads(fact, version))
    out = []
    for i, s in enumerate(p["parts"]):
        if s["how"] not in ("under", "none"):
            continue
        now = {r["under"]: r["v"] for r in q(f"with y as ({after}) select coalesce(u{i}, '') under, sum(v) v from y where n{i} and own{_end(p)} group by 1", *a_args)}
        for r in q(f"with y as ({before}) select coalesce(u{i}, '') under, sum(v) v0, min(per) first_p, max(per) last_p from y where n{i} and own{_end(p)} group by 1 having sum(v) <> 0 order by 1", *b_args):
            out.append({**r, "v": now.get(r["under"]) or 0.0, "i": i, "dimension": s["dimension"], "level": s["level"], "unit": g["unit"], "part": s})
    return out


def members_under(part: dict, under: str) -> list[str]:
    """The members of a part's level under a parent — every member of the level where it has none; [] where the build does not
    list them."""
    if part["how"] == "under" and under:
        m = _map_sql(part["way"])
        return [r["f"] for r in q(f"select distinct f from {m} where t = ? order by 1", under)] if m else []
    sql = MEMBERS.get((part["dimension"], part["level"]))
    return [r["m"] for r in q(f"select distinct m from ({sql}) where m is not null order by 1")] if sql else []


def answers_for(who: str | None, fact: str, part: dict, under: str) -> bool:
    """Whether a person answers for a no member (ambiguity #417 (c)): whoever prepares the fact where the no member's parent
    stands — a role of the whole fact, or one held at the parent or at a member the parent belongs to; a no member with no
    parent (the figures never held the dimension) is answered for by a role of the whole fact alone."""
    if not who:
        return False
    rows = q("select site, customer, cost_centre from dims.planning_authority where person = ? and fact = ? and level = 'prepare' and plan is null", who, fact)
    if not rows:
        return False
    if any(all(r[k] is None for k in ("site", "customer", "cost_centre")) for r in rows):
        return True
    if part["how"] != "under" or not under:
        return False
    mine = {r[k] for r in rows for k in ("site", "customer", "cost_centre") if r[k]}
    if under in mine:
        return True
    steps, start = _steps(), (part["from"]["dimension"], part["from"]["level"])
    todo, seen = [start], {start}
    while todo:                                      # every level the parent belongs to, through the build's structures
        for n in steps.get(todo.pop(), ()):
            if n in seen:
                continue
            seen.add(n); todo.append(n)
            m = _map_sql(path(start, n, steps) or [])
            if m and q(f"select 1 from {m} where f = ? and t in ({', '.join('?' for _ in mine)}) limit 1", under, *mine):
                return True
    return False


def grain_history(fact: str) -> list[dict]:
    """Each change of a fact's grain, oldest first — who, when, from what to what (#417 (g)). Audit only: nothing reads it to
    decide how a figure reads. Read from the register as it stands; the first change is from the grain the build wrote."""
    words = {(x["dimension"], x["level"]): x["level_words"] for x in q("select dimension, level, level_words from dims.ref_dimension")}
    say = lambda parts: " × ".join(words.get((x["dimension"], x["level"]), x["level"]) + (f" ({x['role']})" if x.get("role") else "") for x in parts)
    master = CONFIG.root / "data" / "generated" / GRAIN.group / f"{GRAIN.table}.csv"
    rows = []
    if master.exists():
        with master.open(newline="", encoding="utf-8") as f:
            rows += list(csv.DictReader(f))
    rows += GRAIN.rows()
    acts: dict = {}
    for r in rows:
        if r.get("fact") == fact and r.get("dimension"):
            acts.setdefault(r["act_id"], {"by": r.get("set_by"), "on": r.get("set_on") or "", "parts": []})["parts"].append(
                {"dimension": r["dimension"], "level": r["level"], "role": r.get("role") or None, "ord": float(r.get("ord") or 0)})
    was = say(written(fact))
    out = []
    for a, x in sorted(acts.items(), key=lambda kv: (kv[1]["on"], kv[0])):
        now = say(sorted(x["parts"], key=lambda y: y["ord"]))
        out.append({"act": a, "by": x["by"], "on": x["on"], "from": was, "to": now})
        was = now
    return out


def grain_changes() -> dict[str, int]:
    """How many times each fact's grain has been changed, read from the register as it stands."""
    master = CONFIG.root / "data" / "generated" / GRAIN.group / f"{GRAIN.table}.csv"
    rows = []
    if master.exists():
        with master.open(newline="", encoding="utf-8") as f:
            rows += list(csv.DictReader(f))
    acts = {(r.get("fact"), r.get("act_id")) for r in rows + GRAIN.rows() if r.get("fact") and r.get("dimension")}
    out: dict = {}
    for f, _ in acts:
        out[f] = out.get(f, 0) + 1
    return out


_FINER: dict = {"stamp": None, "facts": {}}


def held_finer(fact: str) -> bool:
    """Whether a fact's grain holds a level the figures the build writes for it are not written at — so that an entry or a
    load at the build's grain would read in a no member. Asked once a run."""
    stamp = CONFIG.db.stat().st_mtime if CONFIG.db.exists() else 0
    if _FINER["stamp"] != stamp:
        _FINER["stamp"], _FINER["facts"] = stamp, {}
        set_ = {}
        for x in q("select fact, dimension, level, role from dims.ref_fact_dimension where grain_act is not null order by ord"):
            set_.setdefault(x["fact"], []).append(x)
        steps = _steps()
        for f, parts in set_.items():
            _FINER["facts"][f] = plan(f, parts, steps)["finer"]
    return _FINER["facts"].get(fact, False)


def check_entry(facts: str | tuple[str, ...]) -> dict:
    """The receipt's check that what is entered is entered at the grain its fact is held at (#417 (c)): nothing enters a no
    member by entry or load. A fact whose grain is finer than what this page writes is spread from the Fact library — unless
    the finer level is one a declared spread holds it at (#418 (e)), where what is entered is spread as it is taken in."""
    facts = (facts,) if isinstance(facts, str) else tuple(dict.fromkeys(facts))
    finer = [f for f in facts if held_finer(f)]
    return {"check": "entered at the grain it is held at", "ok": not finer,
            "says": "it is" if not finer else
            f"{', '.join(f.replace('_', ' ') for f in finer)} is held at a grain finer than this page enters it, so the figure would read in a no member — "
            "a planner spreads it on the fact's page in the Fact library"}


def check_load(fact: str, version: str | None, periods: list[str]) -> dict:
    """A load's check (#417 (c) as revised by period): where the fact is held finer than the load writes, a figure in the
    version's actual periods — before its horizon — may land and read in a no member, as a record does; a figure in its
    forecast periods may not: the open plan goes deeper by a spread, never by landing in a no member."""
    v = reads.version(version) if version else None
    start = str((v or {}).get("horizon_start") or "")              # a period code, e.g. 2027P05
    weeks = sorted({str(p) for p in periods if p})
    period_of = {str(r["week_start"]): r["period"] for r in q("select week_start, period from dims.dim_week")} if start and weeks else {}
    ahead = [w for w in weeks if start and (period_of.get(w) or "9999") >= start]   # a week off the calendar is not taken for an actual
    ok = not held_finer(fact) or not ahead
    return {"check": "forecast periods at the grain they are held at", "ok": ok,
            "says": ("it is" if not held_finer(fact) else "every period sent is an actual period — it reads in a no member") if ok else
            f"{fact.replace('_', ' ')} is held at a grain finer than this load sends, and {len(ahead)} of its weeks from {ahead[0]} are "
            "forecast periods, which would read in a no member — a planner spreads it on the fact's page in the Fact library"}


def stamp() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")
