"""Registers the plan reads: the version control, roles, the capacity register, planning
assumptions, campaign windows. Small, declared, effective-dated where it matters."""

from __future__ import annotations

from .calendar import Week, periods
from .structures import LINES, COST_CENTRES


# What each kind of version reaches by default: the periods by month planned after its from point, then quarters. A
# version's horizon is set from its kind when it is named and is the version's own from then on.
VERSION_KINDS = [
    # kind, label, periods, quarters, says, the process that owns plans of this kind (DEC-20261115-03 point 1 — a
    # deployment's declaration: a finance-only one gives the latest view to financial planning)
    ("actual", "Actuals", 0, 0, "what happened, closed by the period; nothing is planned on it", "actuals"),
    ("business_plan", "Business plan", 12, 0, "the fiscal year it is named for, every period of it planned", "finplan"),
    ("latest_view", "Latest view", 18, 0, "eighteen periods by month from the last actual one, past the year end", "ibp"),
]
# A step may plan a shorter window than the version, never a longer one: the lesser of the two is planned.
STEP_HORIZONS = [
    # step, label, periods, says
    ("opex_schedule", "Opex schedule", 12, "a rolling year: the twelve periods after the version's last actual one"),
]


def version_kinds() -> list[dict]:
    return [{"version_kind": k, "kind_label": l, "horizon_periods": p, "horizon_quarters": q, "says": s, "ord": i, "process": pr}
            for i, (k, l, p, q, s, pr) in enumerate(VERSION_KINDS, start=1)]


def step_horizons() -> list[dict]:
    return [{"step": k, "step_label": l, "horizon_periods": p, "says": s, "ord": i} for i, (k, l, p, s) in enumerate(STEP_HORIZONS, start=1)]


def versions(weeks: list[Week], plan_fy: int, latest_closed: str) -> list[dict]:
    """Every forward view is a version, named by the cycle that produced it, with a reach and a horizon.
    ACTUAL is the closed history; B<year>01 the business plan for the year (FY27 P01 | Budget); F<first planned period> the latest view
    produced by a cycle, calculated 36 periods from the period after the one it closed; scenarios hang off the version they were read against.
    The from point is the last period a version treats as actual, fixed when it is named: the business plan has none in
    its year (it was made before the year began), the latest view the period its cycle closed. The horizon — periods by
    month after the from point, then quarters — is set from the version's kind when it is named."""
    kind = {k: (p, q) for k, _, p, q, _, _ in VERSION_KINDS}
    rows = [
        {"version_id": "ACTUAL", "version_kind": "actual", "cycle": "", "fiscal_year": "", "horizon_start": weeks[0].period,
         "horizon_end": latest_closed, "calendar_variant": "4-4-5", "standard_version": "STD-FY2027", "reference_version": "",
         "status": "closed", "owner": "finance", "named_on": "2026-10-26", "from_period": latest_closed},
        {"version_id": bp_id(plan_fy), "version_kind": "business_plan", "cycle": f"AOP FY{plan_fy}", "fiscal_year": plan_fy,
         "horizon_start": f"{plan_fy}P01", "horizon_end": f"{plan_fy}P12", "calendar_variant": "4-4-5", "standard_version": "STD-FY2027",
         "reference_version": "", "status": "frozen", "owner": "finance", "named_on": "2026-06-15", "from_period": f"{plan_fy - 1}P12"},
        # the cycle before's plan, as the business closed it (ambiguity #381 (c)): named open, closed by an act (`version_acts`)
        {"version_id": prior_lv_id(latest_closed), "version_kind": "latest_view", "cycle": f"IBP {_prev(latest_closed)}", "fiscal_year": plan_fy,
         "horizon_start": _next(_prev(latest_closed)), "horizon_end": f"{plan_fy + 3}P{int(_prev(latest_closed)[-2:]):02d}", "calendar_variant": "4-4-5",
         "standard_version": "STD-FY2027", "reference_version": bp_id(plan_fy), "status": "open", "owner": "finance", "named_on": PRIOR_CYCLE["named_on"],
         "from_period": _prev(latest_closed)},
        {"version_id": lv_id(latest_closed), "version_kind": "latest_view", "cycle": f"IBP {latest_closed}", "fiscal_year": plan_fy,
         "horizon_start": f"{plan_fy}P05", "horizon_end": f"{plan_fy + 3}P04", "calendar_variant": "4-4-5", "standard_version": "STD-FY2027",
         "reference_version": bp_id(plan_fy), "status": "open", "owner": "finance", "named_on": "2026-11-02", "from_period": latest_closed},
    ]
    for r in rows:
        r["horizon_periods"], r["horizon_quarters"] = kind[r["version_kind"]]
    return rows


def period_control(weeks: list[Week], latest_closed: str) -> list[dict]:
    rows = []
    for p in periods(weeks):
        state = "CLOSED" if p["period"] <= latest_closed else ("OPEN" if p["period"] == _next(latest_closed) else "FUTURE")
        rows.append({**p, "period_start": p["period_start"].isoformat(), "period_end": p["period_end"].isoformat(), "state": state})
    return rows


def lv_id(latest_closed: str) -> str:
    """A forecast's key: its kind and its first planned period — the plan from that period on (DEC-20261118-03 point 5)."""
    return "F" + _next(latest_closed).replace("P", "")


def prior_lv_id(latest_closed: str) -> str:
    """The latest view of the cycle before: its first planned period the last closed one."""
    return lv_id(_prev(latest_closed))


# The cycle before, as the business ran it (ambiguity #381 (c)) — the storyline's values: when its plan was named, and the
# act that closed it as the next cycle began. Its entries are `plan.prior_cycle_entries`; what it read from outside, the
# arrivals the current cycle took (the story's simplification: the cycle before's own run and file are not in the world).
PRIOR_CYCLE = {"named_on": "2026-10-05", "closed_by": "ibp.manager@caldera", "closed_on": "2026-11-02T08:30:00",
               "reason": "the cycle closed: the plan of record for its cycle", "taken_on": "2026-10-05T09:00:00"}


def bp_id(plan_fy: int) -> str:
    """A budget's key: its kind and its first planned period, the year's first."""
    return f"B{plan_fy}01"


def _prev(period: str) -> str:
    fy, p = int(period[:4]), int(period[-2:])
    return f"{fy}P{p - 1:02d}" if p > 1 else f"{fy - 1}P12"


def _next(period: str) -> str:
    fy, p = int(period[:4]), int(period[-2:])
    return f"{fy}P{p + 1:02d}" if p < 12 else f"{fy + 1}P01"


# --- roles: a role is a bundle of actions; an assignment binds a principal at a node of a hierarchy -----------------

ROLE_DEFINITIONS = [
    ("DEMAND_PLANNER",       "Demand planner",            "Owns the statistical baseline and the baseline adjustment; the unconstrained demand plan is the sum."),
    ("KEY_ACCOUNT_MANAGER",  "Key account manager",       "Owns distribution and the customer structure for the accounts held."),
    ("TRADE_MARKETING",      "Trade marketing",           "Owns the promotions calendar and the promotion mapping review."),
    ("SALES_FINANCE",        "Sales finance",             "Owns the terms register, the price list and the gross-to-net."),
    ("PORTFOLIO_MARKETING",  "Portfolio marketing",       "Owns innovation and lifecycle exit, and the commercial side of the material structure."),
    ("SUPPLY_PLANNER",       "Supply planner",            "Owns the capacity registers, routes, the production policy entry and the supply constraint."),
    ("MATERIALS_PLANNER",    "Materials planner",         "Owns the material balance by key material and plant: what is bought, and what moves between plants."),
    ("PROCUREMENT",          "Procurement manager",       "Owns what materials cost: supplier prices and freight contracts."),
    ("NETWORK_PLANNER",      "Network planner",           "Owns nodes, lanes, sourcing rules and service levels."),
    ("PLANT_MANAGER",        "Plant manager",             "Accepts the production policy and tier steps within site authority; budget holder for the factory cost centres."),
    ("QUALITY",              "Quality and technical",     "Owns yield assumptions, shelf life and specification-driven recipe versions."),
    ("PEOPLE",               "People and culture",        "Holds the position register, roster patterns, the agreement register and unproductive-hours assumptions."),
    ("COMMERCIAL_FINANCE",   "Commercial finance",        "Owns plans, assumptions, the standard, the schedule, the balance sheet and reconciliation at entry."),
    ("RECONCILIATION_OWNER", "Reconciliation owner",      "Enters allocation and timing deltas and records the decision as the named latest view."),
    ("EXECUTIVE",            "Executive",                 "Accepts the decision that resets the reference; approves the business plan and capital."),
    ("HEAD_OF_DEMAND",       "Head of demand planning",   "Leads the demand plan: every unit's demand rolls to them; they alone submit the plan."),
    ("ADMINISTRATOR",        "Administrator",             "Installs the plan and can always set up roles, whoever else may: the one fixed way in."),
    ("PLAN_READER",          "Plan reader",               "Reads the plan and its readings at a scope and nothing else."),
    ("PLAN_ADMINISTRATOR",   "Plan administrator",        "Closes and reopens the plans of a kind (ambiguity #350)."),
    ("AUDITOR",              "Auditor",                   "Reads everything, changes nothing."),
]

ROLE_ACTIONS = {
    "DEMAND_PLANNER":       ["layer.1.enter", "layer.2.enter", "layer.1.withdraw", "layer.2.withdraw", "layer.1.submit", "layer.2.submit", "layer.1.reopen", "layer.2.reopen",
                             "demand.unit.submit", "demand.unit.reopen", "read.plan", "read.reading", "read.drill", "read.health"],
    "HEAD_OF_DEMAND":       ["layer.1.enter", "layer.2.enter", "layer.1.withdraw", "layer.2.withdraw", "layer.1.submit", "layer.2.submit", "layer.1.reopen", "layer.2.reopen",
                             "demand.unit.submit", "demand.unit.reopen", "demand.plan.submit", "demand.plan.reopen", "read.plan", "read.reading", "read.drill", "read.health"],
    "KEY_ACCOUNT_MANAGER":  ["layer.4.enter", "layer.9.enter", "layer.4.withdraw", "layer.4.submit", "layer.4.reopen", "structure.customer.maintain", "mapping.accept", "mapping.alter", "read.plan", "read.reading", "read.drill"],
    "TRADE_MARKETING":      ["layer.6.enter", "layer.6.withdraw", "layer.6.submit", "layer.6.reopen", "register.promo_calendar.maintain", "mapping.accept", "mapping.alter", "read.plan", "read.reading", "read.drill"],
    "SALES_FINANCE":        ["register.terms.maintain", "register.price_list.maintain", "overlay.finance.enter", "mapping.accept", "mapping.alter", "read.plan", "read.reading", "read.drill"],
    "PORTFOLIO_MARKETING":  ["layer.7.enter", "layer.8.enter", "layer.7.withdraw", "layer.8.withdraw", "layer.7.submit", "layer.8.submit", "layer.7.reopen", "layer.8.reopen", "structure.material.maintain", "mapping.accept", "mapping.alter", "read.plan", "read.reading", "read.drill"],
    "SUPPLY_PLANNER":       ["delta.supply.enter", "register.capacity.machine.maintain", "register.capacity.labour.maintain", "register.capacity.storage.maintain", "register.routes.maintain", "register.downtime.maintain", "structure.material.maintain", "structure.location.maintain", "bom.version.release", "run.plan", "read.plan", "read.reading", "read.drill", "read.health", "read.screen.material_balance", "read.screen.my_plans", "read.screen.supply_plan"],
    "MATERIALS_PLANNER":    ["register.supply_plan.maintain", "read.plan", "read.reading", "read.drill", "read.screen.material_exposure", "read.screen.sources_of_supply", "read.screen.supplier_performance", "read.screen.supply_plan", "read.screen.bills_in_use"],
    "PROCUREMENT":          ["register.supply_plan.maintain", "register.supplier_price_list.maintain", "register.freight_contract.maintain", "read.plan", "read.reading", "read.drill"],
    "NETWORK_PLANNER":      ["register.sourcing.maintain", "register.service_level.maintain", "register.capacity.logistics.maintain", "structure.location.maintain", "read.plan", "read.reading", "read.drill"],
    "PLANT_MANAGER":        ["policy.production.accept", "tier.step.accept", "headcount.enter", "schedule.line.enter", "capex.project.enter", "read.plan", "read.reading", "read.drill", "read.health", "read.screen.material_balance"],
    "QUALITY":              ["register.yield.maintain", "register.shelf_life.maintain", "read.plan", "read.reading", "read.drill"],
    "PEOPLE":               ["structure.position.maintain", "register.agreement.maintain", "register.unproductive_hours.maintain", "read.plan", "read.reading", "read.pay"],
    "COMMERCIAL_FINANCE":   ["register.assumptions.maintain", "register.cost_input.maintain", "capex.project.enter",
                             "review.revenue.close", "review.labour.close", "review.opex.close", "review.capital.close", "register.cost_centre_map.maintain", "schedule.line.enter", "register.timing_policy.maintain", "register.customs.maintain", "register.hedge_book.maintain", "register.calendar.maintain", "version.name", "version.declare_reference", "scenario.create", "standard.derive", "standard.declare", "cycle.open", "cycle.close", "run.plan", "read.plan", "read.reading", "read.drill", "read.health", "read.proof", "read.pay"],
    "RECONCILIATION_OWNER": ["delta.allocation.enter", "delta.timing.enter", "shaping.enter", "register.customer_priority.maintain", "scenario.promote", "decision.record", "review.reconciliation.close", "review.demand.close", "read.plan", "read.reading", "read.drill", "read.health"],
    "EXECUTIVE":            ["decision.accept", "review.mbr.close", "read.plan", "read.reading", "read.drill", "read.proof"],
    "ADMINISTRATOR":        ["register.roles.maintain", "register.dimensions.maintain", "read.plan", "read.reading", "read.proof"],
    "PLAN_READER":          ["read.plan", "read.reading"],
    "PLAN_ADMINISTRATOR":   ["version.freeze", "read.plan", "read.reading"],
    "AUDITOR":              ["read.plan", "read.reading", "read.drill", "read.health", "read.proof"],
}

