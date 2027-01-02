"""The plan as entered: layer entries on a version, the promotions calendar, the terms register.

Nothing here is a plan total. A layer entry is one owner's contribution at the slice they chose —
a scope on each dimension, a time window, a value that is either cases or a rate on the baseline,
and the rule that spreads it to the storage grain. The models spread, sum and value; this file is
what the people typed.

Three versions carry entries. B202701 (FY27 P01 | Budget) is the frozen business plan: its baseline was entered in June
as cases by material × account × period (run-rate × trend × a little optimism) and it does not move.
F202705 (FY27 P05) is the open latest view: its baseline is computed by the models from history at the
cycle; the people enter adjustments, listings, launches and exits over the top. F202704 (FY27 P04) is the cycle
before's latest view, closed with the entries it had then (`prior_cycle_entries`).
"""

from __future__ import annotations

from .registers import bp_id, lv_id, prior_lv_id

from collections import defaultdict

from .calendar import Week, periods
from .structures import Material, ACCOUNTS, SHIP_TOS, account_ranges, CATEGORIES, PROMO_GROUPS
from .history import list_base

TREND = {"declining": -0.045, "growing": 0.09, "flat": 0.005}

# reason code → (description, layers it is offered on)
REASON_CODES = {
    "MARKET_INTEL":     ("Market intelligence from the account team",        "2"),
    "CATEGORY_DECLINE": ("Category decline steeper than the fitted trend",   "2"),
    "CATEGORY_GROWTH":  ("Category growth stronger than the fitted trend",   "2"),
    "ONE_OFF":          ("Known one-off: a tender, a fill, a disruption",     "2"),
    "RANGE_REVIEW":     ("Range review outcome",                             "2,4"),
    "SHAPING":          ("Demand shaped toward what can be made",            "2"),
    "NEW_LISTING":      ("New listing with a ranging date",                  "4"),
    "DELISTING":        ("Listing withdrawn",                                "4"),
    "POD_CHANGE":       ("Points of distribution gained or lost",            "4"),
    "LAUNCH":           ("Launch volume typed in by marketing",              "7"),
    "CANNIBALISATION":  ("Volume the launch takes from a neighbour",         "7"),
    "EXIT_RUN_OUT":     ("Discontinuation run-out",                          "8"),
    "BUDGET":           ("Business plan contribution",                       "1,7"),
}


def reason_codes() -> list[dict]:
    return [{"reason_code": c, "description": d, "layers": l} for c, (d, l) in REASON_CODES.items()]


def _entry(version: str, layer: int, by: str, on: str, reason: str, effect: str,
           mat: str, cust: str, p_from: str, p_to: str, kind: str, value: float, spread: str, note: str = "") -> dict:
    return {"action": "enter", "withdraws": "", "version_id": version, "layer_no": layer, "entered_by": by, "entered_on": on,
            "reason_code": reason, "effect_type": effect, "scope_material": mat, "scope_customer": cust, "period_from": p_from,
            "period_to": p_to, "value_kind": kind, "value": value, "spread_rule": spread, "note": note}


