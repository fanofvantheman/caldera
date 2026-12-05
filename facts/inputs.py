"""The distribution calculation's inputs as facts (`facts.store`): how the plan's inputs are cut into facts, put back
together for the calculation (`calc.inventory`), and changed by a planner in their own state.

A fact here is a unit someone owns and pulls as one:

    ["demand", category, location]     cases by material and week, on the location that serves it
    ["direct", category, plant]        the same, for customers supplied straight from a plant
    ["service", class]                 the fill rate of each material in a service class
    ["sourcing", location]             which plant supplies each material there, and its share
    ["variability", location]          how variable each material's demand is there
    ["capacity", location]             what the location can do in a week, by resource — logistics' own
    ["lead"]  ["review"]  ["typed"]  ["calendar"]  ["nodes"]      the rest of what the calculation reads, whole
    ["ref", "category" | "pallet" | "names"]                      what the readings are named and converted by

A change writes whole new versions of the facts it touches and records how they were made — "moved 10%", "level set to
97%" — so the intent is kept beside the result, and a further move is worked from the committed version, never compounded."""
from __future__ import annotations

from collections import defaultdict

from .store import Store, key_of, parts_of

ITEMS = {"g_demand": ("demand", "direct"), "g_policy": ("service",), "g_routing": ("sourcing", "lead"), "pallet": ("ref",), "g_dist": ("capacity",)}      # the kinds of fact an object on the graph holds
# the calculated objects: the readings each holds in a state, and the objects each is worked from. This is the dependency
# graph a recalculation is carried out over — one asked of an object is resolved upstream through it. Pull never reaches them.
CALC = {"g_drp": {"holds": ("replen", "dc_demand"), "from": ("g_demand", "g_policy", "g_routing")},
        "g_goods": {"holds": ("network", "dc_stock", "plant_goods"), "from": ("g_drp",)},
        "g_dist": {"holds": ("distplan",), "from": ("g_drp", "pallet")}}      # also holds facts (ITEMS): its capacity is its owner's, its utilisation calculated
_WHOLE: dict[str, dict] = {}                      # inputs put back together, by the inputs' own name: they never change, so neither does this


def split(sc: dict) -> dict[str, list[list]]:
    """Cut the inputs as read (`inp`) and their naming (`cat`, `cls`, `upp`, `plants`) into facts: key → rows."""
    inp, cat, cls = sc["inp"], sc["cat"], sc["cls"]
    out: dict[str, list[list]] = defaultdict(list)
    for (node, m, w), v in inp["demand"].items():
        out[key_of("demand", cat.get(m) or "", node)].append([m, w, v])
    for (plant, m, w), v in (inp.get("direct") or {}).items():
        out[key_of("direct", cat.get(m) or "", plant)].append([m, w, v])
    for m, f in inp["fill"].items():
        out[key_of("service", cls.get(m) or "")].append([m, f])
    for (node, m), ps in inp["sourcing"].items():
        out[key_of("sourcing", node)] += [[m, p, s] for p, s in ps]
    for (node, m), s in inp["sigma"].items():
        out[key_of("variability", node)].append([m, s])
    out[key_of("lead")] = [[a, b, n] for (a, b), n in inp["lead"].items()]
    out[key_of("review")] = [[inp["review_weeks"]]]
    out[key_of("typed")] = [[m, p, per, v] for (m, p, per), v in inp["typed"].items()]
    out[key_of("calendar")] = [[w, inp["period_of"][w], inp["fy_of"][inp["period_of"][w]]] for w in inp["weeks"]]
    out[key_of("nodes")] = [[n, k] for n, k in inp["kinds"].items()]
    out[key_of("ref", "category")] = [[m, c] for m, c in cat.items()]
    out[key_of("ref", "pallet")] = [[i, u] for i, u in sc["upp"].items()]
    out[key_of("ref", "names")] = [[n, name] for n, name in sc["plants"].items()]
    for node, caps in (sc.get("cap") or {}).items():
        out[key_of("capacity", node)] = [[j, float(c)] for j, c in enumerate(caps)]
    return dict(out)