# principal, role, scope dimension, scope node — demand is planned by unit; one head leads; account managers at their majors
ROLE_ASSIGNMENTS = [
    ("head.demand@caldera",         "HEAD_OF_DEMAND",       "customer",     "ALL"),
    ("planner.westbrook@caldera",   "DEMAND_PLANNER",       "customer",     "PU_WES"),
    ("planner.carters@caldera",     "DEMAND_PLANNER",       "customer",     "PU_CAR"),
    ("planner.merritt@caldera",     "DEMAND_PLANNER",       "customer",     "PU_MER"),
    ("planner.independents@caldera","DEMAND_PLANNER",       "customer",     "PU_IND"),
    ("planner.horeca@caldera",      "DEMAND_PLANNER",       "customer",     "PU_HOR"),
    ("kam.westbrook@caldera",       "KEY_ACCOUNT_MANAGER",  "customer",     "WES"),
    ("kam.carters@caldera",         "KEY_ACCOUNT_MANAGER",  "customer",     "CAR"),
    ("kam.merritt@caldera",         "KEY_ACCOUNT_MANAGER",  "customer",     "MER"),
    ("trade.marketing@caldera",     "TRADE_MARKETING",      "customer",     "ALL"),
    ("portfolio.marketing@caldera", "PORTFOLIO_MARKETING",  "material",     "ALL"),
    ("supply.planner@caldera",  "SUPPLY_PLANNER",       "location",     "ECH"),
    ("supply.planner@caldera",  "SUPPLY_PLANNER",       "location",     "LOX"),
    ("supply.planner@caldera",  "SUPPLY_PLANNER",       "location",     "MEL"),
    ("supply.planner@caldera",  "SUPPLY_PLANNER",       "location",     "SYD"),
    ("supply.planner@caldera",  "SUPPLY_PLANNER",       "location",     "BNE"),
    ("supply.planner@caldera",  "SUPPLY_PLANNER",       "location",     "ADL"),
    ("materials.planner@caldera", "MATERIALS_PLANNER",  "material",     "ALL"),
    ("materials.loxton@caldera",  "MATERIALS_PLANNER",  "material",     "ALL"),
    ("procurement@caldera",     "PROCUREMENT",          "material",     "ALL"),
    ("supply.planner@caldera",  "NETWORK_PLANNER",      "location",     "ALL"),
    ("supply.planner@caldera",  "QUALITY",              "location",     "ECH"),
    ("supply.planner@caldera",  "QUALITY",              "location",     "LOX"),
    ("plant.manager@caldera",   "PLANT_MANAGER",        "location",     "ECH"),
    ("plant.manager@caldera",   "PLANT_MANAGER",        "location",     "LOX"),
    ("plant.manager@caldera",   "PLANT_MANAGER",        "organisation", "OPS"),
    ("finance.manager@caldera", "COMMERCIAL_FINANCE",   "organisation", "CAL"),
    ("finance.manager@caldera", "SALES_FINANCE",        "customer",     "ALL"),
    ("finance.manager@caldera", "RECONCILIATION_OWNER", "organisation", "CAL"),
    ("finance.manager@caldera", "PEOPLE",               "organisation", "CAL"),
    ("gm@caldera",              "EXECUTIVE",            "organisation", "CAL"),
    ("ibp.manager@caldera",     "PLAN_READER",          "organisation", "CAL"),     # sets up IBP's planning roles through the role assigned below (ambiguity #324)
    # the right to close and reopen a plan is held for a kind of plan (ambiguity #350): the IBP manager's on the latest view, finance's on the business plan
    ("ibp.manager@caldera",     "PLAN_ADMINISTRATOR",   "organisation", "CAL", "latest_view"),
    ("finance.manager@caldera", "PLAN_ADMINISTRATOR",   "organisation", "CAL", "business_plan"),
    ("admin@caldera",           "ADMINISTRATOR",        "organisation", "CAL"),
    ("board.pack@caldera",      "PLAN_READER",          "organisation", "CAL"),
    ("product.development@caldera", "PLAN_READER",      "organisation", "CAL"),     # reads the plan; writes the bills through the planning role below (ambiguity #392 (i))
    ("auditor@caldera",         "AUDITOR",              "organisation", "CAL"),
    # a role the client composed for itself, held for one kind of plan: the sales director types the Sales cost centre's
    # months on the budget, and not on the forecast (DEC-20261114-04 point 3)
    ("sales.director@caldera",  "SALES_BUDGET_HOLDER",  "organisation", "CC_SALES", "business_plan"),
]

# The rights the plan has: every verb a role may grant, closed — a role, shipped or composed, grants only these. Each
# carries its group (where in the plan it acts) and its class of right, read off its last word by one rule.
EXTRA_VERBS = ["mapping.propose", "capex.approve"]   # held by no person: the mapping tool's first pass; a capex gate the plan does not have yet (DEC-20261115-01)
# The right to see a screen without entering on it (ambiguity #356, #357): one for each screen the menu lists by its facts,
# in the register whether or not a role holds it yet, so it can be given. Who enters is asked of who prepares the fact.
SCREENS = ["my_plans", "material_balance", "sources_of_supply", "supplier_performance", "material_exposure", "supply_plan", "inventory", "storage",
           "transfers", "bills_in_use", "orders_against_plan", "bills_of_materials"]
SCREEN_VERBS = [f"read.screen.{k}" for k in SCREENS]
GROUPS = [("layer.", "Layers"), ("demand.", "Submissions"), ("delta.", "Constrained plan"), ("shaping.", "Constrained plan"),
          ("overlay.finance.", "Finance's plan"), ("register.", "Registers"), ("structure.", "Structures"), ("bom.", "Structures"),
          ("mapping.", "Structures"), ("version.", "Versions"), ("scenario.", "Versions"), ("headcount.", "Budget"), ("schedule.", "Budget"),
          ("capex.project.", "Budget"), ("policy.", "Policy"), ("tier.", "Policy"), ("standard.", "Standard"), ("cycle.", "Cycle"),
          ("review.", "Cycle"), ("decision.", "Decision"), ("capex.approve", "Decision"), ("run.", "Run"), ("read.screen.", "Screens"), ("read.", "Read")]
CLASS_OF = {"enter": "enter", "withdraw": "enter", "propose": "enter", "maintain": "maintain", "release": "maintain", "name": "maintain",
            "create": "maintain", "derive": "run", "plan": "run", "submit": "decide", "reopen": "decide", "accept": "decide", "alter": "decide",
            "approve": "decide", "declare": "decide", "declare_reference": "decide", "freeze": "decide", "promote": "decide", "record": "decide",
            "open": "decide", "close": "decide"}


def verb_class(verb: str) -> str:
    if verb.startswith("read."):
        return "read"
    return CLASS_OF[verb.rsplit(".", 1)[1]]


def verbs() -> list[dict]:
    held = {a for al in ROLE_ACTIONS.values() for a in al} | {a for al in COMPOSED_ROLES.values() for a in al[2]}
    order = [g for _, g in GROUPS]
    out = []
    for v in sorted(held | set(EXTRA_VERBS) | set(SCREEN_VERBS)):
        group = next(g for p, g in GROUPS if v.startswith(p))
        out.append({"verb": v, "verb_group": group, "right_class": verb_class(v), "ord": order.index(group)})
    return out


# a role the client composed from the rights above — its own row beside the canonical ones, under register.roles.maintain
COMPOSED_ROLES = {"SALES_BUDGET_HOLDER": ("Sales budget holder", "The sales director's own budget lines: the Sales cost centre's months and headcount.",
                                          ["schedule.line.enter", "headcount.enter", "read.plan", "read.reading"])}
ROLE_COLUMNS = ["role_code", "role_name", "description", "action", "composed_by", "composed_on"]


# a report a person made: a saved question over the measure register, never figures (DEC-20261114-02) — one row a report
REPORT_COLUMNS = ["report_id", "owner", "report_name", "measures", "rows_axis", "rows_level", "columns_axis", "versions", "compare",
                  "filter_material", "filter_customer", "saved_on"]


def reports(plan_fy: int, latest_closed: str) -> list[dict]:
    return [{"report_id": "RP-00001", "owner": "finance.manager@caldera", "report_name": "Net revenue by category and year, the latest view against the business plan",
             "measures": "valued.net_sales;finance.revenue", "rows_axis": "material", "rows_level": "category", "columns_axis": "fiscal_year",
             "versions": f"{lv_id(latest_closed)};{bp_id(plan_fy)}", "compare": "Y", "filter_material": "", "filter_customer": "", "saved_on": "2026-11-04T09:00:00"}]


def composed_roles() -> list[dict]:
    return [{"role_code": code, "role_name": name, "description": d, "action": a, "composed_by": "finance.manager@caldera", "composed_on": "2026-11-03T09:00:00"}
            for code, (name, d, acts) in COMPOSED_ROLES.items() for a in acts]