def business_plan_entries(materials: list[Material], shipments: list[dict], plan_fy: int) -> list[dict]:
    """The business plan's layer 1: FY2026 run-rate by material × account × fiscal period, trended, +3% optimism."""
    by_cell: dict[tuple[str, str, int], float] = defaultdict(float)
    for r in shipments:
        fy, p = int(r["period"][:4]), int(r["period"][-2:])
        if fy == plan_fy - 1:
            by_cell[(r["material_code"], r["account_code"], p)] += r["cases"]
    trend = {m.material_code: TREND[CATEGORIES[m.category_code][1]] for m in materials}
    status = {m.material_code: m.lifecycle_status for m in materials}
    rows = []
    for (mat, acct, p), cases in sorted(by_cell.items()):
        if status[mat] == "delisting" and p >= 11:
            continue                                            # the budget planned the exit at P11
        value = round(cases * (1 + trend[mat]) * 1.03 / 10) * 10
        if value <= 0:
            continue
        rows.append(_entry(bp_id(plan_fy), 1, "head.demand@caldera", "2026-06-10", "BUDGET", "primary",
                           mat, acct, f"{plan_fy}P{p:02d}", f"{plan_fy}P{p:02d}", "cases", value, "history_shape"))
    # the budget assumed the adult cups launch from P05 at the two majors; it has since slipped to P07
    for p in range(5, 13):
        for acct in ("WES", "CAR"):
            rows.append(_entry(bp_id(plan_fy), 7, "portfolio.marketing@caldera", "2026-06-10", "LAUNCH", "primary",
                               "CUP_ADULT-CUP_2x170", acct, f"{plan_fy}P{p:02d}", f"{plan_fy}P{p:02d}", "cases",
                               min(1000 + 250 * (p - 5), 2500), "catchment", "AOP launch assumption"))
    return rows


def prior_cycle_entries(plan_fy: int, latest_closed: str) -> list[dict]:
    """The cycle before's entries, as its plan closed with them (ambiguity #381 (c)): the adult cups launch then planned
    from P06, a period earlier than now; neither the category decline nor the Merritt listing yet known; the rest as
    this cycle has it."""
    return latest_view_entries(plan_fy, latest_closed, prior=True)


