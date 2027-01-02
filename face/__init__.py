"""The planning face, on the chassis. The chassis is the shell, the session, the landing writer, receipts, roles, the
run and the read-only warehouse; this package is the plan's pages and the plan's checks — what an entry must satisfy
to be placed, which the chassis does not know.

The product is organised around the person, not the process: the processes in play are a register below, each with
its areas and pages and the verbs that make a page relevant; a person sees what their roles reach, and their home
page is what those processes expect of them.

  uv run python -m face            # http://localhost:8010 — reloads on changes under face/; --no-reload for the room
  uv run python -m face --skin     # the same face in the specimen client colours below
"""
from __future__ import annotations

import pathlib
import sys

import chassis
from chassis.roles import WarehouseRoles
from chassis.session import Session, default_holder
from dataclasses import dataclass, field, replace

from chassis.ui import Area, Choice, Process, Section, Shell, Tab
from chassis.warehouse import Busy, q

from flask import request

from . import reads
from .words import dim as _dim

ROOT = pathlib.Path(__file__).resolve().parents[1]
chassis.configure(root=ROOT, db="data/caldera.duckdb", receipts="data/receipts", landing="data/landing",
                  run_commands=[["uv", "run", "python", "-m", "ingest.pipeline"],
                                ["uv", "run", "sqlmesh", "plan", "prod", "--restate-model", "*", "--auto-apply", "--no-prompts"]])

_answered: dict = {}


def steady_q(sql: str, *params) -> list[dict]:
    """The warehouse read, and — while a run holds the file — what the same question last answered. For questions whose
    answer a run does not move in seconds (who may do what, the structures a set-up screen offers), so a page that does not
    read the plan's figures stays open while a run started in the background writes (DEC-20261124-10 point 3)."""
    try:
        rows = q(sql, *params)
    except Busy:
        if (sql, params) in _answered:
            return _answered[(sql, params)]
        raise
    _answered[(sql, params)] = rows
    return rows


def _steady(name: str, fn):
    """A function of the context block, answered as it last answered the same arguments while a run holds the warehouse."""
    if fn is None:
        return None

    def call(*args):
        k = (name, repr(args))
        try:
            _answered[k] = fn(*args)
        except Busy:
            if k not in _answered:
                raise
        return _answered[k]
    return call


roles = WarehouseRoles(steady_q)
session = Session(default=default_holder("layer.1.enter", roles.actions_held))

READ = ["read.plan"]
ENTER = [f"layer.{n}.enter" for n in (1, 2, 4, 6, 7, 8, 9)]
HEALTH = "plan.run_health"      # one row per worklist; every worklist row carries `whose`
RUNG = "plan.rung"
FIN_READ = ["register.assumptions.maintain", "overlay.finance.enter", "read.proof"]
VERSION_VERBS = ["version.name", "version.freeze", "version.declare_reference", "decision.accept", "decision.record", "read.proof"]
COST_READ = ["register.cost_centre_map.maintain", "register.cost_input.maintain", "schedule.line.enter", "headcount.enter", "read.proof"]
CONTEXT_ALL = ("version", "fy", "customer", "material")          # the context keys a page applies (DEC-20261113-07)
COST_SIDE = ("version", "fy", "entity", "cc")                    # a cost-side screen: one cost centre at a time (DEC-20261115-02)

# ---- the processes in play: a register, not a menu ----
# An entry names the facts it works on, once (ambiguity #331, #340): the menu lists it to whoever prepares one of them,
# read from the entitlements, and to whoever holds the screen's own right — seeing it without entering on it (#357).
# An entry that works on no declared fact keeps its list of rights.
# A fact is open or controlled (ambiguity #364): a screen of the main plan whose facts are all open is listed to everyone,
# to look at; a screen that shows a controlled fact is listed, and opened at its address, only on the two tests above.
FACT = "fact:"


def facts(*names: str) -> list[str]:
    """The facts an entry works on, as the marks the shell lists an entry on beside the rights a person holds."""
    return [FACT + n for n in names]


PLAN_ACTS = facts("ibp_plan_fork", "ibp_plan_back", "ibp_plan_final")      # the acts on the IBP plan whole (ambiguity #469 (c))

SCREEN = "read.screen."


def seen(screen: str) -> list[str]:
    """The right to see a screen without entering on it (ambiguity #356, #357): a screen listed by its facts carries one, so
    seeing it can be given to a role that owns none of them. Who enters is asked of who prepares the fact, never of this."""
    return [SCREEN + screen]


