"""The inventory plan (DEC-20261117-02): replenishment at each stocking point, mapped back to the plant that supplies it —
the production requirement the supply side owes the rest of the plan. The model (models/plan/inventory_flow.py), the
supply pages and the storage page's stress test call the same function, so a reading on a page is the plan's arithmetic.

Two tiers, the default topology (`location_and_drp.md`): ship-to → its serving DC → the plant that supplies the DC.
A direct ship-to passes no DC: its cases are demand on the plant that makes the material, in the week they ship.

  demand at a DC      the plan's cases at the ship-tos it serves, by week — the demand plan as it stands on the Plan: one
                      number for each figure, no copy kept between stages (DEC-20261119-01)
  safety stock        solved for the declared fill rate of the material's class: z such that σ√(L+R) × G(z) ÷ Q = 1 − target,
                      Q a review period's demand; safety stock = z × σ√(L+R). σ is the weekly variability of what the node
                      shipped over the last 52 closed weeks — the note's fallback (demand variability, an upper bound):
                      Caldera keeps no weekly residual of the plan, and the page says so
  order-up-to         S = the demand over the next L + R weeks + safety stock; each week the node receives max(0, S − opening)
                      and ships its demand; the closing is carried
  the plant           the DCs' receipts, each sent L weeks before it lands (the lane's transit, in whole weeks), by the share
                      of the sourcing rule, are the plant's demand; it holds its own safety stock on the same rule and makes
                      max(0, S − opening): the production requirement — a quantity by material × plant × week, read at the
                      period, not sequenced against the lines
  opening             a position in two parts (ambiguity #283): in transit — what a plant has sent a DC and the DC has not
                      received, the lane's transit time of the DC's demand by the sourcing share, landing in the weeks that
                      time reaches — and on hand, the target at the first week less it. Caldera loads no stock position:
                      both are declared stand-ins. What is in transit is fixed by the opening, so a stress on demand does
                      not move it; an order placed in the plan lands no sooner than the lane's transit. Where the world says
                      what stands of a product at a point at the plan's close (dims.ref_opening_stock, #471 (o)), that is what
                      is on hand there and the stand-in is not read — last season's pack, of what is packed once a year
  a good bought in    what the centres ask of its plant is what the plant's stock of it gives, a purchase in place of production:
                      the material balance holds that stock (#474 (d)), so the flow gives the centres' side and no plant's row

The allocation of supply is a term of the plant's walk (ambiguity #384 (a)). *A pack* adds its cases to what the plant makes
in its period, spread over the period's weeks as a typed figure is (by the proposal's shape, evenly where it is nil): what
it makes stands at the plant and is carried, so the weeks after propose less. *A share* takes the proposal's place in its
period, spread the same way; the stock is short by what was not made and the walk asks for it again in the weeks after.
Where a period holds both, the share stands. A typed production quantity for a period stands over both: it replaces the
plant's proposal in that period, spread over its weeks by the shape of the proposal with the allocation in it. `hold` —
production held as planned for a run of weeks while demand moves (the stress test) — is the same replacement, by week.
The plant's walk is `plant`, the one function the run, the stress test and a person's own material plan call
(face/purchasing_plan.py, over a copy of what the centres ask of the plant — plan.plant_demand).

Finished stock is then read by age (`aged`, #384 (d)), after the flow and changing nothing in it: at each stocking point
what is made or lands is a layer and what ships takes the least life left first, the arithmetic of the materials' layers
(`calc.purchases._aged`). A layer is its days of life left and its cases; made at a plant it starts at the product's full
life at the start of the week it is made; what a plant sends a centre is its oldest, with the days it has left, and ages on
the road. The opening — on hand and on the road — is one layer at full life until the world supplies its ages. A week's
seven days pass at its end; a layer still held when its days run out is *passing its life unsold*: counted once, at the
point it stands (on the road, the centre it is bound for), in the period of the week its life ends. Read inside the horizon
only. Nothing leaves the flow: the cases stay in its stock and are shipped later, oldest first, so what is made afterwards
is understated by what would have replaced them."""
from __future__ import annotations

import math
from collections import defaultdict