def latest_view_entries(plan_fy: int, latest_closed: str, prior: bool = False) -> list[dict]:
    v = prior_lv_id(latest_closed) if prior else lv_id(latest_closed)
    dp, pm = "head.demand@caldera", "portfolio.marketing@caldera"
    kam_of = {"WES": "kam.westbrook@caldera", "CAR": "kam.carters@caldera", "MER": "kam.merritt@caldera"}
    planner_of = {"WES": "planner.westbrook@caldera", "CAR": "planner.carters@caldera"}
    on = "2026-10-06" if prior else "2026-11-03"
    fy1 = plan_fy + 1
    launch = 6 if prior else 7                 # the cycle before planned the launch a period earlier
    rows = [
        # layer 2 — judgement at the slice the planner chose; near horizon in cases, far horizon as rates
        _entry(v, 2, planner_of["WES"], on, "MARKET_INTEL", "primary", "SNACK_CUPS", "WES", f"{plan_fy}P05", f"{plan_fy}P08", "rate_on_baseline", 0.06, "baseline_shape",
               "Account team expects the cups reset to hold through summer"),
        *[_entry(v, 2, dp, on, "CATEGORY_DECLINE", "primary", prod, "ALL", f"{plan_fy}P09", f"{fy1}P04", "rate_on_baseline", -0.03, "baseline_shape",
                 "Scan data shows the category falling faster than the fitted trend; the exiting and delisted lines are left to their own layers")
          for prod in ("PEACH_SL", "PEAR_HV")],
        _entry(v, 2, planner_of["CAR"], on, "RANGE_REVIEW", "primary", "PG_REDGUM", "CAR", f"{plan_fy}P06", f"{plan_fy}P06", "cases", 4000, "baseline_shape",
               "Pipeline fill for the Redgum shelf relay"),
        # layer 4 — distribution: one listing gained (no history, so catchment), one lost (a rate on what was there)
        *[_entry(v, 4, kam_of["MER"], on, "NEW_LISTING", "primary", "CUP_PEAR-CUP_4x120", "MER", f"{plan_fy}P{p:02d}", f"{plan_fy}P{p:02d}", "cases",
                 min(600 + 300 * (p - 6), 1500), "catchment", "Pear cups ranged at Merritt from P06") for p in range(6, 13)],
        *[_entry(v, 4, kam_of["MER"], on, "NEW_LISTING", "primary", "CUP_PEAR-CUP_4x120", "MER", f"{fy1}P{p:02d}", f"{fy1}P{p:02d}", "cases", 1500, "catchment")
          for p in range(1, 5)],
        _entry(v, 4, kam_of["WES"], on, "DELISTING", "primary", "FRUIT_SAL-CAN_825", "WES", f"{plan_fy}P07", f"{fy1}P04", "rate_on_baseline", -1.0, "baseline_shape",
               "825 g fruit salad delisted at Westbrook from P07"),
        # layer 7 — innovation: the adult cups launch, typed in by marketing, now from P07; cannibalisation as its own line
        *[_entry(v, 7, pm, on, "LAUNCH", "primary", "CUP_ADULT-CUP_2x170", acct, f"{plan_fy}P{p:02d}", f"{plan_fy}P{p:02d}", "cases",
                 min(800 + 400 * (p - launch), 3000), "catchment", "Launch ramp, both majors") for p in range(launch, 13) for acct in ("WES", "CAR")],
        *[_entry(v, 7, pm, on, "LAUNCH", "primary", "CUP_ADULT-CUP_2x170", acct, f"{fy1}P{p:02d}", f"{fy1}P{p:02d}", "cases", 3000, "catchment")
          for p in range(1, 5) for acct in ("WES", "CAR")],
        _entry(v, 7, pm, on, "CANNIBALISATION", "cannibalisation", "CUP_PEAR-CUP_4x120", "WES", f"{plan_fy}P07", f"{fy1}P04", "rate_on_baseline", -0.05, "baseline_shape",
               "Adult cups take some pear-cup shoppers"),
        _entry(v, 7, pm, on, "CANNIBALISATION", "cannibalisation", "CUP_PEAR-CUP_4x120", "CAR", f"{plan_fy}P07", f"{fy1}P04", "rate_on_baseline", -0.05, "baseline_shape"),
        # layer 8 — lifecycle exit: apricot halves run out over P08 and stop at P09
        _entry(v, 8, pm, on, "EXIT_RUN_OUT", "primary", "APRICOT_HV-CAN_410", "ALL", f"{plan_fy}P08", f"{plan_fy}P08", "rate_on_baseline", -0.5, "baseline_shape",
               "Run-out of remaining stock"),
        _entry(v, 8, pm, on, "EXIT_RUN_OUT", "primary", "APRICOT_HV-CAN_410", "ALL", f"{plan_fy}P09", f"{fy1}P04", "rate_on_baseline", -1.0, "baseline_shape"),
    ]
    if prior:                                  # not yet known to the cycle before: the scan data's decline, the Merritt listing
        rows = [r for r in rows if r["reason_code"] != "CATEGORY_DECLINE" and not (r["reason_code"] == "NEW_LISTING" and r["scope_customer"] == "MER")]
    return rows


