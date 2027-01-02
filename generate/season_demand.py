"""What each plan asks of each plant, week by week: the demand a season's pack is sized on (ambiguity #470, #471).

The world supplies each season's allocation of a crop, its bills in use and its buying as their owners' rows, pushed before
the cycle opened. They are sized from the demand of the plan as built, which no supply row moves, so the demand is taken from
a built plan once and kept beside the generator as a file:

    .venv/bin/python -m generate.season_demand          takes it again, after the demand of the world has changed

season_demand.csv   version, plant, product, safety stock, the period the plan opens after, and the cases asked of the plant
                    in each week after it, in order
"""
from __future__ import annotations

import csv
from pathlib import Path

FILE = Path(__file__).resolve().parent / "season_demand.csv"
BUILD = FILE.parents[1]


def read() -> list[dict]:
    with open(FILE, newline="") as f:
        return [{**r, "safety_stock": float(r["safety_stock"]), "weeks": [float(x) for x in r["weeks"].split()]} for r in csv.DictReader(f)]


def take(db: str | None = None) -> int:
    import duckdb
    con = duckdb.connect(db or str(BUILD / "data" / "caldera.duckdb"), read_only=True)
    rows = con.execute("""select d.version_id, v.from_period, d.plant_code, d.material_code, any_value(d.safety_stock) ss, list(d.demand order by d.week_id) w
                          from plan.plant_demand d join dims.ctl_version v using (version_id) where v.base_version is null or v.version_kind = 'latest_view'
                          group by all order by 1, 3, 4""").fetchall()
    with open(FILE, "w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["version_id", "from_period", "plant_code", "material_code", "safety_stock", "weeks"])
        for v, fp, pl, m, ss, w in rows:
            out.writerow([v, fp, pl, m, f"{ss:.3f}", " ".join(f"{x:.3f}".rstrip("0").rstrip(".") for x in w)])
    return len(rows)


if __name__ == "__main__":
    print(f"{take()} products taken into {FILE.name}")