# The planning role architecture as the organisation set it up (DEC-20261124-07): role types, their entitlements over the
# planning facts, the roles — each a type in one place — and who is assigned each. On the demo's people.
SET = {"set_by": "gm@caldera", "set_on": "2026-06-29T09:00:00"}
ROLE_TYPES = [  # code, name, purpose, cardinality, site level, customer level, cost centre level[, process — integrated business planning unless said]
    ("HEAD_OF_DEMAND", "Head of demand planning", "Leads the demand plan and its review.", "single", "", "", ""),
    ("DEMAND_PLANNER", "Demand planner", "Plans demand for the customers of one planning unit.", "multiple", "", "planning_unit", ""),
    ("TRADE_MARKETING", "Trade marketing", "Plans the promotions: what each does to volume and what it is funded with.", "single", "", "", ""),      # ambiguity #463 (i)
    ("SUPPLY_PLANNER", "Supply planner", "Plans what the network needs and holds.", "single", "", "", ""),
    ("PROCUREMENT_MANAGER", "Procurement manager", "Negotiates what materials cost.", "single", "", "", ""),
    ("CENTRAL_MATERIALS_PLANNER", "Central materials planner", "Moves materials between plants and keeps what is assumed written off.", "single", "", "", ""),
    ("PURCHASING_MANAGER", "Materials planner", "Plans what is bought for a plant.", "multiple", "plant", "", ""),
    ("PLANT_MANAGER", "Plant manager", "Plans what a plant makes and who makes it.", "multiple", "plant", "", ""),
    ("COMMERCIAL_FINANCE", "Commercial finance", "Values the plan.", "single", "", "", ""),
    ("IBP_MANAGER", "IBP manager", "Runs the integrated business planning process and sets up its roles.", "single", "", "", ""),
    ("LOGISTICS_PLANNER", "Logistics planner", "Moves what is sent between sites and keeps what it costs.", "single", "", "", ""),
    ("GROWER_SERVICES", "Grower services", "Keeps what each grower's ground is expected to deliver.", "single", "", "", ""),
    ("PEOPLE", "People and culture", "Keeps what labour costs.", "single", "", "", ""),
    ("PRODUCT_DEVELOPMENT", "Product development", "Writes what each product is made of and answers for the bill being right.", "single", "", "", ""),      # ambiguity #389
    ("BUSINESS_REVIEW", "Business review", "Sets the business's strategy: its statements, and market share or margin by channel and category.", "single", "", "", ""),   # ambiguity #456 (c); no domain said
    # financial planning (DEC-20261124-08): its own types, not reconciled with those above
    ("FINANCIAL_PLANNER", "Financial planner", "Values the plan: stock, overhead and shrinkage.", "single", "", "", "", "financial"),
    # the budget holder of the method's notes (ambiguity #424 (f), #429 (a)): told apart by cost centre, at the cost centre —
    # the grain its two facts are held at
    ("COST_CENTRE_OWNER", "Cost centre owner", "Enters and stands behind the operating expenses and the capital plan of one cost centre.",
     "multiple", "", "", "cost_centre", "financial"),
]
TYPE_DOMAIN = {  # the domain of its process each type plans in (dims.ref_domain)
    "HEAD_OF_DEMAND": "demand", "DEMAND_PLANNER": "demand", "TRADE_MARKETING": "demand", "SUPPLY_PLANNER": "supply", "PLANT_MANAGER": "manufacturing",
    "PROCUREMENT_MANAGER": "procurement", "PURCHASING_MANAGER": "procurement", "CENTRAL_MATERIALS_PLANNER": "procurement", "LOGISTICS_PLANNER": "inventory", "GROWER_SERVICES": "procurement", "PEOPLE": "people", "COMMERCIAL_FINANCE": "finance",
    "FINANCIAL_PLANNER": "fpa", "COST_CENTRE_OWNER": "fpa",
}
PLANNING_ROLES = [  # number, type, name, site, customer, cost centre
    ("1000", "HEAD_OF_DEMAND", "Head of demand planning", "", "", ""),
    ("1001", "DEMAND_PLANNER", "Demand planner, Carters", "", "PU_CAR", ""), ("1002", "DEMAND_PLANNER", "Demand planner, Horeca", "", "PU_HOR", ""),
    ("1003", "DEMAND_PLANNER", "Demand planner, Other independents", "", "PU_IND", ""), ("1004", "DEMAND_PLANNER", "Demand planner, Merritt", "", "PU_MER", ""),
    ("1005", "DEMAND_PLANNER", "Demand planner, Westbrook", "", "PU_WES", ""),
    ("1006", "TRADE_MARKETING", "Trade marketing", "", "", ""),
    ("1010", "SUPPLY_PLANNER", "Supply planner", "", "", ""), ("1015", "PROCUREMENT_MANAGER", "Procurement manager", "", "", ""),
    ("1016", "GROWER_SERVICES", "Grower services", "", "", ""),
    ("1018", "CENTRAL_MATERIALS_PLANNER", "Central materials planner", "", "", ""),
    ("1020", "PURCHASING_MANAGER", "Materials planner, Echuca", "ECH", "", ""), ("1021", "PURCHASING_MANAGER", "Materials planner, Loxton", "LOX", "", ""),
    ("1030", "PLANT_MANAGER", "Plant manager, Echuca", "ECH", "", ""), ("1031", "PLANT_MANAGER", "Plant manager, Loxton", "LOX", "", ""),
    ("1040", "COMMERCIAL_FINANCE", "Commercial finance", "", "", ""), ("1045", "LOGISTICS_PLANNER", "Logistics planner", "", "", ""), ("1050", "PEOPLE", "People and culture", "", "", ""),
    ("1060", "FINANCIAL_PLANNER", "Financial planner", "", "", ""), ("1070", "IBP_MANAGER", "IBP manager", "", "", ""),
    ("1080", "PRODUCT_DEVELOPMENT", "Product development", "", "", ""),      # the storyline's person (ambiguity #389, #392 (i))
    ("1090", "BUSINESS_REVIEW", "Business review", "", "", ""),              # held by the general manager (ambiguity #456 (c); CH, 2026-12-06)
    # a cost centre owner for each cost centre a line is entered at (ambiguity #429 (a)): the story's twenty; the four held at a
    # function (#424 (f)) are gone, their numbers not used again
    ("1100", "COST_CENTRE_OWNER", "Cost centre owner, Echuca fruit hall", "", "", "CC_E_FRUIT"), ("1101", "COST_CENTRE_OWNER", "Cost centre owner, Echuca tomato hall", "", "", "CC_E_TOM"),
    ("1102", "COST_CENTRE_OWNER", "Cost centre owner, Echuca beans and spaghetti", "", "", "CC_E_BEANS"), ("1103", "COST_CENTRE_OWNER", "Cost centre owner, Echuca spreads", "", "", "CC_E_SPRD"),
    ("1104", "COST_CENTRE_OWNER", "Cost centre owner, Echuca engineering and maintenance", "", "", "CC_E_MAINT"), ("1105", "COST_CENTRE_OWNER", "Cost centre owner, Echuca warehouse", "", "", "CC_E_WHSE"),
    ("1106", "COST_CENTRE_OWNER", "Cost centre owner, Loxton production", "", "", "CC_L_PROD"), ("1107", "COST_CENTRE_OWNER", "Cost centre owner, Loxton engineering and maintenance", "", "", "CC_L_MAINT"),
    ("1108", "COST_CENTRE_OWNER", "Cost centre owner, Loxton warehouse", "", "", "CC_L_WHSE"), ("1109", "COST_CENTRE_OWNER", "Cost centre owner, Logistics", "", "", "CC_LOG"),
    ("1110", "COST_CENTRE_OWNER", "Cost centre owner, Quality and technical", "", "", "CC_QA"), ("1111", "COST_CENTRE_OWNER", "Cost centre owner, Procurement and grower intake", "", "", "CC_PROC"),
    ("1112", "COST_CENTRE_OWNER", "Cost centre owner, Planning", "", "", "CC_PLAN"), ("1113", "COST_CENTRE_OWNER", "Cost centre owner, Sales and key accounts", "", "", "CC_SALES"),
    ("1114", "COST_CENTRE_OWNER", "Cost centre owner, Marketing", "", "", "CC_MKT"), ("1115", "COST_CENTRE_OWNER", "Cost centre owner, Trade marketing", "", "", "CC_TM"),
    ("1116", "COST_CENTRE_OWNER", "Cost centre owner, Finance", "", "", "CC_FIN"), ("1117", "COST_CENTRE_OWNER", "Cost centre owner, People and culture", "", "", "CC_HR"),
    ("1118", "COST_CENTRE_OWNER", "Cost centre owner, IT", "", "", "CC_IT"), ("1119", "COST_CENTRE_OWNER", "Cost centre owner, Executive", "", "", "CC_EXEC"),
]
PLANNING_ASSIGNMENTS = [
    ("head.demand@caldera", "1000"), ("planner.carters@caldera", "1001"), ("planner.horeca@caldera", "1002"), ("planner.independents@caldera", "1003"),
    ("planner.merritt@caldera", "1004"), ("planner.westbrook@caldera", "1005"),
    ("trade.marketing@caldera", "1006"),
    # two materials planners — one at Echuca only, one central and at Loxton (CH, 2026-12-30: the story's short crop is
    # Loxton's, and its planner holds every fact its answers enter) — and procurement its own person (world.md, The organisation)
    ("supply.planner@caldera", "1010"), ("procurement@caldera", "1015"),
    ("supply.planner@caldera", "1045"),
    ("procurement@caldera", "1016"),        # grower services: held by the procurement manager's person (ambiguity #299 (i); CH, 2026-12-08)     # logistics: the person who holds the network's lanes, until CH says who (ambiguity #288, #292)
    ("materials.planner@caldera", "1020"), ("materials.loxton@caldera", "1018"), ("materials.loxton@caldera", "1021"),
    ("plant.manager@caldera", "1030"), ("plant.manager@caldera", "1031"), ("finance.manager@caldera", "1040"), ("finance.manager@caldera", "1050"),
    ("finance.manager@caldera", "1060"), ("ibp.manager@caldera", "1070"),
    ("product.development@caldera", "1080"),        # who writes what each product is made of (ambiguity #392 (i))
    ("gm@caldera", "1090"),                         # the business review: the general manager (ambiguity #456 (c))
    # who holds each cost centre (ambiguity #429 (d)): the plant manager the eleven of Operations, the finance manager the other
    # nine for every plan, and the sales director Sales and key accounts for the budget alone, beside the finance manager
    ("plant.manager@caldera", "1100"), ("plant.manager@caldera", "1101"), ("plant.manager@caldera", "1102"), ("plant.manager@caldera", "1103"),
    ("plant.manager@caldera", "1104"), ("plant.manager@caldera", "1105"), ("plant.manager@caldera", "1106"), ("plant.manager@caldera", "1107"),
    ("plant.manager@caldera", "1108"), ("plant.manager@caldera", "1109"), ("plant.manager@caldera", "1110"),
    ("finance.manager@caldera", "1111"), ("finance.manager@caldera", "1112"), ("finance.manager@caldera", "1113"), ("finance.manager@caldera", "1114"),
    ("finance.manager@caldera", "1115"), ("finance.manager@caldera", "1116"), ("finance.manager@caldera", "1117"), ("finance.manager@caldera", "1118"),
    ("finance.manager@caldera", "1119"),
    ("sales.director@caldera", "1113", "budget"),
    # an agent, one more holder of the central materials planner's role (ambiguity #426 (a)): the story's
    ("agent.materials@caldera", "1018"),
]
# The register of agents (ambiguity #426 (a)): a principal listed here is an agent; the world's row. What answers for it is
# supplied here too (ambiguity #434 (a)): the model, empty meaning the script; the effort it is asked at; the ceiling of a
# question — the most responses, the most acts in a response, the most minutes, the most its calls may be counted to cost,
# in the currency named; the prices the cost is counted at, a million tokens in and out; and whether another model may
# answer where the one named declines. Caldera's: the most cost is a placeholder (CH named no figure), the prices that
# model's list prices. No key is held: the provider's client reads the sign-in on the machine. The share demand is read above and
# below plan at on a question's review (ambiguity #438 (g)), as a fraction: Caldera's five in a hundred is a placeholder.
# Whether each call carries the provider's automatic caching, and the prices a million tokens written to the cache and read
# from it are counted at (the input price where none is given): the model's list prices for a five-minute cache.
AGENT_COLUMNS = ["principal", "agent_name", "model", "effort", "most_responses", "most_acts", "most_minutes", "most_cost", "cost_currency",
                 "price_in_per_million", "price_out_per_million", "may_fall_back", "demand_share", "cache",
                 "price_cache_write_per_million", "price_cache_read_per_million"]
AGENTS = [("agent.materials@caldera", "Materials planning agent", "claude-opus-5-6", "medium", 4, 6, 5, 5.0, "USD", 4.0, 20.0, "yes", 0.05, "yes", 5.0, 0.2)]
# Whether an agent may do each act of the workflow (ambiguity #426 (c)): as first set, supplied with the story
AGENT_SETTINGS = [("push", "yes"), ("close", "no"), ("reopen", "no"), ("send", "no")]


def agents() -> dict[str, list[dict]]:
    return {"reg_agent": [{**dict(zip(AGENT_COLUMNS, a)), **SET} for a in AGENTS],
            "reg_agent_setting": [{"act": a, "may": m, **SET} for a, m in AGENT_SETTINGS]}