def promo_events(weeks: list[Week], plan_fy: int, latest_closed: str, materials: list[Material]) -> list[dict]:
    """The promotions calendar for the open version: dated windows (the grocers' promotional week starts on a Wednesday),
    one mechanic per event — the one that sets the volume shape — an uplift assumption, and the funding: the price
    reduction and scan funding per case, a fixed fee where there is a catalogue page or a display, retail-media money,
    or a drawdown on the account's annual co-op envelope.

    The mix is the trade's, not a brochure: ambient grocery promotes on price, so two events in three are price-led and
    about half of those carry a catalogue or display fee. Around them, the non-price families as they actually occur:
    two display-only gondola ends (one funded from the co-op envelope), a Christmas seasonal display on the family-size
    fruit cans, a points offer with retail-media funding, and a clearance run-out of the 825 g fruit salad ahead of its
    delisting at Westbrook. Sampling and bonus packs are on the register with no event — rare on cans."""
    v = lv_id(latest_closed)
    mat = {m.material_code: m for m in materials}
    def avg_list(group: str) -> float:
        ms = [mat[c] for c in (PROMO_GROUPS[group][1] if group in PROMO_GROUPS else [group])]      # a promotion is on a group or on one product
        return sum(list_base(m) for m in ms) / len(ms)
    period_start = {p["period"]: p["period_start"] for p in periods(weeks)}
    plan = [  # (account, promo group, period, offset days into the period, length days, mechanic, uplift, tpr % of list, catalogue)
        ("WES", "PG_VALLEY_410", f"{plan_fy}P05", 9, 14, "half_price", 1.10, 0.25, True),
        ("CAR", "PG_CUPS_4PK",   f"{plan_fy}P06", 2, 7,  "price_cut",  0.60, 0.18, False),
        ("WES", "PG_BEANS_SPAG", f"{plan_fy}P06", 16, 7, "multi_buy",  0.45, 0.12, False),
        ("CAR", "PG_VALLEY_410", f"{plan_fy}P07", 9, 14, "half_price", 1.00, 0.25, True),
        ("MER", "PG_REDGUM",     f"{plan_fy}P08", 2, 14, "price_cut",  0.50, 0.15, True),
        ("WES", "PG_CUPS_4PK",   f"{plan_fy}P08", 16, 7, "price_cut",  0.70, 0.18, False),
        ("CAR", "PG_BEANS_SPAG", f"{plan_fy}P09", 9, 7,  "multi_buy",  0.45, 0.12, False),
        ("WES", "PG_REDGUM",     f"{plan_fy}P10", 2, 14, "price_cut",  0.55, 0.15, True),
        ("WES", "PG_VALLEY_410", f"{plan_fy}P11", 9, 14, "half_price", 1.10, 0.25, True),
        ("CAR", "PG_CUPS_4PK",   f"{plan_fy}P12", 16, 7, "price_cut",  0.60, 0.18, False),
        ("CAR", "PG_VALLEY_410", f"{plan_fy + 1}P02", 9, 14, "half_price", 1.00, 0.25, True),
        ("WES", "PG_CUPS_4PK",   f"{plan_fy + 1}P03", 2, 7,  "price_cut",  0.70, 0.18, False),
        ("WES", "PG_ROSSO_JARS", f"{plan_fy}P09", 16, 7, "multi_buy",  0.50, 0.15, False),
        ("CAR", "PG_ROSSO_JARS", f"{plan_fy + 1}P01", 9, 14, "price_cut", 0.55, 0.18, True),
    ]
    beyond_price = [  # the other families: (account, promo group or product, period, offset, days, mechanic, uplift, dip, tpr % of list, funding)
        ("WES", "FRUIT_SAL-CAN_825", f"{plan_fy}P06", 9, 14, "clearance",      0.40, 0.00, 0.30, {}),
        ("CAR", "PG_VALLEY_825",   f"{plan_fy}P06", 16, 14, "seasonal_event", 0.35, 0.10, 0.00, {"fixed_fee": 10000.0, "_fee_code": "GEF"}),
        ("WES", "PG_BEANS_SPAG",   f"{plan_fy}P08", 9, 14, "gondola_end",    0.30, 0.05, 0.00, {"fixed_fee": 12000.0, "_fee_code": "GEF"}),
        ("CAR", "PG_REDGUM",       f"{plan_fy}P09", 23, 14, "gondola_end",   0.30, 0.05, 0.00, {"envelope_drawdown": 10000.0}),
        ("WES", "PG_ROSSO_JARS",   f"{plan_fy}P12", 9, 14, "points_offer",   0.10, 0.00, 0.00, {"media_fee": 12000.0}),
    ]
    scan_accounts = {a[0] for a in ACCOUNTS if a[11] == "Y"}
    rows = []
    def add(eid, acct, grp, period, off, days, mech, uplift, dip, tpr, scan, funding):
        start = period_start[period].fromordinal(period_start[period].toordinal() + off)   # a Wednesday: the grocers' week
        end = start.fromordinal(start.toordinal() + days - 1)
        rows.append({"event_id": eid, "version_id": v, "account_code": acct, "promo_group_code": grp,
                     "window_start": start.isoformat(), "window_end": end.isoformat(), "mechanic": mech,
                     "uplift_pct": uplift, "dip_pct": dip, "tpr_per_case": tpr, "scan_funding_per_case": scan,
                     "fixed_fee": funding.get("fixed_fee", 0.0), "media_fee": funding.get("media_fee", 0.0),
                     "envelope_drawdown": funding.get("envelope_drawdown", 0.0), "status": "agreed", "owner": "trade.marketing@caldera",
                     "baseline_version": v, "_fee_code": funding.get("_fee_code", "CATF")})
    for i, (acct, grp, period, off, days, mech, uplift, tpr_pct, catalogue) in enumerate(plan, start=1):
        add(f"EV-{plan_fy}-{i:03d}", acct, grp, period, off, days, mech, uplift, 0.15, round(avg_list(grp) * tpr_pct, 2),
            1.50 if acct in scan_accounts else 0.0, {"fixed_fee": 15000.0} if catalogue else {})
    # numbered after the ids the promotions system's next export already uses (015–018)
    for i, (acct, grp, period, off, days, mech, uplift, dip, tpr_pct, funding) in enumerate(beyond_price, start=19):
        add(f"EV-{plan_fy}-{i:03d}", acct, grp, period, off, days, mech, uplift, dip, round(avg_list(grp) * tpr_pct, 2),
            1.50 if acct in scan_accounts and tpr_pct else 0.0, funding)
    return rows


