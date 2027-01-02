"""Ingestion: every file in the landing, loaded by dlt into the `bronze` dataset of the local
DuckDB warehouse.

One resource per file. Every resource is `write_disposition="replace"`: bronze is the ephemeral
landing, truncated whole on every load and holding only what is on file, stamped with where it
came from (source file, file row). History is owned downstream by the models.

Two sources feed a plan table: the generated file (what was loaded from the client's systems) and
every file the face has since placed under data/landing/<sub>/<table>/ — appended in file order,
which is time order. The face is the landing's only writer.

Run:  uv run python -m ingest.pipeline [--root data/generated] [--db data/caldera.duckdb] [--no-check]

Before loading, what the build must be supplied is checked over the same files (ingest/supplied.py); a required failure
stops the run before anything is loaded.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import dlt
from chassis.ingest import log_resource

# file stem → numeric columns (the file is text; the door casts)
REFERENCE = {
    "dim_week": ("fiscal_year", "fiscal_week", "fiscal_period", "quarter", "calendar_year", "calendar_month"),
    "ctl_period": ("fiscal_year", "fiscal_period", "quarter", "weeks"),
    "ctl_version": ("horizon_periods", "horizon_quarters"),
    "ref_version_kind": ("horizon_periods", "horizon_quarters", "ord"),
    "ref_verb": ("ord",),
    "ref_step_horizon": ("horizon_periods", "ord"),
    "dim_category": (),
    "dim_product": (),
    "dim_format": ("size_g", "units_per_case", "case_net_kg"),
    "dim_material": ("units_per_case", "case_net_kg", "base_cases_per_week"),
    "dim_input_material": (),
    "ref_promo_group": (),
    "ref_bom": ("quantity_per_case", "yield_pct"),
    "ref_bill": ("added_hours_per_k",),
    "ref_key_material_buying": ("cover_periods", "opening_periods", "opening_cost_factor", "opening_quantity", "transit_periods", "transit_arrives"),
    "ref_input_storage": ("units_per_pallet",),
    "ref_open_order": ("quantity", "delivered_quantity"),            # the ERP's open orders, each due date as seen (ambiguity #303 (e))
    "ref_opening_stock": ("quantity",),                              # what a plan opens with of a product or a material, where the world says it (ambiguity #471 (o))
    "ref_stock_layer": ("days_left", "share"),                       # the opening's days of life left, as layers (ambiguity #303 (g), #336 (b))
    "ref_life_band": ("ord", "upper_days"),                          # the bands of days of life left (ambiguity #336 (e))
    "ref_variety": (),                                               # each crop's varieties and their windows (ambiguity #299 (c))
    "ref_label": (),                                                 # the world's words for the build's (ambiguity #304 (b))
    "ref_crop_intake": ("delivered_quantity",),
    "ref_making_bill": ("yield_pct", "conversion_cost"),             # the bills that make an intermediate (ambiguity #308 (b))
    "ref_attribute_holder": (),
    "ref_customer_class": (), "ref_product_class": (), "ref_cut_order": ("ord",),           # the classes and the order of the cut (ambiguity #343 (c), (d))
    "ref_delegation_limit": ("owner_up_to", "review_up_to"),                               # how far a fact's owner and its review settle a gap, by fact (ambiguity #383 (a))
    "ref_cover_held": ("periods_of_use",),                                                 # the cover above which stock is held above cover (ambiguity #343 (a))
    "ref_supplier_standard": ("value",),                             # in full's tolerance and the level expected (ambiguity #335 (a))                                      # which of a source's attributes the ERP holds (ambiguity #334 (a))
    "ref_currency": (),                                              # the rate each currency is read through (ambiguity #306 (e))                      # last season's intake delivered by field (ambiguity #305 (b))
    "ref_storage_capacity": ("pallets", "rate_per_pallet_week", "working_limit"),
    "dim_account": ("payment_terms_days", "settlement_discount_pct"),
    "dim_ship_to": ("stores_served",),
    "dim_node": (),
    "dim_plant_area": (),
    "dim_line": (),
    "ref_lane": ("transit_days", "cost_per_pallet"),
    "ref_plant_lane": ("capacity_tonnes",),                          # the lanes between the plants (ambiguity #375 (c))
    "ref_route": ("rate_cases_per_hour", "changeover_hours"),
    "dim_cost_centre": (),
    # the cost side: the legal entities, each one's ledger cost centres, the mapping to the plan's, the chart, the drivers
    "dim_entity": (),
    "ref_plant_entity": (),                                          # the company each plant belongs to (ambiguity #362)
    "dim_ledger_cost_centre": (),
    "reg_cost_centre_map": (),
    "dim_gl_account": (),
    "ref_cost_driver": ("ord",),
    # the capital plan: the asset classes and the fixed-asset register as loaded
    "ref_asset_class": ("life_years", "residual_pct", "ord"),
    "reg_asset": ("cost", "accumulated", "lifetime_units"),
    # the standard: each input's price and the index it moves with; each line's crew
    "reg_input_price": ("price",),
    "ref_line_crew": ("crew",),
    # labour: each entity's agreement, the on-costs, the positions (by role) and the people (by name)
    "ref_entitlement_kind": ("ord",),
    "ref_on_cost": ("rate",),
    "reg_position": ("fte", "hours_per_week"),
    "reg_person": ("annual_salary", "incentive_pct"),
    "reg_capacity_machine": ("shifts", "working_days", "available_hours", "planned_downtime_hours", "efficiency_assumption"),
    "reg_assumption": ("value",),
    "ref_reason_code": (),
    "ref_mechanic": ("default_uplift_pct", "default_dip_pct"),
    "ref_term": ("ord",),                                            # the business's own terms, each on one basis (ambiguity #476 (b))
    "ref_funding_type": (),
    "ref_promo_status": (),
    "ctl_role_definition": (),
    "ctl_role_action": (),
    "ctl_role_assignment": (),
    # the structures' loads, and each structure as at the load before — what changed is read against them
    "ctl_structure_load": (),
    "prior_dim_material": ("units_per_case", "case_net_kg", "base_cases_per_week"),
    "prior_dim_ship_to": ("stores_served",),
    "prior_dim_node": (),
    "prior_ref_lane": ("transit_days", "cost_per_pallet"),
}
HISTORY = {
    "shipments": ("cases", "tonnes", "gross_sales", "net_sales", "fixed_fee", "media_fee", "envelope_drawdown"),
    "price_list": ("price_per_case",),
    "forecast_snapshot": ("lag", "cases"),
    "cost_actual": ("amount",),
}
PLAN = {
    "layer_entry": ("layer_no", "value"),
    "reg_promo_event": ("uplift_pct", "dip_pct", "tpr_per_case", "scan_funding_per_case", "fixed_fee", "media_fee", "envelope_drawdown"),
    "reg_promo_neighbour": ("rate",),
    "tpm_event": ("uplift_pct", "dip_pct"),
    "tpm_funding": ("line_no", "rate"),
    "reg_terms": ("rate",),
    "reg_submission": (),
    "fcst_run": ("horizon_weeks",),
    "fcst_series": ("cases",),
    "reg_door_act": (),
    "reg_finance_overlay": ("value", "source_at_entry"),
    "reg_finance_source": (),
    "reg_schedule_edit": ("value", "calc_at_entry"),
    "reg_assumption_amend": ("value",),
    "reg_version_act": (),
    "reg_strategic_plan": ("first_year", "last_year"),
    "reg_strategic_growth": ("fiscal_year", "growth_pct"),
    "reg_role": (),
    "reg_role_type": (),
    "reg_planning_entitlement": (),
    "reg_fact_access": (),
    "reg_dimension_name": (),                                        # the business's names for the dimensions and levels (ambiguity #414 (d))
    "reg_fact_grain": (),                                            # a fact's grain set under Admin, an act a whole grain (ambiguity #414 (f))
    "reg_fact_spread": ("share",),                                   # a no member's figures spread by a planner in an open plan (ambiguity #417 (c))
    "reg_planning_role": (),
    "reg_planning_assignment": (),
    "reg_entitlement": ("value",),
    "reg_report": (),
    "reg_entitlement_proposal": ("value",),
    "reg_capex": ("spend", "life_years", "lifetime_units", "rate", "lease_charge"),
    "reg_cost_pool_rule": (),
    "reg_profit_definition": (),                                     # the definitions of profit and the one steered by (ambiguity #425)
    "reg_response_guide": ("position",),                             # the business's guide for a response (ambiguity #440 (b))
    "reg_strategy_statement": ("position",),                         # the business's strategy (ambiguity #456 (a))
    "reg_strategy_priority": (),
    "reg_agent": ("most_responses", "most_acts", "most_minutes", "most_cost", "price_in_per_million", "price_out_per_million", "demand_share",
                  "price_cache_write_per_million", "price_cache_read_per_million"),   # the agents and what answers for each (ambiguity #426 (a), #434 (a))
    "reg_agent_setting": (),                                         # what an agent may do on each act (ambiguity #426 (c))
    "reg_the_day": (),                                               # the day it is in the world: the world's, a story's or a showing's (ambiguity #451 (a))
    "reg_purchase_act": (),
    "reg_unit_cost_act": ("per_case",),
    "reg_sourcing": ("share",),
    "reg_production_act": ("quantity",),
    "reg_stage_act": (),
    "reg_stage_setting": (),
    "reg_recalc_setting": (),
    "reg_supersession": ("share", "uplift_pct"),
    "reg_supply_contract": ("minimum_quantity", "maximum_quantity", "period_limit", "yield_per_hectare", "price", "lead_periods",
                            "option_notice_periods", "option_last_period", "option_price", "shortfall_charge", "over_max_price"),
    "reg_supply_contract_line": ("call_off_quantity", "area"),
    "reg_provisional": ("share",),                                   # provisional records and their successors (ambiguity #334 (c))
    "reg_bill": ("added_hours_per_k",),                              # the bills planning holds before the ERP does: each one's header (ambiguity #392 (a))
    "reg_bill_line": ("quantity_per_case", "yield_pct"),             # and its lines, placed whole with the act that saves them
    "reg_bill_in_use": (),
    "reg_contract_element": ("area",),
    "reg_supply_estimate": ("quantity", "shift_periods"),
    "reg_freight_rate": ("rate_per_pallet",),                        # the freight rate on a lane between the plants, dated (ambiguity #375)
    "reg_fact_act": (),                                              # a push of what a role owns of a fact (ambiguity #377 (b))
    "reg_review_act": (),                                            # a review closed or reopened (ambiguity #377 (f))
    "reg_cut": (),                                                   # a cut announced, moved, withdrawn or taken (ambiguity #442 (b))
    "reg_page_commentary": (),                                       # what is written on a review page at a copy (ambiguity #409 (f))
    "reg_transfer_freight": ("amount",),                             # freight typed against a transfer in the main plan (ambiguity #377 (c))
    "reg_allocation": ("quantity", "cases"),                         # the allocation of supply standing in an IBP plan (ambiguity #302 (e))
    "reg_planned_requirement": ("quantity", "calculated"),           # the planned requirement standing in an IBP plan (ambiguity #387 (f))
    "reg_open_order": ("quantity", "delivered_quantity"),            # the ERP's orders seen during the cycle (ambiguity #388 (d))
    "reg_scheduled_receipt": ("quantity", "delivered_quantity"),     # the orders standing in an IBP plan, pushed by their owner (#388 (e))
    "version_shipments": ("cases", "tonnes", "gross_sales", "net_sales", "fixed_fee", "media_fee", "envelope_drawdown"),   # a plan's own actuals, copied at its naming (ambiguity #417 (xiv))
    "version_cost_actual": ("amount",),
}
# The models that first read each register the face writes — the one map every run's scope is read from
# (DEC-20261119-06 point 2). A run loads the registers waiting and evaluates these and everything after them.
READ_BY = {
    "layer_entry": ("plan.layer_entry",),
    "reg_promo_event": ("plan.promo_typed_event", "plan.change_record"),
    "reg_promo_neighbour": ("plan.promo_neighbour",),
    "tpm_event": ("plan.promo_sender_event", "plan.promo_funding", "plan.version_sender_file"),
    "tpm_funding": ("plan.promo_funding",),
    "reg_terms": ("plan.terms",),
    "reg_submission": ("plan.submission", "plan.step_state", "plan.change_record"),
    "fcst_run": ("plan.forecast_run",),
    "fcst_series": ("plan.forecast_series",),
    "reg_door_act": ("plan.door_act", "dims.reg_entitlement"),
    "reg_finance_overlay": ("plan.finance_edit", "plan.finance_edit_cell", "plan.change_record"),
    "reg_finance_source": ("plan.finance_source",),
    "reg_schedule_edit": ("plan.schedule_edit",),
    "reg_assumption_amend": ("plan.assumption_in_force", "dims.reg_assumption", "plan.change_record"),
    "reg_version_act": ("dims.ctl_version", "plan.version_act", "plan.version_run", "plan.version_sender_file"),
    "reg_strategic_plan": ("plan.strategic_plan",),
    "reg_strategic_growth": ("plan.strategic_growth",),
    "reg_role": ("dims.ctl_role_definition", "dims.ctl_role_action"),
    "reg_role_type": ("dims.planning_role_type",),
    "reg_planning_entitlement": ("dims.planning_entitlement", "dims.fact_owner"),
    "reg_fact_access": ("dims.fact_access",),
    "reg_dimension_name": ("dims.ref_dimension",),
    "reg_fact_grain": ("dims.ref_fact_dimension",),
    "reg_fact_spread": ("plan.fact_spread",),
    "reg_planning_role": ("dims.planning_role",),
    "reg_planning_assignment": ("dims.planning_assignment",),
    "reg_entitlement": ("dims.reg_entitlement",),
    "reg_report": ("plan.report",),
    "reg_entitlement_proposal": ("dims.reg_entitlement", "plan.worklist_entitlement_queue"),
    "reg_capex": ("plan.capex_item",),
    "reg_cost_pool_rule": ("plan.cost_pool_map",),
    "reg_profit_definition": ("dims.profit_definition",),
    "reg_response_guide": ("dims.response_guide",),
    "reg_strategy_statement": ("dims.strategy_statement",),
    "reg_strategy_priority": ("dims.strategy_priority",),
    "reg_agent": ("dims.agent",),
    "reg_agent_setting": ("dims.agent_setting",),
    "reg_the_day": ("dims.the_day",),
    "reg_purchase_act": ("plan.purchase_act", "plan.transfer_act", "plan.transfer_freight"),
    "reg_unit_cost_act": ("plan.unit_cost_act",),
    "reg_sourcing": ("plan.sourcing_rule",),
    "reg_production_act": ("plan.production_act",),
    "reg_stage_act": (),                                             # the sign-offs once given on a stage: kept, read by nothing (ambiguity #468 (b))
    "reg_stage_setting": ("plan.stage_setting",),
    "reg_recalc_setting": ("plan.recalc_setting",),
    "reg_supersession": ("plan.supersession_link",),
    "reg_supply_contract": ("dims.dim_input_material", "dims.supply_contract", "dims.supply_contract_line"),
    "reg_provisional": ("dims.provisional_succession",),
    "reg_bill": ("dims.ref_bill",),
    "reg_bill_line": ("dims.ref_bom",),
    "reg_supply_contract_line": ("dims.supply_contract_line",),
    "reg_bill_in_use": ("plan.bill_in_use_act",),
    "reg_contract_element": ("dims.contract_element",),
    "reg_supply_estimate": ("plan.supply_estimate",),
    "reg_freight_rate": ("dims.reg_freight_rate",),
    "reg_fact_act": ("plan.fact_act",),
    "reg_review_act": ("plan.review_state",),
    "reg_cut": ("plan.cut",),
    "reg_page_commentary": ("plan.page_commentary",),
    "reg_transfer_freight": ("plan.transfer_freight_act",),
    "reg_allocation": ("plan.allocation_act",),
    "reg_planned_requirement": ("plan.planned_requirement",),
    "reg_open_order": ("dims.ref_open_order",),
    "reg_scheduled_receipt": ("plan.scheduled_receipt_act",),
    "price_list": ("history.price_list",),
    "version_shipments": ("plan.version_shipments",),
    "version_cost_actual": ("plan.version_cost_actual",),
}
# a run's scope is read from the landing by ingest/scope.py; tests/run_scope.py checks this map against the models
INTEGER = frozenset({"layer_no", "line_no", "lag", "fiscal_year", "fiscal_week", "fiscal_period", "quarter", "calendar_year", "calendar_month", "weeks",
           "size_g", "units_per_case", "stores_served", "transit_days", "shifts", "working_days", "payment_terms_days", "horizon_weeks", "horizon_periods", "horizon_quarters", "ord"})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="data/generated")
    ap.add_argument("--db", default="data/caldera.duckdb")
    ap.add_argument("--landing", default="data/landing", help="what the face has written since the load: appended to the same tables")
    ap.add_argument("--only", nargs="+", default=None, help="load just these tables — a run scoped to what one act can reach")
    ap.add_argument("--no-check", action="store_true", help="load without checking first what the build must be supplied (ingest/supplied.py)")
    args = ap.parse_args()
    root = Path(args.root)
    landing = Path(args.landing)
    if not args.no_check:                  # what the build must be supplied, checked over these files before anything is loaded (ambiguity #296)
        from ingest import supplied
        if supplied.report(root, landing):
            raise SystemExit(1)
    pipeline = dlt.pipeline(pipeline_name="caldera_bronze", destination=dlt.destinations.duckdb(args.db),
                            dataset_name="bronze", pipelines_dir="data/.dlt")
    resources = []
    only = set(args.only) if args.only else None
    for name, numeric in ({} if only else REFERENCE).items():
        p = root / "reference" / f"{name}.csv"
        if p.exists() and p.stat().st_size > 0:
            resources.append(log_resource(p, [], name, numeric, INTEGER))
    for sub, group in (("history", HISTORY), ("plan", PLAN)):
        for name, numeric in group.items():
            if only and name not in only:
                continue
            p = root / sub / f"{name}.csv"
            placed = sorted((landing / sub / name).glob("*.csv")) if (landing / sub / name).is_dir() else []   # file order is time order
            if p.exists() and p.stat().st_size > 0:
                with p.open(encoding="utf-8") as fh:
                    header_only = bool(fh.readline()) and not fh.readline().strip()
                resources.append(_empty(p, name, numeric) if header_only and not placed else log_resource(p, placed, name, numeric, INTEGER))
    info = pipeline.run(resources)
    print(info)


def _empty(master: Path, name: str, numeric: tuple[str, ...]):
    """A register with a header and no row yet (nothing taken in) is an empty table, not a missing one: the header is the
    contract. dlt makes no table for a resource that yields nothing, so this one yields the table's schema alone — and,
    replaced like every other, a register emptied since the last load reads empty."""
    from chassis.ingest import columns

    @dlt.resource(name=name, write_disposition="replace", columns=columns(master, numeric, INTEGER))
    def resource():
        yield dlt.mark.materialize_table_schema()
    return resource


if __name__ == "__main__":
    main()