PLANNING_ENTITLEMENTS = {  # fact: {role type: level}; exactly one prepares, and it is the only level — a fact carries its owner and nothing else (#363); fact and type of one process; seeing a screen is the screen's right (#357)
    "demand_forecast": {"DEMAND_PLANNER": "prepare"},
    "baseline_volume": {"DEMAND_PLANNER": "prepare"},      # layer 1, which the demand planner enters and decides already (ambiguity #406)
    "production_quantities": {"PLANT_MANAGER": "prepare"},
    "raw_material_requirements": {"SUPPLY_PLANNER": "prepare"},
    "planned_requirement": {"PURCHASING_MANAGER": "prepare"},      # the plant's materials planner holds the requirement as planned (ambiguity #387 (a))
    # what the material balance rests on (ambiguity #388 (b)): owners provisional, a row of the world each — the build reads only that one holds each
    "scheduled_receipts": {"PURCHASING_MANAGER": "prepare"},
    "raw_material_opening_stock": {"PURCHASING_MANAGER": "prepare"},
    "raw_material_in_transit": {"PURCHASING_MANAGER": "prepare"},
    "raw_material_cover": {"SUPPLY_PLANNER": "prepare"},
    "inventory_targets": {"SUPPLY_PLANNER": "prepare"},
    "purchases_under_contract": {"PURCHASING_MANAGER": "prepare"},      # the plant's materials planner calls off what is agreed (ambiguity #372)
    "purchases_open_market": {"PURCHASING_MANAGER": "prepare"},         # the plant's materials planner too: they hold the amount until the order shows (ambiguity #388 (b); was procurement's, #372 (c))
    "material_transfers": {"CENTRAL_MATERIALS_PLANNER": "prepare"},
    "transfer_freight": {"LOGISTICS_PLANNER": "prepare"},
    "freight_rates": {"LOGISTICS_PLANNER": "prepare"},      # the rate on each lane between the plants (ambiguity #375 (a))
    "ibp_roles_setup": {"IBP_MANAGER": "prepare"}, "financial_roles_setup": {"FINANCIAL_PLANNER": "prepare"},      # who sets up each process's roles (ambiguity #324)
    "supply_allocation": {"CENTRAL_MATERIALS_PLANNER": "prepare"},
    "bills_of_materials": {"PRODUCT_DEVELOPMENT": "prepare"},      # the bill being right (CH, 2026-12-17; ambiguity #389): the plant runs it and owns no part of it
    "bills_in_use": {"CENTRAL_MATERIALS_PLANNER": "prepare"},      # which bill runs, where and when: a planning decision, apart from the bill being right (#389)
    "material_write_offs": {"CENTRAL_MATERIALS_PLANNER": "prepare"},
    "purchase_prices": {"PROCUREMENT_MANAGER": "prepare"},
    "expected_supply": {"GROWER_SERVICES": "prepare"},
    "supply_contracts": {"PROCUREMENT_MANAGER": "prepare"},
    "storage_capacity": {"SUPPLY_PLANNER": "prepare"},
    "overflow_storage_rates": {"SUPPLY_PLANNER": "prepare"},      # whoever prepares storage capacity, until the organisation says otherwise (ambiguity #374 (e))
    "shrinkage_volume": {"SUPPLY_PLANNER": "prepare"},
    "shrinkage_expense": {"FINANCIAL_PLANNER": "prepare"},
    "factory_headcount": {"PLANT_MANAGER": "prepare"},
    "labour_rates": {"PEOPLE": "prepare"},
    "labour_productivity": {"PLANT_MANAGER": "prepare"},
    "manufacturing_overhead": {"FINANCIAL_PLANNER": "prepare"},
    "raw_material_average_cost": {"FINANCIAL_PLANNER": "prepare"},      # ambiguity #359
    "inventory_valuation": {"FINANCIAL_PLANNER": "prepare"},
    "intercompany_material_sales": {"FINANCIAL_PLANNER": "prepare"},        # ambiguity #362
    "standard_cost": {"FINANCIAL_PLANNER": "prepare"},      # ambiguity #371
    # CH's case of a fact in two processes (ambiguity #395 (g), #396 (a)): the price is IBP's, entered by Commercial finance
    "sales_prices": {"COMMERCIAL_FINANCE": "prepare"},      # the list, until the business has a revenue manager (CH, 2027-01-01; ambiguity #462 (c))
    # who maintains the terms register, on each basis
    "terms_on_list": {"COMMERCIAL_FINANCE": "prepare"}, "terms_on_invoice": {"COMMERCIAL_FINANCE": "prepare"}, "terms_as_amounts": {"COMMERCIAL_FINANCE": "prepare"},
    # who keeps the promotions calendar (ambiguity #463 (a))
    "promo_volume": {"TRADE_MARKETING": "prepare"}, "promo_funding_per_case": {"TRADE_MARKETING": "prepare"}, "promo_funding_amounts": {"TRADE_MARKETING": "prepare"},
    "revenue": {"FINANCIAL_PLANNER": "prepare"},
    "gross_revenue": {"FINANCIAL_PLANNER": "prepare"},      # beside net revenue (ambiguity #410 (1))
    # financial planning's typed figures (ambiguity #424 (e), #429 (a)): the budget holder's, told apart by cost centre
    "operating_expenses": {"COST_CENTRE_OWNER": "prepare"}, "capital_plan": {"COST_CENTRE_OWNER": "prepare"},
    # the classes the default cut of a shortage runs through, and how far each level may settle a gap (ambiguity #343 (d), (e))
    "customer_class": {"HEAD_OF_DEMAND": "prepare"},
    "demand_summary_commentary": {"DEMAND_PLANNER": "prepare"},      # a review page's commentary, its owner the page's own (ambiguity #409 (d))
    "product_class": {"HEAD_OF_DEMAND": "prepare"},
    "delegation_limits": {"IBP_MANAGER": "prepare"},
    # who closes a review of the process and who reopens one (ambiguity #377 (g)): as the world supplies them, the IBP manager
    # for integrated business planning, the financial planner for financial planning
    "ibp_review_close": {"IBP_MANAGER": "prepare"}, "ibp_review_reopen": {"IBP_MANAGER": "prepare"},
    "ibp_plan_fork": {"IBP_MANAGER": "prepare"}, "ibp_plan_back": {"IBP_MANAGER": "prepare"}, "ibp_plan_final": {"IBP_MANAGER": "prepare"},
    # who sets the business's guide for a response (ambiguity #440 (b)): the IBP manager, who sets up the process's roles — a placeholder
    "ibp_response_guide": {"IBP_MANAGER": "prepare"},
    "strategy_statements": {"BUSINESS_REVIEW": "prepare"},    # the business's strategy, the business review's (ambiguity #456 (c))
    "strategy_priority": {"BUSINESS_REVIEW": "prepare"},
    "ibp_cut": {"IBP_MANAGER": "prepare"},          # who calls a cut of the IBP plan (ambiguity #442 (a)): the IBP manager, with the closing of reviews — a placeholder
    "profit_steered_by": {"FINANCIAL_PLANNER": "prepare"},      # who prepares the definitions of profit (ambiguity #425 (h)): the story's

    # what a gap costs, as facts of the object it is on: who prepares one answers for it (ambiguity #345)
    "lost_sales_material": {"PURCHASING_MANAGER": "prepare"},
    "excess_material_write_off": {"PURCHASING_MANAGER": "prepare"},
    "stock_above_cover": {"PURCHASING_MANAGER": "prepare"},
    "lost_sales_production": {"PLANT_MANAGER": "prepare"},
    # finished stock passing its life unsold (ambiguity #384 (e)): the supply planner's, who answers for the inventory targets and
    # the storage — the storyline's to say otherwise
    "finished_stock_past_life": {"SUPPLY_PLANNER": "prepare"},
}
# Who owns a fact in the planning process that does not own the number (DEC-20261218-01 point 4; ambiguity #395 (a), (h)):
# role type: the facts of the other process it owns in its own — it takes each in, adjusts it where its process adjusts it,
# and answers for it in its own review. Asked for every fact its process holds or its figures rest on (the run refuses one
# left out); the story's rows, and changed like any other. The same register as above: a cell is of its type's process.
OWNED_IN_ANOTHER_PROCESS = {
    # financial planning: what it takes — the volume, the price, the purchases, the bills — and what its costing and its stock rest on
    "FINANCIAL_PLANNER": ("demand_forecast", "sales_prices", "terms_on_list", "terms_on_invoice", "terms_as_amounts", "promo_volume", "promo_funding_per_case", "promo_funding_amounts", "purchases_under_contract", "purchases_open_market", "bills_of_materials",
                          "shrinkage_volume", "factory_headcount", "labour_rates", "labour_productivity", "production_quantities",
                          "purchase_prices", "material_transfers", "planned_requirement", "scheduled_receipts",
                          "raw_material_opening_stock", "raw_material_in_transit", "expected_supply"),
    # integrated business planning: finance's facts it reads — the standard and the average cost its quantities are valued at
    "COMMERCIAL_FINANCE": ("standard_cost", "raw_material_average_cost"),
    "HEAD_OF_DEMAND": ("revenue", "gross_revenue"),      # answers for the demand plan valued, and enters nothing of it
}


# The business's definitions of profit and the one it steers by (ambiguity #425 (h)): each a name and the statement lines it
# takes in. Caldera's two are the words its delegation limits already use. **Placeholders, Fable's and not CH's** (as #343 (o)).
_GROSS = ["gross_revenue", "returns_and_allowances", "trade_discounts", "trade_promotions_and_spend", "cost_of_goods_sold",
          "material_variances", "labour_variances", "overhead_variances", "production_volume_variances", "inventory_and_cost_adjustments"]
_OPERATING = _GROSS + ["freight_and_transportation", "warehousing_and_storage", "handling_and_fulfilment", "distribution_packaging",
                       "returns_and_reverse_logistics", "personnel_costs", "premises_and_occupancy", "it_and_communications",
                       "travel_and_entertainment", "motor_vehicle_expenses", "advertising_and_brand_marketing", "research_and_development",
                       "professional_and_legal_fees", "insurance", "other_operating_expenses", "depreciation_ppe", "amortisation_intangibles"]
PROFIT_DEFINITIONS = [("gross_profit", "Gross profit", _GROSS), ("operating_profit", "Operating profit", _OPERATING)]
PROFIT_STEERED_BY = "operating_profit"


def profit_definitions() -> list[dict]:
    """The register of acts on the entry Profit steered by, as set up: each definition declared, then the one steered by named."""
    by, at = "finance.manager@caldera", "2026-06-29T09:00:00"
    rows = [{"act_id": f"PD-SETUP-{i:02d}", "act": "declare", "definition": d, "definition_name": n, "statement_lines": ";".join(ls),
             "reason": "as set up", "set_by": by, "set_at": at} for i, (d, n, ls) in enumerate(PROFIT_DEFINITIONS, 1)]
    return rows + [{"act_id": "PD-SETUP-STEER", "act": "steer", "definition": PROFIT_STEERED_BY, "definition_name": "", "statement_lines": "",
                    "reason": "as set up", "set_by": by, "set_at": at}]


# the business's guide for a response, as supplied with the story (ambiguity #440 (b)): CH's own example, CH's to change — short
# statements in plain words, in an order, no weights
RESPONSE_GUIDE = [("G1", "Bill changes before transfers, transfers before new contracts.")]


def response_guides() -> list[dict]:
    """The register of acts on the entry *Guide for a response*, as set up: each statement added, in order."""
    return [{"act_id": f"RG-SETUP-{i:02d}", "act": "add", "process": "ibp", "statement_id": k, "statement": t, "position": i, "reason": "as set up",
             "set_by": "ibp.manager@caldera", "set_at": "2026-06-29T09:00:00"} for i, (k, t) in enumerate(RESPONSE_GUIDE, 1)]


