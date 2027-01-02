"""A plan's own actuals (ambiguity #417 (xiv)): every plan is a rolling plan, its own data. When its cycle starts — when it
is named with its Actual to — the actuals for its actual periods are copied into it, at the grain the actuals hold, and
every model and page reads the plan's actual periods from that copy, never from history. A restatement of the actuals
after that never moves the plan; the next plan named with a later Actual to takes the restated figures.

Its actual periods are the periods to its Actual to in the fiscal year its horizon starts in — the year-to-date the
pages show as actual. A plan named before its year has none and copies nothing.

Two copies, each the actuals' own rows with the plan's key: the shipments at material × ship-to × week with what each
invoiced and what was paid on it beside the invoice, and the ledgers at entity × the ledger's cost centre × account × period. Written by the act of naming (the
face) and, for a plan named before the copy was built, by the generator from the actuals it made. The same function
decides the periods for both."""
from __future__ import annotations

SHIPMENTS = ["version_id", "week_id", "period", "material_code", "ship_to_code", "account_code", "cases", "tonnes", "is_promo_week",
             "gross_sales", "net_sales", "fixed_fee", "media_fee", "envelope_drawdown", "copied_from", "copied_on"]
LEDGER = ["version_id", "entity_code", "ledger_cost_centre", "account_code", "period", "amount", "copied_from", "copied_on"]
TABLES = {"version_shipments": ("the shipments", SHIPMENTS), "version_cost_actual": ("the ledgers", LEDGER)}


def actual_periods(periods: list[tuple[str, int]], from_period: str, horizon_start: str) -> list[str]:
    """A plan's actual periods: `periods` is the calendar as (period, fiscal year) in order; those to `from_period` in the
    fiscal year `horizon_start` falls in, before the horizon."""
    fy = next((y for p, y in periods if p == horizon_start), None)
    return [p for p, y in periods if y == fy and p <= (from_period or "") and p < horizon_start]


def from_rows(version: str, shipments: list[dict], ledger: list[dict], periods: list[str], copied_from: str, copied_on: str) -> dict[str, list[dict]]:
    """The copy of a plan's actual periods from the actuals' own rows (dicts carrying the actuals' columns)."""
    keep = set(periods)
    def row(r: dict, cols: list[str]) -> dict:
        return {**{c: r.get(c, "") for c in cols}, "version_id": version, "copied_from": copied_from, "copied_on": copied_on}
    return {"version_shipments": [row(r, SHIPMENTS) for r in shipments if r["period"] in keep],
            "version_cost_actual": [row(r, LEDGER) for r in ledger if r["period"] in keep]}