Z_MAX = 4.0


def loss(z: float) -> float:
    """The standard normal loss function G(z) = φ(z) − z(1 − Φ(z))."""
    phi = math.exp(-z * z / 2) / math.sqrt(2 * math.pi)
    return phi - z * (1 - 0.5 * math.erfc(-z / math.sqrt(2)))


def safety_stock(sigma: float, mean: float, lead_weeks: int, review_weeks: int, fill_rate: float) -> float:
    """Fill-rate safety stock (location_and_drp.md §Replenishment logic): find z with σ√(L+R) G(z) / Q = 1 − target."""
    if not sigma or sigma <= 0 or not mean or mean <= 0 or fill_rate is None:
        return 0.0
    s = sigma * math.sqrt(max(lead_weeks + review_weeks, 1))
    q = mean * review_weeks
    want = (1 - fill_rate) * q / s                    # G(z) must fall to this; G decreases in z
    if want >= loss(0.0):
        return 0.0                                    # the review quantity alone meets the fill rate: no buffer
    lo, hi = 0.0, Z_MAX
    for _ in range(60):
        mid = (lo + hi) / 2
        if loss(mid) > want:
            lo = mid
        else:
            hi = mid
    return hi * s


def walk(demand: list[float], ss: float, cover: int, opening: float | None = None, fixed: dict[int, float] | None = None,
         transit: dict[int, float] | None = None, extra: dict[int, float] | None = None) -> list[dict]:
    """One node × material over its weeks: order-up-to S = the demand over the next `cover` weeks + safety stock. `fixed`
    by week index replaces the receipt (a production held or typed, a share). `extra` by week index is made on top of what
    the week proposes (a pack), and carried. `transit` by week index is what lands from the stock in transit at the
    opening. Opening on hand at the first week's target less what is in transit, unless given."""
    n = len(demand)
    fixed, transit, extra = fixed or {}, transit or {}, extra or {}
    target = [sum(demand[w:w + cover]) + ss for w in range(n)]
    stock = max(0.0, target[0] - sum(transit.values())) if opening is None else opening
    rows = []
    for w in range(n):
        landed = float(transit.get(w) or 0.0)
        receipt = fixed[w] if w in fixed else max(0.0, target[w] - stock - landed) + float(extra.get(w) or 0.0)
        peak = stock + landed + receipt
        close = peak - demand[w]
        rows.append({"opening": stock, "in_transit": landed, "receipt": receipt, "demand": demand[w], "closing": close, "peak": peak, "target": target[w], "safety_stock": ss})
        stock = close
    return rows


def _spread(total: float, shape: list[float]) -> list[float]:
    """A period's figure over its weeks by a shape (the proposal's), evenly where the shape is nil."""
    tot = sum(shape)
    return [total * (b / tot if tot > 0 else 1 / len(shape)) for b in shape]