# the business's strategy, as supplied with the story (ambiguity #456 (a)): the world's four statements, as worded there, and
# market share or margin by channel and category — each cell a channel, its sub-channel or every one of it (''), and a
# category; the twelve the world says, the other four categories not said. Set by the business review (world.md, The strategy).
STRATEGY_STATEMENTS = [
    ("S1", "Caldera is moving its fruit from cans to cups. Cups are the growth, and the premium cup launch is this year's bet."),
    ("S2", "Its own brands earn the margin. Private label fills the plants and keeps the two majors close. When fruit is short, the brands come first."),
    ("S3", "It takes its growers' whole crop every year and means to keep them."),
    ("S4", "Last season was thin, so stock carried in is low and cash is tight until this season's pack is sold. It pays for certainty on the launch and stays lean elsewhere."),
]
STRATEGY_PRIORITY = [  # channel, sub-channel ('' every one), category, priority
    ("grocery", "major chains", "CANNED_FRUIT", "margin"), ("grocery", "major chains", "SNACK_CUPS", "share"),
    ("grocery", "independents", "CANNED_FRUIT", "margin"), ("grocery", "independents", "SNACK_CUPS", "share"),
    ("discount", "", "CANNED_FRUIT", "margin"), ("discount", "", "SNACK_CUPS", "margin"),
    ("wholesale", "club", "CANNED_FRUIT", "margin"), ("wholesale", "club", "SNACK_CUPS", "margin"),
    ("foodservice", "", "CANNED_FRUIT", "margin"), ("foodservice", "", "SNACK_CUPS", "margin"),
    ("export", "", "CANNED_FRUIT", "margin"), ("export", "", "SNACK_CUPS", "margin"),
]


def strategies() -> dict[str, list[dict]]:
    """The two registers of acts on the business's strategy, as set up: each statement added in turn, each cell said."""
    at, by = "2026-06-29T09:00:00", "gm@caldera"
    return {"reg_strategy_statement": [{"act_id": f"SS-SETUP-{i:02d}", "act": "add", "statement_id": k, "statement": t, "position": i, "reason": "as set up",
                                        "set_by": by, "set_at": at} for i, (k, t) in enumerate(STRATEGY_STATEMENTS, 1)],
            "reg_strategy_priority": [{"act_id": f"SP-SETUP-{i:02d}", "channel": c, "sub_channel": sc, "category_code": cat, "priority": v, "reason": "as set up",
                                       "set_by": by, "set_at": at} for i, (c, sc, cat, v) in enumerate(STRATEGY_PRIORITY, 1)]}


def planning_roles() -> dict[str, list[dict]]:
    """The four registers of the role architecture, as set up."""
    return {
        "reg_role_type": [{"type_code": c, "type_name": n, "purpose": p, "cardinality": k, "site_level": s, "customer_level": cu, "cost_centre_level": cc,
                           "process": (pr or ["ibp"])[0], "domain": TYPE_DOMAIN.get(c, ""), **SET} for c, n, p, k, s, cu, cc, *pr in ROLE_TYPES],
        "reg_planning_entitlement": [{"fact": f, "type_code": t, "level": lv, **SET} for f, m in PLANNING_ENTITLEMENTS.items() for t, lv in m.items()]
                                    + [{"fact": f, "type_code": t, "level": "prepare", **SET} for t, fs in OWNED_IN_ANOTHER_PROCESS.items() for f in fs],
        "reg_planning_role": [{"role_no": no, "type_code": t, "role_name": n, "purpose": "", "site": s, "customer": cu, "cost_centre": cc, "status": "live", **SET}
                              for no, t, n, s, cu, cc in PLANNING_ROLES],
        # the plan an assignment is held for, one its role's process keeps; empty for every one (ambiguity #429 (c))
        "reg_planning_assignment": [{"person": p, "role_no": no, "valid_from": "2026-06-29", "valid_to": "", "plan": (pl or [""])[0], **SET}
                                    for p, no, *pl in PLANNING_ASSIGNMENTS],
    }


SUPPLY_CONTRACTS = [  # code, name, supplier, material, kind, from, through, minimum, maximum, a period's limit, yield a hectare, yield assumption, price, index, note
    ("SUGAR-A", "Sugar supply agreement", "Murray Valley Sugar", "SUGAR", "continuous", "2026P01", "2028P06", 1500.0, 2200.0, 300.0, "", "", 870.0, "SUGAR_IDX",
     "annual supply contract tied to the sugar index; both plants call off against it"),
    ("BEANS-A", "Dry bean supply contract", "Wimmera Pulse Traders", "BEANS_DRY", "continuous", "2026P01", "2027P12", 1200.0, 1500.0, 140.0, "", "", 1360.0, "",
     "fixed price to December; spot after it"),
    ("CANS-A", "Can supply agreement", "Southern Can Company", "CAN_410_E", "continuous", "2026P01", "2028P06", 42000000.0, 66000000.0, 10000000.0, "", "", 0.048, "",
     "fixed for the year; both plants call off against it"),
    ("JUICE-A", "Pear juice concentrate supply agreement", "Pacific Juice Ingredients", "PEAR_JUICE_CONC", "continuous", "2026P01", "2027P12", 800.0, 1300.0, 300.0, "", "", 2100.0, "",
     "bought in bulk, at least 20 t an order; arrives with about a year of life"),
    # crops (ambiguity #299, #304): a grower's contract — the crop, its yield a hectare at contract — over its fields (CONTRACT_ELEMENTS)
    ("TOMATO-ROSSI", "Tomato grower contract, Rossi", "Rossi Farms", "TOMATO", "seasonal", "", "", "", "", "", 100.0, "", "", "", "the whole crop is taken, settled at intake"),
    ("TOMATO-BIANCHI", "Tomato grower contract, Bianchi", "Bianchi and Sons", "TOMATO", "seasonal", "", "", "", "", "", 100.0, "", "", "", "the whole crop is taken, settled at intake"),
    ("PEACH-KEMP", "Peach grower contract, Kemp", "Kemp Orchards", "PEACH", "seasonal", "", "", "", "", "", 30.0, "", "", "", "the whole crop is taken"),
    ("PEACH-ALESSI", "Peach grower contract, Alessi", "Alessi Family Orchards", "PEACH", "seasonal", "", "", "", "", "", 30.0, "", "", "", "the whole crop is taken"),
    ("PEACH-DOYLE", "Peach grower contract, Doyle", "Doyle Horticulture", "PEACH", "seasonal", "", "", "", "", "", 30.0, "", "", "", "the whole crop is taken"),
    ("PEACH-MURRAY", "Peach grower contract, Murray", "Murray Bend Orchards", "PEACH", "seasonal", "", "", "", "", "", 30.0, "", "", "", "the whole crop is taken"),
    ("PEACH-PETRIE", "Peach grower contract, Petrie", "Petrie Brothers", "PEACH", "seasonal", "", "", "", "", "", 30.0, "", "", "", "the whole crop is taken"),
    ("PEAR-LOWE", "Pear grower contract, Lowe", "Lowe Orchards", "PEAR", "seasonal", "", "", "", "", "", 30.0, "", "", "", "the whole crop is taken; its fields deliver to both plants"),
]
# the supply of a finished good bought in (ambiguity #474): one agreement a good, its price a case delivered, one price a pack size
BOUGHT_IN_SUPPLIER = ("Goulburn Passata Company", "fixed for the year, delivered to the plant in cases ready to sell")
BOUGHT_IN_COVER = 0.5              # periods of what is asked of the plant, held against a late delivery
BOUGHT_IN_LEAD = 2


SUPPLY_CONTRACT_LINES = [  # contract, plant, the plant's call-off a period (continuous), hectares contracted for delivery to it (seasonal)
    ("SUGAR-A", "ECH", 105.0, ""), ("SUGAR-A", "LOX", 50.0, ""), ("BEANS-A", "ECH", 110.0, ""), ("CANS-A", "ECH", 3000000.0, ""), ("CANS-A", "LOX", 1800000.0, ""), ("JUICE-A", "ECH", 35.0, ""), ("JUICE-A", "LOX", 55.0, ""),
    # a crop's line a plant carries the hectares its fields deliver there (their sum), read where a contract holds no fields
    ("TOMATO-ROSSI", "ECH", "", 130.0), ("TOMATO-BIANCHI", "ECH", "", 114.0), ("PEACH-KEMP", "LOX", "", 173.0), ("PEACH-ALESSI", "LOX", "", 130.0),
    ("PEACH-DOYLE", "LOX", "", 129.0), ("PEACH-MURRAY", "ECH", "", 60.0), ("PEACH-PETRIE", "ECH", "", 45.0), ("PEAR-LOWE", "ECH", "", 93.0), ("PEAR-LOWE", "LOX", "", 28.0),
]


# How each key material is bought at a plant (ambiguity #295): source (contract, spot or campaign), the cover a closing is
# held against (periods of requirement), the opening — in periods of requirement, or as a quantity for a material with no
# standard requirement — and its cost against the price in force, the stock in transit when a plan opens and the plan
# period it lands in, a note. Specimen figures standing in for the ERP's at the actuals cutoff, not a client's values.
# input, plant, source, cover, opening periods, opening cost factor, opening quantity, transit periods, transit lands, note
KEY_MATERIAL_BUYING = [
    ("TOMATO",     "ECH", "campaign", 0.0, 3.2, 1.06, "",    "", "", "grower contracts settled at intake; last season's pack dearer"),
    ("PEACH",      "LOX", "campaign", 0.0, 2.2, 0.97, "",    "", "", "intake January to April"),
    ("PEACH",      "ECH", "campaign", 0.0, 2.2, 0.97, "",    "", "", "intake January to April"),
    ("PEAR",       "ECH", "campaign", 0.0, 3.2, 1.02, "",    "", "", "intake February to April"),
    ("PEAR",       "LOX", "campaign", 0.0, 3.2, 1.02, "",    "", "", "intake February to April"),
    ("SUGAR",      "ECH", "contract", 1.0, 1.5, 1.01, "",    "", "", "annual supply contract tied to the sugar index"),
    ("SUGAR",      "LOX", "contract", 1.0, 1.5, 1.01, "",    "", "", "annual supply contract tied to the sugar index"),
    ("BEANS_DRY",  "ECH", "contract", 2.0, 2.5, 1.04, "",    "", "", "fixed-price contract to December; spot after it"),
    ("PEAR_JUICE_CONC", "ECH", "contract", 2.0, 4.0, 1.00, "", "", "", "the packing juice, bought in bulk on a long lead time"),
    ("PEAR_JUICE_CONC", "LOX", "contract", 2.0, 6.0, 1.00, "", "", "", "the packing juice, bought in bulk on a long lead time; last season's bulk buy still on hand"),
    ("CAN_410_E",  "ECH", "contract", 1.0, 1.0, 1.00, "",    "", "", "can supply agreement, fixed for the year"),
    ("CAN_410_E",  "LOX", "contract", 1.0, 1.0, 1.00, "",    "", "", "can supply agreement, fixed for the year"),
    ("CUP_120",    "LOX", "spot",     1.5, 1.0, 1.05, "",    0.5, 1, "imported cups bought spot, with the resin index; a shipment on the water"),
    ("PEACH_FROZ", "LOX", "spot",     0.0, 0.0, 1.00, 120.0, "", "", "bought frozen when a frozen-fruit bill is in use; a stock held"),
    ("PEAR_FROZ",  "LOX", "spot",     0.0, 0.0, 1.00, 60.0,  "", "", "bought frozen when a frozen-fruit bill is in use; a stock held"),
    # made in the campaign and drawn through the year, or bought dearer on the open market; each plan's opening is the world's row (ref_opening_stock)
    ("PEACH_BULK", "LOX", "spot",     0.0, 2.0, 0.80, "",    "", "", "canned in bulk in the season; bought when the season's runs out"),
    ("PEAR_BULK",  "LOX", "spot",     0.0, 2.0, 0.80, "",    "", "", "canned in bulk in the season; bought when the season's runs out"),
    ("TOMATO_PASTE", "ECH", "spot",   0.0, 2.0, 0.80, "",    "", "", "made in the season from the season's tomatoes; bought when the season's runs out"),
    ("PEACH_PUREE_FROZ", "LOX", "spot", 0.0, 0.0, 1.00, 30.0, "", "", "made in season from fresh peach, or bought; a stock held"),
]