def promo_neighbours(events: list[dict]) -> list[dict]:
    """The neighbour lines declared on events: a promoted range taking volume from (or lending it to) a neighbouring
    range of our own at the same account, as a rate on the neighbour's baseline in the event's window. Declared, never
    estimated; one is seeded — the Valley Gold 410 g half price at Westbrook takes shoppers from the 825 g cans."""
    first = next(e for e in events if e["account_code"] == "WES" and e["promo_group_code"] == "PG_VALLEY_410")
    return [{"neighbour_id": "NB-0001", "version_id": first["version_id"], "event_id": first["event_id"], "scope_material": "PG_VALLEY_825",
             "effect_type": "cannibalisation", "rate": -0.12, "entered_by": "trade.marketing@caldera", "entered_at": "2026-11-03T09:00:00",
             "note": "half price on the 410 g cans takes family-size shoppers from the 825 g cans"}]


# the business's own terms (ambiguity #476 (b)): each named once, with its basis — which of the terms' facts it is an instance of —
# and what else the business says of it. Flow position, conditionality and settlement timing are independent; the band is presentation
TERMS = [  # (term, name, basis, flow position, conditionality, settlement timing, band)
    ("standing_discount",   "Standing discount",   "pct_of_list",    "on_invoice",  "unconditional", "in_period",    "on_invoice"),
    ("retro_rebate",        "Retro rebate",        "pct_of_invoice", "off_invoice", "unconditional", "quarterly",    "volume_terms"),
    ("volume_rebate",       "Volume rebate",       "pct_of_invoice", "off_invoice", "volume",        "annual_retro", "volume_terms"),
    ("warehouse_allowance", "Warehouse allowance", "pct_of_invoice", "off_invoice", "unconditional", "in_period",    "service"),
    ("settlement_discount", "Settlement discount", "pct_of_invoice", "off_invoice", "payment",       "in_period",    "payment"),
    ("coop_envelope",       "Co-op envelope",      "lump_sum",       "off_invoice", "event",         "annual_retro", "promotion"),
]


def term_names() -> list[dict]:
    return [{"term": t, "term_name": n, "driver_basis": b, "flow_position": f, "conditionality": c, "settlement_timing": s, "band": d, "ord": i}
            for i, (t, n, b, f, c, s, d) in enumerate(TERMS, start=1)]