def plant(dem: list[float], ss: float, review_weeks: int, weeks: list[str], period_of: dict[str, str], typed: dict[str, float] | None = None,
          hold: dict[int, float] | None = None, pack: dict[str, float] | None = None, share: dict[str, float] | None = None,
          opening: float | None = None) -> list[dict]:
    """One material at one plant over its weeks (#384 (a)): its demand — what the centres it supplies ask of it and what it
    ships to customers direct — walked to its order-up-to target, with the allocation of supply as a term of the walk and a
    typed figure over both. By period: `typed`, `pack`, `share` (cases); by week index: `hold`. Each weekly row carries
    `proposed` (the proposal with the allocation in it — what stands where nothing is typed), `without_allocation` (what the
    walk alone proposes, nothing typed and no allocation: what a share is read against), `allocated` (the pack or share
    made in the week) and `typed`."""
    typed, hold, pack, share = typed or {}, hold or {}, pack or {}, share or {}
    n = len(weeks)
    alone = walk(dem, ss, review_weeks, opening=opening)
    o = alone[0]["opening"] if alone else opening
    by_period: dict[str, list[int]] = defaultdict(list)
    for w in range(n):
        by_period[period_of[weeks[w]]].append(w)
    fixed: dict[int, float] = {}
    extra: dict[int, float] = {}
    for per, ws in by_period.items():
        shape = [alone[w]["receipt"] for w in ws]
        if share.get(per) is not None:
            fixed.update(zip(ws, _spread(float(share[per]), shape)))
        elif pack.get(per):
            extra.update(zip(ws, _spread(float(pack[per]), shape)))
    proposal = walk(dem, ss, review_weeks, opening=o, fixed=fixed, extra=extra) if (fixed or extra) else alone
    over: dict[int, float] = {}
    for per, ws in by_period.items():
        t = typed.get(per)
        if t is not None:
            over.update(zip(ws, _spread(float(t), [proposal[w]["receipt"] for w in ws])))
    for w, h in hold.items():
        if 0 <= w < n:
            over[w] = h
    if over:
        rows = walk(dem, ss, review_weeks, opening=o, fixed={**fixed, **over}, extra={w: x for w, x in extra.items() if w not in over})
    else:
        rows = [dict(r) for r in proposal]
    for w, r in enumerate(rows):
        per = period_of[weeks[w]]
        r["proposed"] = proposal[w]["receipt"]
        r["without_allocation"] = alone[w]["receipt"]
        r["allocated"] = (fixed.get(w, extra.get(w)) if w not in over else None)
        r["typed"] = w in over and per in typed
    return rows


def flow(weeks: list[str], period_of: dict[str, str], demand: dict[tuple, float], sourcing: dict[tuple, list[tuple]], lead: dict[tuple, int],
         sigma: dict[tuple, float], fill: dict[str, float], review_weeks: int = 1, typed: dict[tuple, float] | None = None,
         hold: dict[tuple, float] | None = None, direct: dict[tuple, float] | None = None, transit: dict[tuple, dict] | None = None,
         alloc: dict[tuple, dict] | None = None, opening: dict[tuple, float] | None = None) -> dict:
    """The whole network on one plan.
    demand      (dc, material, week) → cases
    sourcing    (dc, material) → [(plant, share)]
    lead        (plant, dc) → weeks
    sigma       (node, material) → weekly σ
    fill        material → the fill rate of its class
    typed       (material, plant, period) → a production quantity typed for the period
    hold        (material, plant, week) → production held at this quantity in that week
    direct      (plant, material, week) → cases shipped from the plant straight to a customer
    transit     (dc, material) → {week index: cases} landing from the stock in transit at the opening (`in_transit`)
    alloc       (material, plant, period) → {"pack": cases, "share": cases}: the allocation of supply standing in the plan
    opening     (node, material) → cases on hand when the plan opens, where the world says it
    Returns {"nodes": {(node, material): [weekly rows]}, "production": {(material, plant): [weekly]}, "sources": {(material, plant, week): {dc: cases}},
    "orders": {(plant, material): weekly demand on the plant}, "plant_ss": {(plant, material): its safety stock}}."""
    typed, hold, transit, alloc, opening = typed or {}, hold or {}, transit or {}, alloc or {}, opening or {}
    idx = {w: i for i, w in enumerate(weeks)}
    n = len(weeks)
    dcs = sorted({(d, m) for d, m, _ in demand})
    nodes: dict[tuple, list[dict]] = {}
    orders: dict[tuple, list[float]] = defaultdict(lambda: [0.0] * n)            # (plant, material) → weekly demand on the plant
    sources: dict[tuple, dict] = defaultdict(lambda: defaultdict(float))         # (material, plant, week) → {dc: cases}
    for d, m in dcs:
        dem = [float(demand.get((d, m, w)) or 0.0) for w in weeks]
        rules = sourcing.get((d, m)) or []
        lmax = max((lead.get((p, d), 0) for p, _ in rules), default=0)
        mean = sum(dem) / n if n else 0.0
        ss = safety_stock(sigma.get((d, m), 0.0), mean, lmax, review_weeks, fill.get(m))
        # nothing ordered in the plan lands before the lane's transit: those weeks receive what is on the road and no more
        rows = walk(dem, ss, lmax + review_weeks, fixed={w: 0.0 for w in range(min(lmax, n))}, transit=transit.get((d, m)), opening=opening.get((d, m)))
        nodes[(d, m)] = rows
        for p, share in rules:
            L = lead.get((p, d), 0)
            for w, r in enumerate(rows):
                sent = w - L                           # sent L weeks before it lands
                if sent >= 0 and r["receipt"]:
                    orders[(p, m)][sent] += r["receipt"] * share
                    sources[(m, p, weeks[sent])][d] += r["receipt"] * share
    for (p, m, w), c in (direct or {}).items():
        if w in idx:
            orders[(p, m)][idx[w]] += c
    production: dict[tuple, list[dict]] = {}
    plant_ss: dict[tuple, float] = {}
    by_mp: dict[tuple, dict] = defaultdict(lambda: {"typed": {}, "hold": {}, "pack": {}, "share": {}})
    for (m, p, per), t in typed.items():
        by_mp[(m, p)]["typed"][per] = t
    for (m, p, w), h in hold.items():
        if w in idx:
            by_mp[(m, p)]["hold"][idx[w]] = h
    for (m, p, per), x in alloc.items():
        for k in ("pack", "share"):
            if x.get(k) is not None:
                by_mp[(m, p)][k][per] = x[k]
    for (p, m), dem in orders.items():
        mean = sum(dem) / n if n else 0.0
        ss = safety_stock(sigma.get((p, m), 0.0), mean, 0, review_weeks, fill.get(m))
        plant_ss[(p, m)] = ss
        x = by_mp.get((m, p)) or {}
        rows = plant(dem, ss, review_weeks, weeks, period_of, typed=x.get("typed"), hold=x.get("hold"), pack=x.get("pack"), share=x.get("share"),
                     opening=opening.get((p, m)))
        production[(m, p)] = rows
        nodes[(p, m)] = rows
    return {"nodes": nodes, "production": production, "sources": sources, "weeks": weeks, "period_of": period_of, "orders": dict(orders), "plant_ss": plant_ss}