SETUP = facts("ibp_roles_setup", "financial_roles_setup") + ["register.roles.maintain"]
DIMENSIONS_VERB = "register.dimensions.maintain"      # the right to set up the business: its dimensions' names and its facts' grain (ambiguity #414 (b))      # #324: the set-up entries, and the one fixed right beside them
PROCESSES = [
    # the planner's own plans, apart from the IBP plan: what each reads, and the copy sent into an IBP plan (DEC-20261121-01)
    # Materials, with four screens (ambiguity #298 (g), #303 (j)): comparing is done on the balance, not a screen of its own.
    # Three areas (#433 (a)): the home, where a plan is opened from; the pages of the plan opened, which the context block
    # above them names and changes; and the page of no plan
    Process("purchasing", "Materials", says="Your materials plans: the balance of each material at each plant, what you plan to buy and from where, and the copy you push into an IBP plan.", own=True, areas=[
        Area("purchasing", "Materials", [
            # the holders of the stage a plan's figures are asked of answer here too (by request, DEC-20261123-01)
            Section("my_plans", "My plan", "plan.purchasing_plans", verbs=facts("planned_requirement", "purchases_under_contract", "purchases_open_market", "purchase_prices", "material_transfers", "bills_in_use", "supply_allocation", "expected_supply") + seen("my_plans")),
        ]),
        Area("plan_opened", "Plan opened", [
            Section("purchases", "Material balance", "plan.material_purchases", verbs=facts("planned_requirement", "purchases_under_contract", "purchases_open_market", "purchase_prices", "material_transfers", "expected_supply", "supply_allocation") + seen("material_balance"), uses=("purchasing",)),
            Section("contracts", "Sources of supply", "plan.purchasing_contracts", verbs=facts("supply_contracts", "purchase_prices") + seen("sources_of_supply"), uses=("purchasing",)),
        ]),
        Area("suppliers", "Suppliers", [
            # read only: how suppliers' orders and growers' estimates have held up (ambiguity #301, #305)
            Section("suppliers", "Supplier performance", "plan.supplier_performance", verbs=facts("supply_contracts", "expected_supply") + seen("supplier_performance")),
        ]),
    ]),
    Process("ibp", "Integrated business planning", says="Demand through supply to the one set of numbers the business runs on.", areas=[
        # an object with several views is one entry with tabs; the menu stays process → area → entry
        Area("demand", "Demand", [
            Section("demandplan", "Demand plan", "plan.demand", tabs=[
                # DR1 – Demand Summary's screen (ambiguity #409 (c)): the facts it shows, its page's commentary among them
                Tab("demand", "Plan", "plan.demand", verbs=READ + facts("baseline_volume", "demand_forecast", "demand_summary_commentary"), uses=("version", "customer", "material")),
                Tab("entries", "Entries", "plan.entries", verbs=READ, uses=("version",)),
                Tab("new", "New entry", "plan.entry_new", verbs=ENTER)]),
            Section("submissions", "Submissions", "plan.submissions", verbs=READ, uses=("version", "customer")),
            Section("baseline", "Baseline", "plan.forecast", tabs=[
                Tab("forecast", "Statistical forecast", "plan.forecast", verbs=["layer.1.enter", "read.drill"]),
                Tab("accuracy", "Forecast accuracy", "plan.accuracy", verbs=READ)]),
            Section("promotions", "Promotions", "plan.events", tabs=[
                Tab("events", "Events", "plan.events", verbs=facts("promo_volume", "promo_funding_per_case", "promo_funding_amounts") + ["register.promo_calendar.maintain", "layer.6.enter", "read.drill"]),
                Tab("calendar", "Calendar", "plan.calendar", verbs=facts("promo_volume", "promo_funding_per_case", "promo_funding_amounts") + ["register.promo_calendar.maintain", "layer.6.enter", "read.drill", "read.plan"], uses=("customer",)),
                Tab("mapping", "Mapping review", "plan.mapping", verbs=["mapping.accept", "mapping.alter"]),
                Tab("structure", "Their structure to ours", "plan.mapping_structure", verbs=["mapping.accept", "mapping.alter", "register.promo_calendar.maintain", "read.drill"])]),
            # the rate registers: every planner reads them; only Finance (the holders of the maintain verbs) amends them
            Section("prices", "Prices and terms", "plan.terms", uses=("customer",), tabs=[
                Tab("terms", "Terms", "plan.terms", verbs=facts("terms_on_list", "terms_on_invoice", "terms_as_amounts") + ["register.terms.maintain", "register.price_list.maintain", "read.drill", "read.plan"]),
                Tab("pricelists", "Price lists", "plan.price_lists", verbs=facts("sales_prices") + ["register.price_list.maintain", "read.drill", "read.plan"])]),
            Section("money", "Revenue bridge", "plan.money", verbs=["read.drill", "read.proof", "register.terms.maintain"], uses=("version",)),
        ]),
        Area("supply", "Supply", [
            # the key raw materials in each case's cost, on the Plan (DEC-20261120-05); the purchasing plans are a process of their own
            Section("exposure", "Material exposure", "plan.material_exposure", uses=("version", "location"), verbs=facts("raw_material_requirements", "purchase_prices") + seen("material_exposure")),
            # the production requirement by plant, with the stocking points it comes from; production typed over it (DEC-20261117-02)
            Section("supply", "Supply plan", "plan.supply_plan", uses=("version", "location", "material"), verbs=facts("production_quantities") + seen("supply_plan")),
            # the main plan's balance, read only, whoever keeps a plan of their own (theirs is under Materials); seen by whoever sees that one
            Section("main_balance", "Material balance", "plan.main_balance", uses=("version",), verbs=facts("planned_requirement", "purchases_under_contract", "purchases_open_market", "purchase_prices", "material_transfers", "expected_supply", "supply_allocation") + seen("material_balance")),
            Section("capacity", "Capacity", RUNG, {"slug": "capacity"}, verbs=["register.capacity.machine.maintain", "register.capacity.labour.maintain", "register.capacity.storage.maintain", "register.capacity.logistics.maintain", "schedule.line.enter", "headcount.enter"]),
            # replenishment at each stocking point to an order-up-to target (DEC-20261117-02)
            Section("inventory", "Inventory", "plan.inventory", uses=("version", "location", "material"), verbs=facts("inventory_targets") + seen("inventory")),
            # pallet positions against capacity by class, and the stress test as a reading (DEC-20261117-03)
            Section("storage", "Storage", "plan.storage", uses=("version",), verbs=facts("storage_capacity") + seen("storage")),
            # transfers between plants, logistics' side: the freight on each, and the lanes against what is planned on them (ambiguity #288)
            Section("transfers", "Transfers", "plan.transfers", uses=("version",), verbs=facts("transfer_freight", "material_transfers", "freight_rates") + seen("transfers")),
            # the alternate bills of materials in use in the Plan, with the hours and the store they take (ambiguity #289, #293)
            Section("bills", "Bills in use", "plan.bills_in_use", uses=("version",), verbs=facts("bills_in_use") + seen("bills_in_use")),
            # what each product is made of at each plant: the ERP's bills and the bills planning holds before the ERP does (ambiguity #389, #392)
            Section("bills_of_materials", "Bills of materials", "plan.bills_of_materials", verbs=facts("bills_of_materials") + seen("bills_of_materials")),
            # each order tied back to the plan, and each request sent to the ERP, as the main plan reads them (ambiguity #391); read only
            Section("orders_against_plan", "Orders against plan", "plan.orders_against_plan", uses=("version",), verbs=facts("scheduled_receipts", "purchases_open_market", "purchases_under_contract") + seen("orders_against_plan")),
        ]),
        Area("innovation", "Innovation", [
            Section("launches", "Launches", "plan.launches", verbs=["layer.7.enter", "structure.material.maintain", "read.drill"], uses=("version",), tabs=[
                Tab("launches", "Launches", "plan.launches", verbs=["layer.7.enter", "structure.material.maintain", "read.drill"]),
                # links between materials: one link, five presets (DEC-20261118-01)
                Tab("supersession", "Supersession", "plan.supersession", verbs=["layer.7.enter", "structure.material.maintain", "read.drill", "read.plan"])]),
            Section("exits", "Exits", "plan.exits", verbs=["layer.8.enter", "structure.material.maintain", "read.drill"], uses=("version",)),
        ]),
        Area("reconciliation", "Reconciliation", [
            # the facts a gap is read in (ambiguity #472 (g)): the supply review's, which the reconciliation rests on
            Section("gap", "Gap to reference", "plan.gap", verbs=facts("lost_sales_material", "excess_material_write_off", "stock_above_cover", "finished_stock_past_life") + ["review.reconciliation.close", "delta.allocation.enter", "shaping.enter", "version.name", "decision.accept", "read.proof"], uses=("version",)),
            Section("scenarios", "Scenarios", RUNG, {"slug": "scenarios"}, verbs=["scenario.create", "scenario.promote", "decision.accept"]),
        ]),
        Area("management", "Management", [
            # a new IBP plan begins as the prior plan carried across: the naming act, with what is carried shown before (DEC-20261121-02)
            Section("start", "Start a plan", "plan.plan_start", verbs=["version.name"], uses=("version",)),
            # plan administration: the plans of the kinds this process owns, each process its own (DEC-20261115-03 a)
            Section("versions", "Plan administration", "plan.versions", verbs=VERSION_VERBS + PLAN_ACTS + ["read.plan"], tabs=[
                Tab("versions", "Plans", "plan.versions", verbs=VERSION_VERBS + PLAN_ACTS),
                # each stage handed over by its owner (DEC-20261118-04)
                # the plans that feed the IBP plan and the key figures each owns and reads (DEC-20261124-05 point 7)
                Tab("plan_list", "Plans and their figures", "plan.plan_list", verbs=VERSION_VERBS + ["read.plan", "register.supply_plan.maintain"]),
                Tab("stages", "Handovers", "plan.stages", verbs=VERSION_VERBS + ["read.plan", "demand.plan.submit", "delta.supply.enter", "register.supply_plan.maintain"], uses=("version",)),
                # overrides ported from a sandbox into its Plan, or from a Plan into the next (DEC-20261119-01)
                Tab("port", "Port", "plan.port", verbs=VERSION_VERBS + ["delta.supply.enter", "register.supply_plan.maintain", "overlay.finance.enter"], uses=("version",)),
                # the record of acts read as a page: every act on the version, who, when, why, whether it stands (DEC-20261114-01 c)
                Tab("version_history", "Change history", "plan.change_history", verbs=VERSION_VERBS + ["read.plan"], uses=("version",))]),
            Section("workflow", "Workflow", "plan.workflow", uses=("version",), verbs=["demand.plan.submit", "review.demand.close", "read.plan"]),
            # what each owner has pushed, each review closed and reopened (ambiguity #377 (h)): read by everyone in the plan
            Section("reviews", "Reviews", "plan.reviews", uses=("version",), verbs=facts("ibp_review_close", "ibp_review_reopen", "ibp_cut") + READ),
            Section("review", "Management review", RUNG, {"slug": "review"}, verbs=["review.mbr.close", "decision.accept", "decision.record", "read.proof"]),
            # the business's strategy, set by the business review and read by everyone (ambiguity #456 (d))
            Section("strategy", "Strategy", "plan.strategy", verbs=facts("strategy_statements", "strategy_priority") + READ),
        ]),
    ]),
    # the chain Finance builds a plan along, one area per step, in order (DEC-20261113-12); a step not yet built is shown
    # in its place and says so; set-up last, because it is read, not worked
    Process("finplan", "Financial planning", says="The plan valued, step by step: revenue, cost of goods, labour, opex, capital, non-operating, the balance sheet and cash, the statements.", areas=[
        Area("revenue", "Revenue", [
            # one tab per measure of the register, each a view of the same working copy, then the versions laid over one another
            Section("revenue", "Revenue", "plan.revenue", verbs=facts("gross_revenue", "revenue") + FIN_READ, uses=CONTEXT_ALL, tabs=[
                Tab("fin_volume", "Volume", "plan.revenue", {"measure": "volume"}, verbs=FIN_READ),
                Tab("fin_list_price", "List price", "plan.revenue", {"measure": "list_price"}, verbs=FIN_READ),
                Tab("fin_terms_list_rate", "Terms on list price", "plan.revenue", {"measure": "terms_list_rate"}, verbs=FIN_READ),
                Tab("fin_funding_case", "Funding a case", "plan.revenue", {"measure": "funding_case"}, verbs=FIN_READ),
                Tab("fin_terms_invoice_rate", "Terms on invoiced value", "plan.revenue", {"measure": "terms_invoice_rate"}, verbs=FIN_READ),
                Tab("fin_terms_as_amounts", "Terms as amounts", "plan.revenue", {"measure": "terms_as_amounts"}, verbs=FIN_READ),
                Tab("fin_funding_amounts", "Funding as amounts", "plan.revenue", {"measure": "funding_amounts"}, verbs=FIN_READ),
                Tab("fin_revenue", "Net revenue", "plan.revenue", {"measure": "revenue"}, verbs=FIN_READ),
                Tab("fin_versions", "Plans", "plan.revenue_versions", verbs=FIN_READ)]),
            # the same page as Demand's, listed here too: the menu stays in Financial planning (via), and whoever holds the
            # maintain right amends it from either process — nothing says where it lives
            Section("rev_prices", "Prices and terms", "plan.terms", {"via": "finplan"}, uses=("customer",), tabs=[
                Tab("fin_terms", "Terms", "plan.terms", {"via": "finplan"}, verbs=facts("terms_on_list", "terms_on_invoice", "terms_as_amounts") + ["register.terms.maintain", "register.price_list.maintain", "read.drill", "read.plan"]),
                Tab("fin_pricelists", "Price lists", "plan.price_lists", {"via": "finplan"}, verbs=facts("sales_prices") + ["register.price_list.maintain", "read.drill", "read.plan"])]),
            # steps of the chain whose registers live under Demand, where the planners read them: shown here as links, not moved
            Section("rev_promotions", "Promotions · in Demand", "plan.events", verbs=["register.promo_calendar.maintain", "layer.6.enter", "read.drill"]),
        ]),
        Area("cogs", "Cost of goods", [
            # the same page and working copy as Revenue's tabs: a volume typed there shows here
            # it opens on the cost of a case; the money is the line it makes, as revenue is of volume and price (DEC-20261116-01)
            Section("cogs", "Cost of goods", "plan.revenue", {"measure": "unit_cost"}, uses=CONTEXT_ALL, tabs=[
                Tab("fin_unit_cost", "Cost per case", "plan.revenue", {"measure": "unit_cost"}, verbs=FIN_READ),
                Tab("fin_cogs", "Cost of goods", "plan.revenue", {"measure": "cogs"}, verbs=FIN_READ),
                Tab("fin_margin", "Margin", "plan.revenue", {"measure": "margin"}, verbs=FIN_READ),
                # the planned unit cost against the standard, line by line (DEC-20261116-02 point 9) — not "variance", which is
                # the grid's reading of Finance's plan against the demand plan
                Tab("fin_against", "Against standard", "plan.revenue", {"measure": "against"}, verbs=FIN_READ)]),
            # the standard: a unit cost in four components, each read from the model that holds it (DEC-20261115-04)
            Section("standard", "Standard by plant", "plan.standard", uses=("version", "fy", "location", "material"),
                    verbs=facts("standard_cost") + ["standard.derive", "standard.declare", "register.cost_input.maintain", *FIN_READ], tabs=[
                Tab("std_standard", "Standard", "plan.standard", verbs=["standard.derive", "standard.declare", "register.cost_input.maintain", *FIN_READ]),
                # a component typed where its drivers are missing, by Finance's entry right (DEC-20261116-02 point 7)
                Tab("std_typed", "Typed", "plan.unit_cost_typed", verbs=FIN_READ + ["overlay.finance.enter"], uses=("version",))]),
            # the purchase plan's stock, read as given: Finance does not plan purchases (DEC-20261116-04 points 5, 7)
            Section("material_stock", "Material stock", "plan.material_stock", uses=("version", "location"), verbs=[*FIN_READ, "register.cost_input.maintain"]),
            Section("supply_contracts", "Supply contracts", "plan.supply_contracts", uses=("version",), verbs=[*FIN_READ, "register.cost_input.maintain"]),
            Section("landed", "Landed cost", RUNG, {"slug": "landed"}, verbs=["register.supplier_price_list.maintain", "register.freight_contract.maintain", "register.hedge_book.maintain", "register.customs.maintain"]),
        ]),
        # the cost side: the entities' ledgers read through the plan's own cost centres (DEC-20261113-03)
        Area("labour", "Labour", [
            Section("headcount", "Headcount", "plan.headcount_role", uses=COST_SIDE, tabs=[
                Tab("hc_role", "By role", "plan.headcount_role", verbs=COST_READ),
                Tab("hc_name", "By name", "plan.headcount_name", verbs=["read.pay"]),
                # the reviewer's and the process owner's views of the same object (DEC-20261115-02 point 5)
                Tab("hc_review", "Review", "plan.headcount_review", verbs=["review.labour.close"]),
                Tab("hc_compare", "Compare", "plan.headcount_compare", verbs=["review.labour.close"]),
                # what the labour model prices: the kinds, and each agreement's entitlements with their clauses (DEC-20261114-03)
                Tab("hc_entitlements", "Entitlements", "plan.entitlements", verbs=COST_READ + ["register.agreement.maintain"], uses=("entity",))]),
        ]),
        Area("opex", "Opex", [
            Section("schedule", "Opex schedule", "plan.schedule", verbs=facts("operating_expenses") + COST_READ, uses=COST_SIDE, tabs=[
                Tab("sch_schedule", "Schedule", "plan.schedule", verbs=COST_READ),
                # the reviewer's and the process owner's views of the same object (DEC-20261115-02 point 5)
                Tab("sch_review", "Review", "plan.schedule_review", verbs=["review.opex.close"]),
                Tab("sch_compare", "Compare", "plan.schedule_compare", verbs=["review.opex.close"])]),
        ]),
        Area("capital", "Capital", [
            # the capital plan: planned, not approved — projects, sustaining rates, leases, the register walked (DEC-20261115-01)
            Section("capex", "Projects and depreciation", "plan.capex", uses=("version", "fy"), verbs=facts("capital_plan") + ["capex.project.enter", *COST_READ, *FIN_READ]),
        ]),
        Area("nonop", "Non-operating", [
            Section("nonop", "Interest, tax and other", RUNG, {"slug": "nonop"}, verbs=FIN_READ),
        ]),
        Area("balance", "Balance sheet and cash", [
            Section("balance", "Balance sheet plan", RUNG, {"slug": "balance"}, verbs=["register.timing_policy.maintain", "read.proof"]),
            Section("cash", "Cash", RUNG, {"slug": "cash"}, verbs=["register.timing_policy.maintain", "read.proof"]),
        ]),
        Area("statements", "Statements", [
            Section("pnl", "P&L plan", RUNG, {"slug": "pnl"}, verbs=["register.assumptions.maintain", "register.timing_policy.maintain", "read.proof"]),
        ]),
        Area("setup", "Set-up", [
            # the financial plan's own administration and workflow: the same pages, listed here (via) and scoped to its kinds and steps
            Section("fp_admin", "Plan administration", "plan.versions", {"via": "finplan"}, verbs=VERSION_VERBS + ["read.plan"], tabs=[
                Tab("fp_versions", "Plans", "plan.versions", {"via": "finplan"}, verbs=VERSION_VERBS + FIN_READ),
                Tab("fp_history", "Change history", "plan.change_history", {"via": "finplan"}, verbs=VERSION_VERBS + FIN_READ, uses=("version",))]),
            Section("fp_profit", "Profit steered by", "plan.profit", {"via": "finplan"}, verbs=facts("profit_steered_by") + FIN_READ),
            Section("fp_workflow", "Workflow", "plan.workflow", {"via": "finplan"}, uses=("version",),
                    verbs=["schedule.line.enter", "headcount.enter", "capex.project.enter", "overlay.finance.enter", "review.opex.close", "read.proof"]),
            Section("slots", "Where each number comes from", "plan.slots", verbs=FIN_READ),
            Section("rules", "How each figure is calculated", "plan.rules", verbs=FIN_READ),
            Section("costcentres", "Cost centres", "plan.cost_centres", uses=("entity", "cc"), tabs=[
                Tab("cc_tree", "Cost centres", "plan.cost_centres", verbs=COST_READ),
                Tab("cc_entities", "Entities and ledgers", "plan.cost_entities", verbs=COST_READ, uses=("entity",)),
                Tab("cc_actuals", "Actuals", "plan.cost_actuals", verbs=COST_READ),
                Tab("cc_mapping", "Mapping review", "plan.cost_mapping", verbs=["register.cost_centre_map.maintain", "read.proof"], uses=())]),
            # the cost pools a case's cost is made of, the map of cost centre × account onto them and onto the statement lines
            # (DEC-20261116-03; ambiguity #420)
            Section("costpools", "Cost pools", "plan.cost_pools", uses=("version",), tabs=[
                Tab("pools_set", "Pools", "plan.cost_pools", verbs=COST_READ + FIN_READ),
                Tab("pools_map", "The map", "plan.cost_pool_map", verbs=COST_READ + FIN_READ),
                Tab("pools_lines", "Statement lines", "plan.statement_lines_page", verbs=COST_READ + FIN_READ)]),
            # the one set every plan is valued with — everyone who plans reads it; Finance amends it (DEC-20261113-10)
            Section("assumptions", "Assumptions", "plan.assumptions", uses=("version", "fy"), verbs=sorted(set(READ + FIN_READ + COST_READ))),
        ]),
    ]),
    # the long-term plan: the same objects coarser over five years, with a declared few capacities read against the volume
    # path (DEC-20261113-01) — its own process, owned by Finance, after the plan it is read against
    Process("strategic", "Strategic plan", says="Five years at category × channel: the latest view where it reaches, growth beyond, and the few capacities that would force a decision.", areas=[
        Area("strategic", "Strategic plan", [
            Section("strategic", "Five-year plan", "plan.strategic", verbs=FIN_READ + ["read.plan"]),
            Section("st_admin", "Plan administration", "plan.versions", {"via": "strategic"}, verbs=VERSION_VERBS + FIN_READ),
        ]),
    ]),
    Process("actuals", "Actuals", says="What happened, closed and proved, for the plan to be read against.", areas=[
        Area("close", "Close", [
            Section("cycle", "Period control", RUNG, {"slug": "cycle"}, verbs=["cycle.open", "cycle.close", "register.calendar.maintain"]),
            Section("proof", "Proof", RUNG, {"slug": "proof"}, verbs=["read.proof"]),
        ]),
    ]),
    Process("admin", "Admin", says="The run, its health, the registers that hold the rest up.", areas=[
        Area("run", "Run", [
            Section("run", "Run and health", "plan.run", verbs=["run.plan", "read.health"]),
        ]),
        # setting the business up, once, before data (ambiguity #414 (a)): the dimensions and the names the business calls them
        # by, and every planning fact and what it carries — what explains, defines, aggregates and manages it (#351), its grain
        # set on its row there by whoever holds the right to set up the business
        Area("business_setup", "Business set-up", [
            Section("dimensions", "Dimensions", "plan.dimensions", verbs=READ + SETUP + [DIMENSIONS_VERB]),
            # what the plan does, and will not do, because a figure is held by a dimension, a level or an attribute (#419 (e))
            Section("dimension_behaviours", "What each dimension does", "plan.dimension_behaviours", verbs=READ + SETUP + [DIMENSIONS_VERB]),
            Section("fact_library", "Fact library", "plan.fact_library", verbs=READ + SETUP + [DIMENSIONS_VERB]),
            # what the plan fixes and what a business sets, with what its choice must respect (ambiguity #427): read, never set, here
            Section("whose", "What is the business’s", "plan.whose", verbs=READ + SETUP),
        ]),
        # read-only: what the plan was given, from whom and when, and what is not yet fit to plan — maintained elsewhere
        # set-up: the rights the plan has, the roles made of them, and composing one of the client's own (DEC-20261114-04)
        Area("roles", "Roles", [
            # set-up is not part of the chain: these ask the set-up entries at the menu and at the address alike (ambiguity #331 (e), #340 (e))
            Section("roles", "Roles", "plan.roles", verbs=SETUP, tabs=[
                Tab("roles_rights", "Rights", "plan.roles", verbs=SETUP),
                Tab("roles_roles", "Roles", "plan.roles_list", verbs=SETUP),
                Tab("roles_compose", "Compose a role", "plan.role_compose", verbs=SETUP)]),
            # the four steps are the screens' own cards, so the section lists no tabs (ambiguity #143)
            Section("planning_roles", "Planning roles", "plan.planning_types", verbs=SETUP, uses=("process",)),
            # what an agent is told: the business's guide for a response and the model's part, by its wordings (ambiguity #440 (e))
            Section("agent_told", "What an agent is told", "plan.agent_told", verbs=SETUP + facts("ibp_response_guide")),
        ]),
        Area("structures", "Structures", [
            Section("structures", "Structures as loaded", "plan.structures", verbs=["read.plan", "read.health", "structure.material.maintain",
                                                                                      "structure.customer.maintain", "structure.location.maintain"]),
        ]),
    ]),
]