BOUGHT_IN_PRICE = (12.60, 13.40)   # $ a case under the agreement, and on the open market


def declare_bought_in(materials: list, asked: dict[str, float]) -> None:
    """Each finished good bought in, declared as any bought material is (ambiguity #474 (a)): its agreement with the plant's
    call-off a period, how it is bought there, its price. `asked`: product → what the plant was asked for a period."""
    from . import costs
    from .structures import INPUT_STORAGE, bought_at
    supplier, note = BOUGHT_IN_SUPPLIER
    for m in materials:
        pl, code = bought_at(m), f"FG-{m.material_code}"
        if not pl or any(c[0] == code for c in SUPPLY_CONTRACTS):
            continue
        q = float(round(asked.get(m.material_code, 0.0), -1))
        SUPPLY_CONTRACTS.append((code, f"{m.material_name}, supplied finished", supplier, m.material_code, "continuous", "2026P01", "2028P12", round(q * 9), round(q * 18), round(q * 3), "", "",
                                 BOUGHT_IN_PRICE[0], "", note))
        SUPPLY_CONTRACT_LINES.append((code, pl, q, ""))
        SOURCE_LEAD[code] = BOUGHT_IN_LEAD
        KEY_MATERIAL_BUYING.append((m.material_code, pl, "contract", BOUGHT_IN_COVER, 0.6, 1.00, "", "", "", "bought finished, received at the plant and sent on with what is made there"))
        costs.INPUT_PRICES[m.material_code] = BOUGHT_IN_PRICE[1]
        COVER_HELD[m.material_code] = 2.0


def key_material_buying() -> list[dict]:
    cols = ("input_code", "plant_code", "source", "cover_periods", "opening_periods", "opening_cost_factor", "opening_quantity", "transit_periods", "transit_arrives", "note")
    return [dict(zip(cols, r)) for r in KEY_MATERIAL_BUYING]


# the growing region a seasonal contract's crop is grown in (ambiguity #290, #294): each region's contract names its own
# yield assumption, so one region's season moves only its own crop
CONTRACT_REGION = {"TOMATO-ROSSI": "Goulburn Valley", "TOMATO-BIANCHI": "Goulburn Valley", "PEACH-KEMP": "Riverland", "PEACH-ALESSI": "Riverland",
                   "PEACH-DOYLE": "Riverland", "PEACH-MURRAY": "Goulburn Valley", "PEACH-PETRIE": "Goulburn Valley", "PEAR-LOWE": "Goulburn Valley"}
# A crop contract's elements (ambiguity #299, #304): a piece of ground — its area, variety, growing region and the plant it
# delivers to. Their areas sum to the hectares each region's pooled contract had at each plant, so the tonnage is unchanged.
CONTRACT_ELEMENTS = [  # contract, element, name, hectares, variety, region, plant
    ("PEACH-KEMP", "KEMP-N", "North", 101.0, "GOLDEN_QUEEN", "Riverland", "LOX"), ("PEACH-KEMP", "KEMP-RF", "River flat", 72.0, "TATURA_204", "Riverland", "LOX"),
    ("PEACH-ALESSI", "ALESSI-H", "Home", 130.0, "GOLDEN_QUEEN", "Riverland", "LOX"),
    ("PEACH-DOYLE", "DOYLE-L", "Lake", 72.0, "TATURA_204", "Riverland", "LOX"), ("PEACH-DOYLE", "DOYLE-R", "Ridge", 57.0, "GOLDEN_QUEEN", "Riverland", "LOX"),
    ("PEACH-MURRAY", "MURRAY-A", "Block A", 60.0, "GOLDEN_QUEEN", "Goulburn Valley", "ECH"), ("PEACH-PETRIE", "PETRIE-C", "Creek", 45.0, "TATURA_204", "Goulburn Valley", "ECH"),
    ("PEAR-LOWE", "LOWE-O", "Orchard", 93.0, "PACKHAM", "Goulburn Valley", "ECH"), ("PEAR-LOWE", "LOWE-S", "South", 28.0, "PACKHAM", "Goulburn Valley", "LOX"),
    ("TOMATO-ROSSI", "ROSSI-1", "Field one", 130.0, "H1015", "Goulburn Valley", "ECH"), ("TOMATO-BIANCHI", "BIANCHI-1", "River paddock", 114.0, "H1015", "Goulburn Valley", "ECH"),
]
# Varieties (ambiguity #299 (c)): each of one material, its fruit coming in over a window inside the season
VARIETIES = [("GOLDEN_QUEEN", "Golden Queen", "PEACH", "Jan-Apr"), ("TATURA_204", "Tatura 204", "PEACH", "Jan-Apr"),
             ("PACKHAM", "Packham's Triumph", "PEAR", "Feb-Apr"), ("H1015", "H 1015", "TOMATO", "Feb-Apr")]
# The world's words for the build's (ambiguity #304 (b)): what an element of a crop contract is called here
LABELS = [("element", "field"), ("elements", "fields")]
# The day it is in the world (ambiguity #451 (a)): one declared day, never the machine's — Friday 20 November 2026, inside the
# open period and the last day the world's own records reach. A story may declare its own and a showing set another (#452); this
# is the default they stand over. Moved deliberately, by changing this row and building the world again.
THE_DAY = "2026-11-20"
THE_DAY_COLUMNS = ["day", "declared_by", "set_by", "set_on"]


def the_day() -> list[dict]:
    """The register of the day, as the world declares it: one row, the world's, under any a showing places."""
    return [{"day": THE_DAY, "declared_by": "world", "set_by": "", "set_on": ""}]


ESTIMATED_ON = "2026-10-01"          # the season's first estimate on every field: the area × the yield at contract


def contract_elements() -> dict[str, list[dict]]:
    """The crop contracts' fields, and the first estimate on each — specimen figures; Caldera loads none."""
    by = {"set_by": "procurement@caldera", "set_on": "2026-06-29T09:00:00"}
    yld = {c[0]: float(c[10]) for c in SUPPLY_CONTRACTS if c[4] == "seasonal"}
    return {"reg_contract_element": [{"contract_code": c, "element_code": e, "element_name": n, "area": a, "variety": v, "region": r, "plant_code": pl, "status": "live", **by}
                                     for c, e, n, a, v, r, pl in CONTRACT_ELEMENTS],
            "reg_supply_estimate": last_season()[0] + [{"act_id": f"EST-{i:04d}", "element_code": e, "recorded_on": ESTIMATED_ON, "quantity": a * yld[c], "shift_periods": 0,
                                     "reason": "the season's first estimate: as contracted", "entered_by": "procurement@caldera", "entered_at": ESTIMATED_ON + "T09:00:00"}
                                    for i, (c, e, n, a, v, r, pl) in enumerate(CONTRACT_ELEMENTS, start=1)]}


def varieties() -> list[dict]:
    return [{"variety": v, "variety_name": n, "material_code": m, "window": w} for v, n, m, w in VARIETIES]


def labels() -> list[dict]:
    return [{"term": t, "label": l} for t, l in LABELS]


# a source's lead time (ambiguity #298 (c), #303 (d)): whole periods from the act to the arrival — specimen figures
SOURCE_LEAD = {"SUGAR-A": 1, "BEANS-A": 1, "CANS-A": 2, "JUICE-A": 3}
MARKET_LEAD = 1                     # the open market's, for every material
# A continuous contract's terms beyond its band (ambiguity #300, #306): the optional volume's notice (periods), the last fiscal
# period of the cycle it may be called for, its price and its condition in words; a charge a unit for ending a cycle under the
# minimum; a price above the maximum (none: what is over is open-market supply); whether a shortfall or an unused right
# carries into the next cycle. Specimen figures.
TERM_COLUMNS = ("option_notice_periods", "option_last_period", "option_price", "option_condition", "shortfall_charge", "over_max_price",
                "carry_shortfall", "carry_unused")
SOURCE_TERMS = {
    "SUGAR-A": {"option_notice_periods": 2, "option_last_period": 10, "option_price": 905.0, "option_condition": "called in writing with two periods' notice, while the mill has cane",
                "shortfall_charge": 40.0, "carry_shortfall": "Y", "carry_unused": "N"},
    "CANS-A": {"over_max_price": 0.052, "carry_shortfall": "N", "carry_unused": "Y"},
    "BEANS-A": {"carry_shortfall": "N", "carry_unused": "N"},
}
# A source's price in a currency not the business's own (ambiguity #306 (e)): the open market for cups, quoted in US dollars
SOURCE_CURRENCY = {"MKT-CUP_120": ("USD", 0.043)}
# Each currency a price may be quoted in: the rate assumption that converts it, and how that rate is quoted
CURRENCIES = [("USD", "FX_AUDUSD", "foreign_per_home")]
# the open market as a source (ambiguity #298 (a)): one a key material, no supplier, its price empty (read as the price in force)
MARKET = "MKT-"                     # its code is this and the material's
# A source procurement expects and the ERP's contract that arrives for it (ambiguity #329, #334 (j), (l)): the anticipated source
# is kept by procurement; the ERP's contract is held by the register from the day it arrives. Specimen figures.
ANTICIPATED = [  # code, name, supplier, material, from, through, maximum, a period's limit, price, lead periods, plant, call-off a period, note
    ("PEACH-RFP-X", "Packer's peach, proposed", "Riverland Fruit Packers", "PEACH", "2027P07", "2027P09", 900.0, 300.0, 680.0, 1, "LOX", 0.0,
     "a packer's offer of fresh peach in season, under discussion"),
]
ERP_ARRIVING = [  # code, name, supplier, material, from, through, minimum, maximum, a period's limit, price, lead periods, plant, call-off a period, arrives on,
    #                the request it answers — `open`: the oldest request for a contract standing at its material and a plant (ambiguity #400 (g))
    ("PEACH-RFP", "Packer's peach supply agreement", "Riverland Fruit Packers", "PEACH", "2027P07", "2027P09", 0.0, 750.0, 250.0, 675.0, 1, "LOX", 0.0, "2026-12-01", "open"),
]
# Which of a source's attributes the ERP holds and which planning keeps (ambiguity #329 (a), #334 (a)): this business's ERP
ATTRIBUTE_HOLDER = {
    "erp": ("contract_name", "supplier", "input_code", "kind", "plants", "term_from", "term_through", "price", "price_index", "currency", "minimum_quantity",
            "maximum_quantity", "period_limit", "region", "yield_per_hectare"),
    "planning": ("lead_periods", "option_notice_periods", "option_last_period", "option_price", "option_condition", "shortfall_charge", "over_max_price",
                 "carry_shortfall", "carry_unused", "note"),
}


# What the business holds its suppliers to (ambiguity #330 (c), (e), #335 (a)): in full within a tolerance (none: exact), and the
# level a measure is expected to reach — specimen figures
SUPPLIER_STANDARD = [("in_full_tolerance_pct", 0.0), ("expected_level_pct", 90.0)]


# What a gap is judged and cut by (ambiguity #343 (b)-(e), (o)): the world's rows, placeholders until CH says, said so in
# the storyline. Customer class and product class A to D, a standing fact each; the order the default cut runs through;
# for each fact a gap is judged on, up to how much its owner settles alone and up to how much its review does (ambiguity
# #383 (a), (e): the outcomes of the Material balance and the freight a transfer answering a gap commits, each carried
# across from the measure it is valued in); the cover above which stock is held above cover, in periods of use.
CUSTOMER_CLASS = {"WES": "A", "CAR": "A", "MER": "B", "CRS": "B", "BRD": "C", "ALS": "C", "HLM": "C", "EXPJ": "D"}
# brand and priority first (ambiguity #456 (e2)): private label before own brand, the second statement's "the brands come first";
# margin before share, where share is the priority the volume being what is protected — that share is cut last is a reading,
# not the business's word, and both rows' places are placeholders, the business's to reorder
CUT_ORDER = [("brand", "private label first"), ("priority", "margin first"), ("customer_class", "D to A"), ("product_class", "D to A"),
             ("margin_per_unit", "least first")]