def terms_register() -> list[dict]:
    """What is agreed with each account: a rate or an amount on one of the business's named terms, from a date. The term says its
    basis and where it lands; the row says who, how much and when."""
    def t(acct, code, term, rate, note="", valid_to=""):
        return {"account_code": acct, "instrument_code": f"{acct}-{code}", "term": term, "rate": rate, "scope_material": "ALL",
                "valid_from": "2026-06-29", "valid_to": valid_to, "note": note}
    rows = []
    for acct, *_ in ACCOUNTS:
        if acct in ("WES", "CAR"):
            rows += [t(acct, "RR", "retro_rebate", 0.025), t(acct, "VR", "volume_rebate", 0.015, "accrual rate; tier reached is a true-up"),
                     t(acct, "WA", "warehouse_allowance", 0.010)]
            # the annual co-op envelope: an amount committed for the year, spent by the events that draw on it — the money
            # is counted once, at the event; the agreement reads committed, drawn and remaining
            rows.append(t(acct, "COOP", "coop_envelope", 120000.0 if acct == "WES" else 90000.0,
                          "annual co-op envelope; drawn by events, counted at the event", "2027-06-27"))
        elif acct == "MER":
            rows += [t(acct, "SD", "standing_discount", 0.030), t(acct, "RR", "retro_rebate", 0.010), t(acct, "ST", "settlement_discount", 0.015)]
        elif acct == "CRS":
            rows.append(t(acct, "SD", "standing_discount", 0.020))
        elif acct == "HLM":                              # the distributor's margin, on the invoice, and a small rebate for the range it carries
            rows += [t(acct, "SD", "standing_discount", 0.050), t(acct, "RR", "retro_rebate", 0.010)]
        elif acct == "BRD":
            rows += [t(acct, "SD", "standing_discount", 0.040), t(acct, "RR", "retro_rebate", 0.010)]
        # ALD: contract price, no instruments; EXPJ: FOB price, no instruments
    return rows


def submissions(latest_closed: str) -> list[dict]:
    """The submission acts on file for the open cycle: who declared what complete, where, when. A submission is an act
    row, never a flag; the run derives every state from the latest act per subject and node. Seeded so the demo opens
    mid-cycle: Carters is closed through to its unit; Westbrook's contributors are in but its planner is still working;
    Merritt's account manager has not submitted; the smaller units have nothing to submit yet."""
    v = lv_id(latest_closed)
    acts = [
        # subject, node, by, on, note
        ("layer:4", "CAR",    "kam.carters@caldera",         "2026-11-04", "Range review outcomes in; Redgum relay volumes agreed with the buyer"),
        ("layer:6", "CAR",    "trade.marketing@caldera",     "2026-11-05", "Calendar agreed to P12"),
        ("layer:7", "ALL",    "portfolio.marketing@caldera", "2026-11-06", "Adult cups ramp as slipped to P07; cannibalisation held at 5%"),
        ("layer:8", "ALL",    "portfolio.marketing@caldera", "2026-11-06", "Apricot halves run-out over P08, exit P09"),
        ("layer:1", "PU_CAR", "planner.carters@caldera",     "2026-11-07", ""),
        ("layer:2", "PU_CAR", "planner.carters@caldera",     "2026-11-07", "No further adjustment this cycle"),
        ("unit",    "PU_CAR", "planner.carters@caldera",     "2026-11-07", "Carters demand complete for 2027P04 cycle"),
        ("layer:4", "WES",    "kam.westbrook@caldera",       "2026-11-05", "825 g fruit salad delisting confirmed from P07"),
        ("layer:6", "WES",    "trade.marketing@caldera",     "2026-11-06", "Two half-price events still provisional with the buyer; submitted as planned"),
    ]
    rows = [{"submission_id": f"SB-{i:04d}", "action": "submit", "version_id": v, "subject": subj, "scope_node": node,
             "submitted_by": by, "submitted_on": on, "note": note, "due_on": ""} for i, (subj, node, by, on, note) in enumerate(acts, start=1)]
    # the financial plan's steps on the same register (DEC-20261115-03): each step's due date on the cycle, set by Commercial
    # finance; two factory cost centres' opex handed over by the plant manager — the beans hall's, and the fruit hall's, accepted — and Loxton production's
    # sent back for the energy contract; nothing else in yet
    fin, plant = "finance.manager@caldera", "plant.manager@caldera"
    steps = [
        ("due", "step:revenue", "ALL", fin, "2026-11-03", "", "2026-11-13"), ("due", "step:labour", "ALL", fin, "2026-11-03", "", "2026-11-20"),
        ("due", "step:opex", "ALL", fin, "2026-11-03", "", "2026-11-20"), ("due", "step:capital", "ALL", fin, "2026-11-03", "", "2026-11-27"),
        ("submit", "step:opex", "CC_E_BEANS", plant, "2026-11-10", "Beans and spaghetti in; nothing typed over the drivers", ""),
        ("submit", "step:opex", "CC_E_FRUIT", plant, "2026-11-10", "", ""),
        ("accept", "step:opex", "CC_E_FRUIT", fin, "2026-11-12", "Agreed at the cost review", ""),
        ("submit", "step:opex", "CC_L_PROD", plant, "2026-11-11", "", ""),
        ("send_back", "step:opex", "CC_L_PROD", fin, "2026-11-12", "The electricity rate is still the old contract's", ""),
    ]
    return rows + [{"submission_id": f"SB-{len(rows) + i:04d}", "action": a, "version_id": v, "subject": subj, "scope_node": node, "submitted_by": by,
                    "submitted_on": on, "note": note, "due_on": due} for i, (a, subj, node, by, on, note, due) in enumerate(steps, start=1)]


