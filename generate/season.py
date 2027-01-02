"""The seasons the world packs (ambiguity #453, #470, #471): each crop's allocation among its uses, the bills in use outside the
campaign, the buying that follows the pack, and the stock a plan opens with from the season before — the owners' rows, as
pushed before the cycle opened. Nothing here draws on the generator's random stream.

Which crops are packed in season, the share of the cups packed and the sizes are the world's rows below; the rule is:

  in each period of a campaign the crop that arrives is divided whole among its uses —
  a product with a bill on the same crop canned in bulk takes the crop for PACKED_SHARE of its demand over the twelve periods
  from the campaign's first; the making of the bulk fruit takes the crop for the rest of it;
  a material a year of other products is made from (paste) takes the crop for their demand over the same twelve periods;
  every other product made from the crop takes what is left, each by what it needs to the next campaign.
  The lines' share is spread over the campaign by its weeks and the makings, which take no line, take the remainder.

A pack is what an allocation adds to what the plant would make anyway in the period, so each is worked by the plant's own walk
(`calc.inventory.plant`) to bring the period's making to its allocation.
"""
from __future__ import annotations

from collections import defaultdict

from calc.inventory import plant as walk_plant
from calc.purchases import COVER_AHEAD, standing_orders, window_length, window_periods
from .registers import STOCK_LAYERS

from . import season_demand

PACKED_IN_SEASON = ("PEACH", "PEAR", "TOMATO")
PACKED_SHARE = 0.80                 # of a year's demand for a product that can also be made from the crop canned in bulk: the business's judgement
LEFT_UNSPOKEN = 1e-6                # of a period's arrivals, so that a rounding is never a shortage
OPENING_OVER = 1.02                 # last season's pack: what is asked until the campaign, its first week and the safety stock, and this much over
BULK_BILL = "BULK"
# the buying a pack makes seasonal: input, the multiple it is bought in
SEASONAL_BUYING = {"SUGAR": 1.0, "PEAR_JUICE_CONC": 20.0, "CAN_410_E": 1000.0, "CUP_120": 1000.0}
PUSHED = {"business_plan": "2026-06-10T09:00:00", "prior": "2026-10-05T09:00:00", "latest": "2026-11-02T09:00:00"}
PLANNER = {"ECH": "materials.echuca@caldera", "LOX": "materials.loxton@caldera"}


def asked_a_period() -> dict[str, float]:
    """What each product was asked of its plant a period, over the first year of the latest plan taken."""
    got = season_demand.read()
    last = max((r for r in got), key=lambda r: r["from_period"])["version_id"]
    return {r["material_code"]: sum(r["weeks"][:52]) / 12 for r in got if r["version_id"] == last}


def on_order(plans: list[dict], orders: list[dict], closes: dict, of) -> dict[tuple, float]:
    """What is on order in each plan, by the rule the run reads it by (`calc.purchases.standing_orders`)."""
    out: dict[tuple, float] = defaultdict(float)
    for v in plans:
        for o in standing_orders(orders, closes[v["from_period"]], of):
            out[(v["version_id"], o["input_code"], o["plant_code"], o["period"])] += o["quantity"]
    return out