DELEGATION_LIMITS = [  # fact, its owner alone up to, its review up to — dollars over the horizon, in the measure the fact is valued in
    ("lost_sales_material", 50_000, 250_000), ("excess_material_write_off", 50_000, 250_000),
    ("stock_above_cover", 250_000, 1_000_000), ("transfer_freight", 25_000, 100_000)]
HELD_FOR_THE_YEAR = {"PEACH_BULK", "PEAR_BULK", "TOMATO_PASTE"}
COVER_HELD = {"PEACH_FROZ": 6.0, "PEACH_PUREE_FROZ": 6.0, "PEAR_FROZ": 6.0}     # periods of use; any other key material: its cover planned + 2


def customer_classes(accounts: list[tuple]) -> list[dict]:
    return [{"account_code": a[0], "customer_class": CUSTOMER_CLASS.get(a[0], "C")} for a in accounts]


def product_classes(materials: list[dict]) -> list[dict]:
    """A class on every product, one launching or not finished included: the tenth by volume A, the next fifth B, then C; a
    product delisting, and the last tenth, D."""
    ranked = sorted(materials, key=lambda m: -float(m.get("base_cases_per_week") or 0))
    n = len(ranked)
    def cls(i, m):
        if m.get("lifecycle_status") == "delisting" or i >= n * 0.9:
            return "D"
        return "A" if i < n * 0.1 else "B" if i < n * 0.3 else "C"
    return [{"material_code": m["material_code"], "product_class": cls(i, m)} for i, m in enumerate(ranked)]


def cut_order() -> list[dict]:
    return [{"ord": i, "attribute": a, "direction": d} for i, (a, d) in enumerate(CUT_ORDER, start=1)]


def delegation_limits() -> list[dict]:
    return [{"fact": f, "owner_up_to": a, "review_up_to": b} for f, a, b in DELEGATION_LIMITS]


def cover_held() -> list[dict]:
    return [{"input_code": r[0], "plant_code": r[1], "periods_of_use": COVER_HELD.get(r[0], float(r[3] or 0) + 2.0)} for r in KEY_MATERIAL_BUYING
            if r[0] not in HELD_FOR_THE_YEAR]      # what a crop is made into is held for the year by its nature: no cover is declared to read it against (ambiguity #470)


def supplier_standard() -> list[dict]:
    return [{"setting": k, "value": v} for k, v in SUPPLIER_STANDARD]


def attribute_holders() -> list[dict]:
    return [{"kind": "source", "attribute": a, "held_by": h} for h, attrs in ATTRIBUTE_HOLDER.items() for a in attrs]


def provisional_records() -> list[dict]:
    """The register of provisional records and their successors (ambiguity #329 (b), #334 (c)): the world's anticipated sources, made."""
    return [{"kind": "source", "provisional_id": a[0], "successor_id": "", "share": "", "state": "made", "plan_id": "", "reason": a[12],
             "set_by": "procurement@caldera", "set_on": "2026-11-20T09:00:00"} for a in ANTICIPATED]


def supply_contracts() -> dict[str, list[dict]]:
    """The sources of supply as agreed, and each one's delivery places — specimen figures: Caldera loads no contracts. The
    world's contracts stand in for the ERP's and load as agreed (ambiguity #298 (a)); one open-market source a key material
    delivers to every plant holding it, at an indicative price (empty: the price in force)."""
    by = {"set_by": "procurement@caldera", "set_on": "2026-06-29T09:00:00"}
    cols = ("contract_code", "contract_name", "supplier", "input_code", "kind", "term_from", "term_through", "minimum_quantity", "maximum_quantity", "period_limit",
            "yield_per_hectare", "yield_assumption", "price", "price_index", "note")
    held: dict[str, list[str]] = {}
    for i, pl, *_ in KEY_MATERIAL_BUYING:
        held.setdefault(i, []).append(pl)
    no_terms = dict.fromkeys(TERM_COLUMNS, "")
    market = [{"contract_code": MARKET + i, "contract_name": "Open market", "supplier": "", "input_code": i, "kind": "market", "term_from": "", "term_through": "",
               "minimum_quantity": "", "maximum_quantity": "", "period_limit": "", "yield_per_hectare": "", "yield_assumption": "",
               "price": SOURCE_CURRENCY.get(MARKET + i, ("", ""))[1], "price_index": "", "currency": SOURCE_CURRENCY.get(MARKET + i, ("", ""))[0],
               "note": "what can be found, at an indicative price", "region": "", "state": "market", "lead_periods": MARKET_LEAD, "matched_to": "", "status": "live",
               **no_terms, **by} for i in held]
    blank = {k: "" for k in cols}
    expected = [{**blank, "contract_code": a[0], "contract_name": a[1], "supplier": a[2], "input_code": a[3], "kind": "continuous", "term_from": a[4], "term_through": a[5],
                 "maximum_quantity": a[6], "period_limit": a[7], "price": a[8], "note": a[12], "region": "", "state": "anticipated", "lead_periods": a[9], "currency": "",
                 "matched_to": "", "status": "live", **no_terms, "set_by": "procurement@caldera", "set_on": "2026-11-20T09:00:00"} for a in ANTICIPATED]
    arriving = [{**blank, "contract_code": e[0], "contract_name": e[1], "supplier": e[2], "input_code": e[3], "kind": "continuous", "term_from": e[4], "term_through": e[5],
                 "minimum_quantity": e[6], "maximum_quantity": e[7], "period_limit": e[8], "price": e[9], "region": "", "state": "agreed", "lead_periods": e[10],
                 "currency": "", "matched_to": "", "status": "live", **no_terms, "arrives_on": e[13], "request_ref": e[14], "set_by": "ERP", "set_on": e[13] + "T06:00:00"} for e in ERP_ARRIVING]
    rows = [{**dict(zip(cols, c)), "region": CONTRACT_REGION.get(c[0], ""), "state": "agreed", "lead_periods": SOURCE_LEAD.get(c[0], ""),
             "currency": "", "matched_to": "", "status": "live", **no_terms, **SOURCE_TERMS.get(c[0], {}), **by} for c in SUPPLY_CONTRACTS] + market + expected + arriving
    return {"reg_supply_contract": [{"arrives_on": "", "scope": "", "request_ref": "", **r} for r in rows],
            "reg_supply_contract_line": [{"contract_code": c, "plant_code": p, "call_off_quantity": q, "area": a, "status": "live", **by} for c, p, q, a in SUPPLY_CONTRACT_LINES]
                                        + [{"contract_code": MARKET + i, "plant_code": pl, "call_off_quantity": "", "area": "", "status": "live", **by}
                                           for i, pls in held.items() for pl in pls]
                                        + [{"contract_code": c, "plant_code": pl, "call_off_quantity": q, "area": "", "status": "live", **by}
                                           for c, pl, q in [(a[0], a[10], a[11]) for a in ANTICIPATED] + [(e[0], e[11], e[12]) for e in ERP_ARRIVING]],
            "reg_provisional": provisional_records()}


# The ERP's open orders (ambiguity #298, #303 (e)), a specimen standing in for Caldera's: each agreed continuous contract
# line's call-off in the periods its lead time closes after the actuals close, so no balance moves. Each row is a due date
# planning saw on a day; an order whose date moved has a row for each date seen. Two have moved — within their period.
MOVED_ORDERS = {("SUGAR-A", "ECH", 0): (3, 7), ("CANS-A", "LOX", 1): (6,)}     # (contract, plant, which period after the close): days later each time seen


def open_orders(periods: list[dict], latest_closed: str) -> list[dict]:
    import datetime as _dt
    after = [p for p in periods if p["period"] > latest_closed]
    close = next(p for p in periods if p["period"] == latest_closed)
    seen0 = _dt.date.fromisoformat(str(close["period_end"])[:10]) - _dt.timedelta(days=21)
    supplier = {c[0]: c[2] for c in SUPPLY_CONTRACTS}
    out, n = [], 4500200
    for c, pl, q, _a in SUPPLY_CONTRACT_LINES:
        if q in ("", None):
            continue
        for k in range(SOURCE_LEAD.get(c, 0)):
            if k >= len(after):
                break
            n += 1
            due = _dt.date.fromisoformat(str(after[k]["period_start"])[:10]) + _dt.timedelta(days=4)
            base = {"order_no": str(n), "line_no": "10", "supplier": supplier[c], "source_code": c, "input_code": next(x[3] for x in SUPPLY_CONTRACTS if x[0] == c),
                    "plant_code": pl, "quantity": q, "ordered_on": (due - _dt.timedelta(days=28 * SOURCE_LEAD.get(c, 1))).isoformat(), "delivered_on": "", "delivered_quantity": ""}
            out.append({**base, "due_date": due.isoformat(), "seen_on": seen0.isoformat()})
            for j, d in enumerate(MOVED_ORDERS.get((c, pl, k), ()), start=1):
                out.append({**base, "due_date": (due + _dt.timedelta(days=d)).isoformat(), "seen_on": (seen0 + _dt.timedelta(days=9 * j)).isoformat()})
    return out + past_orders(periods, latest_closed)


# Past orders, delivered (ambiguity #301, #305 (g)): sixteen periods before the close for each agreed contract line, so
# suppliers read visibly different — sugar on time and in full; cans often moved and late; beans short-delivered.
# For an order k periods back: (days the date moved each time it was seen, days delivered after the date first promised, share delivered)
PAST_PATTERN = {
    "SUGAR-A": lambda k: ((), 0, 1.0),
    "CANS-A": lambda k: ((7,) if k % 3 == 0 else (), 10 if k % 4 == 0 else (7 if k % 3 == 0 else 0), 1.0),
    "BEANS-A": lambda k: ((5,) if k == 6 else (), 5 if k == 6 else 0, 0.85 if k % 2 == 0 else 1.0),
    "JUICE-A": lambda k: ((), 0, 1.0),
}
PAST_PERIODS = 16


def past_orders(periods: list[dict], latest_closed: str) -> list[dict]:
    import datetime as _dt
    before = [p for p in periods if p["period"] <= latest_closed][-PAST_PERIODS:]
    supplier = {c[0]: c[2] for c in SUPPLY_CONTRACTS}
    out, n = [], 4500000
    for c, pl, q, _a in SUPPLY_CONTRACT_LINES:
        if q in ("", None) or c not in PAST_PATTERN:
            continue
        for k, per in enumerate(reversed(before), start=1):
            n += 1
            moves, late, share = PAST_PATTERN[c](k)
            due = _dt.date.fromisoformat(str(per["period_start"])[:10]) + _dt.timedelta(days=4)
            ordered = due - _dt.timedelta(days=28 * SOURCE_LEAD.get(c, 1))
            base = {"order_no": str(n), "line_no": "10", "supplier": supplier[c], "source_code": c, "input_code": next(x[3] for x in SUPPLY_CONTRACTS if x[0] == c),
                    "plant_code": pl, "quantity": q, "ordered_on": ordered.isoformat(), "delivered_on": (due + _dt.timedelta(days=late)).isoformat(),
                    "delivered_quantity": round(float(q) * share, 2)}
            out.append({**base, "due_date": due.isoformat(), "seen_on": (ordered + _dt.timedelta(days=2)).isoformat()})
            seen, d = ordered + _dt.timedelta(days=2), due
            for j, m in enumerate(moves, start=1):
                d, seen = d + _dt.timedelta(days=m), seen + _dt.timedelta(days=10)
                out.append({**base, "due_date": d.isoformat(), "seen_on": seen.isoformat()})
    return out


# Last season on each field (ambiguity #305 (b), (g)): its first estimate (as contracted), its last, and what was delivered —
# each as a share of what the field was contracted to yield
LAST_SEASON = 2026
LAST_SEASON_SHARES = {  # grower contract: (last estimate, delivered)
    "PEACH-KEMP": (0.96, 0.94), "PEACH-ALESSI": (1.0, 0.82), "PEACH-DOYLE": (1.02, 1.01), "PEACH-MURRAY": (1.0, 0.97), "PEACH-PETRIE": (1.0, 1.0),
    "PEAR-LOWE": (0.97, 0.95), "TOMATO-ROSSI": (1.0, 1.03), "TOMATO-BIANCHI": (0.95, 0.9),
}


