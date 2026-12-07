"""The one calculation, run in both places (ambiguity #289, #293): a purchasing plan's own requirement, worked over the
copies it takes, is the IBP plan's (plan.material_requirement) when both are on the standard bill. Writes nothing in the
build's data: the plan is made in a temporary folder and removed.

    uv run python -m tests.bill_requirement        # from build/, with the warehouse built (its first run with the bills)

For each IBP plan with no bill in use, and each plant whose key materials it plans: every key material and period, the
plan's figure against the warehouse's, to a millionth.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

BUILD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BUILD))
if os.environ.get("FACE_ROOT"):
    sys.path.insert(0, os.environ["FACE_ROOT"])

import chassis                                        # noqa: E402
import duckdb                                         # noqa: E402
from chassis.warehouse import q                       # noqa: E402

chassis.configure(root=BUILD, db="data/caldera.duckdb", receipts="data/receipts", landing="data/landing")

from calc import bills as B                           # noqa: E402
from face import purchasing_plan as PP                # noqa: E402


def main() -> None:
    held = {r["version_id"] for r in q("select distinct version_id from plan.bill_in_use")}
    sources = [v["version_id"] for v in PP.sources() if v["version_id"] not in held][:2]
    assert sources, "no IBP plan without a bill in use to compare on"
    tmp = Path(tempfile.mkdtemp())
    real = PP._plans_dir
    PP._plans_dir = lambda: tmp                        # the plan and its copies live here and nowhere else
    failing = 0
    try:
        for src in sources:
            p = PP.make("test@caldera", "standard bill check", src, PP.key_plants(), None)
            con = duckdb.connect()
            for pl, cid in p["reads"]["consumption"].items():
                meta = PP.copy_meta(p, cid)
                assert PP.worked(p, tmp / p["id"] / "copies" / cid), f"{src} at {pl}: the copy does not carry production and the bills"
                mine = {(r[0], r[1]): r[2] for r in con.execute(f"select input_code, period, quantity from ({B.requirement_sql(PP._tables(p, pl, meta))})").fetchall()}
                theirs = {(r["input_code"], r["period"]): r["quantity"] for r in
                          q("select input_code, period, quantity from plan.material_requirement where version_id = ? and plant_code = ?", src, pl)}
                off = [k for k in set(mine) | set(theirs) if abs((mine.get(k) or 0.0) - (theirs.get(k) or 0.0)) > 1e-6 * max(1.0, abs(theirs.get(k) or 0.0))]
                failing += len(off)
                print(f"{src} {pl}: {len(theirs)} figures in the IBP plan, {len(mine)} in the purchasing plan, {len(off)} differ" + (f" — e.g. {sorted(off)[:3]}" if off else ""))
            con.close()
    finally:
        PP._plans_dir = real
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"passed: {failing} failing" if not failing else f"FAILED: {failing} failing")
    sys.exit(1 if failing else 0)


if __name__ == "__main__":
    main()