def _entries():
    for p in PROCESSES:
        for a in p.areas:
            for s in a.sections:
                yield f"{p.label} › {a.label} › {s.label}", s
                for t in s.tabs:
                    yield f"{p.label} › {a.label} › {s.label} › {t.label}", t


def undeclared() -> list[str]:
    """What the register of processes names that the plan does not have, said. An entry may name only the facts the
    entitlements can be given on (ambiguity #340 (c)). An entry listed by its facts carries a right of its own to be seen by
    — never facts alone — and that right is one the register of rights has (ambiguity #357): seeing a screen without
    entering on it is given on the screen, not on a fact."""
    declared = {r["fact"] for r in steady_q("select fact from dims.ref_fact")}
    rights = {r["verb"] for r in steady_q("select verb from dims.ref_verb")}
    bad = [f"{where} names the fact {v[len(FACT):]}, which the register of facts does not declare"
           for where, e in _entries() for v in e.verbs if v.startswith(FACT) and v[len(FACT):] not in declared]
    bad += [f"{where} is listed by its facts alone, with no right of its own to be seen by" for where, e in _entries()
            if e.verbs and all(v.startswith(FACT) for v in e.verbs)]
    bad += [f"{where} names the right {v}, which the register of rights does not have"
            for where, e in _entries() for v in e.verbs if v.startswith(SCREEN) and v not in rights]
    from . import review_pages                  # a review page's screen and facts, read against the menu (ambiguity #409 (h))
    bad += review_pages.refused()
    return bad


