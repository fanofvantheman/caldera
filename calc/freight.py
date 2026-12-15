"""Freight on a transfer between plants (ambiguity #375): worked — the pallets moved × the lane's rate in force — and a
typed amount stands over it. One calculation, called by the run (`plan.transfer_freight`) and by the Transfers page.

The pallets moved are the transfer's quantity over what of the material goes to a pallet position
(dims.ref_storage_attribute), rounded up to whole pallets a transfer. The rate in force in a period is the lane's rate from
the latest period at or before it (dims.reg_freight_rate). Nothing here reads the warehouse."""
from __future__ import annotations

import math


def pallets(quantity: float | None, units_per_pallet: float | None) -> int | None:
    """Whole pallets a transfer moves; None where the material says no units a position."""
    if quantity is None or not units_per_pallet or units_per_pallet <= 0:
        return None
    return int(math.ceil(float(quantity) / float(units_per_pallet) - 1e-9)) if quantity > 0 else 0


def rate_in_force(rates: list[dict], from_plant: str, to_plant: str, period: str) -> float | None:
    """The lane's rate in a period: rows {from_plant, to_plant, rate_from, rate_per_pallet}."""
    xs = [r for r in rates if r["from_plant"] == from_plant and r["to_plant"] == to_plant and str(r["rate_from"]) <= period]
    return float(max(xs, key=lambda r: str(r["rate_from"]))["rate_per_pallet"]) if xs else None


def worked(quantity: float | None, units_per_pallet: float | None, rate: float | None) -> float | None:
    p = pallets(quantity, units_per_pallet)
    return None if p is None or rate is None else p * rate


def standing(typed: float | None, worked_amount: float | None) -> tuple[float | None, str | None]:
    """What stands: a typed amount over the worked one; an empty cell goes back to the worked amount."""
    if typed is not None:
        return typed, "typed"
    return (worked_amount, "worked") if worked_amount is not None else (None, None)
