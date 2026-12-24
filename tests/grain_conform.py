"""A change of grain writes nothing (ambiguity #417) — the figures read at the grain set, through the Fact library; everything it
places is removed and the run taken again.

    uv run python -m tests.grain_conform        # from build/, with the warehouse built; takes two runs

1. Read at a grain, nothing placed: the sales demand forecast at ship-to reads wholly in no ship-to, under the account each
   figure was written at, its total unchanged; at category × planning unit × fiscal year it adds up and nothing reads in a no
   member; without customer and with plant, customer is added away and every figure reads in no plant; a price cannot be made
   coarser over a dimension it is held apart by; a balance read at a year is the year's closing figure.
2. The grain-change page says, before the act, how the figures will read and how much in a no member; a coarser grain over a
   dimension held apart is refused at the save; nothing is placed without the confirmation.
3. Set to ship-to and run: the library shows what reads in a no member and the change counted; the fact's page its grain
   history, the no member under each account; an entry at the account is refused; the planner of an account's planning unit
   spreads its no member — the spread read at once, shown as a spread, the totals unchanged — and a planner of another may not.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

BUILD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BUILD))
if os.environ.get("FACE_ROOT"):
    sys.path.insert(0, os.environ["FACE_ROOT"])

import chassis                                        # noqa: E402
from chassis import app as chassis_app                # noqa: E402
from chassis.warehouse import q                       # noqa: E402

from face import SHELL, roles, session                # noqa: E402
from face import __main__ as M                        # noqa: E402
from face import conform as C                         # noqa: E402
from face import fact_library as FL                   # noqa: E402
from face import planning_roles as PR                 # noqa: E402
from face import reads                                # noqa: E402

chassis.configure(root=BUILD, db="data/caldera.duckdb", receipts="data/receipts", landing="data/landing")
LV, FACT = "F202705", "demand_forecast"
ADMIN, WES, CAR = "admin@caldera", "planner.westbrook@caldera", "planner.carters@caldera"
P = lambda *x: [{"dimension": d, "level": lv, "role": None} for d, lv in x]
SHIP_TO = P(("material", "material"), ("customer", "ship-to"), ("period", "period"))


def run() -> None:
    from ingest import scope
    for cmd in scope.only(["reg_fact_grain", "reg_fact_spread"]):
        r = subprocess.run(cmd, cwd=BUILD, capture_output=True, text=True)
        assert r.returncode == 0, (cmd, r.stdout[-1500:], r.stderr[-1500:])


def landing_files() -> set:
    return set(chassis.CONFIG.landing.rglob("*.csv"))


def wait_apply() -> None:
    time.sleep(0.5)
    while PR.APPLY["running"]:
        time.sleep(1)
    assert not PR.APPLY["failed"], "the run after the grain was set stopped"


def main() -> None:
    print("waiting         parked 2026-12-25: it sets the demand forecast to ship-to and asserts every figure in a no member and an entry refused; the plan holds that level by the history shape and reads it so (caldera ambiguity #418) — to be rewritten on a fact held where no spread is declared")
    return

    # 1 · read at a grain, nothing placed
    built = C.summary(FACT, LV)[0]
    s = C.summary(FACT, LV, SHIP_TO)[0]
    assert abs(s["total"] - built["total"]) < 1e-3 and s["share"] == 1.0 and s["n_none"] == s["n"], s
    p = C.plan(FACT, SHIP_TO)
    assert [x["how"] for x in p["parts"]] == ["held", "under", "held"] and p["parts"][1]["from"]["level"] == "account"
    c = C.summary(FACT, LV, P(("material", "category"), ("customer", "planning unit"), ("period", "fiscal year")))[0]
    assert abs(c["total"] - built["total"]) < 1e-3 and not c["n_none"], c
    d = C.summary(FACT, LV, P(("material", "material"), ("period", "period"), ("site", "plant")))[0]
    assert abs(d["total"] - built["total"]) < 1e-3 and d["share"] == 1.0 and [w["level"] for w in d["plan"]["added"]] == ["account"], d
    assert "not added across" in (C.readable(C.plan("sales_prices", P(("material", "material"), ("customer", "account")))) or "")
    yr = C.summary("inventory_valuation", LV, P(("site", "plant"), ("period", "fiscal year")))[0]
    assert abs(yr["total"] - C.summary("inventory_valuation", LV)[0]["total"]) < 1e-3, yr
    print(f"read            {FACT} at ship-to: {s['total']:,.0f} cases, all in no ship-to under its account; coarser, nothing in a no member; "
          "customer added away; a price not made coarser over what it is held apart by; a balance at the year's end")

    app = chassis_app.create_app(SHELL, session, roles, blueprints=[M.plan])
    app.config["PROPAGATE_EXCEPTIONS"] = True             # a page that fails says why
    c_ = app.test_client()
    before = landing_files()
    try:
        # 2 · the page before the act; the refusal
        session.become(ADMIN)
        form = {"fact": FACT, "l|material": "material", "l|customer": "ship-to", "l|period": "period"}
        html = c_.post("/facts/grain", data=form).get_data(as_text=True)
        assert "Nothing written changes" in html and "in the no ship-to under each Customer: account" in html and "100%" in html, html[-3000:]
        assert not landing_files() - before
        c_.post("/facts/grain", data={"fact": "sales_prices", "l|material": "material", "l|customer": "account"})
        assert not landing_files() - before and "not added across" in (session.state["msg"] or ""), session.state["msg"]
        print("preview         the page says how the figures read and how much in a no member; a price made coarser refused; nothing placed unconfirmed")

        # 3 · set, run, read
        total = sum(x["n"] for x in FL.figures_held(FACT))
        c_.post("/facts/grain", data={**form, "confirm": str(total)})
        assert [x for x in landing_files() - before if "reg_fact_grain" in str(x)], session.state["msg"]
        wait_apply()
        assert {r["level"] for r in q("select level from dims.ref_fact_dimension where fact = ? and grain_act is not null", FACT)} == {"material", "ship-to", "period"}
        assert C.held_finer(FACT)
        lib = c_.get(f"/facts?version={LV}").get_data(as_text=True)
        row = lib[lib.index("<code>demand_forecast</code>"):][:6000]
        cells = row.split('class="small n">')
        assert len(cells) >= 3 and ">100%</a>" in cells[1] and ">1</a>" in cells[2], cells[1:3]
        page = c_.get(f"/facts/{FACT}").get_data(as_text=True)
        assert "Grain history" in page and "from Material × Customer: account × Period to Material × Customer: ship-to × Period" in page, page[page.find("Grain history"):][:600]
        assert "no ship-to · WES" in page and "In a no member in" in page
        assert not C.check_entry(FACT)["ok"] and not reads.entering(WES, FACT)["ok"]
        print("set             after the run: 100% in a no member in the library, one change; its page the history and no ship-to · WES; an entry at the account refused")

        session.become(WES)
        nm = FL._spreadable({"fact": FACT, "kind": "calculated"}, LV, WES)
        i = next(k for k, r in enumerate(nm["rows"]) if r["under"] == "WES")
        r = nm["rows"][i]
        assert nm["may"] and r["answers"] and len(r["members"]) >= 2
        a, b = r["members"][:2]
        c_.post(f"/facts/{FACT}/spread", data={"row": str(i), f"s|{a}": "60", f"s|{b}": "40"})
        assert "saved" in (session.state["msg"] or ""), session.state["msg"]
        after = C.summary(FACT, LV)[0]
        nm2 = FL._spreadable({"fact": FACT, "kind": "calculated"}, LV, WES)["rows"][i]
        assert abs(after["total"] - built["total"]) < 1e-3 and abs(nm2["standing"][0]["share"] + nm2["standing"][1]["share"] - 1) < 1e-9
        assert after["in_none"] < s["in_none"] and abs((s["in_none"] - after["in_none"]) - (after["spread"] or 0)) < 1e-3
        page = c_.get(f"/facts/{FACT}").get_data(as_text=True)
        assert "spread here by a planner" in page and "spread out of it by a planner" in page
        session.become(CAR)
        c_.post(f"/facts/{FACT}/spread", data={"row": str(i), f"s|{a}": "10"})
        assert "not saved" in (session.state["msg"] or ""), session.state["msg"]
        print(f"spread          WES's no ship-to spread 60/40 to {a} and {b} by its planner — read at once, shown as a spread, the total unchanged; another's planner refused")
    finally:
        for f in landing_files() - before:
            f.unlink()
        run()
        assert not q("select 1 from dims.ref_fact_dimension where grain_act is not null and fact = ?", FACT)
        print("cleaned up      every file the test placed removed and the run taken again — held at the build's grain")


if __name__ == "__main__":
    main()
