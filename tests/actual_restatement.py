"""A plan is its own data: a restatement of the actuals after a plan began does not move it — checked through a run.

    uv run python -m tests.actual_restatement        # from build/, with the warehouse built; takes four runs

Every plan holds its own copy of the actuals for its actual periods, at the grain the actuals hold, and reads them from
there. The actuals are then restated for one of the latest view's actual periods — a shipment that was missed, and a
correcting line on a ledger — as rows added to the history in the landing, never the history rewritten, and the run taken.
The actuals move — the shipments, the ledgers' cost through the pools; the latest view's actual periods do not — its
actuals on the demand review, at Finance's grain, its cost through the pools and its cost per case, the opex schedule's
actual months. Then two plans are named: a what-if of the latest view carries the latest view's actuals, unrestated (the
same cycle), and a plan for a new cycle actual to the last closed period takes the actuals as restated. Everything it
placed is removed and the runs taken again, so the plan and the actuals are left as they were.
"""
from __future__ import annotations

import csv
import os
import sys
from pathlib import Path

BUILD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BUILD))
if os.environ.get("FACE_ROOT"):
    sys.path.insert(0, os.environ["FACE_ROOT"])

import chassis                                        # noqa: E402
from chassis import app as chassis_app                # noqa: E402
from chassis.run import Runner                        # noqa: E402
from chassis.warehouse import q                       # noqa: E402

from face import SHELL, roles, session                # noqa: E402
from face import __main__ as M                        # noqa: E402

chassis.configure(root=BUILD, db="data/caldera.duckdb", receipts="data/receipts", landing="data/landing")
HOLDER = "finance.manager@caldera"
STAMP = "29991231T000000-restatement-test.csv"
# the actuals taken in again, restated: loaded alone and every model after them evaluated
HISTORY_RUN = [["uv", "run", "python", "-m", "ingest.pipeline", "--only", "shipments", "cost_actual"],
               ["uv", "run", "sqlmesh", "plan", "prod", "--restate-model", "history.shipments+", "--restate-model", "history.cost_actual+",
                "--auto-apply", "--no-prompts"]]


def landing_files() -> set:
    return set((BUILD / "data" / "landing").rglob("*.csv"))


def plan_actuals(v: str, period: str) -> dict:
    """What a plan holds for one of its actual periods, on every surface that reads it."""
    with _ctx():
        fin = M.reads.finance_actuals(v, [period])
        cpc = M.reads.actual_costs(v, [period])
    return {
        "demand review": q("select round(sum(cases), 6) c, round(sum(net_sales), 4) n from plan.demand_review where version_id = ? and source = 'actual' and period = ?", v, period)[0],
        "Finance's grain": (round(sum(r["cases"] for r in fin), 6), round(sum(r["net_sales"] for r in fin), 4)),
        "cost through the pools": q("select round(sum(actual), 4) a, round(sum(absorbed), 4) b from plan.actual_cost_pool where version_id = ? and period = ?", v, period)[0],
        "cost per case": round(sum(x["unit_cost"] or 0 for x in cpc.values()), 6),
        "the ledgers' copy": q("select round(sum(amount), 4) a from plan.version_cost_actual where version_id = ? and period = ?", v, period)[0]["a"],
    }


_APP = None


def _ctx():
    return _APP.test_request_context()


def actuals(period: str) -> dict:
    return {"shipped": q("select round(sum(cases), 6) c from history.shipments_period where period = ?", period)[0]["c"],
            "pools": q("select round(sum(actual), 4) a from plan.actual_cost_pool where version_id = 'ACTUAL' and period = ?", period)[0]["a"]}


