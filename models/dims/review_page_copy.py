"""The copies of each page of the report set (ambiguity #409 (e), #472 (e)): a page and a member of its cut where its condition
holds — every member of the cut where it names none; one copy, the whole business, where it has no cut — with the role that produces it: the role of the type that owns the page's commentary fact in
the page's process whose member is the copy's or stands above it in the structure; a role of the whole business produces
every copy. No plan's own: a copy moves when the condition fact does (the class of a customer), and the condition is read
through the register of where facts are held (dims.ref_fact_figure, reading text; dims.ref_fact_dimension, the column that
carries the cut), never written here. The structures a cut is read through are the build's (STRUCTURE): a cut on a dimension
with none has no copies, and says so by having none."""
from __future__ import annotations

import typing as t
from datetime import datetime

import pandas as pd
from sqlmesh import ExecutionContext, model

COLUMNS = {"page": "TEXT", "member": "TEXT", "member_name": "TEXT", "role_no": "TEXT", "role_name": "TEXT", "type_code": "TEXT", "place": "TEXT"}
# each dimension a page can be cut on: its structure (ancestor, descendant, the levels each is at) and the names of its members
STRUCTURE = {"customer": ("dims.dim_customer_hierarchy",
                          "select account_code as code, account_name as name from dims.dim_account union all "
                          "select distinct planning_unit, planning_unit_name from dims.dim_account where planning_unit is not null union all "
                          "select ship_to_code, ship_to_name from dims.dim_ship_to"),
             "site": ("dims.dim_location_hierarchy", "select node_code as code, node_name as name from dims.dim_node")}
# a level whose members the structure holds among another's: the plants are nodes of a kind
MEMBERS = {("site", "plant"): "select node_code as code from dims.dim_node where node_kind = 'plant' order by 1"}
WHOLE = ("ALL", "The whole business")                     # the one copy of a page read whole
ROLE_COLUMN = {"site": "site", "customer": "customer", "cost_centre": "cost_centre"}


def _records(df: pd.DataFrame) -> list[dict]:
    df = df.astype(object)
    return df.where(df.notna(), None).to_dict("records")


@model(
    name="dims.review_page_copy",
    kind="FULL",
    grain=["page", "member"],
    depends_on=["dims.ref_review_page", "dims.ref_dimension", "dims.ref_fact_figure", "dims.ref_fact_dimension", "dims.fact_owner",
                "dims.planning_role_type", "dims.planning_role", "dims.dim_customer_hierarchy", "dims.dim_account", "dims.dim_ship_to", "dims.ref_customer_class",
                "dims.dim_location_hierarchy", "dims.dim_node"],
    columns=COLUMNS,
    description="Each copy of a review page: a member of its cut where its condition holds, and the role that produces it.",
)
def execute(context: ExecutionContext, start: datetime, end: datetime, execution_time: datetime, **kwargs: t.Any) -> t.Iterator[pd.DataFrame]:
    T = context.resolve_table
    pages = _records(context.fetchdf(f"select * from {T('dims.ref_review_page')}"))
    words = {(r["dimension"], r["level"]): (r["role_level"] or r["level"].replace("-", "_").replace(" ", "_"), r["role_type"])
             for r in _records(context.fetchdf(f"select dimension, level, role_level, role_type from {T('dims.ref_dimension')}"))}
    out = []
    for p in pages:
        if not p["cut_dimension"]:
            out.append({"page": p["page"], "member": WHOLE[0], "member_name": WHOLE[1], "role_no": None, "role_name": None, "type_code": None, "place": ""})
            continue
        if p["cut_dimension"] not in STRUCTURE:
            continue
        table, names_sql = STRUCTURE[p["cut_dimension"]]
        lvl, role_type = words.get((p["cut_dimension"], p["cut_level"]), (None, None))
        names = {r["code"]: r["name"] for r in _records(context.fetchdf(names_sql.replace("dims.dim_account", T("dims.dim_account")).replace("dims.dim_ship_to", T("dims.dim_ship_to")).replace("dims.dim_node", T("dims.dim_node"))))}
        own_list = MEMBERS.get((p["cut_dimension"], p["cut_level"]))
        members = [r["code"] for r in _records(context.fetchdf(own_list.replace("dims.dim_node", T("dims.dim_node")) if own_list else
            f"select distinct descendant_code as code from {T(table)} where depth = 0 and descendant_level = '{lvl}' order by 1"))]
        if p["condition_fact"]:
            fig = _records(context.fetchdf(f"select held_in, column_name from {T('dims.ref_fact_figure')} where fact = '{p['condition_fact']}' and reading = 'text'"))
            col = _records(context.fetchdf(f"select column_name from {T('dims.ref_fact_dimension')} where fact = '{p['condition_fact']}' "
                                           f"and dimension = '{p['cut_dimension']}' and level = '{p['cut_level']}'"))
            if not fig or not col or not col[0]["column_name"]:
                continue                                   # a condition not tied to its words: no copy can be read (the page is refused on its register)
            value = str(p["condition_value"]).replace("'", "''")
            held = {r["m"] for r in _records(context.fetchdf(
                f"select {col[0]['column_name']} as m from {T(fig[0]['held_in'])} where {fig[0]['column_name']} = '{value}'"))}
            members = [m for m in members if m in held]
        # the owner of the commentary fact in the review's process, and its roles
        own = _records(context.fetchdf(f"select type_code from {T('dims.fact_owner')} where fact = '{p['commentary_fact']}' and process = '{p['process']}'")) if p["commentary_fact"] else []
        roles = _records(context.fetchdf(f"select role_no, role_name, type_code, site, customer, cost_centre from {T('dims.planning_role')} "
                                         f"where live and type_code = '{own[0]['type_code']}'")) if own else []
        above = {}
        for r in _records(context.fetchdf(f"select ancestor_code, descendant_code from {T(table)}")):
            above.setdefault(r["descendant_code"], set()).add(r["ancestor_code"])
        col_r = ROLE_COLUMN.get(role_type or "")
        for m in members:
            by = next((r for r in roles if not (r.get(col_r) if col_r else None) or r.get(col_r) in above.get(m, {m})), None)
            out.append({"page": p["page"], "member": m, "member_name": names.get(m, m), "role_no": by and by["role_no"], "role_name": by and by["role_name"],
                        "type_code": by and by["type_code"], "place": (by.get(col_r) if by and col_r else "") or ""})
    yield pd.DataFrame(out, columns=list(COLUMNS)) if out else pd.DataFrame({k: pd.Series(dtype="object") for k in COLUMNS})
