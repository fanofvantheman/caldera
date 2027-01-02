"""Finance's plan at its grain — account × material × period: volume, list price, what
each kind of terms and of promotional funding takes, and the two revenues, each apart with the demand plan beneath (caldera ambiguity #462 (e), #476 (g));
cost of goods and margin from the planned unit cost per case by plant (plan.planned_unit_cost).

Fed cells start as the demand plan valued; built cells exist only where Finance has typed at the grain and have no
source. Every figure in force is then replayed in the order it was typed: the cells it wrote when it was typed are put
back — the mix fixed as at typing — and a figure saved before spreads were recorded is spread now. A volume on a fed
cell is put back as Finance's adjustment to the demand plan: the demand plan now plus the difference it was typed at
(`cases_adjustment`), so the total moves when the demand plan does; a list price, a rate, an amount and a built cell, as typed. The
arithmetic is `calc.finance`, the same function the face calls as a person types, so the grid before a save and this
model after it agree to the cent; both hand it the rules of `plan.ref_grid_measure`. Ordered, iterative arithmetic,
which is why it is Python (charter, scope default 2).
"""
from __future__ import annotations

import typing as t
from collections import defaultdict
from datetime import datetime

import pandas as pd
from sqlmesh import ExecutionContext, model

from calc.finance import COLUMNS, DEMAND, PER_CASE_KEYS, Grid, cost_sql, rules_from

TYPES = {c: "INT" if c == "fiscal_year" else "TEXT" if c in ("version_id", "account_code", "material_code", "period", "source") or c.endswith("_edit_id") else "DOUBLE"
         for c in COLUMNS}


@model(
    "plan.finance_plan",
    kind="FULL",
    grain=["version_id", "account_code", "material_code", "period"],
    depends_on=["plan.demand_financialised", "plan.planned_unit_cost", "plan.cost_variance", "plan.finance_edit", "plan.finance_edit_cell", "plan.finance_source", "plan.ref_grid_measure",
                "dims.dim_customer_hierarchy", "dims.dim_material_hierarchy", "dims.dim_period", "dims.ctl_version"],
    columns={c: TYPES[c] for c in COLUMNS},
    description="Finance's plan: volume, list price, terms, promotional funding, gross and net revenue at account × material × period, fed by the demand plan or built by Finance.",
)
def execute(context: ExecutionContext, start: datetime, end: datetime, execution_time: datetime, **kwargs: t.Any) -> pd.DataFrame:
    T = context.resolve_table
    # rounded below a millionth: a parallel sum adds in no fixed order, and a run-out's cancelling lines otherwise leave
    # ±1e-14 cases that flip a price between none and -0 from one run to the next
    demand = context.fetchdf(f"""select version_id, account_code, material_code, period, round(sum(cases), 6) cases, round(sum(gross_at_list), 6) gross_sales,
                                        round(sum(terms_on_list), 6) terms_on_list, round(sum(temporary_price_reduction + scan_funding), 6) funding_per_case,
                                        round(sum(gross_invoice), 6) invoiced, round(sum(terms_on_invoice), 6) terms_on_invoice,
                                        round(sum(terms_as_amounts), 6) terms_as_amounts, round(sum(promo_funding_amounts), 6) funding_amounts,
                                        round(sum(returns_and_ullage + claims), 6) returns_claims, round(sum(net_sales), 6) net_sales
                                 from {T('plan.demand_financialised')} group by all""")[["version_id", "account_code", "material_code", "period", *DEMAND]]
    edits = context.fetchdf(f"""select edit_id, version_id, scope_customer, scope_material, period, measure, value, source_at_entry
                                from {T('plan.finance_edit')} where state = 'in_force' order by entered_on, edit_id""")
    written = context.fetchdf(f"select typed, account_code, material_code, value, source_at_entry from {T('plan.finance_edit_cell')} order by edit_id")
    decl = context.fetchdf(f"select account_code, material_code, source from {T('plan.finance_source')} where valid")
    cust = context.fetchdf(f"select ancestor_code, descendant_code from {T('dims.dim_customer_hierarchy')} where descendant_level = 'account'")
    mats = context.fetchdf(f"select ancestor_code, descendant_code from {T('dims.dim_material_hierarchy')} where descendant_level = 'material'")
    fy_of = {p: int(fy) for p, fy in context.fetchdf(f"select period, fiscal_year from {T('dims.dim_period')}").itertuples(index=False, name=None)}
    actual_through = {v: f for v, f in context.fetchdf(f"select version_id, from_period from {T('dims.ctl_version')} where from_period is not null").itertuples(index=False, name=None)}
    reg = context.fetchdf(f"select * from {T('plan.ref_grid_measure')}").astype(object)
    rules = rules_from(reg.where(reg.notna(), None).to_dict("records"))

    declared = {(a, m): s for a, m, s in decl.itertuples(index=False, name=None)}
    def source_of(acct: str, mat: str) -> str:
        return declared.get((acct, mat)) or declared.get((acct, "ALL")) or "fed"
    accounts_under: dict[str, set] = defaultdict(set)
    for a, d in cust.itertuples(index=False, name=None):
        accounts_under[a].add(d)
    materials_under: dict[str, set] = defaultdict(set)
    for a, d in mats.itertuples(index=False, name=None):
        materials_under[a].add(d)
    on_record: dict[str, list] = defaultdict(list)
    for typed, a, m, x, then in written.itertuples(index=False, name=None):
        on_record[typed].append((a, m, float(x), None if pd.isna(then) else float(then)))     # the source at the cell when it was typed

    # the planned unit cost per case of each material in each period (DEC-20261115-04, DEC-20261116-02)
    # and its four components, each carried on the cell with its amount (DEC-20261115-04 point 4)
    # and the standard of the year with each line against it (DEC-20261116-02)
    standard = {(r["version_id"], r["material_code"], r["period"]): {k: (None if pd.isna(r[k]) else float(r[k])) for k in PER_CASE_KEYS}
                for r in context.fetchdf(cost_sql(T('plan.planned_unit_cost'), T('plan.cost_variance'))).to_dict("records")}
    grid = Grid(dict(accounts_under), dict(materials_under), source_of, fy_of, rules, actual_through, standard).from_source(demand.itertuples(index=False, name=None))
    grid.replay([{**e, "source_at_entry": None if pd.isna(e["source_at_entry"]) else float(e["source_at_entry"])} for e in edits.to_dict("records")], on_record)
    return pd.DataFrame(list(grid.cells.values()), columns=COLUMNS)