def main() -> None:
    global _APP
    app = chassis_app.create_app(SHELL, session, roles, blueprints=[M.plan])
    _APP = app
    c = app.test_client()
    landing_before, receipts_before = landing_files(), set(chassis.CONFIG.receipts.glob("*.json"))
    with app.test_request_context():
        LV = M.reads.default_version()
        lv = M.reads.version(LV)
    BP = lv["reference_version"]
    last_closed = q("select max(period) p from dims.dim_period where period_state = 'CLOSED'")[0]["p"]
    acts = [r["period"] for r in q("""select distinct period from plan.version_shipments where version_id = ? order by 1""", LV)]
    assert acts and acts[-1] == lv["from_period"], (acts, lv["from_period"])
    P = acts[1] if len(acts) > 1 else acts[0]          # the actual period restated
    W, N = f"{LV}-R", f"{BP}-R"
    # every plan's actual periods are its own copy, at the grain the actuals hold
    n_hist = q("select count(*) n from history.shipments where period between ? and ?", acts[0], acts[-1])[0]["n"]
    n_copy = q("select count(*) n from plan.version_shipments where version_id = ?", LV)[0]["n"]
    assert n_copy == n_hist, (n_copy, n_hist)
    print(f"its own         {LV} holds {n_copy} shipment rows by material × ship-to × week for {acts[0]}–{acts[-1]}, the actuals' own grain")

    # a shipment that was missed: a material and ship-to shipped in the period, in a week of it with no row
    miss = q("""with w as (select week_id from dims.dim_week where period = ?),
                     k as (select material_code, ship_to_code, any_value(account_code) account_code, avg(cases) cases, avg(net_sales / cases) price
                           from history.shipments where period = ? group by all)
                select k.*, w.week_id from k cross join w
                where not exists (select 1 from history.shipments s where s.material_code = k.material_code and s.ship_to_code = k.ship_to_code and s.week_id = w.week_id)
                order by k.cases desc limit 1""", P, P)[0]
    cases = 5000.0
    line = q("""select a.entity_code, a.ledger_cost_centre, a.account_code from plan.cost_actual a
                join plan.cost_pool_cell c on c.entity_code = a.entity_code and c.cost_centre_code = a.cost_centre_code and c.account_code = a.account_code
                where a.state = 'mapped' and a.period = ? and c.component = 'variable_overhead' and c.plant_code is not null
                order by a.amount desc limit 1""", P)[0]
    amount = 50000.0
    before_lv, before = plan_actuals(LV, P), actuals(P)
    placed = []
    try:
        for name, row in (("shipments", {"week_id": miss["week_id"], "period": P, "material_code": miss["material_code"], "ship_to_code": miss["ship_to_code"],
                                         "account_code": miss["account_code"], "cases": cases, "tonnes": 0, "is_promo_week": "N",
                                         "gross_sales": round(cases * miss["price"], 2), "net_sales": round(cases * miss["price"], 2)}),
                          ("cost_actual", {**line, "period": P, "amount": amount})):
            folder = BUILD / "data" / "landing" / "history" / name
            folder.mkdir(parents=True, exist_ok=True)
            with open(BUILD / "data" / "generated" / "history" / f"{name}.csv", encoding="utf-8") as fh:
                header = next(csv.reader(fh))
            f = folder / STAMP
            with f.open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=header); w.writeheader(); w.writerow({k: row.get(k, "") for k in header})
            placed.append(f)
        log = Runner(HISTORY_RUN).run()
        assert "✗" not in log, log[-1500:]
        after = actuals(P)
        assert abs(after["shipped"] - before["shipped"] - cases) < 1e-6, (before, after)
        assert abs(after["pools"] - before["pools"] - amount) < 1e-4, (before, after)
        after_lv = plan_actuals(LV, P)
        assert after_lv == before_lv, (before_lv, after_lv)
        print(f"restated        {P}: {cases:,.0f} cases of {miss['material_code']} to {miss['ship_to_code']} in {miss['week_id']} and {amount:,.0f} on ledger line "
              f"{line['entity_code']}/{line['ledger_cost_centre']}/{line['account_code']} — the actuals moved (shipped {before['shipped']:,.0f} → {after['shipped']:,.0f}, "
              f"pools {before['pools']:,.0f} → {after['pools']:,.0f}); {LV} did not: " + ", ".join(before_lv))
        session.become(HOLDER)
        page = c.get(f"/schedule?version={LV}")
        assert page.status_code == 200

        # the same cycle carries its base's actuals; a new cycle takes them as they stand
        session.become(HOLDER)
        c.post("/versions/name", data={"base_version": LV, "version_id": W, "reason": "test: a what-if after a restatement", "from_period": ""})
        r1 = session.last
        assert r1["placed"], r1
        says1 = next(x["says"] for x in r1["checks"] if x["check"] == "its own actuals")
        c.post("/versions/name", data={"base_version": BP, "version_id": N, "reason": "test: the next cycle after a restatement", "from_period": last_closed})
        r2 = session.last
        assert r2["placed"], r2
        says2 = next(x["says"] for x in r2["checks"] if x["check"] == "its own actuals")
        with app.test_request_context():
            log = M.Runner(None).run()
        assert "✗" not in log, log[-1500:]
        w_ = plan_actuals(W, P)
        assert w_["demand review"] == before_lv["demand review"] and w_["the ledgers' copy"] == before_lv["the ledgers' copy"], (w_, before_lv)
        n_ = plan_actuals(N, P)
        assert abs(n_["demand review"]["c"] - before_lv["demand review"]["c"] - cases) < 1e-6, (n_, before_lv)
        assert abs(n_["the ledgers' copy"] - before_lv["the ledgers' copy"] - amount) < 1e-4, (n_, before_lv)
        assert plan_actuals(LV, P) == before_lv
        print(f"named           {W} (a what-if: {says1}) holds {LV}'s actuals, unrestated; {N} (a new cycle: {says2}) holds them restated "
              f"(+{cases:,.0f} cases, +{amount:,.0f} on the ledgers in {P}); {LV} still as it began")
    finally:
        session.become(HOLDER)
        for f in landing_files() - landing_before:
            f.unlink()
        for f in set(chassis.CONFIG.receipts.glob("*.json")) - receipts_before:
            f.unlink()
        if placed:
            log = Runner(HISTORY_RUN).run()
            assert "✗" not in log, log[-1500:]
            with app.test_request_context():
                log = M.Runner(None).run()
            assert "✗" not in log, log[-1500:]
            assert actuals(P) == before, (actuals(P), before)
            assert plan_actuals(LV, P) == before_lv
            assert not q("select 1 from dims.ctl_version where version_id in (?, ?)", W, N)
        print(f"cleaned up: the restatement, the acts, the copies and the receipts removed, the runs taken again — the actuals and {LV} as they were, {W} and {N} gone")


if __name__ == "__main__":
    main()