def rows(versions: list[dict], periods: list[dict], weeks: list, materials: list, elements: list[dict], varieties: dict, inputs: dict, bills: list[dict],
         lines: list[dict], making: list[tuple], growth: dict, buying: list[dict], call_off: dict, orders: dict) -> dict[str, list[dict]]:
    """`versions`: the plans, each with its close and last period · `elements`: each field's plant, crop, variety and tonnes ·
    `varieties`: variety → its window · `inputs`: input → its season · `growth`: category → its growth a year · `buying`: the key
    materials' own rows · `call_off`: (input, plant) → (source, its call-off a period) · `orders`: (version, input, plant,
    period) → what is on order."""
    order = [p["period"] for p in periods]
    fp = {p["period"]: int(p["fiscal_period"]) for p in periods}
    nweeks = {p["period"]: int(p["weeks"]) for p in periods}
    category = {m.material_code: m.category_code for m in materials}
    primary = {(b["plant_code"], b["parent_material"]): b["bill_code"] for b in bills if b["is_primary"] == "Y"}
    held_bills = {(b["plant_code"], b["parent_material"], b["bill_code"]) for b in bills}
    per_case: dict[tuple, dict] = defaultdict(dict)
    for r in lines:
        per_case[(r["plant_code"], r["parent_material"], r["bill_code"])][r["component_material"]] = float(r["quantity_per_case"])
    made_from = {(m[2], m[3]): [x for x in making if x[2] == m[2] and x[3] == m[3]] for m in making}
    asked: dict[str, list[dict]] = defaultdict(list)
    for r in season_demand.read():
        asked[r["version_id"]].append(r)
    out: dict[str, list[dict]] = {"reg_allocation": [], "reg_bill_in_use": [], "reg_purchase_act": [], "ref_opening_stock": []}
    said: dict[tuple, float] = {}                                           # the opening rows, one a (item, plant, close): the latest plan's

    for v in versions:
        vid, close = v["version_id"], v["from_period"]
        mine_ = asked.get(vid)
        if not mine_:
            raise SystemExit(f"season_demand.csv holds nothing of {vid}: take it again (python -m generate.season_demand)")
        after_ = [w for w in weeks if w.period > close][:len(mine_[0]["weeks"])]           # the plan runs as far as the demand taken does
        ps, wk = sorted({w.period for w in after_}), [w.week_id for w in after_]
        per_of = {w.week_id: w.period for w in weeks}
        at_plant: dict[str, dict[str, dict]] = defaultdict(dict)
        for r in mine_:
            at_plant[r["plant_code"]][r["material_code"]] = r
        when = PUSHED["business_plan" if v["version_kind"] == "business_plan" else "prior" if v is not versions[-1] else "latest"]
        for pl, prods in sorted(at_plant.items()):
            who = PLANNER[pl]
            by_period = {m: _sums(r["weeks"], wk, per_of) for m, r in prods.items()}
            packs: dict[str, dict[str, float]] = defaultdict(dict)
            opening: dict[str, float] = {}
            target: dict[tuple, float] = {}                                 # (product, period) → the cases the allocation gives it
            makes: dict[tuple, float] = defaultdict(float)                  # (making bill, period) → the crop taken
            for crop in PACKED_IN_SEASON:
                fields = [e for e in elements if e["plant_code"] == pl and e["input_code"] == crop]
                if not fields:
                    continue
                arrive: dict[str, float] = defaultdict(float)
                for e in fields:
                    w_ = varieties[e["variety"]]
                    for p in window_periods(w_, {p: fp[p] for p in order if p >= ps[0]}):
                        arrive[p] += e["quantity"] / window_length(w_)
                users = {m: per_case[(pl, m, primary[(pl, m)])][crop] for m in prods if crop in per_case.get((pl, m, primary.get((pl, m))), {})}
                split = {m for m in users if (pl, m, BULK_BILL) in held_bills}
                crop_bills = [b for b in made_from.get((pl, crop), []) if _fed(b[4], pl, prods, per_case, primary, held_bills)]
                seasons: dict[str, list[str]] = defaultdict(list)
                for p in sorted(arrive):
                    seasons[p[:4]].append(p)
                seasons = {fy: xs for fy, xs in seasons.items() if xs[0] in ps}       # a season the plan ends inside is divided whole, and the part it holds kept
                firsts = [xs[0] for xs in seasons.values()]
                # last season's pack, standing when the plan opens: asked until the campaign and through its first week
                for m in users:
                    if m not in split and firsts and firsts[0] > ps[0]:
                        n = sum(1 for w in wk if per_of[w] < firsts[0]) + 1
                        opening[m] = round((sum(prods[m]["weeks"][:n]) + prods[m]["safety_stock"]) * OPENING_OVER, 1)
                for fy, xs in sorted(seasons.items()):
                    year = {m: _twelve(by_period[m], ps, xs[0], 1 + growth.get(category[m], 0.0)) for m in prods}
                    have = sum(arrive[p] for p in xs)
                    spoken = {m: PACKED_SHARE * year[m] * users[m] for m in split}
                    made = 0.0
                    take: dict[str, float] = {}
                    for b in crop_bills:                                    # the crop each making takes in the season
                        y = b[5] / 100.0
                        need = sum((1 - PACKED_SHARE) * year[m] * per_case[(pl, m, BULK_BILL)].get(b[4], 0.0) for m in split) \
                            + sum(year[m] * per_case[(pl, m, primary[(pl, m)])].get(b[4], 0.0) for m in prods if (pl, m) in primary)
                        take[b[0]] = need / y
                        made += need / y
                    rest = [m for m in users if m not in split]
                    stock = {m: _carried(prods[m], wk, per_of, opening.get(m), packs.get(m), xs[0]) for m in rest}
                    need = {m: max(year[m] * 1.0 + prods[m]["safety_stock"] - stock[m], 0.0) * users[m] for m in rest}
                    left = have - sum(spoken.values()) - made
                    if left < 0:
                        raise SystemExit(f"{vid} {pl}: the {crop} contracted does not cover what is packed and made from it in FY{fy}: {have:,.0f} t against {have - left:,.0f} t")
                    if not rest and crop_bills:                            # nothing else is made from the crop here: the making takes the rest
                        take = {b: t * (1 + left / made) for b, t in take.items()}
                        made, left = made + left, 0.0
                    total = sum(need.values())
                    give = {m: left * need[m] / total for m in rest} if total else {}
                    span = sum(nweeks[p] for p in xs)
                    avail = {p: arrive[p] * (1 - LEFT_UNSPOKEN) for p in xs}
                    for m, t in spoken.items():
                        for p in xs:
                            target[(m, p)] = t * nweeks[p] / span / users[m]
                    after = {p: avail[p] - sum(spoken.values()) * nweeks[p] / span for p in xs}
                    lined = _level(after, {p: nweeks[p] for p in xs}, sum(after.values()) - made) if made > 1e-9 else dict(after)
                    for p in xs:
                        for m, t in give.items():
                            target[(m, p)] = lined[p] * (t / left) / users[m] if left else 0.0
                        for b, t in take.items():
                            makes[(b, p)] += (after[p] - lined[p]) * t / made if made else 0.0
                    xs = [p for p in xs if p in ps]
                    for m in list(spoken) + list(give):
                        packs[m].update(_packs(prods[m], wk, per_of, opening.get(m), packs[m], {p: target[(m, p)] for p in xs}))
                    mine = [(p, "pack", m, packs[m][p] * users[m], packs[m][p]) for m in users for p in xs if packs[m].get(p, 0.0) > 1e-9]
                    mine += [(p, "make", b[0], makes[(b[0], p)], "") for b in crop_bills for p in xs if makes[(b[0], p)] > 1e-9]
                    for p, kind, use, q, cs in sorted(mine):
                        out["reg_allocation"].append({"act_id": f"ALC-{vid}-{pl}-{crop}-{p}-{use}", "version_id": vid, "input_code": crop, "plant_code": pl, "period": p,
                                                      "use_kind": kind, "use": use, "quantity": f"{q:.9f}", "cases": "" if cs == "" else f"{cs:.9f}",
                                                      "entered_by": who, "entered_at": when})
                # the bulk fruit is the bill in use in every period the crop does not come in
                runs, run = [], []
                last = order[min(order.index(ps[-1]) + 12, len(order) - 1)]
                for p in [p for p in order if ps[0] <= p <= last]:
                    if fp[p] in {fp[x] for x in arrive}:
                        runs, run = runs + ([run] if run else []), []
                    else:
                        run.append(p)
                runs += [run] if run else []
                for m in sorted(split):
                    for r in runs:
                        out["reg_bill_in_use"].append({"act_id": f"BIU-{vid}-{pl}-{m}-{r[0]}", "version_id": vid, "material_code": m, "plant_code": pl, "from_period": r[0],
                                                       "to_period": r[-1], "bill_code": BULK_BILL, "reason": "packed from the fruit canned in bulk, outside the campaign",
                                                       "entered_by": who, "entered_at": when})
            # what the plant makes with the packs in it, and what that draws of each input
            camp = {(m, p) for m in prods for p in ps if target.get((m, p)) is not None}
            need_of: dict[tuple, float] = defaultdict(float)
            for m, r in prods.items():
                if (pl, m) not in primary:
                    continue
                made_ = _made(r, wk, per_of, opening.get(m), packs.get(m))
                for p in ps:
                    b = BULK_BILL if (pl, m, BULK_BILL) in held_bills and (m, p) not in camp else primary[(pl, m)]
                    for i, q in per_case[(pl, m, b)].items():
                        need_of[(i, p)] += made_.get(p, 0.0) * q
            for m, o in opening.items():
                said[(m, pl, close)] = o
                if v is versions[-1]:                                       # and at each close still to come before the campaign, as this plan has it
                    first = min(p for (x, p) in target if x == m)
                    rows_ = _walk(prods[m], wk, per_of, o, packs.get(m))
                    for p in ps:
                        if p < first and order[order.index(p) + 1] < first:
                            said[(m, pl, p)] = round([x["closing"] for w, x in zip(wk, rows_) if per_of[w] == p][-1], 1)
            feeds = {b[4]: b for b in making if b[2] == pl and b[3] in PACKED_IN_SEASON and any(x[0] == b[0] for x in makes)}
            for o, b in feeds.items():                                      # what is made in season opens with what is drawn of it until then
                first = min(p for (x, p) in makes if x == b[0])
                for c in [close] + ([p for p in ps if p < first and order[order.index(p) + 1] < first] if v is versions[-1] else []):
                    said[(o, pl, c)] = round(sum(need_of[(o, p)] for p in ps if c < p < first) * OPENING_OVER, 2)
            # the buying the pack makes seasonal, and a finished good bought in (what the centres ask of the plant is what it uses): each
            # period, what its closing wants over what it has
            for k in buying:
                i = k["input_code"]
                sold = i in prods                                            # a finished good: it has no bill, and is asked for itself
                if k["plant_code"] != pl or not (i in SEASONAL_BUYING or sold):
                    continue
                lot, req = SEASONAL_BUYING.get(i, 10.0), [by_period[i].get(p, 0.0) if sold else need_of[(i, p)] for p in ps]
                src, q0 = call_off.get((i, pl), ("MKT-" + i, 0.0))
                head = sum(req[:3]) / len(req[:3])
                stock = float(k["opening_periods"] or 0.0) * head
                transit = {ps[max(int(k["transit_arrives"] or 1), 1) - 1]: float(k["transit_periods"] or 0.0) * head} if k["transit_periods"] else {}
                lost, days = {}, 0                                           # what of the opening passes its life before it is used, in the period it does
                for j, p in enumerate(ps):
                    was, days = days, days + 7 * sum(1 for w in wk if per_of[w] == p)
                    for (li, lp, left, share) in STOCK_LAYERS:
                        if (li, lp) == (i, pl) and was < left <= days:
                            lost[p] = max(0.0, share * stock - sum(req[:j + 1]))
                for j, p in enumerate(ps):
                    stock -= lost.get(p, 0.0)
                    due = orders.get((vid, i, pl, p), 0.0)
                    ahead = req[j + 1:j + 1 + COVER_AHEAD] or [req[j]]
                    want = float(k["cover_periods"] or 0.0) * sum(ahead) / len(ahead) * 1.001
                    short = want + req[j] - stock - transit.get(p, 0.0) - due
                    buy = lot * -(-max(short, 0.0) // lot)
                    stock += transit.get(p, 0.0) + due + buy - req[j]
                    if due and not buy:
                        continue
                    out["reg_purchase_act"].append({"act_id": f"PUR-{vid}-{pl}-{i}-{p}", "action": "set", "withdraws": "", "version_id": vid, "input_code": i,
                                                    "plant_code": pl, "source_code": src, "period": p, "quantity": round(buy, 2), "price": "",
                                                    "reason": "bought to what is asked of the plant" if sold else "bought to the season's pack", "entered_by": who, "entered_at": when})
    out["ref_opening_stock"] = [{"item_code": i, "node_code": n, "period": p, "quantity": q, "note": "what last season's pack left, for the periods before this one"}
                                for (i, n, p), q in sorted(said.items())]
    return out


def _sums(vals: list[float], wk: list[str], per_of: dict) -> dict[str, float]:
    out: dict[str, float] = defaultdict(float)
    for w, x in zip(wk, vals):
        out[per_of[w]] += x
    return out


def _twelve(by: dict[str, float], ps: list[str], first: str, g: float) -> float:
    """A product's demand over the twelve periods from `first`: where the plan holds fewer, the last twelve it holds, grown."""
    i = ps.index(first)
    xs = ps[i:i + 12]
    if len(xs) == 12 or len(ps) < 12:
        return sum(by.get(p, 0.0) for p in xs) * 12 / len(xs)
    return sum(by.get(p, 0.0) for p in ps[-12:]) * g


def _fed(o: str, pl: str, prods: dict, per_case: dict, primary: dict, held: set) -> bool:
    """Whether a year of any product at the plant is made from the intermediate: its primary bill, or the bulk bill."""
    return any(o in per_case.get((pl, m, primary.get((pl, m))), {}) or ((pl, m, BULK_BILL) in held and o in per_case[(pl, m, BULK_BILL)]) for m in prods)


def _level(after: dict[str, float], w: dict[str, float], total: float) -> dict[str, float]:
    """`total` over the periods by their weeks, none above what it has left."""
    got, open_ = {}, set(after)
    while open_:
        rate = (total - sum(got.values())) / sum(w[p] for p in open_)
        over = [p for p in open_ if rate * w[p] > after[p]]
        if not over:
            return got | {p: rate * w[p] for p in open_}
        for p in over:
            got[p] = after[p]
            open_.discard(p)
    return got


def _walk(r: dict, wk: list[str], per_of: dict, opening: float | None, pack: dict | None) -> list[dict]:
    return walk_plant(r["weeks"], r["safety_stock"], 1, wk, per_of, pack=pack or {}, opening=opening)


def _made(r: dict, wk: list[str], per_of: dict, opening: float | None, pack: dict | None) -> dict[str, float]:
    return _sums([x["receipt"] for x in _walk(r, wk, per_of, opening, pack)], wk, per_of)


def _carried(r: dict, wk: list[str], per_of: dict, opening: float | None, pack: dict | None, first: str) -> float:
    """What the plant holds of a product when a campaign begins."""
    return next(x["opening"] for w, x in zip(wk, _walk(r, wk, per_of, opening, pack)) if per_of[w] == first)


def _packs(r: dict, wk: list[str], per_of: dict, opening: float | None, have: dict, want: dict[str, float]) -> dict[str, float]:
    """The pack that brings each period's making to what the allocation gives the product."""
    out = dict(have)
    for p in sorted(want):
        out[p] = want[p]
        for _ in range(40):
            off = _made(r, wk, per_of, opening, out)[p] - want[p]
            if abs(off) < 1e-9 or (off > 0 and out[p] <= 0):
                break
            out[p] = max(out[p] - off, 0.0)
    return {p: out[p] for p in want}