def last_season() -> tuple[list[dict], list[dict]]:
    """Last season's estimates on every field and its delivered intake — specimen figures."""
    yld = {c[0]: float(c[10]) for c in SUPPLY_CONTRACTS if c[4] == "seasonal"}
    est, intake = [], []
    for i, (c, e, n, a, v, r, pl) in enumerate(CONTRACT_ELEMENTS, start=1):
        last, got = LAST_SEASON_SHARES.get(c, (1.0, 1.0))
        q = a * yld[c]
        est.append({"act_id": f"EST-L{i:04d}-1", "element_code": e, "recorded_on": "2025-10-01", "quantity": q, "shift_periods": 0,
                    "reason": "last season's first estimate: as contracted", "entered_by": "procurement@caldera", "entered_at": "2025-10-01T09:00:00"})
        if abs(last - 1.0) > 1e-9:
            est.append({"act_id": f"EST-L{i:04d}-2", "element_code": e, "recorded_on": "2026-01-20", "quantity": round(q * last, 2), "shift_periods": 0,
                        "reason": "revised before intake", "entered_by": "procurement@caldera", "entered_at": "2026-01-20T09:00:00"})
        intake.append({"element_code": e, "fiscal_year": LAST_SEASON, "delivered_quantity": round(q * got, 2)})
    return est, intake


# The opening's age (ambiguity #303 (g)): the ERP's batches as layers — each a share of the opening and its age in periods
# at the close; the opening itself stays the stand-in it is. A material with none is one layer received at the close.
STOCK_LAYERS = [  # input, plant, days of life left at the close, share of the opening (ambiguity #336 (b))
    ("PEACH_FROZ", "LOX", 270, 0.35), ("PEACH_FROZ", "LOX", 330, 0.65),
    ("PEAR_FROZ", "LOX", 300, 1.0),
    ("PEAR_JUICE_CONC", "LOX", 60, 0.4), ("PEAR_JUICE_CONC", "LOX", 250, 0.6),    # last season's bulk buy, part of it near the end of its life
    ("PEAR_JUICE_CONC", "ECH", 220, 1.0),
    ("CUP_120", "LOX", 1005, 0.5), ("CUP_120", "LOX", 1065, 0.5),
]
# The bands stock is read in by days of life left (ambiguity #336 (e)): each band's upper bound in days (none: the last) and its
# words. Claude's proposal, not ruled.
LIFE_BANDS = [(30, "Under 30 days left"), (90, "30 to 90 days left"), (180, "90 to 180 days left"), (None, "Over 180 days left")]


def stock_layers() -> list[dict]:
    return [{"input_code": i, "plant_code": p, "days_left": a, "share": s} for i, p, a, s in STOCK_LAYERS]


def life_bands() -> list[dict]:
    return [{"ord": i, "upper_days": "" if u is None else u, "label": l} for i, (u, l) in enumerate(LIFE_BANDS, start=1)]


def roles() -> tuple[list[dict], list[dict], list[dict]]:
    defs = [{"role_code": c, "role_name": n, "built_in": "Y", "description": d} for c, n, d in ROLE_DEFINITIONS]
    acts = [{"role_code": r, "action": a} for r, al in ROLE_ACTIONS.items() for a in al]
    asg = [{"principal": a[0], "principal_type": "user", "role_code": a[1], "scope_dimension": a[2], "scope_node": a[3],
            "valid_from": "2026-06-29", "valid_to": "", "assigned_by": "gm@caldera", "assigned_on": "2026-06-29",
            "version_kind": a[4] if len(a) > 4 else ""}            # blank: held for every kind of plan
           for a in ROLE_ASSIGNMENTS]
    return defs, acts, asg


# --- capacity register: machine availability per line per period, campaign windows widen the hours -------------------

# days a week a hall runs in its campaign: all three seven, so a normal crop is packed in it (ambiguity #470 (f))
CAMPAIGN_DAYS = {"FRUIT": 7, "TOMATO": 7, "CUPS": 7}
# a line whose campaign runs more shifts than one over its base
CAMPAIGN_SHIFTS = {"L_LOX_CUP_2": 3}
CAMPAIGN = {  # hall → fiscal periods in the campaign window (Jan–Apr ≈ P07–P10), at both plants
    "FRUIT": (7, 10), "TOMATO": (8, 10), "CUPS": (7, 10),
}


def capacity_register(weeks: list[Week]) -> list[dict]:
    """Each line's tier by period: its base shifts on five days outside the campaign; in the campaign window of its hall,
    one more shift (to three at most, or the line's own) on six days or the hall's own."""
    rows = []
    for p in periods(weeks):
        for line_code, _plant, area, _name, _uom, _speed, base_shifts in LINES:
            hall = area.split("_", 1)[1]
            in_campaign = hall in CAMPAIGN and CAMPAIGN[hall][0] <= p["fiscal_period"] <= CAMPAIGN[hall][1]
            shifts = CAMPAIGN_SHIFTS.get(line_code, min(3, base_shifts + 1)) if in_campaign else base_shifts
            days = p["weeks"] * (CAMPAIGN_DAYS.get(hall, 6) if in_campaign else 5)
            hours = shifts * 8 * days
            rows.append({"line_code": line_code, "period": p["period"], "tier": f"{shifts}-shift", "shifts": shifts,
                         "working_days": days, "available_hours": hours, "planned_downtime_hours": round(hours * 0.06, 1),
                         "efficiency_assumption": 0.82, "campaign_window": "Y" if in_campaign else "N"})
    return rows


def assumptions() -> list[dict]:
    rows = []
    series = {
        "FX_AUDUSD":   ("AUD/USD spot", "rate", 0.66),
        "CPI":         ("Consumer price inflation, annual", "pct", 0.032),
        "WAGE_INDEX":  ("Wage price index, annual", "pct", 0.038),
        "ENERGY_IDX":  ("Energy price index (FY2027P01 = 100)", "index", 100.0),
        "TINPLATE_IDX":("Tinplate price index (FY2027P01 = 100)", "index", 100.0),
        "RESIN_IDX":   ("PP resin price index (FY2027P01 = 100)", "index", 100.0),
        "SUGAR_IDX":   ("Sugar price index (FY2027P01 = 100)", "index", 100.0),
        "USAGE_ECH":   ("Expected usage at Echuca, % of the bill", "index", 100.0),
        "USAGE_LOX":   ("Expected usage at Loxton, % of the bill", "index", 100.0),
        "EFFICIENCY_ECH": ("Expected efficiency at Echuca, % of the route's rate achieved", "index", 100.0),
        "EFFICIENCY_LOX": ("Expected efficiency at Loxton, % of the route's rate achieved", "index", 100.0),
        "RETURNS_RATE":("Returns and ullage, share of invoice value (history rate)", "pct", 0.004),
        "CLAIMS_RATE": ("Shortage and damage claims, share of invoice value (history rate)", "pct", 0.003),
    }
    for version_id, note in (("B202701", "flat across the horizon in the business plan"), ("F202704", "carried from the business plan"),
                             ("F202705", "carried from the business plan; no change this cycle")):
        for code, (name, kind, value) in series.items():
            rows.append({"assumption_code": code, "assumption_name": name, "kind": kind, "version_id": version_id,
                         "period": "", "value": value, "owner": "finance.manager@caldera", "note": note})
    return rows


# Finance's acts on the assumptions: an amendment is a value from a period on one version, never an edit of the value in
# force; the latest act per version × assumption × period stands, and runs until the next one starts
ASSUMPTION_AMEND_COLUMNS = ["amend_id", "version_id", "assumption_code", "valid_from", "value", "note", "entered_by", "entered_on"]


def assumption_amendments(latest_closed: str) -> list[dict]:
    """One amendment on the latest view, as Finance placed it this cycle: the energy index from the period the new contract
    starts (January 2027). Nothing calculated reads the energy index yet — the standard it values is not built."""
    return [{"amend_id": "AA-00001", "version_id": lv_id(latest_closed), "assumption_code": "ENERGY_IDX", "valid_from": "2027P07", "value": 108.0,
             "note": "new energy contract from 1 January 2027", "entered_by": "finance.manager@caldera", "entered_on": "2026-11-02T10:00:00"}]


# closing and reopening a version: one row per act; a version's state is read from these (plan.version_state)
VERSION_ACT_COLUMNS = ["act_id", "version_id", "act", "reason", "entered_by", "entered_on", "horizon_periods"]


def version_acts(plan_fy: int, latest_closed: str, runs: list[dict], sender_files: list[dict]) -> list[dict]:
    """The acts the business took before the build: the business plan closed when the board agreed it; the cycle before's
    plan reading the forecasting run and the promotions file (`take`, the story's simplification), and closed by the IBP
    manager as the next cycle began (ambiguity #381 (c))."""
    prior = prior_lv_id(latest_closed)
    rows = [{"act_id": "VA-00001", "version_id": bp_id(plan_fy), "act": "close", "reason": "agreed by the board — the year's reference",
             "entered_by": "finance.manager@caldera", "entered_on": "2026-06-30T17:00:00"}]
    take = {"version_id": prior, "act": "take", "reason": "read by the cycle's plan", "entered_by": PRIOR_CYCLE["closed_by"],
            "entered_on": PRIOR_CYCLE["taken_on"], "source_version": lv_id(latest_closed)}
    rows += [{**take, "act_id": f"VA-{len(rows) + i:05d}", "arrival": "forecast_run", "arrival_id": r["run_id"], "account_code": r["account_code"],
              "arrival_taken_in_at": r["taken_in_at"]} for i, r in enumerate(runs, start=1)]
    rows += [{**take, "act_id": f"VA-{len(rows) + i:05d}", "arrival": "sender_file", "arrival_id": f["sender_file"], "account_code": "",
              "arrival_taken_in_at": f["taken_in_at"]} for i, f in enumerate(sender_files, start=1)]
    rows.append({"act_id": f"VA-{len(rows) + 1:05d}", "version_id": prior, "act": "close", "reason": PRIOR_CYCLE["reason"],
                 "entered_by": PRIOR_CYCLE["closed_by"], "entered_on": PRIOR_CYCLE["closed_on"]})
    return [{**{c: "" for c in VERSION_ACT_COLUMNS}, **r} for r in rows]


# a version act's columns: closing, reopening and a horizon use the first seven; naming a version from a base carries the
# version as named (copied from the base at naming), and a take names an arrival the version reads
VERSION_ACT_COLUMNS = ["act_id", "version_id", "act", "reason", "entered_by", "entered_on", "horizon_periods",
                       "base_version", "version_kind", "cycle", "fiscal_year", "from_period", "horizon_start", "horizon_end", "horizon_quarters",
                       "calendar_variant", "standard_version", "reference_version", "owner",
                       "arrival", "arrival_id", "account_code", "arrival_taken_in_at", "source_version"]


# the strategic plan: one plan over five years, reading the latest view inside its reach and growing by category beyond
def strategic_plan(plan_fy: int, latest_closed: str) -> list[dict]:
    return [{"plan_id": f"SP-FY{plan_fy}", "plan_name": f"Five-year plan FY{plan_fy}–FY{plan_fy + 4}", "latest_view": lv_id(latest_closed),
             "first_year": plan_fy, "last_year": plan_fy + 4, "owner": "finance.manager@caldera", "named_on": "2026-11-02"}]


STRATEGIC_GROWTH = {"CANNED_FRUIT": -0.010, "TOMATOES": 0.010, "BEANS_SPAG": 0.005, "PASTA_SAUCE": 0.030, "SNACK_CUPS": 0.060, "SPREADS": 0.000}


def strategic_growth(plan_fy: int) -> list[dict]:
    """Finance's growth by category for the years beyond the latest view's reach — the far-horizon rates."""
    return [{"plan_id": f"SP-FY{plan_fy}", "category_code": c, "fiscal_year": y, "growth_pct": g,
             "note": "category trend held", "entered_by": "finance.manager@caldera", "entered_on": "2026-11-02T10:00:00"}
            for y in range(plan_fy + 3, plan_fy + 5) for c, g in STRATEGIC_GROWTH.items()]


def currencies() -> list[dict]:
    return [{"currency": c, "rate_assumption": a, "quoted": q} for c, a, q in CURRENCIES]