def controlled() -> set[str]:
    """The facts kept to those let in (ambiguity #364); every other fact is open. None from a warehouse not yet rebuilt
    with the register: nothing can have been set there."""
    try:
        return {r["fact"] for r in steady_q("select fact from dims.fact_access where access = 'controlled'")}
    except Busy:
        raise
    except Exception:
        return set()


def _fact_screens():
    """Each entry the menu lists by its facts: whether it is one of a person's own plans, the entry, its facts, and the
    screen's own right."""
    for p in PROCESSES:
        for a in p.areas:
            for s in a.sections:
                for e in (s, *s.tabs):
                    fs = [v[len(FACT):] for v in e.verbs if v.startswith(FACT)]
                    if fs:
                        yield bool(getattr(p, "own", False)), e, fs, [v for v in e.verbs if v.startswith(SCREEN)]


def held_of(who: str | None) -> set[str]:
    """What the shell lists a person's entries on: the rights they hold — a screen's own among them — and each fact they
    prepare (ambiguity #331 (a), #340 (a), #357); and, for everyone, the right of each screen of the main plan whose
    facts are all open (ambiguity #364 (d)) — never a screen of a person's own plans, nor one showing a controlled fact.
    Refused — no page opens — while the register of processes names what the plan does not have."""
    bad = undeclared()
    if bad:
        raise RuntimeError("the register of processes names what the plan does not have: " + "; ".join(bad))
    if not who:
        return set()
    shut = controlled()
    return set(roles.actions_held(who)) | {FACT + r["fact"] for r in steady_q(
        "select distinct fact from dims.planning_authority where person = ? and level = 'prepare'", who)} | {
        v for own, _, fs, screen in _fact_screens() if not own and not shut.intersection(fs) for v in screen}


