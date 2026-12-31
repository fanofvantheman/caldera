"""The distribution calculation's inputs as facts (`facts.store`): how the plan's inputs are cut into facts, put back
together for the calculation (`calc.inventory`), and changed by a planner in their own state.

A fact here is a unit someone owns and pulls as one:

    ["baseline", category, location]   the statistical baseline: cases by material and week, on the location that serves it
                                       (a fourth part, "direct": customers supplied straight from a plant)
    ["mix", category, location]        who takes it: each planning unit's share by period, of the baseline and of what is added
    ["uplift", category, location]     trade promotions' own: each promotion's rate on the baseline, by material and week
    ["layers", category, location]     demand planning's own: the adjustments to the baseline — a rate by material and week,
                                       and one rate for the whole category there (material and week "*")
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

ITEMS = {"g_base": ("baseline", "mix"), "g_promo": ("uplift",), "g_demand": ("layers",), "g_policy": ("service",), "g_routing": ("sourcing", "lead"), "pallet": ("ref",), "g_dist": ("capacity",)}      # the kinds of fact an object on the graph holds
# the calculated objects: the readings each holds in a state, and the objects each is worked from. This is the dependency
# graph a recalculation is carried out over — one asked of an object is resolved upstream through it. Pull never reaches them.
CALC = {"g_promo": {"holds": ("promos",), "from": ("g_base",)},      # what promotions add, worked from the baseline held
        "g_demand": {"holds": ("demand",), "from": ("g_base", "g_promo")},      # the baseline, what promotions add and the adjustments, put together
        "g_drp": {"holds": ("replen", "dc_demand"), "from": ("g_demand", "g_policy", "g_routing")},
        "g_goods": {"holds": ("network", "dc_stock", "plant_goods"), "from": ("g_drp",)},
        "g_dist": {"holds": ("distplan",), "from": ("g_drp", "pallet")}}      # also holds facts (ITEMS): its capacity is its owner's, its utilisation calculated
APART = ("proposal",)                           # facts of a person's own that the distribution calculation does not read: the purchases proposed on the material balance, whole
_WHOLE: dict[str, dict] = {}                      # inputs put back together, by the inputs' own name: they never change, so neither does this


def split(sc: dict) -> dict[str, list[list]]:
    """Cut the inputs as read (`inp`) and their naming (`cat`, `cls`, `upp`, `plants`) into facts: key → rows."""
    inp, cat, cls = sc["inp"], sc["cat"], sc["cls"]
    out: dict[str, list[list]] = defaultdict(list)
    # the demand side, from rows (location, direct, material, week, planning unit, period, baseline, total, promotions)
    B, P, O, mix = defaultdict(float), defaultdict(float), defaultdict(float), defaultdict(lambda: defaultdict(float))
    for node, direct, m, w, unit, period, b, c, p in sc["dem"]:
        g = (cat.get(m) or "", node, bool(direct))
        B[g + (m, w)] += b; P[g + (m, w)] += p; O[g + (m, w)] += c - b - p
        for layer, v in (("b", b), ("p", p), ("o", c - b - p)):
            mix[g][(layer, period, unit)] += v
    fk = lambda kind, g: key_of(kind, g[0], g[1], *(["direct"] if g[2] else []))
    for k, b in B.items():
        g, m, w = k[:3], k[3], k[4]
        out[fk("baseline", g)].append([m, w, b])
        out[fk("uplift", g)]; out[fk("layers", g)]          # held, empty or not, wherever there is a baseline
        for kind, v in (("uplift", P[k]), ("layers", O[k])):
            if abs(v) > 1e-9:
                out[fk(kind, g)].append([m, w, v / b, 0.0] if b else [m, w, 0.0, v])
    for g, d in mix.items():
        tot = defaultdict(float)
        for (layer, period, unit), v in d.items():
            tot[(layer, period)] += v
        out[fk("mix", g)] = [[layer, period, unit, v / tot[(layer, period)]] for (layer, period, unit), v in d.items() if abs(tot[(layer, period)]) > 1e-9 and v]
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
    sid0, sid = sid, st.name_of({"t": "inputs", "facts": st.inputs(sid)})      # a key in memory, never a write: what is calculated in a state does not change what it is worked from
    if sid in _WHOLE:
        return _WHOLE[sid]
    ins = st.inputs(sid0)
    inp = {"demand": {}, "direct": {}, "fill": {}, "sourcing": defaultdict(list), "sigma": {}, "lead": {}, "typed": {}, "kinds": {},
           "weeks": [], "period_of": {}, "fy_of": {}, "review_weeks": 1}
    sc = {"inp": inp, "cat": {}, "cls": {}, "upp": {}, "plants": {}, "cap": {}}
    base, up, lay, mix = {}, {}, {}, {}           # the demand side as held, by (category, location, direct)
    for key in ins:
        p, rows = parts_of(key), st.rows(sid0, key)
        kind = p[0]
        if kind in ("baseline", "uplift", "layers", "mix"):
            g = (p[1], p[2], len(p) > 3)
            if kind == "baseline":
                base[g] = {(m, w): b for m, w, b in rows}
            elif kind == "mix":
                mix[g] = rows
            else:
                (up if kind == "uplift" else lay)[g] = {(m, w): (r, a) for m, w, r, a in rows}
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
    # demand is composed, never held: the baseline, what promotions add to it (a rate on it), and the adjustments (a rate on
    # it by material and week, and one for the whole category at the location). `dside` keeps the three apart by period.
    comp, zero = {}, (0.0, 0.0)
    for g in set(base) | set(up) | set(lay):
        bs, u, l = base.get(g, {}), up.get(g, {}), lay.get(g, {})
        star = l.get(("*", "*"), zero)[0]
        tgt = inp["direct"] if g[2] else inp["demand"]
        for k in set(bs) | set(u) | set(l):
            if k == ("*", "*"):
                continue
            b = bs.get(k, 0.0); ur, ua = u.get(k, zero); lr, la = l.get(k, zero)
            pv, ov = b * ur + ua, b * (lr + star) + la
            tgt[(g[1], k[0], k[1])] = b + pv + ov
            per = inp["period_of"].get(k[1])
            if per:
                c = comp.setdefault((g, per), [0.0, 0.0, 0.0]); c[0] += b; c[1] += pv; c[2] += ov
    sc["dside"] = (comp, mix)
    if len(_WHOLE) > 12:
        _WHOLE.clear()
    _WHOLE[sid] = sc
    return sc


def keys_of(st: Store, sid: str, kinds: tuple, scope: str | None = None) -> list[str]:
    return [k for k in st.facts(sid) if parts_of(k)[0] in kinds and (scope is None or parts_of(k)[1] == scope)]


def _base_rows(st: Store, sid: str, key: str) -> list[list]:
    return st.get(st.get(st.base_of(st.facts(sid)[key]))["content"])["rows"]


def move_demand(st: Store, sid: str, category: str, pct: float, who: str) -> str:
    """Demand for a product category at `pct` percent of its baseline over what the committed adjustments already hold,
    everywhere it is held: demand planning's own adjustment, a rate on the baseline for the whole category at a location."""
    for key in keys_of(st, sid, ("layers",), category):
        base = _base_rows(st, sid, key)
        star = next((r for m, w, r, a in base if m == "*"), 0.0)
        rows = [x for x in base if x[0] != "*"] + ([["*", "*", star + pct / 100, 0.0]] if star + pct / 100 else [])
        sid = st.change(sid, key, rows, who, {"move": "pct", "pct": pct})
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
        if p[0] == "layers" and how.get("move") == "pct":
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


