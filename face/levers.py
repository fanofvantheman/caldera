"""The review of a question read as the lever table (ambiguity #438): for the plan asked on (accept) and for each response, every
figure the build's own, for a script's responses as for a model's.

  worked(p, demand)   a plan's balance, at demand as planned or a share above or below it (#438 (g)), and — as planned — its
                      gaps (`face/gaps.of_plan` over the balance, in the IBP plan its copies were taken from, #438 (a)); held in
                      memory by the state of the plan, its History, so a review opens a second time at once (#438 (j))
  table(r, ...)       the lever table — a row for accept and one for each response (#438 (c)) — what each leaves to be bought
                      and whose (#438 (d)), what each disturbs (#438 (e)), when each must be pulled (#438 (f))

Nothing here is kept: a question's record is not changed after it ends (#428). A figure is never added across materials."""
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
        return {"rows": [], "left": [], "disturbs": [], "share": at, "close": own["actuals_to"] if own else None}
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
    base_money = against(base["gaps"], material, plant, measure) if base and money else None
    cal = _calendar(own) if own else []
    close = own["actuals_to"] if own else None
    rec = r.get("recommended") or {}
    if not rec:                                         # before the recommendation was a field: the word in a response's line
        rec = {"response": next((x["response"] for x in r["lines"] if str(x.get("line") or "").lstrip().lower().startswith("recommended")), None)}
    rows, left, disturbs = [], [], []
    def plain(p_: dict, words: str, key: str) -> dict:
        w_ = worked(p_, demand, at, money) if p_ is not base_p else base
        m_ = against(w_["gaps"], material, plant, measure) if money else None
        return {"key": key, "response": words, "accept": True, "recommended": key == "asked" and rec.get("response") == "accept",
                "levers": "", "first_short": first_short(shortfall(w_["rows"]), about), "pulled": None, "too_late": False,
                "against": (m_ - base_money) if m_ is not None and base_money is not None else None,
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
        disturbs.append({"key": b["id"], "response": resp, **{KIND_SAID[f]: kinds.get(f, 0) for f in ("bills.csv", "transfers.csv", "receipts.csv", "sources.csv")},
                         "products": len(touched["products"]), "plants": len(touched["plants"]), "periods": len(touched["periods"]), "suppliers": len(touched["suppliers"]),
                         "owners": sorted((o["role_name"] + (f" ({o['people']})" if o.get("people") else "")) for o in owners.values())})
        script_lever = (script.get(lines[0]["response"]) or {}).get("lever")
        said = restated.get(b["id"]) or {}
        m = against(w["gaps"], material, plant, measure) if money else None
        rows.append({"key": b["id"], "response": said.get("name") or resp, "accept": False, "recommended": rec.get("response") in (b["id"], resp, lines[0]["response"]),
                     "levers": "; ".join(said.get("levers") or []) or (str(script_lever) if script_lever else ""), "first_short": first_short(sf, about),
                     "pulled": pulled, "too_late": bool(pulled and close and pulled <= close),
                     "against": (m - base_money) if m is not None and base_money is not None else None,
                     "n_left": len({(x["material"], x["plant"]) for x in mine_left if x["kind"] == "short"}) + sum(1 for x in mine_left if x["kind"] == "refused"),
                     "n_owners": len(owners), "n_rows": len(ds), "n_steps": len(steps), "in_step": ok, "branch": b,
                     "not_adopted": sum(1 for st in steps if st["id"] not in {a["adopted"]["step"] for a in W.adopted_from(own["id"], b["id"])}) if own else 0})
    head = [x for x in rows if x["accept"]]
    rest = sorted([x for x in rows if not x["accept"]], key=lambda x: (x["n_owners"], x["n_rows"]))   # least disturbing first (#438 (c))
    return {"rows": head + rest, "left": left, "disturbs": disturbs, "share": at, "close": close, "money": money,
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