def opens(endpoint: str, who: str | None) -> tuple[bool, str]:
    """Whether the menu lists the page at `endpoint` to `who`, and the entry said — the menu's own test, the entry's verbs
    against what the person holds (`held_of`), written once: a reading of what a page shows asks this of the person
    it is made for and reaches no further than the page would (ambiguity #434 (d), #435)."""
    held = held_of(who)
    hit = [(label, e) for label, e in _entries() if e.endpoint == endpoint and not getattr(e, "args", None)]
    if not hit:
        return False, endpoint
    return any(e.visible(held) for _, e in hit), hit[0][0]


def controlled_refused(endpoint: str | None, who: str | None) -> tuple[str, list[str]] | None:
    """For a page whose entry shows a controlled fact: the screen and the facts that close it, where the person neither
    prepares one of its facts nor holds the screen's own right — refused at its address on the menu's own test (ambiguity
    #364 (c)). None: open."""
    shut = controlled()
    hit = [(e, [f for f in fs if f in shut]) for _, e, fs, _ in _fact_screens()
           if shut.intersection(fs) and e.endpoint == endpoint and not getattr(e, "args", None)] if shut else []
    if not hit:
        return None
    held = held_of(who)
    if any(v in held for e, _ in hit for v in e.verbs):
        return None
    names = {r["fact"]: r["fact_name"] for r in steady_q("select fact, fact_name from dims.ref_fact")}
    return hit[0][0].label, sorted({names.get(f, f) for _, fs in hit for f in fs})