# Finance's figures: one `enter` row per figure typed — a node of each structure, a period, volume or price, the value,
# and the demand plan at that node when it was typed (blank where Finance builds and nothing feeds) — and one `cell` row
# per account × material it wrote at that moment, naming the figure in `typed`; a release names a save
FINANCE_COLUMNS = ["edit_id", "action", "withdraws", "save_id", "version_id", "scope_customer", "scope_material", "period", "measure", "value",
                   "source_at_entry", "reason_code", "entered_by", "entered_on", "note", "typed"]
# fed or built, per account × material: the account's row (material ALL) is its default, a material row is an exception
FINANCE_SOURCE_COLUMNS = ["account_code", "material_code", "source", "declared_by", "declared_on", "note"]
BUILT_ACCOUNT = "EXPJ"                                                  # Export: Finance builds it from scratch
BUILT_MATERIALS = {"BRD": ("BEANS-CAN_3KG", "TOM_DICED-CAN_3KG", "PEACH_SL-CAN_3KG")}     # foodservice 3 kg cans at Bradfield


def finance_sources() -> list[dict]:
    """Where Finance's volume and price come from, account by account: fed by the demand plan, or built by Finance. Every
    account is fed except Export; at Bradfield three foodservice cans are built, the tender book being Finance's."""
    by, on = "finance.manager@caldera", "2026-11-02"
    rows = [{"account_code": a[0], "material_code": "ALL", "source": "built" if a[0] == BUILT_ACCOUNT else "fed", "declared_by": by, "declared_on": on,
             "note": "Export is priced and booked by Finance; the demand plan's export line is not its source" if a[0] == BUILT_ACCOUNT else ""}
            for a in ACCOUNTS]
    rows += [{"account_code": acct, "material_code": m, "source": "built", "declared_by": by, "declared_on": on,
              "note": "Foodservice tender volume — Finance holds the tender book"} for acct, mats in BUILT_MATERIALS.items() for m in mats]
    return rows