DAYS_A_WEEK = 7


def _take(lay: list[list], out: float) -> list[list]:
    """What ships from a point's layers: the least life left first (as `calc.purchases._aged`). Takes from `lay` in place and
    returns the pieces taken, each [days left, cases, counted]. What is asked beyond what is held is not taken."""
    lay.sort(key=lambda l: l[0])
    taken = []
    for l in lay:
        if out <= 1e-9:
            break
        x = min(l[1], out)
        if x > 1e-9:
            taken.append([l[0], x, l[2]])
            l[1] -= x
            out -= x
    lay[:] = [l for l in lay if l[1] > 1e-9]
    return taken


def _level(lay: list[list], want: float, full: float) -> None:
    """The layers brought to what the flow holds on hand: more than it holds is taken off the least life left; less is made
    good as a layer at full life (a shortfall carried, as the materials' layers make it good)."""
    held = sum(l[1] for l in lay)
    if held > want + 1e-6:
        _take(lay, held - want)
    elif held < want - 1e-6:
        lay.append([full, want - held, False])


def aged(f: dict, inp: dict) -> dict[tuple, float]:
    """Finished stock read by age after the flow (#384 (d)): (node, material, period) → the cases passing their life unsold
    there, counted once in the period of the week their life ends. `inp["life"]`: material → days of life, None where it
    has no end (never judged). The flow's figures are not changed."""
    life = inp.get("life") or {}
    if not f or not life:
        return {}
    weeks, period_of, lead = f["weeks"], f["period_of"], inp.get("lead") or {}
    transit, n = inp.get("transit") or {}, len(f["weeks"])
    plants_of: dict[str, list[str]] = defaultdict(list)
    for (m, p) in f["production"]:
        plants_of[m].append(p)
    dcs_of: dict[str, list[str]] = defaultdict(list)
    for (node, m) in f["nodes"]:
        if (m, node) not in f["production"]:
            dcs_of[m].append(node)
    out: dict[tuple, float] = defaultdict(float)
    for m in sorted(set(plants_of) | set(dcs_of)):
        full = life.get(m)
        if full is None:
            continue
        full = float(full)
        ps, ds = sorted(plants_of.get(m, [])), sorted(dcs_of.get(m, []))
        lay = {x: [] for x in ps + ds}
        road: dict[str, list[tuple[int, list]]] = {d: [] for d in ds}       # (the week it lands, the layer)
        for x in ps + ds:
            o = f["nodes"][(x, m)][0]["opening"] if n else 0.0
            if o > 1e-9:
                lay[x].append([full, o, False])
        for d in ds:
            for w, c in (transit.get((d, m)) or {}).items():
                if c > 1e-9:
                    road[d].append((w, [full, c, False]))
        for w in range(n):
            for p in ps:
                r = f["nodes"][(p, m)][w]
                if r["receipt"] > 1e-9:
                    lay[p].append([full, r["receipt"], False])
                shipped = r["demand"]
                taken = _take(lay[p], shipped)
                sent = f["sources"].get((m, p, weeks[w])) or {}
                if shipped > 1e-9:
                    for d, c in sent.items():
                        if d in road and c > 1e-9:
                            road[d] += [(w + int(lead.get((p, d), 0)), [t[0], t[1] * c / shipped, t[2]]) for t in taken]
                _level(lay[p], max(r["closing"], 0.0), full)
            for d in ds:
                r = f["nodes"][(d, m)][w]
                lay[d] += [l for wl, l in road[d] if wl <= w]
                road[d] = [(wl, l) for wl, l in road[d] if wl > w]
                _take(lay[d], r["demand"])
                _level(lay[d], max(r["closing"], 0.0), full)
            per = period_of[weeks[w]]
            for x in ps + ds:                             # the week's days pass, on hand and on the road
                pieces = lay[x] + [l for _, l in road.get(x, [])]
                for l in pieces:
                    l[0] -= DAYS_A_WEEK
                    if l[0] <= 1e-9 and not l[2]:
                        l[2] = True
                        out[(x, m, per)] += l[1]
                if len(lay[x]) > 12:                      # layers of one age are one layer
                    merged: dict[tuple, float] = defaultdict(float)
                    for l in lay[x]:
                        merged[(round(l[0], 6), l[2])] += l[1]
                    lay[x] = [[k[0], v, k[1]] for k, v in merged.items()]
    return dict(out)


