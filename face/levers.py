"""The review of a question read as the lever table (ambiguity #438): for the plan asked on (accept) and for each response, every
figure the build's own, for a script's responses as for a model's.

  worked(p, demand)   a plan's balance, at demand as planned or a share above or below it (#438 (g)), and — as planned — its
                      gaps (`face/gaps.of_plan` over the balance, in the IBP plan its copies were taken from, #438 (a)); held in
                      memory by the state of the plan, its History, so a review opens a second time at once (#438 (j))
  table(r, ...)       the lever table — a row for accept and one for each response (#438 (c)) — what each leaves to be bought
                      and whose (#438 (d)), what each disturbs (#438 (e)), when each must be pulled (#438 (f))

  whole(gz, ...)      across every material a case lost is counted once (#446 (a)): for a product, a customer, a plant and a
                      period the most cases any one material's shortage costs it; write-offs, stock above cover and freight
                      each its own material's — not the plan worked again
  bought(...)         an option read once what it leaves is bought: no material and plant on *What an option leaves to be
                      bought* shorter than in the row measured from (#446 (b))
  storage(p)          the positions a plan's own balance takes at each plant, by class and period (#446 (d))
  acts_of(steps)      the acts an option pulls, read from its steps by their kind (#446 (e))

Nothing here is kept: a question's record is not changed after it ends (#428). Tonnes are never added across materials."""
from __future__ import annotations

import re
import threading
from collections import OrderedDict

from chassis.warehouse import q

from . import gaps as GA
from . import plan_acts as PA
from . import purchasing_plan as W

PLANNED, NOT_PLANNED = "planned in the option", "not planned"     # how what an option leaves to another role stands (#449 (e))
DEMANDS = (("planned", "as planned"), ("above", "above plan"), ("below", "below plan"))
FILES = ("receipts.csv", "transfers.csv", "bills.csv", "allocation.csv", "sources.csv", "estimates.csv", "planned.csv")
KIND_SAID = {"bills.csv": "bills held in use", "transfers.csv": "transfers", "receipts.csv": "purchases planned", "sources.csv": "sources kept",
             "allocation.csv": "allocation lines", "estimates.csv": "expected supply", "planned.csv": "requirement adjusted"}
_NOT_COMPARED = {"entered_by", "entered_at", "reason", "note", "adjusted_reason"}
_CACHE: "OrderedDict[tuple, dict]" = OrderedDict()
_HELD = 96                                              # plan states held at once; the oldest goes first
_LOCK = threading.Lock()
_REFUSED = re.compile(r"prepared by (?P<role>.+?)(?: at (?P<plant>[A-Za-z0-9_]+))? —")


def share(agent: str | None) -> float:
    """The share demand is read either side of plan at: the business's, on its agent's row (#438 (g)); none where none is held."""
    try:
        r = q("select demand_share from dims.agent where principal = ?", agent or "")
    except Exception:                                   # noqa: BLE001 — a warehouse before the column
        return 0.0
    return float(r[0]["demand_share"] or 0.0) if r else 0.0


def _state(p: dict) -> tuple:
    """A plan's state: its History as it stands — every write to a plan of one's own is a step of it (#430 (c))."""
    return tuple(st["id"] for st in W.history(p["id"])["steps"])


def source(p: dict) -> str | None:
    """The IBP plan a plan's copies were taken from — the one most of its plants' consumption copies name."""
    n: dict = {}
    for c in (W.reads_of(p).get("consumption") or {}).values():
        if c and c.get("source"):
            n[c["source"]] = n.get(c["source"], 0) + 1
    return max(n, key=lambda k: (n[k], k)) if n else None


def worked(p: dict, demand: str = "planned", at: float = 0.0, money: bool = True) -> dict:
    """{rows, gaps}: the plan's balance at the demand asked — as planned, or `at` above or below in every period — and, as
    planned and where money is asked, its gaps; held by the plan's state."""
    factor = 1.0 + at if demand == "above" else 1.0 - at if demand == "below" else 1.0
    st = _state(p)
    key = (p["id"], st, round(factor, 6))
    with _LOCK:
        got = _CACHE.get(key)
        if got is not None:
            _CACHE.move_to_end(key)
    if got is None:
        got = {"rows": W.balance(p, factor), "gaps": None}
    if money and factor == 1.0 and got["gaps"] is None and got["rows"]:
        v = source(p)
        got = {**got, "gaps": GA.of_plan(v, got["rows"], p) if v else None}
    with _LOCK:
        _CACHE[key] = got
        while len(_CACHE) > _HELD:
            _CACHE.popitem(last=False)
    return got


def shortfall(rows: list[dict]) -> dict[tuple, dict[str, float]]:
    """(material, plant) → period → tonnes short: the closing below nothing, as the profile reads it."""
    out: dict = {}
    for r in rows or []:
        out.setdefault((r["input_code"], r["plant_code"]), {})[r["period"]] = max(0.0, -float(r.get("closing_quantity") or 0.0))
    return out


def first_short(sf: dict, pair: tuple) -> str | None:
    return min((per for per, x in (sf.get(pair) or {}).items() if x > 0.5), default=None)


def against(gz: dict | None, material: str, plant: str, measure: str) -> float | None:
    """A plan's gaps at a material and plant in one measure, every kind of gap there taken together."""
    if not gz:
        return None
    return float(sum((g["total"] or {}).get(measure, 0) for g in gz["gaps"] if g["material"] == material and g["plant"] == plant and not g.get("gone")))


_READ: dict = {}