def assemble(st: Store, sid: str) -> dict:
    """A state put back together as the calculation reads it: {"inp", "cat", "cls", "upp", "plants"}."""
    sid0, sid = sid, st.put({"t": "inputs", "facts": st.inputs(sid)})      # what is calculated in a state does not change what it is worked from
    if sid in _WHOLE:
        return _WHOLE[sid]
    ins = st.inputs(sid0)
    inp = {"demand": {}, "direct": {}, "fill": {}, "sourcing": defaultdict(list), "sigma": {}, "lead": {}, "typed": {}, "kinds": {},
           "weeks": [], "period_of": {}, "fy_of": {}, "review_weeks": 1}
    sc = {"inp": inp, "cat": {}, "cls": {}, "upp": {}, "plants": {}, "cap": {}}
    for key in ins:
        p, rows = parts_of(key), st.rows(sid0, key)
        kind = p[0]
        if kind == "demand":
            inp["demand"].update({(p[2], m, w): v for m, w, v in rows})
        elif kind == "direct":
            inp["direct"].update({(p[2], m, w): v for m, w, v in rows})
        elif kind == "service":
            inp["fill"].update({m: f for m, f in rows}); sc["cls"].update({m: p[1] for m, _ in rows})
        elif kind == "sourcing":
            for m, plant, share in rows:
                inp["sourcing"][(p[1], m)].append((plant, share))
        elif kind == "variability":
            inp["sigma"].update({(p[1], m): s for m, s in rows})
        elif kind == "lead":
            inp["lead"] = {(a, b): n for a, b, n in rows}
        elif kind == "review":
            inp["review_weeks"] = rows[0][0] if rows else 1
        elif kind == "typed":
            inp["typed"] = {(m, pl, per): v for m, pl, per, v in rows}
        elif kind == "calendar":
            inp["weeks"] = [w for w, _, _ in rows]; inp["period_of"] = {w: per for w, per, _ in rows}; inp["fy_of"] = {per: fy for _, per, fy in rows}
        elif kind == "nodes":
            inp["kinds"] = {n: k for n, k in rows}
        elif kind == "capacity":
            sc["cap"][p[1]] = [c for _, c in sorted(rows)]
        elif kind == "ref":
            sc[{"category": "cat", "pallet": "upp", "names": "plants"}[p[1]]] = {a: b for a, b in rows}
    inp["sourcing"] = dict(inp["sourcing"])
    if len(_WHOLE) > 12:
        _WHOLE.clear()
    _WHOLE[sid] = sc
    return sc


def keys_of(st: Store, sid: str, kinds: tuple, scope: str | None = None) -> list[str]:
    return [k for k in st.facts(sid) if parts_of(k)[0] in kinds and (scope is None or parts_of(k)[1] == scope)]


def _base_rows(st: Store, sid: str, key: str) -> list[list]:
    return st.get(st.get(st.base_of(st.facts(sid)[key]))["content"])["rows"]


def move_demand(st: Store, sid: str, category: str, pct: float, who: str) -> str:
    """Demand for a product category at `pct` percent over the committed version it stands on, everywhere it is held."""
    for key in keys_of(st, sid, ("demand", "direct"), category):
        sid = st.change(sid, key, [[m, w, v * (1 + pct / 100)] for m, w, v in _base_rows(st, sid, key)], who, {"move": "pct", "pct": pct})
    return sid


def set_service(st: Store, sid: str, cls: str, level: float | None, who: str) -> str:
    """A service class's fill rate set to `level` (None: as the committed version has it)."""
    for key in keys_of(st, sid, ("service",), cls):
        base = _base_rows(st, sid, key)
        sid = st.change(sid, key, base if level is None else [[m, level] for m, _ in base], who, {"move": "level", "level": level})
    return sid


def move_capacity(st: Store, sid: str, resource: int, pct: float, who: str) -> str:
    """What every location can do of one resource at `pct` percent over the committed version it stands on. A location's
    other resources keep whatever the person has already moved them to."""
    for key in keys_of(st, sid, ("capacity",)):
        v = st.get(st.facts(sid)[key])
        pcts = {int(j): float(x) for j, x in ((v["how"].get("pcts") or {}) if v["local"] else {}).items()}
        pcts[int(resource)] = pct
        pcts = {j: x for j, x in pcts.items() if x}
        sid = st.change(sid, key, [[j, c * (1 + pcts.get(j, 0.0) / 100)] for j, c in _base_rows(st, sid, key)], who, {"move": "capacity", "pcts": {str(j): x for j, x in pcts.items()}})
    return sid