def by_period(weekly: list[dict], weeks: list[str], period_of: dict[str, str]) -> list[dict]:
    """A node's weeks read at the period: flows summed, the closing at the period's last week, the peak the most it held.
    `allocated` is the pack or share made in the period (None where none stands, or a typed figure stands over it)."""
    out: dict[str, dict] = {}
    for w, r in zip(weeks, weekly):
        p = period_of[w]
        o = out.setdefault(p, {"period": p, "demand": 0.0, "receipt": 0.0, "proposed": 0.0, "without_allocation": 0.0, "allocated": None, "opening": r["opening"],
                               "in_transit": 0.0, "peak": 0.0, "safety_stock": r["safety_stock"], "typed": False, "weeks": 0})
        o["demand"] += r["demand"]; o["receipt"] += r["receipt"]; o["in_transit"] += r.get("in_transit", 0.0); o["proposed"] += r.get("proposed", r["receipt"])
        o["without_allocation"] += r.get("without_allocation", r.get("proposed", r["receipt"]))
        if r.get("allocated") is not None:
            o["allocated"] = (o["allocated"] or 0.0) + r["allocated"]
        o["peak"] = max(o["peak"], r["peak"]); o["closing"] = r["closing"]; o["target"] = r["target"]
        o["typed"] |= bool(r.get("typed")); o["weeks"] += 1
    return list(out.values())


COLUMNS = ["version_id", "node_code", "node_kind", "material_code", "period", "fiscal_year", "weeks", "demand", "receipt", "proposed", "opening", "in_transit",
           "closing", "peak", "safety_stock", "target", "typed", "without_allocation", "allocated", "past_life"]
TYPES = {c: "DOUBLE" for c in COLUMNS} | {"version_id": "TEXT", "node_code": "TEXT", "node_kind": "TEXT", "material_code": "TEXT", "period": "TEXT",
                                          "fiscal_year": "INT", "weeks": "INT", "typed": "BOOLEAN"}


