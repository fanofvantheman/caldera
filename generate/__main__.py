"""Generate the synthetic client.  python -m generate [--seed N] [--out DIR]

Deterministic: the same seed produces byte-identical files, so every runner regenerates the same
input and the repository carries the recipe, never the data.
"""

from __future__ import annotations

import argparse
import random
from pathlib import Path

from . import calendar as cal
from .structures import (USEFUL_LIFE, PRODUCT_LIFE, PLANT_LANES, MAKING_BILLS, INPUT_STORAGE, STORAGE_CAPACITY, build_materials, build_bom, build_bills, split_bills, build_routes, INPUT_MATERIALS, CATEGORIES, PRODUCTS, FORMATS,
                         PROMO_GROUPS, ACCOUNTS, PROMOTIONS_MASTER, BASELINE_SOURCE, PROMO_WEEK_START, SHIP_TOS, UNIT_OF, NODES, PLANT_AREAS, LINES, LANES, COST_CENTRES)
from .history import forecast_snapshots, generate_demand, generate_prices, paid_as_amounts, value_shipments
from .registers import declare_bought_in, CONTRACT_ELEMENTS, SUPPLY_CONTRACTS, SUPPLY_CONTRACT_LINES, VARIETIES, STRATEGIC_GROWTH, strategies, key_material_buying, supply_contracts, attribute_holders, supplier_standard, customer_classes, product_classes, cut_order, delegation_limits, cover_held, contract_elements, last_season, currencies, varieties, labels, open_orders, stock_layers, life_bands, lv_id, versions, period_control, roles, verbs, composed_roles, planning_roles, profit_definitions, response_guides, agents, the_day, reports, capacity_register, assumptions, assumption_amendments, version_acts, PRIOR_CYCLE, strategic_plan, strategic_growth, version_kinds, step_horizons
from .plan import TERMS, term_names, business_plan_entries, latest_view_entries, prior_cycle_entries, promo_events, promo_neighbours, terms_register, reason_codes, submissions, finance_edits, finance_sources
from .emit import emit_all, dataclass_rows, header_only
from . import sender
from . import forecaster
from . import loads
from . import costs
from . import documents
from calc import actual_copy
from calc.purchases import period_finder
from . import season

FIRST_FY, LAST_FY, PLAN_FY = 2024, 2030, 2027   # the latest view rolls 36 periods from the cycle
LATEST_CLOSED = "2027P04"          # the last closed period: October 2026
COPIED = ("layer_entry", "reg_promo_event", "reg_promo_neighbour", "reg_finance_overlay", "reg_assumption_amend")