def _read(key: tuple, fn):
    """A reading of the warehouse held for a minute: a review reads the same registers for every option it draws."""
    import time
    k = (*key, int(time.time() // 60))
    with _LOCK:
        if k in _READ:
            return _READ[k]
    v = fn()
    with _LOCK:
        for old in [x for x in _READ if x[-1] != k[-1]]:
            _READ.pop(old, None)
        _READ[k] = v
    return v


def whole(gz: dict | None, measure: str, material: str | None = None, plant: str | None = None) -> float | None:
    """A plan's gaps in one measure across every material (or plant) chosen, a case lost counted once (#446 (a)): for a product,
    a customer, a plant and a period, the most cases any one material's shortage costs it, at the profit those cases carry;
    write-offs, stock held above cover and the freight on transfers added, each its own material's. One material at one plant
    is the local reading (`against`)."""
    if not gz:
        return None
    if material and plant:
        return against(gz, material, plant, measure)
    keep = lambda m, pl: (not material or m == material) and (not plant or pl == plant)
    tot = float(sum((g["total"] or {}).get(measure, 0) for g in gz["gaps"] if not g.get("gone") and keep(g["material"], g["plant"])))
    dd = _read(("definitions", gz.get("version")), lambda: GA.definitions(gz.get("version")))
    defs, amounts = dd["defs"], dd["amounts"]
    each, best = 0.0, {}
    for d in gz.get("detail") or []:
        if d.get("kind") != "short" or not keep(d["input_code"], d["plant_code"]):
            continue
        got, _ = GA.counted(defs, amounts, GA.parts_of(d, amounts))
        x = float(got.get(measure, 0.0))
        each += x
        k = (d.get("material_code"), d.get("account_code"), d["plant_code"], d["period"])
        c = float(d.get("quantity") or 0.0)
        if k not in best or c > best[k][0]:
            best[k] = (c, x)
    return tot - each + sum(x for _, x in best.values())


def bought(p: dict, rows: list[dict], base_rows: list[dict], pairs: set) -> dict | None:
    """An option's gaps once what it leaves is bought (#446 (b)): at each material and plant it leaves to be bought, no period
    shorter than in the row measured from — read from its own balance, nothing worked again but the gaps. Held by its state."""
    v = source(p)
    if not v or not rows:
        return None
    key = (p["id"], _state(p), "bought", tuple(sorted(pairs)), id(base_rows))
    with _LOCK:
        got = _CACHE.get(key)
    if got is not None:
        return got
    base = {(r["input_code"], r["plant_code"], r["period"]): r for r in base_rows or []}
    out = []
    for r in rows:
        if (r["input_code"], r["plant_code"]) in pairs:
            b = base.get((r["input_code"], r["plant_code"], r["period"])) or {}
            r = dict(r)
            for f in ("closing_quantity", "opening_quantity"):
                floor = min(0.0, float(b.get(f) or 0.0))
                if float(r.get(f) or 0.0) < floor:
                    r[f] = floor
        out.append(r)
    got = GA.of_plan(v, out, p)
    with _LOCK:
        _CACHE[key] = got
        while len(_CACHE) > _HELD:
            _CACHE.popitem(last=False)
    return got


def periods_changed(ds: list[dict], plan_periods: list[str]) -> list[str]:
    """The periods an option changes (#446 (g)): a bill held counts every plan period from its first to its last; a transfer,
    a purchase, an allocation line and a requirement their own period."""
    out = set()
    for d in ds:
        r = d["row"]
        if d["file"] == "bills.csv":
            lo, hi = r.get("from_period") or "", r.get("to_period") or "9999"
            out |= {x for x in plan_periods if lo <= x <= hi}
        elif r.get("period"):
            out.add(r["period"])
    return sorted(out)


# the acts an option pulls, by the kind of its steps (#446 (e)): read from what changed, never from what the agent said
def acts_of(p: dict, steps: list[dict]) -> list[str]:
    reg = W.register_sources()
    out = []
    for st in steps:
        for c in st.get("changes") or []:
            f = c.get("file")
            if f == "bills.csv":
                out.append("alternate_bill")
            elif f == "transfers.csv":
                out.append("transfer_in")
            elif f == "allocation.csv":
                out.append("shares")
            elif f == "receipts.csv":
                row = c.get("after") or c.get("before") or {}
                row = dict(zip(W.KEYS.get(f, []), c.get("key") or [])) | (row if isinstance(row, dict) else {})
                out.append("call_off" if W._receipt_fact(row, reg) == "purchases_under_contract" else "buy")
    return list(dict.fromkeys(out))


def made_good(rows: list[dict]) -> dict[tuple, dict]:
    """A plan's balance with every shortage made good as it falls (#448 (c)), for storage: (material, plant, period) → {peak,
    short} in the material's unit. Stock below nothing at the start is no stock; in each period the amount by which the balance
    falls further below nothing is a receipt of that period, counted at the peak as a purchase is; nothing made good is taken
    back when a later purchase arrives. `short` is the part of the peak that is what the plan is short of: the peak made good
    less the peak with stock below nothing counted as none."""
    by: dict = {}
    for r in rows or []:
        by.setdefault((r["input_code"], r["plant_code"]), []).append(r)
    out: dict = {}
    f = lambda r, k: float(r.get(k) or 0.0)
    for (m, pl), rs in by.items():
        lift, last = 0.0, None                      # what is made good so far, carried with the balance
        for r in sorted(rs, key=lambda r: r["period"]):
            o, c = f(r, "opening_quantity"), f(r, "closing_quantity")
            if last is None or abs(o - last) > 0.5:     # not carried from the period before: below nothing is no stock
                lift = max(0.0, -o)
            arrives = f(r, "transit_quantity") + f(r, "purchase_quantity") + f(r, "transfer_in_quantity")
            got = max(0.0, -(c + lift))                 # this period's fall below nothing, received in it
            peak = o + lift + arrives + got
            out[(m, pl, r["period"])] = {"peak": peak, "short": peak - (max(0.0, o) + arrives)}
            lift += got
            last = c
    return out


def storage(p: dict) -> list[dict]:
    """The positions a plan's own balance takes (#446 (d)): a row a plant it carries, storage class and period — the key
    materials it carries from its own balance at the period's peak as the storage model reads it (opening, in transit,
    purchases and transfers in), with every shortage made good as it falls (#448 (c)), through the positions a unit takes;
    finished goods and every material it does not carry as they stand in the main plan its copies came from, where stock
    below nothing is no stock (#448 (d)). Read against the own tier, the working limit, the overflow tier and its rate, as the
    Storage page reads the main plan. `short`: the positions that are what the plan is short of."""
    v = source(p)
    if not v:
        return []
    try:
        attr = _read(("storage_attr",), lambda: {a["item_code"]: a for a in q("select item_code, storage_class, units_per_pallet from dims.ref_storage_attribute where item_kind = 'input'")})
        main = _read(("storage_load", v), lambda: q("select * from plan.storage_load where version_id = ? order by node_code, storage_class, period", v))
        stock = _read(("material_stock", v), lambda: q("select input_code, plant_code, period, opening_quantity, transit_quantity, purchase_quantity, transfer_in_quantity from plan.material_stock where version_id = ?", v))
    except Exception:                                   # noqa: BLE001 — a warehouse before the storage model
        return []
    carried = {(k["input_code"], k["plant_code"]) for k in W.structures(p, "dims.ref_key_material") if k["plant_code"] in p["plants"]}
    peak = lambda r: max(0.0, float(r.get("opening_quantity") or 0.0)) + sum(float(r.get(f) or 0.0) for f in ("transit_quantity", "purchase_quantity", "transfer_in_quantity"))
    main_rm: dict = {}                                  # the main plan's key materials, the part this plan replaces — as the model reads them
    for r in stock:
        a = attr.get(r["input_code"])
        if a and (r["input_code"], r["plant_code"]) in carried and a["units_per_pallet"]:
            k = (r["plant_code"], a["storage_class"], r["period"])
            main_rm[k] = main_rm.get(k, 0.0) + peak(r) / float(a["units_per_pallet"])
    own_rm: dict = {}
    short_rm: dict = {}
    for (m, pl, per), x in made_good(worked(p, money=False)["rows"]).items():
        a = attr.get(m)
        if a and (m, pl) in carried and a["units_per_pallet"]:
            k = (pl, a["storage_class"], per)
            own_rm[k] = own_rm.get(k, 0.0) + x["peak"] / float(a["units_per_pallet"])
            short_rm[k] = short_rm.get(k, 0.0) + x["short"] / float(a["units_per_pallet"])
    out = []
    for r in main:
        if r["node_code"] not in p["plants"]:
            continue
        k = (r["node_code"], r["storage_class"], r["period"])
        pk = float(r["peak_pallets"] or 0.0) - main_rm.get(k, 0.0) + own_rm.get(k, 0.0)
        own, over = r["own_pallets"], r["overflow_pallets"]
        over_own = max(0.0, pk - float(own or 0.0))
        out.append({"plant": r["node_code"], "class": r["storage_class"], "period": r["period"], "peak": pk, "main_peak": float(r["peak_pallets"] or 0.0),
                    "short": short_rm.get(k, 0.0),
                    "own": own, "working": r["working_pallets"], "overflow": over, "rate": r["overflow_rate"],
                    "over_own": over_own if own is not None else None,
                    "beyond": max(0.0, pk - float(own or 0.0) - float(over or 0.0)) if own is not None else None,
                    "cost": over_own * float(r["overflow_rate"] or 0.0) * float(r["weeks"] or 0.0) if own is not None else None})
    return out


def storage_rows(p: dict, words: str, key: str, base: list[dict] | None = None) -> list[dict]:
    """*Storage an option takes* (#446 (d)): a row a plant and class — positions at the peak, its period, the own tier, over it
    by, the first period over, beyond the overflow tier by, and what the overflow costs over the plan beyond the row measured
    from (`base`, its storage)."""
    by: dict = {}
    for r in storage(p):
        by.setdefault((r["plant"], r["class"]), []).append(r)
    was: dict = {}
    for r in base or []:
        was[(r["plant"], r["class"])] = was.get((r["plant"], r["class"]), 0.0) + float(r["cost"] or 0.0)
    out = []
    for (pl, cl), rs in sorted(by.items()):
        top = max(rs, key=lambda r: r["peak"])
        cost = sum(float(r["cost"] or 0.0) for r in rs)
        out.append({"key": key, "response": words, "plant": pl, "class": cl, "peak": top["peak"], "peak_period": top["period"], "own": top["own"], "short": top.get("short") or 0.0,
                    "over_own": top["over_own"], "first_over": next((r["period"] for r in sorted(rs, key=lambda r: r["period"]) if (r["over_own"] or 0) > 0.5), None),
                    "beyond": max((r["beyond"] or 0.0) for r in rs) if top["own"] is not None else None,
                    "cost": cost, "cost_over": cost - was.get((pl, cl), 0.0) if base is not None else None})
    return out


def by_period(gz: dict | None, material: str, plant: str, measure: str) -> dict[str, float] | None:
    """A plan's gaps at a material and plant in one measure, period by period."""
    if not gz:
        return None
    out = {per: 0.0 for per in gz["periods"]}
    for g in gz["gaps"]:
        if g["material"] == material and g["plant"] == plant:
            for i, per in enumerate(gz["periods"]):
                out[per] += float((g["by"] or {}).get(measure, [0] * len(gz["periods"]))[i] or 0)
    return out


# ── a response against the plan asked on: its rows, the facts and places they are of, who owns them ───────────────────────

def _norm(v) -> str:
    try:
        return f"{float(v):.6g}"
    except (TypeError, ValueError):
        return str(v or "")


def diff(b: dict, p: dict) -> list[dict]:
    """Every row a response holds differently from the plan asked on, file by file: {file, key, row} — the response's row, or
    the plan's where the response took it away."""
    out = []
    for f in FILES:
        keys = W.KEYS[f]
        mine = {tuple(r.get(k) or "" for k in keys): r for r in W._read_csv(W._plans_dir() / b["id"] / f)}
        theirs = {tuple(r.get(k) or "" for k in keys): r for r in W._read_csv(W._plans_dir() / p["id"] / f)}
        for k in sorted(set(mine) | set(theirs)):
            a, t = mine.get(k), theirs.get(k)
            if a and t and all(_norm(a.get(c)) == _norm(t.get(c)) for c in set(a) | set(t) if c not in _NOT_COMPARED):
                continue
            out.append({"file": f, "key": k, "row": a or t, "gone": a is None})
    return out


def _places(d: dict) -> list[str]:
    r = d["row"]
    if d["file"] == "transfers.csv":
        return [x for x in (r.get("to_plant"), r.get("from_plant")) if x]
    if d["file"] == "sources.csv":
        return [x for x in re.split(r"[;,]", str(r.get("plants") or "")) if x]
    return [r["plant_code"]] if r.get("plant_code") else [""]


def _facts(d: dict, reg: dict) -> tuple[str, ...]:
    r = d["row"]
    if d["file"] == "receipts.csv":
        return (W._receipt_fact(r, reg),)
    if d["file"] == "sources.csv":
        return ("purchases_open_market" if (r.get("kind") or "") == "market" else "purchases_under_contract",)
    return W.KEPT_FACT.get(d["file"], ())


def _owners(fact: str, place: str) -> list[dict]:
    """The roles owning a fact at a place, with the people holding each (agents left out)."""
    return _read(("owners", fact, place or ""), lambda: _owners_now(fact, place))


def _owners_now(fact: str, place: str) -> list[dict]:
    try:
        return q("""select r.role_no, r.role_name, string_agg(distinct a.person, ', ' order by a.person) filter (where a.person not in (select principal from dims.agent)) as people
                    from dims.fact_owner o join dims.planning_role r on r.type_code = o.type_code and r.live and (r.site is null or r.site = ?)
                    left join dims.planning_assignment a on a.role_no = r.role_no and a.live
                    where o.fact = ? and o.process = 'ibp' group by 1, 2 order by 1""", place or "", fact)
    except Exception:                                   # noqa: BLE001 — a warehouse before the owners
        return []


def _role_at(type_name: str, place: str) -> dict:
    """The role of a type, by its name, at a place (or held centrally), with the people holding it (agents left out)."""
    try:
        r = q("""select r.role_no, r.role_name, string_agg(distinct a.person, ', ' order by a.person) filter (where a.person not in (select principal from dims.agent)) as people
                 from dims.planning_role r join dims.planning_role_type t on t.type_code = r.type_code
                 left join dims.planning_assignment a on a.role_no = r.role_no and a.live
                 where r.live and t.type_name = ? and (r.site is null or r.site = ?) group by r.role_no, r.role_name, r.site order by r.site nulls last limit 1""", type_name, place or "")
    except Exception:                                   # noqa: BLE001
        return {}
    return r[0] if r else {}


def _held(who: str) -> set[str]:
    return {r["role_no"] for r in q("select role_no from dims.planning_assignment where person = ? and live", who)}


def _calendar(p: dict) -> list[str]:
    return sorted({r["period"] for r in W.structures(p, "dims.dim_period")})


def _pulled(d: dict, lead: dict, cal: list[str]) -> str | None:
    """The period a differing row must be acted on by: a purchase's period less its source's lead time, a transfer's period, a
    bill's first period, an allocation line's or a requirement's period; a source kept or an estimate has none."""
    r = d["row"]
    f = d["file"]
    if f == "receipts.csv":
        per, n = r.get("period") or "", int(float(lead.get(r.get("source_code") or "") or 0))
        return cal[max(0, cal.index(per) - n)] if per in cal else per or None
    if f == "bills.csv":
        return r.get("from_period") or None
    if f in ("transfers.csv", "allocation.csv", "planned.csv"):
        return r.get("period") or None
    return None


# ── the table ────────────────────────────────────────────────────────────────────────────────────────────────────────────

MEASURED = (("asked", "before you asked"), ("ref", "vs reference point"), ("push", "vs last push"))


def points(r: dict) -> dict:
    """The points a question's options may be measured from (#444 (j)): the plan as it stood when asked — its point, or for a
    question asked before points were kept the plan as it stands (#444 (m)); the reference point in force; the last push —
    the last two where there is one. {key: (state or None, words)}."""
    from . import history as H
    own = W.plan(r["plan"]) if r.get("own_there") else None
    out = {"asked": (r.get("point"), "before you asked" if r.get("point") else "your plan as it stands")}
    if own and W.history(own["id"]).get("chain"):
        c = W.chain(own["id"], own)
        head = c.st.ref(c.head)
        ref = H.reference(c, head, {"kind": "none"}) if head else {"kind": "none"}
        if ref.get("kind") == "ref":
            out["ref"] = (ref["id"], f"vs reference point — {ref['name']}")
        last = c.st.ref(c.closed)
        if last:
            out["push"] = (last, "vs last push")
    return out


def table(r: dict, material: str, plant: str, measure: str, about: tuple, demand: str = "planned", who: str | None = None, frm: str = "asked") -> dict:
    """The lever table of a question (#438 (c)), with what each response leaves to be bought (d) and what it disturbs (e). `about`:
    the material and plant the question is most about — its first period short is read there; `material`, `plant`, `measure`:
    the review's filters, which the figure against accept is read in. Money only once the run has ended (#438 (j))."""
    from . import agent as A
    from . import supply_requests as SR
    who = who or r["asked_by"]
    money = not r.get("running")
    at = share(r.get("agent"))
    own = W.plan(r["plan"]) if r.get("own_there") else None
    made = r.get("made") or {}
    if not made:                                        # a question with no branch left works none of it (#438 (j))
        return {"rows": [], "left": [], "disturbs": [], "storage": [], "share": at, "close": own["actuals_to"] if own else None}
    reg = W.register_sources()
    srcs = SR._sources()
    held = _held(who)
    script = {x["name"]: x for x in ((A.script() or {}).get("responses") or [])} if (r.get("answered_by") or "script") == "script" else {}
    pts = points(r)
    frm = frm if frm in pts else "asked"
    asked_p = W.as_at(own, r.get("point")) if own else None      # the plan as it stood when asked (#444 (h), (j))
    base_p = W.as_at(own, pts[frm][0]) if own and frm != "asked" else asked_p
    base = worked(base_p, demand, at, money) if base_p else None
    base_sf = shortfall(base["rows"]) if base else {}
    base_money = whole(base["gaps"], measure, material, plant) if base and money else None      # every material: a case once (#446 (a))
    plan_periods = [x["period"] for x in W.periods(own)["periods"] if not x["actual"]] if own else []
    base_store = storage(base_p) if base_p and money else None
    base_health = health(base_p) if base_p and money else None      # health by fact, each fact by its own test (#447)
    cal = _calendar(own) if own else []
    close = own["actuals_to"] if own else None
    rec = r.get("recommended") or {}
    if not rec:                                         # before the recommendation was a field: the word in a response's line
        rec = {"response": next((x["response"] for x in r["lines"] if str(x.get("line") or "").lstrip().lower().startswith("recommended")), None)}
    rows, left, disturbs, store = [], [], [], []
    def plain(p_: dict, words: str, key: str) -> dict:
        w_ = worked(p_, demand, at, money) if p_ is not base_p else base
        m_ = whole(w_["gaps"], measure, material, plant) if money else None
        if money:
            store.extend(storage_rows(p_, words, key, base_store))
        a_ = (m_ - base_money) if m_ is not None and base_money is not None else None
        hz = against_health(health(p_), base_health) if money else []
        return {"health": hz, "quick": quick(hz) if p_ is base_p else option_quick(hz), "base": p_ is base_p, "key": key, "response": words, "accept": True, "recommended": key == "asked" and rec.get("response") == "accept",
                "levers": "", "first_short": first_short(shortfall(w_["rows"]), about), "pulled": None, "too_late": False,
                "against": a_, "bought": a_, "to_buy": None, "to_buy_planned": None, "to_buy_unplanned": None, "no_price": 0, "acts": [],
                "n_left": 0, "n_owners": 0, "n_rows": len(diff(p_, base_p)) if p_ is not base_p else 0, "n_steps": 0, "in_step": None, "branch": None}
    if own:                                             # Before you asked, then My plan as it stands, a row of its own (#444 (j))
        rows.append(plain(asked_p, "Before you asked" if r.get("point") else "My plan as it stands", "asked"))      # a question asked before points were kept reads as it did (#444 (m))
        if r.get("point"):
            rows.append(plain(own, "My plan as it stands", "now"))
    lines_by: dict = {}                                 # a response is known by its branch, not its name (#439 (g))
    for x in r["lines"]:
        lines_by.setdefault(x.get("plan") or x["response"], []).append(x)
    restated = r.get("restated") or {}
    for key_, lines in lines_by.items():
        pid = next((x["plan"] for x in lines if x.get("plan")), None)
        b = made.get(pid) if pid else None
        resp = (restated.get(pid) or {}).get("name") or lines[0]["response"]
        refused = [x for x in lines if not x["ok"] and _REFUSED.search(x.get("says") or "")]
        if not b:
            continue
        w = worked(b, demand, at, money)
        sf = shortfall(w["rows"])
        ds = diff(b, asked_p) if own else []
        lead = {k: v.get("lead_periods") for k, v in srcs.items()}
        lead.update({s["contract_code"]: s.get("lead_periods") for s in W.own_sources(b["id"])})
        pulled = min((x for x in (_pulled(d, lead, cal) for d in ds) if x), default=None)
        # (d) what it leaves to be bought: wherever its balance is short and the plan asked on is not, or is shorter
        mine_left = []
        for pair, per in sorted(sf.items()):
            worst = max(per.values() or [0.0])
            was = max((base_sf.get(pair) or {}).values() or [0.0])
            if worst > 0.5 and worst > was + 0.5:
                at_worst = max(per, key=lambda k: per[k])
                row = next((x for x in w["rows"] if (x["input_code"], x["plant_code"]) == pair and x["period"] == at_worst), {})
                price = row.get("purchase_price")
                owner = (_owners("purchases_open_market", pair[1]) or [{}])[0]
                mine_left.append({"key": b["id"], "response": resp, "kind": "short", "how": NOT_PLANNED, "fact": W.PIECE_SAID["purchases_open_market"], "qty": worst,
                                  "mine": PA.whose(b, "purchases_open_market", pair[1])["mine"],
                                  "material": pair[0], "plant": pair[1], "worst": worst, "from": first_short(sf, pair),
                                  "was": was, "price": float(price) if price not in (None, "") else None,
                                  "value": worst * float(price) if price not in (None, "") else None,
                                  "sources": sum(1 for s in srcs.values() if s["input_code"] == pair[0] and pair[1] in re.split(r"[;,]", str(s.get("plants") or ""))),
                                  "role": owner.get("role_name"), "role_no": owner.get("role_no"), "people": owner.get("people")})
        for x in refused:                               # an act refused to the agent as another role's: that role needs to finish it
            m = _REFUSED.search(x["says"])
            o = _role_at(m.group("role"), m.group("plant") or "")
            mine_left.append({"key": b["id"], "response": resp, "kind": "refused", "how": "refused to the agent", "fact": "", "qty": None, "mine": False,
                              "material": "", "plant": m.group("plant") or "", "worst": None, "from": None, "was": None,
                              "price": None, "value": None, "sources": None, "role": o.get("role_name") or m.group("role"), "role_no": o.get("role_no"),
                              "people": o.get("people"), "step": x.get("step") or ""})
        # what it planned on another role's fact (#449 (e)): a row a fact, a material and a plant, with whose it is to push
        prices = {k: v.get("price") for k, v in srcs.items()}
        prices.update({o["contract_code"]: o.get("price") for o in W.own_sources(b["id"])})
        plan_price = {(r["input_code"], r["plant_code"], r["period"]): r.get("purchase_price") for r in w["rows"] or []}
        planned_: dict = {}
        for d in ds:
            if d["gone"] or d["file"] not in ("receipts.csv", "transfers.csv", "bills.csv", "allocation.csv", "planned.csv"):
                continue
            rw = d["row"]
            for f in _facts(d, reg):
                pl = rw.get("to_plant") if d["file"] == "transfers.csv" else rw.get("plant_code") or ""
                o = PA.whose(b, f, pl)
                if o["mine"]:
                    continue
                mat = rw.get("input_code") or rw.get("material_code") or ""
                e = planned_.setdefault((f, mat, pl), {"key": b["id"], "response": resp, "kind": "planned", "how": PLANNED, "fact": W.PIECE_SAID.get(f, f.replace("_", " ")),
                                                       "material": mat, "plant": pl, "qty": None, "value": None, "from": None, "worst": None, "was": None, "price": None,
                                                       "sources": None, "role": o["role"], "role_no": o.get("role_no"), "people": o["people"], "mine": False})
                per = rw.get("period") or rw.get("from_period")
                if per and (e["from"] is None or per < e["from"]):
                    e["from"] = per
                if d["file"] in ("receipts.csv", "transfers.csv"):
                    try:
                        x = float(rw.get("quantity") or 0.0)
                    except (TypeError, ValueError):
                        x = 0.0
                    e["qty"] = (e["qty"] or 0.0) + x
                    pr = rw.get("price") if d["file"] == "receipts.csv" and rw.get("price") not in (None, "") else prices.get(rw.get("source_code") or "") if d["file"] == "receipts.csv" else None
                    if pr in (None, "") and d["file"] == "receipts.csv":       # a source with no price of its own: the plan's price there
                        pr = plan_price.get((mat, pl, rw.get("period")))
                    if pr not in (None, ""):
                        e["value"] = (e["value"] or 0.0) + x * float(pr)
        mine_left = sorted(planned_.values(), key=lambda x: (x["fact"], x["material"], x["plant"])) + mine_left
        left += mine_left
        # (e) what it disturbs: its steps by kind, what its rows touch, and the other owners who must agree
        steps = W.history(b["id"])["steps"]
        kinds: dict = {}
        for st in steps:
            for f in {c["file"] for c in st.get("changes") or [] if c["file"] in KIND_SAID}:
                kinds[f] = kinds.get(f, 0) + 1
        owners: dict = {}                               # every step another role's, with the roles of the shortages it leaves (#449 (e))
        for x in mine_left:
            if x.get("role_no") and not x.get("mine"):
                owners[x["role_no"]] = {"role_no": x["role_no"], "role_name": x["role"], "people": x["people"]}
            elif x["kind"] == "refused" and x["role"]:
                owners.setdefault(f"refused:{x['role']}:{x['plant']}", {"role_no": None, "role_name": x["role"] + (f", {x['plant']}" if x["plant"] else ""), "people": None})
        touched = {"products": set(), "plants": set(), "periods": set(), "suppliers": set()}
        for d in ds:
            rw = d["row"]
            if d["file"] == "bills.csv" and rw.get("material_code"):
                touched["products"].add(rw["material_code"])
            for pl in _places(d):
                if pl:
                    touched["plants"].add(pl)
            for k in ("period", "from_period"):
                if rw.get(k):
                    touched["periods"].add(rw[k])
            sup = (srcs.get(rw.get("source_code") or "") or {}).get("supplier") or (rw.get("supplier") if d["file"] == "sources.csv" else None)
            if sup:
                touched["suppliers"].add(sup)
        ok, _ = W.in_step(b)
        pers = periods_changed(ds, plan_periods)       # the periods it changes, a bill over its whole run (#446 (g))
        disturbs.append({"key": b["id"], "response": resp, **{KIND_SAID[f]: kinds.get(f, 0) for f in ("bills.csv", "transfers.csv", "receipts.csv", "sources.csv")},
                         "products": len(touched["products"]), "plants": len(touched["plants"]), "periods": len(pers), "first_period": pers[0] if pers else None,
                         "last_period": pers[-1] if pers else None, "suppliers": len(touched["suppliers"]),
                         "owners": sorted((o["role_name"] + (f" ({o['people']})" if o.get("people") else "")) for o in owners.values())})
        script_lever = (script.get(lines[0]["response"]) or {}).get("lever")
        said = restated.get(b["id"]) or {}
        m = whole(w["gaps"], measure, material, plant) if money else None
        short_left = [x for x in mine_left if x["kind"] == "short"]
        planned_left = [x for x in mine_left if x["kind"] == "planned"]
        mb = None                                      # once what it leaves is bought (#446 (b)): as it stands where it leaves nothing
        if money and m is not None:
            gb = bought(b, w["rows"], base["rows"], {(x["material"], x["plant"]) for x in short_left}) if short_left and base else None
            mb = whole(gb, measure, material, plant) if gb else m
        if money:
            store.extend(storage_rows(b, said.get("name") or resp, b["id"], base_store))
        hz = against_health(health(b), base_health) if money else []
        oq = option_quick(hz)
        if money and frm == "asked":                    # an option's Health, kept for My plans while the option stands as read (#448 (b))
            with _LOCK:
                _OPTION[(b["id"], _state(b))] = oq
                while len(_OPTION) > _HELD:
                    _OPTION.popitem(last=False)
        rows.append({"health": hz, "quick": oq, "base": False, "key": b["id"], "response": said.get("name") or resp, "accept": False, "recommended": rec.get("response") in (b["id"], resp, lines[0]["response"]),
                     "bought": (mb - base_money) if mb is not None and base_money is not None else None,
                     "to_buy": sum(x["value"] for x in short_left + planned_left if x["value"] is not None),
                     "to_buy_planned": sum(x["value"] for x in planned_left if x["value"] is not None),
                     "to_buy_unplanned": sum(x["value"] for x in short_left if x["value"] is not None),
                     "no_price": len({x["material"] for x in short_left if x["value"] is None}),
                     "acts": acts_of(b, steps),
                     "levers": "; ".join(said.get("levers") or []) or (str(script_lever) if script_lever else ""), "first_short": first_short(sf, about),
                     "pulled": pulled, "too_late": bool(pulled and close and pulled <= close),
                     "against": (m - base_money) if m is not None and base_money is not None else None,
                     "n_left": len(mine_left),
                     "n_owners": len(owners), "n_rows": len(ds), "n_steps": len(steps), "in_step": ok, "branch": b,
                     "not_adopted": sum(1 for st in steps if st["id"] not in {a["adopted"]["step"] for a in W.adopted_from(own["id"], b["id"])}) if own else 0})
    head = [x for x in rows if x["accept"]]
    rest = sorted([x for x in rows if not x["accept"]], key=lambda x: (x["n_owners"], x["n_rows"]))   # least disturbing first (#438 (c))
    facts = list(dict.fromkeys(h["fact"] for x in rows for h in x.get("health") or []))
    return {"facts": facts, "standing": standing(base_health), "rows": head + rest, "left": left, "disturbs": disturbs, "storage": store, "share": at, "close": close, "money": money,
            "every": not (material and plant),
            "measured": frm, "measured_from": [(k, v[1]) for k, v in pts.items()]}


def freight_by(p: dict, material: str, plant: str) -> dict[str, dict[str, float]]:
    """The freight on a plan's transfers of a material into and out of a plant, period by period, at the lane's rate in force
    (#438 (h)): {"in": {period: amount}, "out": {...}}."""
    out = {"in": {}, "out": {}}
    for (m, fr, to, per), t in W.freight_worked(p["id"]).items():
        if m != material or t.get("amount") in (None, ""):
            continue
        if to == plant:
            out["in"][per] = out["in"].get(per, 0.0) + float(t["amount"])
        if fr == plant:
            out["out"][per] = out["out"].get(per, 0.0) + float(t["amount"])
    return out


# ── health by fact (ambiguity #447) ─────────────────────────────────────────────────────────────────────────────────────
# Told fact by fact, each by its own test, and the quick reading the worst of them: never a score, a share or a count. Each
# fact's health is kept as its issues, each with a place and a depth, and an option is compared with the row measured from
# issue by issue: what it answers for is what is new or worse (#448 (a), (b)).

STATES = ("would be refused", "over a limit", "carries a gap", "holds", "nothing of it here")      # the worst first (#447 (c))
NOTHING_NEW = "nothing new or worse"                    # an option's Health where it changes nothing for the worse — not a state of a fact
AGAINST = ("new", "worse", "as before", "better")
BALANCE = "the Material balance"
STORAGE = "storage"
NO_OWNER = "no owner is held for storage"
_LANE = re.compile(r"^(?P<fr>\S+) to (?P<to>\S+) in (?P<per>\S+): .* by (?P<by>[\d,.]+) t$")


def _whose(fact: str, place: str) -> str:
    """The role that prepares a fact at a place and who holds it (#448 (f), #438 (e)), in words."""
    o = (_owners(fact, place) or [{}])[0]
    return (o.get("role_name") or "") + (f" ({o['people']})" if o.get("people") else "") if o else ""


def health(p: dict) -> list[dict]:
    """Each fact a materials plan carries, read by what the build already holds for it (#447 (a)), with storage as a limit:
    {fact, state, n, of, worst, others, whose, issues}. An issue is {key, state, depth, says, whose}: for the Material balance
    a balance — the level its gap reaches and the most it is short or over; for storage a class at a plant — the positions
    beyond the overflow tier and over the own tier at the worst period; for transfers a lane and a period — by how much over;
    for a row a push would refuse or leave out, the row (#448 (a)). Worked at reading, kept nowhere, held by the plan's state
    (#447 (f))."""
    key = (p["id"], _state(p), "health")
    with _LOCK:
        got = _CACHE.get(key)
    if got is not None:
        return got
    from . import reads
    v = source(p)
    out = []
    w = worked(p)
    gz = w.get("gaps")
    pairs = {(r["input_code"], r["plant_code"]) for r in w["rows"] or []}
    if gz:
        live = [g for g in gz["gaps"] if not g.get("gone")]
        hit = {(g["material"], g["plant"]) for g in live}
        rank = lambda g: (g["level"], G_KIND.index(g["kind"]) if g["kind"] in G_KIND else 9)
        top = max(live, key=rank, default=None)
        above: dict = {}
        for d in gz.get("detail") or []:
            if d.get("kind") == "above_cover":
                k = (d["input_code"], d["plant_code"], d["period"])
                above[k] = above.get(k, 0.0) + float(d.get("quantity") or 0.0)
        issues = []
        for pair in sorted(hit):
            gs = [g for g in live if (g["material"], g["plant"]) == pair]
            t_ = max(gs, key=rank)
            rs = [r for r in w["rows"] if (r["input_code"], r["plant_code"]) == pair]
            kinds = {g["kind"] for g in gs}
            most = 0.0
            if "short" in kinds:
                most = max([most] + [-float(r.get("closing_quantity") or 0.0) for r in rs])
            if "excess" in kinds:
                most = max([most] + [float(r.get("excess_quantity") or 0.0) for r in rs])
            if "above_cover" in kinds:
                most = max([most] + [x for (m, pl, _), x in above.items() if (m, pl) == pair])
            issues.append({"key": ("balance", *pair), "state": STATES[2], "depth": (t_["level"], most), "whose": _whose("purchases_open_market", pair[1]),
                           "says": f"{t_['label']} at {t_['plant_name']}: {t_['says']} — {t_['level_name']}, {most:,.0f} at the most"})
        out.append({"fact": BALANCE, "state": STATES[2] if live else STATES[3] if pairs else STATES[4], "n": len(hit), "of": len(pairs), "issues": issues,
                    "worst": f"{top['label']} at {top['plant_name']}: {top['says']} — {top['level_name']}" if top else
                    (f"every balance of {len(pairs)} holds" if pairs else ""), "others": "", "whose": ""})
    c = W.checked(p, W.typed(p["id"]), v) if v else None
    role = W.role_of(p)[0] if not p.get("branch_of") else W.role_of(W.plan(p["branch_of"]) or p)[0]
    mine = set(_read(("role_pieces", role), lambda: W.role_pieces(role))) if role else set()
    _preparer = lambda f: _read(("preparer", f), lambda: (reads.fact_preparer(f) or {}).get("type_name")) or ""

    def others_of(fact: str, places: set) -> str:
        theirs = sorted(pl for pl in places if (fact, pl) not in mine and (fact, "") not in mine)
        return ", ".join(f"{pl or 'every plant'}: {_preparer(fact) or 'nobody yet'}'s" for pl in theirs) if role else ""

    def row_issue(fact: str, says: str, place: str = "") -> dict:
        return {"key": ("row", fact, says), "state": STATES[0], "depth": (), "says": says, "whose": _whose(fact, place)}

    def fact_row(fact: str, held: list, bad: list[dict], over: list[dict] = (), places: set = frozenset()) -> dict:
        state = STATES[0] if bad else STATES[1] if over else STATES[3] if held else STATES[4]
        return {"fact": W.PIECE_SAID[fact], "state": state, "n": len(bad) or len(over) or len(held), "of": len(held) + len(bad), "issues": list(bad) + list(over),
                "worst": ([x["says"] for x in bad] or [x["says"] for x in over] or [""])[0], "others": others_of(fact, places) if held or bad else "", "whose": _preparer(fact) or ""}

    def plant_of(says: str) -> str:
        m = re.match(r"^\S+ at (\S+)", says)
        return m.group(1) if m else ""
    if c:
        reg = c["reg"]
        for fact in ("purchases_under_contract", "purchases_open_market"):
            held = [r for r in c["taken"] if W._receipt_fact(r, reg) == fact]
            bad = [row_issue(fact, x, pl) for f, pl, x in c["refused_k"] + c["dropped_k"] if f == fact] + [row_issue(fact, x, plant_of(x)) for k, x in c["late"] if k[0] == fact]
            places = {r["plant_code"] for r in held} | {pl for f, pl, _ in c["refused_k"] + c["dropped_k"] if f == fact}
            out.append(fact_row(fact, held, bad, (), places))
        lanes = []
        for x in c["over_lane"]:
            m = _LANE.match(x)
            lanes.append({"key": ("lane", m.group("fr"), m.group("to"), m.group("per")) if m else ("lane", x), "state": STATES[1],
                          "depth": (float(m.group("by").replace(",", "")),) if m else (), "says": x, "whose": _whose("material_transfers", m.group("to") if m else "")})
        out.append(fact_row("material_transfers", c["moved"], [row_issue("material_transfers", x) for x in c["unmoved"]], lanes, {""}))
        out.append(fact_row("bills_in_use", c["held"], [row_issue("bills_in_use", x, plant_of(x)) for x in c["unheld"]], (), {""}))
        out.append(fact_row("supply_allocation", c["given"], [row_issue("supply_allocation", x, plant_of(x)) for x in c["ungiven"]], (), {a["plant_code"] for a in c["given"]}))
        out.append(fact_row(W.REQ_FACT, c["needs"], [row_issue(W.REQ_FACT, x, plant_of(x)) for x in c["unneeded"]], (), {r["plant_code"] for r in c["needs"]}))
    st = storage(p)
    over = [r for r in st if (r["over_own"] or 0) > 0.5]
    beyond = [r for r in st if (r["beyond"] or 0) > 0.5]
    worst = max(beyond or over, key=lambda r: (r["beyond"] or 0, r["over_own"] or 0), default=None)
    said = lambda r: (f"{r['class']} at {r['plant']} in {r['period']}: {r['peak']:,.0f} positions against {r['own']:,.0f} own"
                      + (f", beyond the overflow tier by {r['beyond']:,.0f}" if r["beyond"] else f", over by {r['over_own']:,.0f}"))
    s_issues = []
    for k in sorted({(r["plant"], r["class"]) for r in over}):
        rs = [r for r in over if (r["plant"], r["class"]) == k]
        top_ = max(rs, key=lambda r: (r["beyond"] or 0, r["over_own"] or 0))
        s_issues.append({"key": ("storage", *k), "state": STATES[1], "depth": (max(r["beyond"] or 0 for r in rs), max(r["over_own"] or 0 for r in rs)),
                         "says": said(top_), "whose": NO_OWNER})
    out.append({"fact": STORAGE, "state": STATES[1] if over else STATES[3] if st else STATES[4], "n": len({(r["plant"], r["class"]) for r in over}),
                "of": len({(r["plant"], r["class"]) for r in st}), "others": "", "whose": NO_OWNER if over else "", "issues": s_issues,
                "worst": said(worst) if worst else ""})
    with _LOCK:
        _CACHE[key] = out
    return out


G_KIND = ("short", "excess", "above_cover")


def quick(rows: list[dict]) -> dict:
    """A plan's quick reading (#447 (c)): the worst state any fact stands in, with the fact it is reached on — the row measured
    from read as it stands."""
    if not rows:
        return {"state": "", "fact": ""}
    top = min(rows, key=lambda x: STATES.index(x["state"]))
    return {"state": top["state"], "fact": top["fact"] if top["state"] not in (STATES[3], STATES[4]) else ""}


def option_quick(rows: list[dict]) -> dict:
    """An option's Health (#448 (b)): the worst state among its issues that are new or worse against the row measured from,
    with the fact it is reached on; where there is none, *nothing new or worse*. An issue standing already sets none."""
    if not rows:
        return {"state": "", "fact": ""}
    hit = [(STATES.index(i["state"]), x["fact"]) for x in rows for i in x.get("issues") or [] if i.get("against") in ("new", "worse")]
    if not hit:
        return {"state": NOTHING_NEW, "fact": ""}
    n, fact = min(hit, key=lambda t: t[0])
    return {"state": STATES[n], "fact": fact}


def _worst(i: dict) -> tuple:
    """An issue's rank, the worst first: its state, then the first part of its depth."""
    return (STATES.index(i["state"]), -float((i.get("depth") or (0,))[0]))      # the level, or the first measure: never units of two materials set against each other


def _deeper(a: tuple, b: tuple) -> int:
    """+1 where depth `a` is deeper than `b` by more than rounding — a higher level, or half a unit, a position or a tonne more
    — read in order; -1 where shallower; 0 as before."""
    for x, y in zip(a, b):
        if x > y + 0.5:
            return 1
        if x < y - 0.5:
            return -1
    return 0


def against_health(rows: list[dict], base: list[dict] | None) -> list[dict]:
    """How each fact stands against the row measured from, issue by issue (#448 (a)): an issue is new — not standing there;
    worse — standing there and deeper by more than rounding; as before; or better. The fact reads new where any issue is new,
    else worse where any is worse, else better where any is better or one standing there is gone, else as before; a fact the
    row measured from had nothing of reads new. `n_new` counts the issues new or worse; `n_standing` those standing already."""
    was = {x["fact"]: x for x in base or []}
    out = []
    for x in rows:
        b = was.get(x["fact"])
        bi = {i["key"]: i for i in (b or {}).get("issues") or []}
        issues = []
        for i in x.get("issues") or []:
            o = bi.get(i["key"])
            how = "new" if o is None else {1: "worse", -1: "better", 0: "as before"}[_deeper(i["depth"], o["depth"])] if i["depth"] else ("new" if o is None else "as before")
            issues.append({**i, "against": how})
        hows = {i["against"] for i in issues}
        gone = bool(set(bi) - {i["key"] for i in issues})
        if b is None or (b["state"] == STATES[4] and x["state"] != STATES[4]):
            how = "new"
        else:
            how = "new" if "new" in hows else "worse" if "worse" in hows else "better" if "better" in hows or gone else "as before"
        nw = [i for i in issues if i["against"] in ("new", "worse")]
        top = min(nw, key=_worst, default=None)
        out.append({**x, "issues": issues, "against": how, "n_new": len(nw), "n_standing": len(issues) - len(nw),
                    "worst_new": top["says"] if top else "", "whose_new": "; ".join(dict.fromkeys(i["whose"] for i in nw if i.get("whose")))})
    return out


def standing(base: list[dict] | None) -> list[dict]:
    """What stands in the row measured from already (#448 (b)): a fact a row with its issues — the state, how many, the worst
    and whose — said once and held against no option."""
    out = []
    for x in base or []:
        iss = x.get("issues") or []
        if not iss:
            continue
        top = min(iss, key=_worst)
        out.append({"fact": x["fact"], "state": x["state"], "n": len(iss), "worst": top["says"],
                    "whose": "; ".join(dict.fromkeys(i["whose"] for i in iss if i.get("whose"))) or "no owner named"})
    return out


_OPTION: "OrderedDict[tuple, dict]" = OrderedDict()     # an option's Health as last read against its question's point, for My plans


def held(p: dict) -> list[dict] | None:
    """A plan's health where it is already held in memory, else None — My plans reads it only so (#447 (d))."""
    with _LOCK:
        return _CACHE.get((p["id"], _state(p), "health"))


def option_held(p: dict) -> dict | None:
    """An option's Health against the plan as it stood when asked, where a review has read it and the option has not moved
    since — My plans reads it only so (#448 (b))."""
    with _LOCK:
        return _OPTION.get((p["id"], _state(p)))