def setup_refused(endpoint: str | None, who: str | None) -> list[str] | None:
    """For a page whose entry names a set-up fact (the administrative kind): what the person would need, where the menu
    leaves them out — the page is refused at its address on the menu's own test (ambiguity #331 (e), #340 (d)). None: open."""
    admin = {FACT + r["fact"] for r in steady_q("select fact from dims.ref_fact where kind = 'administrative'")}
    marks = [e.verbs for _, e in _entries() if e.endpoint == endpoint and not getattr(e, "args", None) and any(v in admin for v in e.verbs)]
    if not marks:
        return None
    held = held_of(who)
    return None if any(v in held for m in marks for v in m) else marks[0]


# a specimen of a client's colours: the face takes them on its named objects only (wordmark, bar, selection, edges, chart
# series) and keeps every state mark, verdict and total in the scheme's own tones; without --skin the face is unskinned
SPECIMEN_SKIN = {"primary": "#a8321e", "secondary": "#5b7a2e", "bar": "#2a221d"}
# ---- the map: what sends, the plan, what is read — a register beside the process register, drawn on one page ----
@dataclass
class Node:
    key: str
    band: str                       # sends | plan | made | read — left to right
    label: str
    says: str
    endpoint: str | None = None
    args: dict = field(default_factory=dict)
    anchor: str = ""
    surfaces: list[str] = field(default_factory=list)       # worklists whose waiting items are this node's
    built: bool = True


MAP_NODES = [
    Node("erp", "sends", "The ERP", "structures, history, prices, terms", "plan.structures"),
    Node("fcs", "sends", "The forecasting system", "the baseline, run by run", "plan.forecast", anchor="sender"),
    Node("tpm", "sends", "The promotions system", "events for the accounts it keeps", "plan.events", anchor="sender"),
    Node("ledgers", "sends", "The ledgers", "two entities' actuals, their own cost centres", "plan.cost_entities"),
    Node("people", "sends", "People who enter", "planners, marketing, Finance", "plan.entries"),
    Node("structures", "plan", "Structures", "materials, customers, lanes", "plan.structures"),
    Node("baseline", "plan", "Baseline", "ours and the run, by account", "plan.forecast", surfaces=["plan.worklist_forecast_queue"]),
    Node("calendar", "plan", "Promotions calendar", "one calendar, two doors", "plan.events",
         surfaces=["plan.worklist_promo_mapping_review", "plan.worklist_promo_held", "plan.worklist_promo_refused"]),
    Node("layers", "plan", "Layer entries", "adjustments, launches, exits", "plan.entries",
         surfaces=["plan.worklist_entry_refused", "plan.worklist_withdrawal_refused", "plan.worklist_entry_unresolved", "plan.worklist_reason_unknown",
                   "plan.worklist_entry_after_submission"]),
    Node("submissions", "plan", "Submissions", "by unit, then the plan", "plan.submissions", surfaces=["plan.worklist_open_submissions"]),
    Node("versions", "plan", "Plans", "open or closed, the reference", "plan.versions"),
    Node("rates", "plan", "Prices and terms", "lists and terms in force", "plan.terms"),
    Node("assumptions", "plan", "Assumptions", "one set by period; what reads each", "plan.assumptions"),
    Node("costcentres", "plan", "Cost centres", "ours over each entity's own", "plan.cost_centres", surfaces=["plan.worklist_cost_centre_unmapped", "plan.worklist_cost_pool_unmapped"]),
    Node("stack", "made", "The demand plan", "every layer, by plan", "plan.demand", surfaces=["plan.worklist_stack_negative"]),
    Node("supply", "made", "Supply plan", "replenishment, cases to make, purchases", "plan.supply_plan"),
    Node("valued", "made", "The plan valued", "through the gross-to-net", "plan.money"),
    Node("schedule", "made", "Opex schedule", "driver × rate, by cost centre", "plan.schedule"),
    Node("labour", "plan", "Headcount", "by role through the agreement; by name", "plan.headcount_role"),
    Node("capital", "plan", "Capital plan", "projects, sustaining, leases; depreciation", "plan.capex"),
    Node("accuracy", "read", "Forecast accuracy", "the plan judged as a forecast", "plan.accuracy"),
    Node("gap", "read", "Gap to reference", "what the cycle exists to close", "plan.gap"),
    Node("revenue", "read", "Plans in net revenue", "the Plans over one another", "plan.revenue_versions"),
    Node("finance", "read", "Revenue", "volume at list, less promotions and terms, fed or built", "plan.revenue"),
    Node("strategic", "read", "Five-year plan", "category × channel × year; the few capacities", "plan.strategic"),
    Node("statements", "read", "Statements", "the P&L read across the chain; the balance sheet", "plan.rung", {"slug": "pnl"}, built=False),
]
# (from, to, what flows); a flow from the first band is a door — something made elsewhere taken in
MAP_FLOWS = [
    ("erp", "structures", "loaded"), ("erp", "baseline", "shipments"), ("erp", "rates", "lists, terms"),
    ("fcs", "baseline", "runs"), ("tpm", "calendar", "events in their codes"), ("ledgers", "costcentres", "actuals in their cost centres"), ("people", "schedule", "typed months and rates"),
    ("people", "layers", "entries"), ("people", "calendar", "typed events"), ("people", "submissions", "acts"), ("people", "finance", "Finance's figures"),
    ("structures", "stack", ""), ("baseline", "stack", ""), ("calendar", "stack", ""), ("layers", "stack", ""), ("submissions", "stack", ""),
    ("versions", "stack", ""), ("rates", "valued", ""), ("assumptions", "valued", "FX, returns, claims"), ("assumptions", "schedule", "CPI"),
    ("stack", "valued", ""), ("costcentres", "schedule", ""), ("labour", "schedule", "labour lines"), ("capital", "schedule", "depreciation, leases"), ("people", "capital", "projects"), ("people", "labour", "positions, people"), ("stack", "schedule", "drivers"), ("schedule", "statements", ""), ("stack", "supply", ""), ("stack", "accuracy", ""),
    ("valued", "gap", ""), ("valued", "revenue", ""), ("valued", "finance", "feeds"), ("valued", "statements", ""), ("supply", "statements", ""), ("valued", "strategic", "the latest view, rolled up"),
]