def primary_lines(tables: dict) -> list[dict]:
    """The primary bill's lines alone — what history was made on."""
    std = {(b["plant_code"], b["parent_material"], b["bill_code"]) for b in tables["ref_bill"] if b["is_primary"] == "Y"}
    return [b for b in tables["ref_bom"] if (b["plant_code"], b["parent_material"], b["bill_code"]) in std]

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261107)
    ap.add_argument("--out", default="data/generated")
    args = ap.parse_args()
    rng = random.Random(args.seed)

    weeks = cal.build(FIRST_FY, LAST_FY)
    history_weeks = [w for w in weeks if w.period <= LATEST_CLOSED]
    materials = build_materials()
    declare_bought_in(materials, season.asked_a_period())             # the finished goods bought in, each a bought material where it is received (ambiguity #474)

    tables = {
        "dim_week": [{**{k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in w.__dict__.items()}} for w in weeks],
        "ctl_period": period_control(weeks, LATEST_CLOSED),
        "ctl_version": versions(weeks, PLAN_FY, LATEST_CLOSED),
        "ref_version_kind": version_kinds(),          # the horizon each kind of version is named with
        "ref_step_horizon": step_horizons(),          # a step's own shorter window, never longer than the version's
        "dim_category": [{"category_code": c, "category_name": n, "trend": t} for c, (n, t) in CATEGORIES.items()],
        "dim_product": [{"product_code": p[0], "product_name": p[1], "category_code": p[2], "segment": p[3], "brand": p[4],
                         "sub_brand": p[5], "price_tier": p[6], "branded": p[7], "seasonal_flag": p[8], "campaign_input": p[9],
                         "useful_life": PRODUCT_LIFE.get(p[0], "")} for p in PRODUCTS],
        "dim_format": [{"format_code": k, "format_name": v[0], "container": v[1], "size_g": v[2], "units_per_case": v[3], "case_net_kg": v[4]} for k, v in FORMATS.items()],
        "dim_material": dataclass_rows(materials),
        "dim_input_material": [{"material_code": r[0], "material_name": r[1], "material_type": r[2], "base_uom": r[3],
                                "campaign_window": r[4], "commodity_link": r[5], "origin": r[6], "key_material": r[7], "perishable": r[8],
                                "useful_life": USEFUL_LIFE.get(r[0], "")} for r in INPUT_MATERIALS],
        "ref_making_bill": [{"bill_code": b, "bill_name": n, "plant_code": pl, "input_code": i, "output_code": o, "yield_pct": y, "conversion_cost": c}
                            for b, n, pl, i, o, y, c in MAKING_BILLS],
        "ref_promo_group": [{"promo_group_code": k, "promo_group_name": v[0], "material_code": m} for k, v in PROMO_GROUPS.items() for m in v[1]],
        "ref_bom": build_bom(materials),              # each bill's lines: the standard, and the approved alternates
        "ref_bill": build_bills(materials),           # the bills' header: standard or alternate, approval, the hours a bill adds
        "ref_key_material_buying": key_material_buying(),     # how each key material is bought at a plant, its cover and opening
        "ref_input_storage": [{"item_code": i, "storage_class": c, "units_per_pallet": u, "unit": n} for i, c, u, n in INPUT_STORAGE],
        "ref_storage_capacity": [{"node_code": n, "storage_class": c, "tier": t, "pallets": p, "rate_per_pallet_week": r, "working_limit": w}
                                 for n, c, t, p, r, w in STORAGE_CAPACITY],
        "dim_account": [{"account_code": a[0], "account_name": a[1], "channel": a[2], "sub_channel": a[3], "account_tier": a[4],
                         "route_to_market": a[5], "state": a[6], "price_list": a[7], "payment_terms_days": a[8],
                         "settlement_discount_pct": a[9], "collaborative_flag": a[10], "scan_flag": a[11], "status": "active",
                         "promotions_master": PROMOTIONS_MASTER.get(a[0], "PLAN"), "baseline_source": BASELINE_SOURCE.get(a[0], "PLAN"), "promo_week_start": PROMO_WEEK_START.get(a[0], ""),
                         "planning_unit": UNIT_OF[a[0]][0], "planning_unit_name": UNIT_OF[a[0]][1]} for a in ACCOUNTS],
        "dim_ship_to": [{"ship_to_code": s[0], "account_code": s[1], "ship_to_name": s[2], "state": s[3], "serving_node": s[4], "stores_served": s[5]} for s in SHIP_TOS],
        "dim_node": [{"node_code": n[0], "node_name": n[1], "node_kind": n[2], "roles": n[3], "ownership": n[4], "state": n[5], "status": n[6]} for n in NODES],
        "dim_plant_area": [{"plant_code": a[0], "area_code": a[1], "area_name": a[2]} for a in PLANT_AREAS],
        "dim_line": [{"line_code": l[0], "plant_code": l[1], "area_code": l[2], "line_name": l[3], "rate_uom": l[4]} for l in LINES],
        "ref_lane": [{"from_node": l[0], "to_code": l[1], "to_kind": l[2], "mode": l[3], "transit_days": l[4], "cost_per_pallet": l[5]} for l in LANES],
        "ref_route": build_routes(materials),
        # the lanes between the plants, the world's rows (ambiguity #375 (c)); the rate each opens with is the first act of its register
        "ref_plant_lane": [{"from_plant": f, "to_plant": t, "mode": m, "capacity_tonnes": c, "note": n} for f, t, m, c, n, _, _ in PLANT_LANES],
        # the labour model is declared per cost centre: by role where the entitlement accrues to the role, by name where not
        "dim_cost_centre": [{"cost_centre_code": c[0], "cost_centre_name": c[1], "parent_code": c[2], "kind": c[3],
                             "labour_model": {"factory": "role", "overhead": "name"}.get(c[3], "")} for c in COST_CENTRES],
        "reg_capacity_machine": capacity_register(weeks),
        "reg_assumption": assumptions(),
        "ref_reason_code": reason_codes(),
        **sender.reference(),
        "ref_term": term_names(),                                             # the business's own terms, each on one basis (ambiguity #476 (b))
    }
    defs, acts, asg = roles()
    tables["ctl_role_definition"], tables["ctl_role_action"], tables["ctl_role_assignment"] = defs, acts, asg
    tables["ref_verb"] = verbs()

    shipments = generate_demand(materials, history_weeks, rng, FIRST_FY)
    period_order = [p["period"] for p in cal.periods(weeks)]
    prices, terms = generate_prices(materials, rng), terms_register()
    history = {"shipments": shipments, "price_list": prices,
               "forecast_snapshot": forecast_snapshots(shipments, materials, period_order, LATEST_CLOSED, rng)}
    value_shipments(shipments, prices, terms, {t[0]: t[2] for t in TERMS}, weeks, rng)         # history is revenue and units; price is the derived figure
    paid_as_amounts(shipments, PROMO_GROUPS)                       # and what past promotions were paid beside the invoice (ambiguity #479 (d)); draws nothing
    entries = business_plan_entries(materials, shipments, PLAN_FY) + latest_view_entries(PLAN_FY, LATEST_CLOSED) + prior_cycle_entries(PLAN_FY, LATEST_CLOSED)
    events = promo_events(weeks, PLAN_FY, LATEST_CLOSED, materials)       # one calendar, re-issued through its two doors
    doors = sender.through_the_doors(events, {a[0]: PROMOTIONS_MASTER.get(a[0], "PLAN") for a in ACCOUNTS})
    plan = {
        "layer_entry": [{"entry_id": f"LE-{i:05d}", **e} for i, e in enumerate(entries, start=1)],
        **doors,
        "reg_promo_neighbour": promo_neighbours(events),
        "reg_terms": terms,
        "reg_submission": submissions(LATEST_CLOSED),
        "reg_finance_overlay": finance_edits(shipments, materials, PLAN_FY, LATEST_CLOSED),     # Finance's figures; draws nothing
        "reg_finance_source": finance_sources(),
        "reg_assumption_amend": assumption_amendments(LATEST_CLOSED),       # Finance's acts on the assumptions; draws nothing
        "reg_strategic_plan": strategic_plan(PLAN_FY, LATEST_CLOSED),         # the five-year plan and the growth beyond the latest view; draw nothing
        "reg_strategic_growth": strategic_growth(PLAN_FY),
        "reg_role": composed_roles(),                                         # the client's own roles, composed from the rights
        **supply_contracts(),                                                 # the supply contracts and their delivery places, as agreed
        **contract_elements(),                                                # the crop contracts' fields and the first estimate on each
        **planning_roles(),                                                   # role types, entitlements, roles, assignments, as set up
        "reg_report": reports(PLAN_FY, LATEST_CLOSED),                        # the reports people made: saved questions over the measure register
        # the freight rate on each lane between the plants, dated, as logistics holds it (ambiguity #375 (a), (c)): the rate it opens with
        "reg_freight_rate": [{"from_plant": f, "to_plant": t, "rate_from": p, "rate_per_pallet": r, "set_by": "supply.planner@caldera", "set_on": "2026-06-29T09:00:00"}
                             for f, t, _, _, _, r, p in PLANT_LANES],
    }
    for name in COPIED:                     # a row copied onto a version named from a base names the act it came from
        plan[name] = [{**r, "copied_from": ""} for r in plan[name]]
    plan["reg_finance_overlay"] = [{**r, "span": ""} for r in plan["reg_finance_overlay"]]    # none typed for a quarter past the months
    fcst, fcst_waiting = forecaster.run(shipments, materials, weeks, LATEST_CLOSED, {a[0]: BASELINE_SOURCE.get(a[0], "PLAN") for a in ACCOUNTS},
                                        lv_id(LATEST_CLOSED))       # after the last draw on rng above: it draws nothing
    plan.update({**fcst, "reg_door_act": plan["reg_door_act"] + fcst["reg_door_act"]})     # one act register for every door
    # closing and reopening versions, and what the cycle before's plan read from outside (ambiguity #381 (c)); draws nothing
    plan["reg_version_act"] = version_acts(PLAN_FY, LATEST_CLOSED, plan["fcst_run"],
                                           sorted({(r["sender_file"], r["taken_in_at"]): r for r in plan["tpm_event"]}.values(), key=lambda r: r["sender_file"]))
    waiting = sender.next_export(events, {p["period"]: p["period_start"] for p in cal.periods(weeks)}, PLAN_FY)
    periods = cal.periods(weeks)
    tables["ref_open_order"] = open_orders(periods, LATEST_CLOSED)      # the ERP's open orders, each due date as planning saw it (ambiguity #303 (e))
    tables["ref_stock_layer"] = stock_layers()
    tables["ref_life_band"] = life_bands()                               # the bands stock is read in by days of life left (ambiguity #336 (e))
    tables["ref_variety"] = varieties()                                  # each crop's varieties and the window each comes in (ambiguity #299 (c))
    tables["ref_label"] = labels()                                       # the world's words for the build's (ambiguity #304 (b))
    # what a gap is cut and judged by (ambiguity #343 (d), (e), (o)): the classes, the order of the cut, the limits, the cover
    tables["ref_customer_class"] = customer_classes(ACCOUNTS)
    tables["ref_cut_order"] = cut_order()
    tables["ref_delegation_limit"] = delegation_limits()
    tables["ref_cover_held"] = cover_held()
    tables["ref_supplier_standard"] = supplier_standard()              # in full's tolerance and the level expected (ambiguity #335 (a))
    tables["ref_attribute_holder"] = attribute_holders()                 # which of a source's attributes the ERP holds, which planning keeps (ambiguity #334 (a))
    tables["ref_currency"] = currencies()                                # the rate each currency a price is quoted in is read through (ambiguity #306 (e))
    tables["ref_crop_intake"] = last_season()[1]                         # last season's intake delivered by field (ambiguity #305 (b))
    tables.update(costs.reference(periods))           # the entities, their ledgers' cost centres, the mapping, the chart
    tables.update(costs.labour_registers(periods))    # the agreements, positions by role, people by name, on-costs
    tables["ref_entitlement_kind"] = costs.entitlement_kinds()
    plan["reg_entitlement"] = tables.pop("reg_entitlement")      # the agreements' entitlements, each with its clause: a register People keeps
    history["cost_actual"] = costs.cost_actuals(shipments, tables["ref_route"], periods, LATEST_CLOSED, args.seed)   # a stream of its own
    plan["reg_schedule_edit"] = costs.schedule_edits(lv_id(LATEST_CLOSED), history["cost_actual"],
                                                     [p["period"] for p in periods if p["period"] <= LATEST_CLOSED][-12:])   # the opex schedule's acts; draws nothing
    plan["reg_schedule_edit"] = [{**r, "copied_from": ""} for r in plan["reg_schedule_edit"]]
    tables.update(costs.capex_reference())              # the asset classes and the fixed-asset register as loaded
    tables.update(costs.standard_inputs(INPUT_MATERIALS))   # each input's price and index; each line's crew
    plan["reg_capex"] = costs.capex_items(PLAN_FY, LATEST_CLOSED, PRIOR_CYCLE["closed_on"])      # the capital plan's items on each version; draws nothing
    plan["reg_purchase_act"] = costs.purchase_acts()                    # the buyer's acts on the purchase plan; draws nothing
    # each season as its owners pushed it: the crop's allocation, the bills in use outside the campaign, the buying that follows,
    # and what stands from the season before when a plan opens (ambiguity #470, #471); draws nothing
    of = period_finder(periods)
    closes = {p["period"]: p["period_end"] for p in periods}
    plans = [v for v in tables["ctl_version"] if v["version_kind"] != "actual" and v["from_period"]]
    yields = {c[0]: (c[3], float(c[10])) for c in SUPPLY_CONTRACTS if c[4] == "seasonal"}
    seasons = season.rows(
        sorted(plans, key=lambda v: (v["from_period"], v["version_id"])), periods, weeks, materials,
        [{"plant_code": pl, "input_code": yields[c][0], "variety": v, "quantity": a * yields[c][1]} for c, _, _, a, v, _, pl in CONTRACT_ELEMENTS],
        {v[0]: v[3] for v in VARIETIES}, {r[0]: r[4] for r in INPUT_MATERIALS}, tables["ref_bill"], tables["ref_bom"], MAKING_BILLS, STRATEGIC_GROWTH,
        tables["ref_key_material_buying"], {(next(c[3] for c in SUPPLY_CONTRACTS if c[0] == l[0]), l[1]): (l[0], float(l[2])) for l in SUPPLY_CONTRACT_LINES if l[2] != ""},
        season.on_order(plans, tables["ref_open_order"], closes, of))
    plan["reg_allocation"], plan["reg_bill_in_use"] = seasons["reg_allocation"], seasons["reg_bill_in_use"]
    plan["reg_purchase_act"] += [{**r, "copied_from": ""} if "copied_from" in plan["reg_purchase_act"][0] else r for r in seasons["reg_purchase_act"]]
    tables["ref_opening_stock"] = seasons["ref_opening_stock"]
    plan["reg_unit_cost_act"] = costs.unit_cost_acts()                  # a component typed over its drivers; draws nothing
    plan["reg_cost_pool_rule"] = costs.pool_rules()                     # the map onto the cost pools, as set up; draws nothing
    plan["reg_profit_definition"] = profit_definitions()                # the definitions of profit and the one steered by (ambiguity #425)
    plan["reg_response_guide"] = response_guides()                      # the business's guide for a response (ambiguity #440 (b))
    plan.update(strategies())                                           # the business's strategy: statements and priority by cell (ambiguity #456 (a))
    plan.update(agents())                                               # the agents, and what an agent may do on each act (ambiguity #426)
    plan["reg_the_day"] = the_day()                                     # the day it is in the world, never the machine's (ambiguity #451 (a))
    history["cost_actual"] += costs.capex_actuals(shipments, tables["ref_route"], periods, LATEST_CLOSED, plan["reg_capex"])   # draws nothing
    history["cost_actual"] += costs.bought_in_actuals(shipments, materials, periods, LATEST_CLOSED)   # the finished goods bought in, at what they cost; draws nothing
    history["cost_actual"] += costs.material_actuals(shipments, tables["ref_route"], primary_lines(tables), INPUT_MATERIALS, periods, LATEST_CLOSED, args.seed)   # a stream of its own
    # each plan's own actuals (ambiguity #417 (xiv)): the actuals for its actual periods, copied into it as of its naming, at
    # the grain they are held — what naming writes for a plan named in the face, written here for the plans named before; draws nothing
    cal_fy = [(p["period"], int(p["fiscal_year"])) for p in periods]
    for name in actual_copy.TABLES:
        plan[name] = []
    for v in tables["ctl_version"]:
        if v["version_kind"] == "actual":
            continue
        cp = actual_copy.from_rows(v["version_id"], shipments, history["cost_actual"],
                                   actual_copy.actual_periods(cal_fy, v["from_period"], v["horizon_start"]), "actuals", v["named_on"])
        for name, rows in cp.items():
            plan[name] += rows
    tables.update(loads.structure_loads(tables))        # the load before, and one member the client has not finished; draws nothing
    tables["ref_product_class"] = product_classes(tables["dim_material"])      # every product the load holds, classed (ambiguity #343 (d))
    # the bills cut by where each lives (ambiguity #392): the ERP's extract, and the bills planning holds before the ERP does
    cut = split_bills(tables["ref_bill"], tables["ref_bom"])
    tables["ref_bill"], tables["ref_bom"] = cut["ref_bill"], cut["ref_bom"]
    plan["reg_bill"], plan["reg_bill_line"] = cut["reg_bill"], cut["reg_bill_line"]
    manifest = emit_all(Path(args.out), tables, history, plan, args.seed, outbox={**waiting, **fcst_waiting})
    # registers with nothing in them yet: the sourcing rules declared over the primary route, production typed over the
    # requirement (DEC-20261117-02 points 3, 8) — their headers alone
    # the sign-offs once given on a stage: nobody gives one any more (ambiguity #468 (b)); the register stays for those given
    header_only(Path(args.out) / "plan" / "reg_stage_act.csv", ["act_id", "version_id", "stage", "action", "reason", "entered_by", "entered_at"])
    header_only(Path(args.out) / "plan" / "reg_stage_setting.csv", ["stage", "kept", "reason", "entered_by", "entered_at"])
    # who sees a fact (ambiguity #364): no act yet — every fact open, the default; the organisation says which are controlled
    header_only(Path(args.out) / "plan" / "reg_fact_access.csv", ["fact", "access", "set_by", "set_on"])
    # the business's own names for the dimensions and levels, and a fact's grain set under Admin (ambiguity #414 (d), (f)): a
    # business that says banner for account is a story's rows (charter rule 10); Caldera says none — the headers alone
    header_only(Path(args.out) / "plan" / "reg_dimension_name.csv", ["dimension", "level", "name", "plural", "set_by", "set_on"])
    header_only(Path(args.out) / "plan" / "reg_fact_grain.csv", ["act_id", "fact", "dimension", "level", "role", "ord", "set_by", "set_on"])
    # a planner's spread of a no member's figures across the members under its parent, in an open plan (ambiguity #417 (c)): none yet
    header_only(Path(args.out) / "plan" / "reg_fact_spread.csv", ["act_id", "fact", "version_id", "dimension", "level", "parent", "member", "share", "set_by", "set_on"])
    # how the models after an override or a port are recalculated (DEC-20261119-01 point 5): no act yet — manual, the default
    header_only(Path(args.out) / "plan" / "reg_recalc_setting.csv", ["act_id", "mode", "reason", "entered_by", "entered_at"])
    header_only(Path(args.out) / "plan" / "reg_supersession.csv", ["act_id", "link_id", "action", "version_id", "kind", "from_material", "to_material", "share",
                                                                   "uplift_pct", "uplift_reason", "switch", "switch_week", "end_week", "accounts", "reason",
                                                                   "entered_by", "entered_at"])
    # the workflow of the plan (ambiguity #377 (b), (f)): the acts on a fact — a push, so far — and the closing and reopening
    # of a review; none yet. And freight typed by logistics against the transfers standing in the main plan (#377 (c))
    header_only(Path(args.out) / "plan" / "reg_fact_act.csv", ["act_id", "version_id", "fact", "place", "act", "reason", "entered_by", "entered_at", "by_agent", "process"])
    # what is written on a review page at each copy (ambiguity #409 (f)): none until a planner writes some
    header_only(Path(args.out) / "plan" / "reg_page_commentary.csv", ["act_id", "version_id", "page", "member", "words", "entered_by", "entered_at"])
    header_only(Path(args.out) / "plan" / "reg_review_act.csv", ["act_id", "version_id", "review", "act", "reason", "entered_by", "entered_at", "by_agent"])
    # a cut of an IBP plan announced, moved, withdrawn or taken (ambiguity #442 (b)): nothing announced as set up
    header_only(Path(args.out) / "plan" / "reg_cut.csv", ["act_id", "act", "version_id", "moment", "note", "reason", "cut_no", "entered_by", "entered_at"])
    header_only(Path(args.out) / "plan" / "reg_transfer_freight.csv", ["act_id", "version_id", "input_code", "from_plant", "to_plant", "period", "amount",
                                                                       "entered_by", "entered_at"])
    # the planned requirement standing in an IBP plan, pushed whole from a purchasing plan a plant at a time (ambiguity #387 (f)):
    # none until one is; until then the main plan reads the calculation
    header_only(Path(args.out) / "plan" / "reg_planned_requirement.csv", ["act_id", "version_id", "input_code", "plant_code", "period", "quantity", "calculated",
                                                                          "adjusted", "reason", "entered_by", "entered_at"])
    # the ERP's orders as seen during the cycle, after the extract the world loads (ambiguity #388 (d)): none until one is seen; and
    # the orders standing in an IBP plan, pushed by their owner a plant at a time (#388 (e))
    header_only(Path(args.out) / "plan" / "reg_open_order.csv", ["act_id", "order_no", "line_no", "supplier", "source_code", "input_code", "plant_code", "quantity", "ordered_on", "delivered_on", "delivered_quantity", "due_date", "seen_on", "request_ref"])
    # each pushed order line carries the reference it came with and what its owner said it answers (ambiguity #391 (c), (d))
    header_only(Path(args.out) / "plan" / "reg_scheduled_receipt.csv", ["act_id", "version_id", "order_no", "line_no", "supplier", "source_code", "input_code", "plant_code", "quantity", "ordered_on", "delivered_on", "delivered_quantity", "due_date", "seen_on", "request_ref",
                                                                        "link", "link_reason", "linked_by", "linked_at", "entered_by", "entered_at"])
    header_only(Path(args.out) / "plan" / "reg_sourcing.csv", ["act_id", "node_code", "material_code", "plant_code", "share", "reason", "entered_by", "entered_at"])
    header_only(Path(args.out) / "plan" / "reg_production_act.csv", ["act_id", "action", "withdraws", "version_id", "material_code", "plant_code", "period",
                                                                     "quantity", "reason", "entered_by", "entered_at"])
    documents.write(Path(args.out))                     # the renegotiated agreement, waiting as text to be taken in; draws nothing
    c = manifest["counts"]
    print(f"generated: {c['dim_material']} materials, {c['dim_ship_to']} ship-tos, {c['dim_week']} weeks, "
          f"{c['shipments']} shipment rows, {c['forecast_snapshot']} forecast snapshot rows, {c['price_list']} price rows, {c['ref_bom']} bom lines, {c['reg_capacity_machine']} capacity rows, "
          f"{c['layer_entry']} layer entries, {c['tpm_event']} promo events from the sender and {c['reg_promo_event']} typed, "
          f"{c['reg_door_act']} door acts, {c['reg_terms']} terms; waiting from the sender: {sender.NEXT_FILE}; "
          f"{c['fcst_series']} forecast rows in run {forecaster.FIRST_RUN}, waiting from the forecasting system: {forecaster.NEXT_RUN}")


if __name__ == "__main__":
    main()
