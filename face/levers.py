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
from . import purchasing_plan as W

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


def storage(p: dict) -> list[dict]:
    """The positions a plan's own balance takes (#446 (d)): a row a plant it carries, storage class and period — the key
    materials it carries from its own balance at the period's peak as the storage model reads it (opening, in transit,
    purchases and transfers in), through the positions a unit takes; finished goods and every material it does not carry as
    they stand in the main plan its copies came from. Read against the own tier, the working limit, the overflow tier and its
    rate, as the Storage page reads the main plan."""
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
    peak = lambda r: sum(float(r.get(f) or 0.0) for f in ("opening_quantity", "transit_quantity", "purchase_quantity", "transfer_in_quantity"))
    main_rm: dict = {}                                  # the main plan's key materials, the part this plan replaces
    for r in stock:
        a = attr.get(r["input_code"])
        if a and (r["input_code"], r["plant_code"]) in carried and a["units_per_pallet"]:
            k = (r["plant_code"], a["storage_class"], r["period"])
            main_rm[k] = main_rm.get(k, 0.0) + peak(r) / float(a["units_per_pallet"])
    own_rm: dict = {}
    for r in worked(p, money=False)["rows"]:
        a = attr.get(r["input_code"])
        if a and (r["input_code"], r["plant_code"]) in carried and a["units_per_pallet"]:
            k = (r["plant_code"], a["storage_class"], r["period"])
            own_rm[k] = own_rm.get(k, 0.0) + peak(r) / float(a["units_per_pallet"])
    out = []
    for r in main:
        if r["node_code"] not in p["plants"]:
            continue
        k = (r["node_code"], r["storage_class"], r["period"])
        pk = float(r["peak_pallets"] or 0.0) - main_rm.get(k, 0.0) + own_rm.get(k, 0.0)
        own, over = r["own_pallets"], r["overflow_pallets"]
        over_own = max(0.0, pk - float(own or 0.0))
        out.append({"plant": r["node_code"], "class": r["storage_class"], "period": r["period"], "peak": pk, "main_peak": float(r["peak_pallets"] or 0.0),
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
        out.append({"key": key, "response": words, "plant": pl, "class": cl, "peak": top["peak"], "peak_period": top["period"], "own": top["own"],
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
        return {"health": hz, "quick": quick(hz), "key": key, "response": words, "accept": True, "recommended": key == "asked" and rec.get("response") == "accept",
                "levers": "", "first_short": first_short(shortfall(w_["rows"]), about), "pulled": None, "too_late": False,
                "against": a_, "bought": a_, "to_buy": None, "no_price": 0, "acts": [],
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
                mine_left.append({"key": b["id"], "response": resp, "kind": "short", "material": pair[0], "plant": pair[1], "worst": worst, "from": first_short(sf, pair),
                                  "was": was, "price": float(price) if price not in (None, "") else None,
                                  "value": worst * float(price) if price not in (None, "") else None,
                                  "sources": sum(1 for s in srcs.values() if s["input_code"] == pair[0] and pair[1] in re.split(r"[;,]", str(s.get("plants") or ""))),
                                  "role": owner.get("role_name"), "role_no": owner.get("role_no"), "people": owner.get("people")})
        for x in refused:                               # an act refused to the agent as another role's: that role needs to finish it
            m = _REFUSED.search(x["says"])
            o = _role_at(m.group("role"), m.group("plant") or "")
            mine_left.append({"key": b["id"], "response": resp, "kind": "refused", "material": "", "plant": m.group("plant") or "", "worst": None, "from": None, "was": None,
                              "price": None, "value": None, "sources": None, "role": o.get("role_name") or m.group("role"), "role_no": o.get("role_no"),
                              "people": o.get("people"), "step": x.get("step") or ""})
        left += mine_left
        # (e) what it disturbs: its steps by kind, what its rows touch, and the other owners who must agree
        steps = W.history(b["id"])["steps"]
        kinds: dict = {}
        for st in steps:
            for f in {c["file"] for c in st.get("changes") or [] if c["file"] in KIND_SAID}:
                kinds[f] = kinds.get(f, 0) + 1
        owners: dict = {}
        for d in ds:
            for f in _facts(d, reg):
                for pl in _places(d):
                    for o in _owners(f, pl):
                        if o["role_no"] not in held:
                            owners[o["role_no"]] = o
        for x in mine_left:
            if x.get("role_no") and x["role_no"] not in held:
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
        mb = None                                      # once what it leaves is bought (#446 (b)): as it stands where it leaves nothing
        if money and m is not None:
            gb = bought(b, w["rows"], base["rows"], {(x["material"], x["plant"]) for x in short_left}) if short_left and base else None
            mb = whole(gb, measure, material, plant) if gb else m
        if money:
            store.extend(storage_rows(b, said.get("name") or resp, b["id"], base_store))
        hz = against_health(health(b), base_health) if money else []
        rows.append({"health": hz, "quick": quick(hz), "key": b["id"], "response": said.get("name") or resp, "accept": False, "recommended": rec.get("response") in (b["id"], resp, lines[0]["response"]),
                     "bought": (mb - base_money) if mb is not None and base_money is not None else None,
                     "to_buy": sum(x["value"] for x in short_left if x["value"] is not None), "no_price": len({x["material"] for x in short_left if x["value"] is None}),
                     "acts": acts_of(b, steps),
                     "levers": "; ".join(said.get("levers") or []) or (str(script_lever) if script_lever else ""), "first_short": first_short(sf, about),
                     "pulled": pulled, "too_late": bool(pulled and close and pulled <= close),
                     "against": (m - base_money) if m is not None and base_money is not None else None,
                     "n_left": len({(x["material"], x["plant"]) for x in mine_left if x["kind"] == "short"}) + sum(1 for x in mine_left if x["kind"] == "refused"),
                     "n_owners": len(owners), "n_rows": len(ds), "n_steps": len(steps), "in_step": ok, "branch": b,
                     "not_adopted": sum(1 for st in steps if st["id"] not in {a["adopted"]["step"] for a in W.adopted_from(own["id"], b["id"])}) if own else 0})
    head = [x for x in rows if x["accept"]]
    rest = sorted([x for x in rows if not x["accept"]], key=lambda x: (x["n_owners"], x["n_rows"]))   # least disturbing first (#438 (c))
    facts = list(dict.fromkeys(h["fact"] for x in rows for h in x.get("health") or []))
    return {"facts": facts, "rows": head + rest, "left": left, "disturbs": disturbs, "storage": store, "share": at, "close": close, "money": money,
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
# Told fact by fact, each by its own test, and the quick reading the worst of them: never a score, a share or a count.

STATES = ("would be refused", "over a limit", "carries a gap", "holds", "nothing of it here")      # the worst first (#447 (c))
BALANCE = "the Material balance"
STORAGE = "storage"


def health(p: dict) -> list[dict]:
    """Each fact a materials plan carries, read by what the build already holds for it (#447 (a)), with storage as a limit:
    {fact, state, n, worst, others, whose}. Worked at reading, kept nowhere, held by the plan's state (#447 (f))."""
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
        top = max(live, key=lambda g: (g["level"], G_KIND.index(g["kind"]) if g["kind"] in G_KIND else 9), default=None)
        out.append({"fact": BALANCE, "state": STATES[2] if live else STATES[3] if pairs else STATES[4], "n": len(hit), "of": len(pairs),
                    "worst": f"{top['label']} at {top['plant_name']}: {top['says']} — {top['level_name']}" if top else
                    (f"every balance of {len(pairs)} holds" if pairs else ""), "others": "", "whose": ""})
    c = W.checked(p, W.typed(p["id"]), v) if v else None
    role = W.role_of(p)[0] if not p.get("branch_of") else W.role_of(W.plan(p["branch_of"]) or p)[0]
    mine = set(_read(("role_pieces", role), lambda: W.role_pieces(role))) if role else set()
    _preparer = lambda f: _read(("preparer", f), lambda: (reads.fact_preparer(f) or {}).get("type_name")) or ""

    def others_of(fact: str, places: set) -> str:
        theirs = sorted(pl for pl in places if (fact, pl) not in mine and (fact, "") not in mine)
        return ", ".join(f"{pl or 'every plant'}: {_preparer(fact) or 'nobody yet'}'s" for pl in theirs) if role else ""

    def fact_row(fact: str, held: list, bad: list[str], over: list[str] = (), places: set = frozenset()) -> dict:
        state = STATES[0] if bad else STATES[1] if over else STATES[3] if held else STATES[4]
        return {"fact": W.PIECE_SAID[fact], "state": state, "n": len(bad) or len(over) or len(held), "of": len(held) + len(bad),
                "worst": (bad or list(over) or [""])[0], "others": others_of(fact, places) if held or bad else "", "whose": _preparer(fact) or ""}
    if c:
        reg = c["reg"]
        for fact in ("purchases_under_contract", "purchases_open_market"):
            held = [r for r in c["taken"] if W._receipt_fact(r, reg) == fact]
            bad = [x for f, _, x in c["refused_k"] + c["dropped_k"] if f == fact] + [x for k, x in c["late"] if k[0] == fact]
            places = {r["plant_code"] for r in held} | {pl for f, pl, _ in c["refused_k"] + c["dropped_k"] if f == fact}
            out.append(fact_row(fact, held, bad, (), places))
        out.append(fact_row("material_transfers", c["moved"], c["unmoved"], c["over_lane"], {""}))
        out.append(fact_row("bills_in_use", c["held"], c["unheld"], (), {""}))
        out.append(fact_row("supply_allocation", c["given"], c["ungiven"], (), {a["plant_code"] for a in c["given"]}))
        out.append(fact_row(W.REQ_FACT, c["needs"], c["unneeded"], (), {r["plant_code"] for r in c["needs"]}))
    st = storage(p)
    over = [r for r in st if (r["over_own"] or 0) > 0.5]
    beyond = [r for r in st if (r["beyond"] or 0) > 0.5]
    worst = max(beyond or over, key=lambda r: (r["beyond"] or 0, r["over_own"] or 0), default=None)
    out.append({"fact": STORAGE, "state": STATES[1] if over else STATES[3] if st else STATES[4], "n": len({(r["plant"], r["class"]) for r in over}),
                "of": len({(r["plant"], r["class"]) for r in st}), "others": "", "whose": "",
                "worst": (f"{worst['class']} at {worst['plant']} in {worst['period']}: {worst['peak']:,.0f} positions against {worst['own']:,.0f} own"
                          + (f", beyond the overflow tier by {worst['beyond']:,.0f}" if worst["beyond"] else f", over by {worst['over_own']:,.0f}")) if worst else ""})
    with _LOCK:
        _CACHE[key] = out
    return out


G_KIND = ("short", "excess", "above_cover")


def quick(rows: list[dict]) -> dict:
    """A plan's quick reading (#447 (c)): the worst state any fact stands in, with the fact it is reached on."""
    if not rows:
        return {"state": "", "fact": ""}
    top = min(rows, key=lambda x: STATES.index(x["state"]))
    return {"state": top["state"], "fact": top["fact"] if top["state"] not in (STATES[3], STATES[4]) else ""}


def against_health(rows: list[dict], base: list[dict] | None) -> list[dict]:
    """How each fact stands against the row measured from (#447 (d)): as before, better, worse, new."""
    was = {x["fact"]: x for x in base or []}
    out = []
    for x in rows:
        b = was.get(x["fact"])
        if not b or (b["state"] == STATES[4] and x["state"] != STATES[4]):
            how = "new"
        else:
            a, z = STATES.index(x["state"]), STATES.index(b["state"])
            how = "worse" if a < z or (a == z and x["n"] > b["n"] and a < 3) else "better" if a > z or (a == z and x["n"] < b["n"] and a < 3) else "as before"
        out.append({**x, "against": how})
    return out


def held(p: dict) -> list[dict] | None:
    """A plan's health where it is already held in memory, else None — My plans reads it only so (#447 (d))."""
    with _LOCK:
        return _CACHE.get((p["id"], _state(p), "health"))