def finance_edits(shipments: list[dict], materials: list[Material], plan_fy: int, latest_closed: str) -> list[dict]:
    """Finance's figures on the latest view. Built: Export, and the three Bradfield cans, for the year's open periods at the
    grain — last year's same period, cases +4% and the list price +3%, with last year's promotional funding a case and the terms on invoiced value at last year's share. Fed: one figure typed at Merritt × pear cups ×
    P08 on 2 Nov, when the demand plan had nothing there; the listing entry of 3 Nov has since moved the source, so the
    figure is marked. A built figure is kept at the standard material: a variant's history (a bonus pack, a private
    label) is folded into the material it rolls to, since a figure there spans its variants. Each figure is typed at the
    grain where nothing stood, so the one cell it wrote is itself. Draws nothing from the random stream."""
    standard = {m.material_code: (m.parent_material or m.material_code) for m in materials}
    v, by = lv_id(latest_closed), "finance.manager@caldera"
    last = int(latest_closed[-2:])
    ly: dict[tuple[str, str, int], list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    built = {(BUILT_ACCOUNT, None)} | {(a, m) for a, ms in BUILT_MATERIALS.items() for m in ms}
    for r in shipments:
        if int(r["period"][:4]) == plan_fy - 1 and ((r["account_code"], None) in built or (r["account_code"], r["material_code"]) in built):
            c = ly[(r["account_code"], standard.get(r["material_code"], r["material_code"]), int(r["period"][-2:]))]
            c[0] += r["cases"]; c[1] += r["net_sales"]; c[2] += r["gross_sales"]
            if r["is_promo_week"] == "Y":                # what promotions took: the price reduction of a fifth of the list (history.value_shipments)
                c[3] += r["gross_sales"] * 0.20
    rows: list[dict] = []
    def add(save: str, acct: str, mat: str, period: str, measure: str, value: float, src, reason: str, on: str, note: str = "") -> None:
        eid = f"FE-{len(rows) // 2 + 1:05d}"
        row = {"edit_id": eid, "action": "enter", "withdraws": "", "save_id": save, "version_id": v,
               "scope_customer": acct, "scope_material": mat, "period": period, "measure": measure, "value": value,
               "source_at_entry": "" if src is None else src, "reason_code": reason, "entered_by": by, "entered_on": on, "note": note, "typed": ""}
        rows.extend([row, {**row, "edit_id": f"{eid}-C0001", "action": "cell", "note": "", "typed": eid}])
    add("FS-0001", "MER", "CUP_PEAR-CUP_4x120", f"{plan_fy}P08", "volume", 800.0, 0.0, "CUSTOMER", "2026-11-02T16:10:00",
        "Merritt will range pear cups from P08 at about 800 cases; the account team's listing is not in yet")
    for (acct, mat, p), (cases, ns, gs, promo) in sorted(ly.items()):
        if p <= last or cases <= 0:
            continue
        save = "FS-0002" if acct == BUILT_ACCOUNT else "FS-0003"
        on = "2026-11-04T09:30:00" if acct == BUILT_ACCOUNT else "2026-11-04T11:00:00"
        note = "Export built from last year's shipments, +4% cases, +3% price" if acct == BUILT_ACCOUNT else "Tender volume at last year's run-rate +4%, price +3%"
        add(save, acct, mat, f"{plan_fy}P{p:02d}", "volume", float(round(cases * 1.04 / 10) * 10), None, "BUILD", on, note)
        # the list price and what comes off it, each on its own basis (ambiguity #462 (n), #476 (g)): last year's funding a case, +3%, and
        # the rest as a share of what is then invoiced, returns within it — so net revenue is last year's a case, +3%
        per, listed = f"{plan_fy}P{p:02d}", round(gs / cases * 1.03, 2)
        net = round(ns / cases * 1.03, 2)
        funding = round(max(min(promo / cases * 1.03, listed - net), 0.0), 4)
        add(save, acct, mat, per, "list_price", listed, None, "BUILD", on, note)
        add(save, acct, mat, per, "funding_case", funding, None, "BUILD", on, note)
        add(save, acct, mat, per, "terms_invoice_rate", round(max(1 - net / (listed - funding), 0.0), 10), None, "BUILD", on, note)
    return rows