# ---- the context: the selections that mean the same on every page, chosen once in the navigation (DEC-20261113-07) ----
# Held in the address and carried on every link; a person's assignments bound what is offered, not what may be read.
def _scope(who: str | None, dimension: str) -> set | None:
    """The nodes of one structure this person's assignments reach — None when they name none there, or name the root."""
    nodes = {r["node"] for r in q("select distinct node from dims.effective_entitlements where principal = ? and scope_dimension = ?", who or "", dimension)}
    return None if not nodes or "ALL" in nodes else nodes


def _bounded(who: str | None, dimension: str, opts: list[dict]) -> str | None:
    return "the nodes your assignments reach" if _scope(who, dimension) is not None else None


def _versions(who, chosen) -> list[dict]:
    """The plan versions — the actuals are not a version a page plans or reads a plan on, so they are not offered."""
    codes = reads.plan_codes()
    return [{"value": v["version_id"], "label": f"{codes.get(v['version_id'], (v['version_id'], ''))[1]} · {v['status']}"} for v in reads.versions() if v.get("version_kind") != "actual"]


def _known_customer(code: str) -> bool:
    return bool(q("select 1 ok from dims.dim_customer_hierarchy where descendant_code = ? limit 1", code))


def _known_material(code: str) -> bool:
    return code == "ALL" or reads.material_node(code) or bool(q("select 1 ok from dims.dim_material where material_code = ? limit 1", code))


def _years(who, chosen) -> list[dict]:
    return [{"value": str(y), "label": f"FY{y}"} for y in reads.fiscal_years(chosen["version"])] if chosen.get("version") else []


def _year_default(who, chosen, opts) -> str | None:
    own = str((reads.version(chosen.get("version") or "") or {}).get("fiscal_year") or "")
    return own if any(o["value"] == own for o in opts) else (opts[0]["value"] if opts else None)


def _customers(who, chosen) -> list[dict]:
    """All, the planning units, the accounts — never a ship-to — in tree order."""
    mine = _scope(who, "customer")
    return [{"value": n["code"], "label": n["label"], "depth": n["depth"]} for n in reads.finance_customer_nodes() if mine is None or n["code"] in mine]


def _customer_default(who, chosen, opts) -> str | None:
    """With nothing chosen: the one account, when the nodes a person is offered reach exactly one (a planner whose unit
    is a single account lands where the demand plan's cells open); otherwise the first node offered."""
    mine = _scope(who, "customer")
    if mine:
        accounts = {r["d"] for r in q(f"""select distinct descendant_code d from dims.dim_customer_hierarchy
                                           where descendant_level = 'account' and ancestor_code in ({','.join('?' * len(mine))})""", *sorted(mine))}
        if len(accounts) == 1 and any(o["value"] == next(iter(accounts)) for o in opts):
            return next(iter(accounts))
    return opts[0]["value"] if opts else None


def _materials(who, chosen) -> list[dict]:
    """All, every category and its products, and the materials of the product in play — the one chosen, or the chosen
    material's — so the list stays short and a material is reached through its product."""
    here = request.args.get("material") or "ALL"
    product = here if q("select 1 ok from dims.dim_material where product_code = ? limit 1", here) else \
        next((r["product_code"] for r in q("select product_code from dims.dim_material where material_code = ?", here)), None)
    rows = q("""select category_code, any_value(category_name) category_name, product_code, any_value(product_name) product_name
                from dims.dim_material group by all order by category_code, product_code""")
    out, cat = [{"value": "ALL", "label": "All materials", "depth": 0}], None
    for r in rows:
        if r["category_code"] != cat:
            cat = r["category_code"]; out.append({"value": cat, "label": r["category_name"], "depth": 1})
        out.append({"value": r["product_code"], "label": r["product_name"], "depth": 2})
        if r["product_code"] == product:
            out += [{"value": m, "label": x["label"], "depth": 3} for m, x in reads.material_tree_under(product).items()]
    mine = _scope(who, "material")
    return [o for o in out if mine is None or o["value"] in mine]


def _entities(who, chosen) -> list[dict]:
    return [{"value": "ALL", "label": "Both entities", "depth": 0}] + \
        [{"value": e["entity_code"], "label": e["entity_name"], "depth": 1} for e in q("select entity_code, entity_name from dims.dim_entity order by entity_code")]


def _centres(who, chosen) -> list[dict]:
    """The plan's cost centres in tree order — the company, its functions, their cost centres — bounded by the nodes the
    person's organisation assignments reach (DEC-20261115-02 point 4)."""
    rows = q('select cost_centre_code code, cost_centre_name "name", parent_code parent, kind from plan.planning_cost_centre order by cost_centre_code')
    kids: dict = {}
    for r in rows:
        kids.setdefault(r["parent"], []).append(r)
    mine = _scope(who, "organisation")
    out: list[dict] = []
    def walk(parent, depth, inside):
        for r in sorted(kids.get(parent, []), key=lambda r: (r["kind"] == "function", r["code"]) if depth > 1 else (0, r["code"])):
            here = inside or mine is None or r["code"] in mine
            if here:
                out.append({"value": r["code"], "label": r["name"], "depth": depth, "leaf": r["kind"] not in ("company", "function")})
            walk(r["code"], depth + 1, here)
    walk(None, 0, False)
    return out


def _centre_default(who, chosen, opts) -> str | None:
    """With nothing chosen: the one cost centre, when a person's assignments reach exactly one — they land in it with
    nothing to choose; otherwise the top of what they reach."""
    leaves = [o for o in opts if o.get("leaf")]
    return leaves[0]["value"] if len(leaves) == 1 else (opts[0]["value"] if opts else None)


def _locations(who, chosen) -> list[dict]:
    """All, then the plants and the stocking DCs — the nodes of the location structure."""
    rows = q("""select h.descendant_code code, coalesce(n.node_name, h.descendant_code) "name" from dims.dim_location_hierarchy h
                left join dims.dim_node n on n.node_code = h.descendant_code
                where h.ancestor_code = 'ALL' and h.descendant_level = 'node' order by h.descendant_code""")
    return [{"value": "ALL", "label": "All locations", "depth": 0}] + [{"value": r["code"], "label": r["name"], "depth": 1} for r in rows]