def moves(st: Store, sid: str) -> dict:
    """What a planner has moved in a state, read from how their own versions were made: {"demand": {category: pct}, "service": {class: level}}."""
    out = {"demand": {}, "service": {}, "capacity": {}}
    for key in st.changed(sid):
        p, how = parts_of(key), st.get(st.facts(sid)[key])["how"]
        if p[0] in ("demand", "direct") and how.get("move") == "pct":
            out["demand"][p[1]] = how["pct"]
        elif p[0] == "service" and how.get("move") == "level":
            out["service"][p[1]] = how["level"]
        elif p[0] == "capacity" and how.get("move") == "capacity":
            out["capacity"].update(how.get("pcts") or {})
    return out


def standing(st: Store, sid: str, committed: str) -> dict:
    """For each object on the graph that holds facts: when the committed versions its facts stand on were made, and whether
    the committed plan has since moved on from any of them."""
    behind = set(st.behind(sid, committed))
    out = {}
    for item, kinds in ITEMS.items():
        ks = keys_of(st, sid, kinds)
        out[item] = {"at": max((st.get(st.base_of(st.facts(sid)[k]))["at"] for k in ks), default=""), "behind": any(k in behind for k in ks) or any(parts_of(k)[0] in kinds for k in behind),
                     "changed": any(st.get(st.facts(sid)[k])["local"] for k in ks)}
    return out


# ---- the dependency graph, and what is carried out over it
def upstream(obj: str) -> tuple[list[str], list[str]]:
    """What an object is worked from, followed all the way up: (the calculated objects, itself included and in the order
    they are worked; the objects holding facts)."""
    calc, held = [], []

    def go(o):
        if o in CALC:
            for d in CALC[o]["from"]:
                go(d)
            if o not in calc:
                calc.append(o)
        if o in ITEMS and o not in held:
            held.append(o)
    go(obj)
    return calc, held


def _ckey(reading: str) -> str:
    return key_of("calculated", reading)


def pull(st: Store, sid: str, committed: str, obj: str, who: str) -> str:
    """A pull asked of an object holding facts ("all": every one): its facts as the committed plan now has them. A
    calculated object is never pulled — it is worked again (`work`) from the state it is in."""
    if obj in CALC:
        raise ValueError(f"{obj} is calculated: it is worked again, not pulled")
    kinds = None if obj == "all" else ITEMS[obj]
    keys = [k for k in set(st.facts(sid)) | set(st.facts(committed)) if kinds is None or parts_of(k)[0] in kinds]
    return st.pull(sid, committed, keys, who)


def work(st: Store, sid: str, objs: list[str], readings: dict, who: str, rule: str, scope, alone: bool = False) -> str:
    """Place in the state the calculated objects `objs` as `readings` — the calculation run on this state's own inputs — has
    them. The caller says which objects: one asked for is worked with everything calculated upstream of it."""
    todo = []
    for o in objs:
        todo += [c for c in ([o] if alone else upstream(o)[0]) if c not in todo]
    res = {_ckey(r): [[readings[r]]] for o in todo for r in CALC[o]["holds"] if r in readings}
    return st.derive(sid, res, who, rule, scope, "recalculate") if res else sid


def worked(st: Store, sid: str, rule: str, scope) -> tuple[dict, dict]:
    """What a state holds calculated, over this scope: (reading → as it was last worked; object → how it stands — when it
    was worked, the objects whose facts have changed in this state since, whether the calculation itself has changed)."""
    held, calc = {}, {}
    for o, c in CALC.items():
        ks = [(r, _ckey(r)) for r in c["holds"] if _ckey(r) in st.facts(sid)]
        ks = [(r, k) for r, k in ks if st.lineage(sid, k)["scope"] == scope]
        if not ks:
            continue
        for r, k in ks:
            held[r] = st.rows(sid, k)[0][0]
        moved = {parts_of(x)[0] for _, k in ks for x in st.since(sid, k)}
        reach = upstream(o)[1]
        calc[o] = {"at": max(st.get(st.facts(sid)[k])["at"] for _, k in ks),
                   "since": [i for i in reach if any(k in moved for k in ITEMS[i])] + (["other"] if moved - {k for i in ITEMS for k in ITEMS[i]} else []),
                   "rule": any(st.lineage(sid, k)["rule"] != rule for _, k in ks)}
    return held, calc