def between(st: Store, was: str, now: str) -> list[dict]:
    """The facts whose content differs between two states, each in its own measure: [{item, kind, scope, was, now, unit, mine}].
    A baseline in cases over the plan; an adjustment as its rate on the whole category; a service level; a capacity by
    resource. Anything else is said to differ, without a figure."""
    rows = lambda sid, k: st.rows(sid, k) if k in st.facts(sid) else []
    item = lambda kind: next((i for i, ks in ITEMS.items() if kind in ks), "")
    groups: dict = defaultdict(list)
    for k in st.differ(was, now):
        p = parts_of(k)
        if p[0] != "calculated":
            groups[(p[0], p[1] if p[0] in ("baseline", "mix", "uplift", "layers", "service") and len(p) > 1 else "")].append(k)
    out = []
    for (kind, scope), ks in sorted(groups.items()):
        e = {"item": item(kind), "kind": kind, "scope": scope, "was": None, "now": None, "unit": "",
             "mine": any(k in st.facts(now) and st.get(st.facts(now)[k])["local"] for k in ks)}      # whether `now` holds it as the person's own change
        if kind == "baseline":
            e.update(was=sum(r[2] for k in ks for r in rows(was, k)), now=sum(r[2] for k in ks for r in rows(now, k)), unit="cases")
        elif kind == "layers":
            star = lambda sid: next((r[2] for r in rows(sid, ks[0]) if r[0] == "*"), 0.0)
            if star(was) != star(now):
                e.update(was=star(was) * 100, now=star(now) * 100, unit="points")
        elif kind == "service":
            lvl = lambda sid: min((r[1] for r in rows(sid, ks[0])), default=None)
            e.update(was=lvl(was), now=lvl(now), unit="level")
        elif kind == "capacity":
            cap = lambda sid: {j: sum(c for k in ks for jj, c in rows(sid, k) if jj == j) for j in {r[0] for k in ks for r in rows(sid, k)}}
            a, b = cap(was), cap(now)
            out += [dict(e, scope=str(j), was=a.get(j), now=b.get(j), unit="capacity") for j in sorted(set(a) | set(b)) if a.get(j) != b.get(j)]
            continue
        out.append(e)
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
    keys = [k for k in set(st.facts(sid)) | set(st.facts(committed)) if (parts_of(k)[0] not in APART if kinds is None else parts_of(k)[0] in kinds)]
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
        moved = {parts_of(x)[0] for _, k in ks for x in st.since(sid, k)} - set(APART)
        reach = upstream(o)[1]
        calc[o] = {"at": max(st.get(st.facts(sid)[k])["at"] for _, k in ks),
                   "since": [i for i in reach if any(k in moved for k in ITEMS[i])] + (["other"] if moved - {k for i in ITEMS for k in ITEMS[i]} else []),
                   "rule": any(st.lineage(sid, k)["rule"] != rule for _, k in ks)}
    return held, calc