def in_transit(weeks: list[str], demand: dict[tuple, float], sourcing: dict[tuple, list[tuple]], days: dict[tuple, float]) -> dict[tuple, dict]:
    """The finished stock on the road to each DC when the plan opens, by the week it lands: (dc, material) → {week index:
    cases}. A lane holds its transit time of what the DC ships — `days` ÷ 7 weeks of it — so the whole weeks of that time
    each land a week's demand and the part week after them its part, by the sourcing share. A stand-in for the ERP's
    figure at the actuals cutoff."""
    out: dict[tuple, dict] = {}
    for (d, m), rules in sourcing.items():
        for p, share in rules:
            t = float(days.get((p, d)) or 0.0) / 7.0
            for w in range(min(math.ceil(t), len(weeks))):
                c = float(demand.get((d, m, weeks[w])) or 0.0) * share * min(1.0, t - w)
                if c:
                    out.setdefault((d, m), {})[w] = out.get((d, m), {}).get(w, 0.0) + c
    return out


def read_inputs(fetch, T, version: str) -> dict:
    """What the flow is made from, read the same way by the run and the face. `fetch(sql)` → rows as dicts."""
    v = version.replace("'", "")
    ver = (fetch(f"select from_period, plan_through from {T('dims.ctl_version')} where version_id = '{v}'") or [{}])[0]
    if not ver.get("from_period"):
        return {}
    wk = fetch(f"""select week_id, period, fiscal_year from {T('dims.dim_week')} where period > '{ver['from_period']}' and period <= '{ver['plan_through']}' order by week_id""")
    weeks = [r["week_id"] for r in wk]
    period_of = {r["week_id"]: r["period"] for r in wk}
    fy_of = {r["period"]: int(r["fiscal_year"]) for r in wk}
    demand = {(r["node_code"], r["material_code"], r["week_id"]): float(r["cases"] or 0) for r in fetch(
        f"""select n.node_code, d.material_code, d.week_id, sum(d.cases) cases from {T('plan.unconstrained_demand')} d
            join {T('dims.ref_serving_node')} n using (ship_to_code) where d.version_id = '{v}' and not n.direct group by all""")}
    direct = {(r["plant_code"], r["material_code"], r["week_id"]): float(r["cases"] or 0) for r in fetch(
        f"""select r.plant_code, d.material_code, d.week_id, sum(d.cases) cases from {T('plan.unconstrained_demand')} d
            join {T('dims.ref_serving_node')} n using (ship_to_code) join {T('dims.product_source')} r on r.material_code = d.material_code
            where d.version_id = '{v}' and n.direct group by all""")}
    sourcing: dict[tuple, list] = defaultdict(list)
    for r in fetch(f"select node_code, material_code, plant_code, share from {T('plan.sourcing_rule')}"):
        sourcing[(r["node_code"], r["material_code"])].append((r["plant_code"], float(r["share"])))
    lanes = fetch(f"select from_node, to_code, transit_days, cast(floor(transit_days / 7) as int) lead_weeks from {T('dims.ref_lane')} where to_kind = 'node'")
    lead = {(r["from_node"], r["to_code"]): int(r["lead_weeks"]) for r in lanes}
    sigma = {(r["node_code"], r["material_code"]): float(r["sigma"] or 0) for r in fetch(f"select node_code, material_code, sigma from {T('plan.demand_variability')}")}
    fill = {r["material_code"]: float(r["fill_rate"]) for r in fetch(f"select material_code, fill_rate from {T('plan.service_class')} where version_id = '{v}'")}
    review = fetch(f"select review_weeks from {T('dims.ref_replenishment')} limit 1")
    typed = {(r["material_code"], r["plant_code"], r["period"]): float(r["quantity"]) for r in fetch(
        f"select material_code, plant_code, period, quantity from {T('plan.production_act')} where version_id = '{v}'")}
    kinds = {r["node_code"]: r["node_kind"] for r in fetch(f"select node_code, node_kind from {T('dims.dim_node')}")}
    alloc: dict[tuple, dict] = {}                     # the allocation of supply standing in the plan: packs and shares, in cases (#384 (a))
    for r in fetch(f"""select "use" material_code, plant_code, period, use_kind, sum(cases) cases from {T('plan.allocation_act')}
                       where version_id = '{v}' and use_kind in ('pack', 'share') and cases is not null group by all"""):
        alloc.setdefault((r["material_code"], r["plant_code"], r["period"]), {})[r["use_kind"]] = float(r["cases"])
    life = {r["material_code"]: (None if r["life_unlimited"] else float(r["life_days"])) for r in fetch(
        f"select material_code, life_days, life_unlimited from {T('dims.dim_material')} where life_days is not null or life_unlimited")}
    return {"weeks": weeks, "period_of": period_of, "fy_of": fy_of, "demand": demand, "sourcing": dict(sourcing), "lead": lead, "sigma": sigma,
            "fill": fill, "review_weeks": int(review[0]["review_weeks"]) if review else 1, "typed": typed, "kinds": kinds, "direct": direct,
            "alloc": alloc, "life": life,
            "opening": {(r["node_code"], r["item_code"]): float(r["quantity"]) for r in fetch(
                f"select node_code, item_code, quantity from {T('dims.ref_opening_stock')} where period = '{ver['from_period']}'")},
            "bought": {(r["plant_code"], r["material_code"]) for r in fetch(f"select plant_code, material_code from {T('dims.product_source')} where source = 'bought'")},
            "transit": in_transit(weeks, demand, sourcing, {(r["from_node"], r["to_code"]): r["transit_days"] for r in lanes})}