def _purchasing_plans(who, chosen) -> list[dict]:
    """The acting planner's own purchasing plans — My plan first, then their scenarios the newest first, each saying which it
    is (ambiguity #431 (i)) — never anyone else's. With none chosen the block opens on My plan."""
    from flask import has_request_context, request
    from . import purchasing_plan
    out = [{"value": p["id"], "label": f"{p['name']} — " + (f"My plan, {purchasing_plan.role_name(purchasing_plan.role_of(p)[0])}" if purchasing_plan.is_my_plan(p) else "a scenario")}
           for p in purchasing_plan.plans(who)]      # a My plan for each role held (#445 (a))
    b = purchasing_plan.plan(request.args.get("purchasing")) if has_request_context() else None
    if b and b.get("branch_of") and b.get("owner") == who:         # a branch is offered only while it is the one opened (ambiguity #430 (b))
        out.append({"value": b["id"], "label": f"{b['name']} — a branch"})
    return out


# a dimension's label is the business's name for it, read when the block is drawn (ambiguity #414 (e); chassis 0.24.0)
CONTEXT = [
    Choice("version", "Plan", _versions, default=lambda who, chosen, opts: reads.default_version() or (opts[0]["value"] if opts else None), strict=True),
    Choice("fy", "Year", _years, default=_year_default, strict=True),
    Choice("customer", lambda: _dim("customer"), _customers, default=_customer_default, note=lambda who, opts: _bounded(who, "customer", opts), known=_known_customer),
    Choice("material", lambda: _dim("material"), _materials, note=lambda who, opts: _bounded(who, "material", opts), known=_known_material),
    # the cost side and supply (DEC-20261115-02 point 2): shown only on the screens that apply them, held once in the address
    Choice("entity", lambda: _dim("entity"), _entities, strict=True),
    Choice("cc", lambda: _dim("cost_centre"), _centres, default=_centre_default,
           note=lambda who, opts: None if "CAL" in (_scope(who, "organisation") or {"CAL"}) else "the cost centres your assignments reach"),
    Choice("location", "Location", _locations, strict=True),
    Choice("purchasing", "Purchasing plan", _purchasing_plans, strict=True),
    # the planning process the planning roles are set up in: one at a time, never both side by side (ambiguity #141)
    Choice("process", "Planning process", lambda who, chosen: [{"value": r["process"], "label": r["process_name"]} for r in q("select process, process_name from dims.ref_process order by ord")], strict=True),
]
# while a run holds the warehouse, the block offers what it offered last, rather than nothing (DEC-20261124-10 point 3)
CONTEXT = [replace(c, **{f: _steady(f"{c.key}.{f}", getattr(c, f)) for f in ("options", "default", "note", "known")}) for c in CONTEXT]

SHELL = Shell(brand="Caldera", strapline="integrated business planning", home="plan.home", who="select", processes=PROCESSES, own_label="My plan", links=[("Map", "plan.map"), ("Graph", "plan.graph"), ("Reports", "plan.reports")],
              context=CONTEXT, skin=SPECIMEN_SKIN if "--skin" in sys.argv[1:] else None)

# the entry file's contract — every column the landing writes; the generator writes the same
SUBMISSION_COLUMNS = ["submission_id", "action", "version_id", "subject", "scope_node", "submitted_by", "submitted_on", "note", "due_on"]
ENTRY_COLUMNS = ["entry_id", "action", "withdraws", "version_id", "layer_no", "entered_by", "entered_on", "reason_code", "effect_type",
                 "scope_material", "scope_customer", "period_from", "period_to", "value_kind", "value", "spread_rule", "note"]

# the promotions doors' contracts — the sender's export taken in (header and funding lines, in our layout, their codes),
# the events typed in the plan, and the mapping register; the generator writes the same columns
TPM_EVENT_COLUMNS = ["sender", "sender_file", "version_id", "taken_in_at", "taken_in_by", "event_id", "planning_account", "planning_account_name",
                     "product_group", "product_group_name", "tactic", "tactic_name", "shopper_start", "shopper_end", "status", "uplift_pct",
                     "dip_pct", "baseline_version"]
TPM_FUNDING_COLUMNS = ["sender", "sender_file", "version_id", "taken_in_at", "event_id", "line_no", "fund_type", "fund_type_name", "rate_basis", "rate"]
PROMO_EVENT_COLUMNS = ["event_id", "version_id", "account_code", "promo_group_code", "window_start", "window_end", "mechanic", "uplift_pct", "dip_pct",
                       "tpr_per_case", "scan_funding_per_case", "fixed_fee", "media_fee", "envelope_drawdown", "status", "owner", "baseline_version",
                       "note", "entered_on"]
# a neighbour line on an event: the latest row per version × event × neighbour scope is in force; a rate of zero removes it
NEIGHBOUR_COLUMNS = ["neighbour_id", "version_id", "event_id", "scope_material", "effect_type", "rate", "entered_by", "entered_at", "note"]
# Finance's acts on the rate registers: an amendment is a new effective-dated row in the register's own layout, never an
# edit of the row in force; who placed it is the file's name and the receipt
TERMS_COLUMNS = ["account_code", "instrument_code", "term", "rate", "scope_material", "valid_from", "valid_to", "note"]
# Finance's figures: one row per figure typed — a customer node at account or above × a material node × a period, volume
# or price, and the demand plan at that node when typed; the figures of one save share its reason; a release names a save
FINANCE_COLUMNS = ["edit_id", "action", "withdraws", "save_id", "version_id", "scope_customer", "scope_material", "period", "measure", "value",
                   "source_at_entry", "reason_code", "entered_by", "entered_on", "note", "typed", "span"]     # span: the quarter a figure was typed for
PRICE_LIST_COLUMNS = ["price_list", "material_code", "currency", "price_per_case", "valid_from", "valid_to", "event"]
# the forecasting system's door — a run's header and its series as taken in, account by account (one header row per
# account that accepted the run); what people decide where its structures and
# ours disagree is an act in the doors' register (chassis door.ACT_COLUMNS), as the promotions mapping is; the generator
# writes the same columns
FCST_RUN_COLUMNS = ["sender", "run_id", "account_code", "version_id", "taken_in_at", "taken_in_by", "made_on", "last_history_week", "first_week", "horizon_weeks",
                    "grain", "content", "history_basis", "method_note"]
FCST_SERIES_COLUMNS = ["sender", "run_id", "version_id", "taken_in_at", "material_code", "material_description", "sender_hierarchy", "account_code",
                       "week_start", "cases"]