def compute(inp: dict, version: str, demand: dict | None = None, hold: dict | None = None, age: bool = True) -> tuple[dict, list[dict]]:
    """The flow on the inputs (or on a demand given instead — a stress test), and its rows at the period, each with what of
    its finished stock passes its life unsold there in the period (`aged`)."""
    if not inp:
        return {}, []
    f = flow(inp["weeks"], inp["period_of"], demand if demand is not None else inp["demand"], inp["sourcing"], inp["lead"], inp["sigma"],
             inp["fill"], inp["review_weeks"], inp["typed"], hold, inp.get("direct"), inp.get("transit"), inp.get("alloc"), inp.get("opening"))
    past = aged(f, inp) if age else {}
    rows = []
    for (node, m), weekly in f["nodes"].items():
        if (node, m) in (inp.get("bought") or ()):          # its stock is the material balance's, never a second (#474 (d))
            continue
        for r in by_period(weekly, inp["weeks"], inp["period_of"]):
            rows.append({**r, "version_id": version, "node_code": node, "node_kind": inp["kinds"].get(node, ""), "material_code": m,
                         "fiscal_year": inp["fy_of"][r["period"]], "past_life": past.get((node, m, r["period"]), 0.0)})
    return f, rows


DEMAND_COLUMNS = ["version_id", "plant_code", "material_code", "week_id", "period", "demand", "safety_stock", "opening", "review_weeks"]
DEMAND_TYPES = {"version_id": "TEXT", "plant_code": "TEXT", "material_code": "TEXT", "week_id": "TEXT", "period": "TEXT", "demand": "DOUBLE",
                "safety_stock": "DOUBLE", "opening": "DOUBLE", "review_weeks": "INT"}


def plant_demand(f: dict, inp: dict, version: str) -> list[dict]:
    """What each plant's walk is made from, week by week (#384 (b)): what the centres it supplies and the customers it ships
    to direct ask of it, its safety stock, its opening on hand and the review period — `plant` over these, a typed figure and
    an allocation is a plant's production. What a person's own material plan copies, so it works production the same way."""
    out = []
    for (p, m), dem in (f.get("orders") or {}).items():
        o = f["nodes"][(p, m)][0]["opening"] if dem else 0.0
        for w, x in zip(f["weeks"], dem):
            out.append({"version_id": version, "plant_code": p, "material_code": m, "week_id": w, "period": f["period_of"][w], "demand": x,
                        "safety_stock": f["plant_ss"].get((p, m), 0.0), "opening": o, "review_weeks": inp["review_weeks"]})
    return out
