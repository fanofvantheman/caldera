"""What the build must be supplied, and the check of it before a run (ambiguity #296).

The build is the capability; the business's own rows — its organisation, plants, materials, bills, contracts, stores,
assumptions — and the file of arrivals a demonstration reads are supplied to it. Each thing the build reads from them is
named here with what it must hold, and checked over the files a run would load: the generated tables and every file the
face has placed in the landing since, the latest act standing as the models read it. Nothing is loaded first.

  required   the run would build something wrong, or fail part-way: the run stops and each is said
  expected   said, and the run goes on

    uv run python -m ingest.supplied [--root data/generated] [--landing data/landing]     # from build/; reads only

`ingest.pipeline` runs it before loading and stops on a required failure (`--no-check` passes it by)."""
from __future__ import annotations

import argparse
import csv
import re
from collections import defaultdict
from pathlib import Path

BUILD = Path(__file__).resolve().parents[1]
SOURCES = ("contract", "spot", "campaign")
ARRIVAL_KINDS = ("baseline", "adjustment", "service", "estimate", "order")


def _rows(root: Path, landing: Path, sub: str, name: str) -> list[dict]:
    """A table as a run would load it: the generated file, then each file placed since, in file order."""
    out: list[dict] = []
    for i, f in enumerate([root / sub / f"{name}.csv"] + sorted((landing / sub / name).glob("*.csv") if (landing / sub / name).is_dir() else [])):
        if f.exists():
            with f.open(newline="", encoding="utf-8") as fh:
                out += [{**r, "_file": f"{i:06d}{f.name}"} for r in csv.DictReader(fh)]
    return out


def _latest(rows: list[dict], key: tuple[str, ...], when: str) -> dict[tuple, dict]:
    """The latest act per key — by its own date, then the file and its order, as the models read a register."""
    out: dict = {}
    for n, r in enumerate(rows):
        k = tuple(r.get(x) or "" for x in key)
        o = (r.get(when) or "", r["_file"], n)
        if k not in out or o >= out[k][0]:
            out[k] = (o, r)
    return {k: v[1] for k, v in out.items()}


def the_day(R) -> str | None:
    """The day it is in the plan's world, as dims.the_day reads it (ambiguity #451 (a)): the latest row of the register of the
    day — the world's under any a showing places — as an ISO date; None where no row holds a date. Never the machine's."""
    import datetime as _dt
    rows = [r for r in R("reg_the_day", "plan") if (r.get("day") or "").strip()]
    if not rows:
        return None
    last = max(enumerate(rows), key=lambda x: ((x[1].get("set_on") or "") != "", x[1].get("set_on") or "", x[1]["_file"], x[0]))[1]
    try:
        return _dt.date.fromisoformat(last["day"].strip()).isoformat()
    except ValueError:
        return None


# what reads the machine's date, in a model or in the code of the face, the loader or the calculation (ambiguity #451 (c)):
# written apart so this file does not find itself
_CLOCK = (r"\bcurrent" + r"_date\b", r"\bcurrent" + r"_timestamp\b")
_CLOCK_PY = (r"date\.to" + r"day\(", r"\.to" + r"day\(\)", r"now\(\)\.da" + r"te\(\)", r"\.da" + r"te\(\)\.isoformat\(")


def clock_readers() -> list[str]:
    """Each place a model reads the machine's date, or the face, the loader or the calculation does: file and line."""
    out = []
    for f in sorted((BUILD / "models").rglob("*")):
        if f.suffix not in (".sql", ".py"):
            continue
        text = f.read_text(encoding="utf-8")
        text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S) if f.suffix == ".sql" else text
        for i, line in enumerate(text.splitlines(), 1):
            code = line.split("--")[0] if f.suffix == ".sql" else line.split("#")[0]
            if any(re.search(p, code, flags=re.I) for p in _CLOCK) or (f.suffix == ".py" and any(re.search(p, code) for p in _CLOCK_PY)):
                out.append(f"{f.relative_to(BUILD)}:{i}")
    for d in ("face", "ingest", "calc"):
        for f in sorted((BUILD / d).rglob("*.py")):
            for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                if any(re.search(p, line.split("#")[0]) for p in _CLOCK_PY):
                    out.append(f"{f.relative_to(BUILD)}:{i}")
    return out


def _bills(R) -> tuple[list[dict], list[dict]]:
    """The bills as dims.ref_bill and dims.ref_bom read them (ambiguity #392 (b), (d)): the ERP's arrived by the day it is,
    and the bills planning holds not succeeded and whose code the ERP does not hold; an ERP primary of a product whose
    anticipated primary stands reads as another bill of it until the match."""
    today = the_day(R) or ""
    key = lambda b: (b["plant_code"], b["parent_material"], b.get("bill_code") or "")
    erp = [b for b in R("ref_bill") if not (b.get("arrives_on") or "") or b["arrives_on"] <= today]
    held = {key(b) for b in erp}
    gone = {r["provisional_id"] for r in _latest(R("reg_provisional", "plan"), ("kind", "provisional_id", "successor_id", "plan_id"), "set_on").values()
            if r.get("kind") == "bill" and r.get("state") == "succeeded" and r.get("successor_id")}
    mine = [b for b in _latest(R("reg_bill", "plan"), ("plant_code", "parent_material", "bill_code"), "set_on").values()
            if (b.get("status") or "live") == "live" and key(b) not in held and "|".join(key(b)) not in gone]
    first = {(b["plant_code"], b["parent_material"]) for b in mine if b.get("is_primary") == "Y"}
    bills = [{**b, "state": "erp", "is_primary": "" if b.get("is_primary") == "Y" and key(b)[:2] in first else b.get("is_primary")} for b in erp] \
        + [{**b, "state": "anticipated"} for b in mine]
    acts = {b["act_id"] for b in mine}
    lines = [r for r in R("ref_bom") if key(r) in held] + [r for r in R("reg_bill_line", "plan") if r.get("act_id") in acts]
    return bills, lines


def _facts() -> list[str]:
    """The planning facts the build declares (models/dims/ref_fact.sql): the build's own list, not the business's."""
    return re.findall(r"^\s*\('([a-z_]+)',", (BUILD / "models" / "dims" / "ref_fact.sql").read_text(), flags=re.M)


def _fact_process() -> dict[str, str]:
    """The planning process that owns each fact (models/dims/ref_fact.sql): a role type of another process preparing a fact
    is that process's owner of it, not a second preparer (ambiguity #395 (a))."""
    return dict(re.findall(r"^\s*\('([a-z_]+)',\s*'(?:[^']|'')*',\s*'(?:calculated|standing|administrative)',\s*(?:NULL|'[^']*'),\s*\d+,\s*'([a-z_]+)'",
                           (BUILD / "models" / "dims" / "ref_fact.sql").read_text(), flags=re.M))


def _wholes() -> set[str]:
    """The facts whose members are facts (part_of, ambiguity #373 (e)): who answers for one is the organisation's to set, and
    may be nobody yet."""
    return set(re.findall(r"^\s*\('[a-z_]+',\s*'part_of',\s*NULL,\s*'([a-z_]+)'\)", (BUILD / "models" / "dims" / "ref_fact_relation.sql").read_text(), flags=re.M))


def _declared(model: str) -> list[str]:
    """The first column of a build-declared list of rows (models/dims/<model>.sql): the build's own list, not the business's."""
    return re.findall(r"^\s*\('([a-z_]+)',", (BUILD / "models" / "dims" / f"{model}.sql").read_text(), flags=re.M)


CUT_ATTRIBUTES = ("brand", "priority", "customer_class", "product_class", "margin_per_unit")      # what the default cut can read (face/gaps.py)


def check(root: Path, landing: Path, arrivals: Path | None = None) -> list[dict]:
    """Every statement checked: [{what, level, ok, says}]."""
    R = lambda name, sub="reference": _rows(root, landing, sub, name)
    out: list[dict] = []

    def say(what: str, level: str, bad: list[str], good: str) -> None:
        out.append({"what": what, "level": level, "ok": not bad, "says": "; ".join(bad[:8]) + (f" and {len(bad) - 8} more" if len(bad) > 8 else "") if bad else good})

    # ── the day it is (ambiguity #451 (c)): supplied, and read from nowhere else ────────────────────────────────────────
    day = the_day(R)
    say("a day is supplied — the day the plan's world stands at", "required", [] if day else ["no row of the register of the day holds a date"],
        f"{day}")
    say("nothing reads the machine's date for a day of the plan's world", "required", clock_readers(),
        "no model reads it, and the face, the loader and the calculation read the day through its one function")

    # ── the organisation (DEC-20261208-01): facts, role types, roles, people ────────────────────────────────────────────
    types = {k[0]: r for k, r in _latest(R("reg_role_type", "plan"), ("type_code",), "set_on").items() if (r.get("cardinality") or "") != "deleted"}
    ents = [r for r in _latest(R("reg_planning_entitlement", "plan"), ("fact", "type_code"), "set_on").values() if r.get("level") == "prepare"]
    prep, elsewhere = defaultdict(list), defaultdict(list)
    owned_by = _fact_process()
    for e in ents:
        tp = (types.get(e["type_code"]) or {}).get("process") or "ibp"
        if tp == owned_by.get(e["fact"], tp):
            prep[e["fact"]].append(e["type_code"])
        else:                                   # a type of another process owns the fact there (ambiguity #395 (a)): not a second preparer
            elsewhere[(e["fact"], tp)].append(e["type_code"])
    facts, wholes = _facts(), _wholes()
    say("every planning fact has exactly one preparing role type", "required",
        [f"{f}: {'none' if not prep.get(f) else ', '.join(sorted(prep[f]))}" for f in facts if len(prep.get(f, [])) > 1 or (not prep.get(f) and f not in wholes)],
        f"{len(facts)} facts, each prepared by one type")
    say("a fact has one owner in each other planning process", "required",
        [f"{f} in {p}: {', '.join(sorted(ts))}" for (f, p), ts in sorted(elsewhere.items()) if len(ts) > 1],
        f"{len(elsewhere)} facts owned in a second process, each by one type")
    say("every role type an entitlement names exists", "required",
        sorted({f"{e['fact']} names {e['type_code']}" for e in ents if e["type_code"] not in types}), f"{len(ents)} entitlements, every type known")
    roles = {k[0]: r for k, r in _latest(R("reg_planning_role", "plan"), ("role_no",), "set_on").items() if (r.get("status") or "live") == "live"}
    say("every role names a role type", "required", sorted(f"{n} names {r['type_code']}" for n, r in roles.items() if r["type_code"] not in types),
        f"{len(roles)} roles")
    asg = [r for r in _latest(R("reg_planning_assignment", "plan"), ("person", "role_no"), "set_on").values() if not r.get("valid_to")]
    say("every assignment names a role", "required", sorted({f"{a['person']} to {a['role_no']}" for a in asg if a["role_no"] not in roles}), f"{len(asg)} assignments")
    staffed = {roles[a["role_no"]]["type_code"] for a in asg if a["role_no"] in roles}
    say("every fact's preparing type is held by someone", "expected",
        sorted(f"{f}: {t}" for f in facts for t in prep.get(f, []) if t not in staffed), "each preparing type has a role someone holds")

    # ── the network and the materials ───────────────────────────────────────────────────────────────────────────────────
    nodes = {r["node_code"]: r for r in R("dim_node")}
    plants = {c for c, r in nodes.items() if r.get("node_kind") == "plant"}
    say("at least one plant", "required", [] if plants else ["no node of kind plant"], f"{len(plants)} plants")
    # the lanes between the plants and the freight rate each opens with (ambiguity #375 (c)): the business's rows
    plane = R("ref_plant_lane")
    say("each lane between the plants names two plants", "required",
        [f"{r.get('from_plant')} to {r.get('to_plant')}" for r in plane if r.get("from_plant") not in plants or r.get("to_plant") not in plants or r.get("from_plant") == r.get("to_plant")],
        f"{len(plane)} lanes between the plants")
    rated = {(r.get("from_plant"), r.get("to_plant")) for r in R("reg_freight_rate", "plan")}
    say("each lane between the plants has a freight rate", "expected",
        [f"{r['from_plant']} to {r['to_plant']}" for r in plane if (r.get("from_plant"), r.get("to_plant")) not in rated],
        "every lane has a rate a pallet")
    inputs = {r["material_code"]: r for r in R("dim_input_material")}
    key = {c for c, r in inputs.items() if (r.get("key_material") or "") == "Y"}
    buy = R("ref_key_material_buying")
    sold = {r["material_code"]: r for r in R("dim_material")}          # a finished good bought in is a bought material where it is received (ambiguity #474)
    say("how each key material is bought names an input, a plant and a known source", "required",
        [f"{r['input_code']} at {r['plant_code']}" for r in buy if r["input_code"] not in {**inputs, **sold} or r["plant_code"] not in plants or (r.get("source") or "") not in SOURCES],
        f"{len(buy)} rows")
    say("every material declares a useful life — a number of periods, 0 or unlimited", "required",
        sorted(c for c, r in inputs.items() if not ((r.get("useful_life") or "").strip().lower() == "unlimited"
                                                    or (r.get("useful_life") or "").strip().replace(".", "", 1).isdigit())), f"{len(inputs)} materials")
    # a finished good's life, as a material's (ambiguity #384 (c)): on the product, days, 0 or unlimited
    products = R("dim_product")
    say("every finished good declares a useful life — a number of days, 0 or unlimited", "required",
        sorted(r["product_code"] for r in products if not ((r.get("useful_life") or "").strip().lower() == "unlimited"
                                                         or (r.get("useful_life") or "").strip().replace(".", "", 1).isdigit())), f"{len(products)} products")
    making = R("ref_making_bill")
    say("every bill that makes an intermediate takes and makes a material, with a yield above zero", "required",
        sorted(b["bill_code"] for b in making if b["input_code"] not in inputs or b["output_code"] not in inputs or not float(b.get("yield_pct") or 0) > 0),
        f"{len(making)} making bills")
    stored = {r["item_code"]: r for r in R("ref_input_storage")}
    bills, bom = _bills(R)
    held = {(b["component_material"], b["plant_code"]) for b in bom if b["component_material"] in key}
    say("every key material held has its storage", "required", sorted({i for i, _ in held if i not in stored}), f"{len({i for i, _ in held})} key materials stored")
    cap = {(r["node_code"], r["storage_class"]) for r in R("ref_storage_capacity")}
    say("every store class a stored input takes is declared at the plants that hold it", "expected",
        sorted({f"{stored[i]['storage_class']} at {pl} for {i}" for i, pl in held if i in stored and (pl, stored[i]["storage_class"]) not in cap}), "every class declared")

    # ── the bills (ambiguity #289, #293) ───────────────────────────────────────────────────────────────────────────────
    std = defaultdict(int)
    for b in bills:
        std[(b["plant_code"], b["parent_material"])] += (b.get("is_primary") == "Y")
    routed = {(r["material_code"], r["plant_code"]) for r in R("ref_route")}
    lines = {(b["plant_code"], b["parent_material"], b.get("bill_code") or "") for b in bom}
    say("every product at a plant it is made at has exactly one primary bill", "required",
        sorted(f"{m} at {pl}: {std.get((pl, m), 0)}" for m, pl in routed if std.get((pl, m), 0) != 1), f"{len(routed)} products at their plants")
    say("every bill has lines", "required",                  # approval stops nothing (ambiguity #390, #392 (h))
        sorted(f"{b['parent_material']} at {b['plant_code']} on {b['bill_code']}" for b in bills
               if (b["plant_code"], b["parent_material"], b["bill_code"]) not in lines),
        f"{len(bills)} bills, {sum(1 for b in bills if b.get('state') == 'anticipated')} not yet in the ERP")

    # ── the contracts and the assumptions (ambiguity #286, #294) ───────────────────────────────────────────────────────
    contracts = [r for r in _latest(R("reg_supply_contract", "plan"), ("contract_code",), "set_on").values() if (r.get("status") or "live") == "live"]
    codes = {r["assumption_code"] for r in R("reg_assumption")}
    seasonal = [c for c in contracts if c.get("kind") == "seasonal"]
    # a crop contract's elements and the varieties they name (ambiguity #299, #304)
    elements = [e for e in _latest(R("reg_contract_element", "plan"), ("element_code",), "set_on").values() if (e.get("status") or "live") == "live"]
    known_v = {v["variety"]: v for v in R("ref_variety")}
    seasonal_codes = {c["contract_code"] for c in seasonal}
    say("every element names a seasonal contract, a plant and an area above zero", "required",
        sorted(f"{e['element_code']}" for e in elements if e["contract_code"] not in seasonal_codes or e.get("plant_code") not in plants or not float(e.get("area") or 0) > 0),
        f"{len(elements)} elements")
    say("every element's variety is known, and of its contract's crop", "expected",
        sorted(f"{e['element_code']}: {e.get('variety')}" for e in elements if e.get("variety") and (e["variety"] not in known_v or known_v[e["variety"]]["material_code"]
               != next((c["input_code"] for c in seasonal if c["contract_code"] == e["contract_code"]), None))), "each variety of its crop")
    say("every element names its growing region", "expected", [e["element_code"] for e in elements if not e.get("region")], "each names its region")
    # the sources of supply, the open orders and the opening's age (ambiguity #298, #303)
    typed_on = [c for c in contracts if c.get("kind") in ("continuous", "market")]
    say("every source of supply has a known state", "required",
        [f"{c['contract_code']}: {c.get('state')!r}" for c in contracts if (c.get("state") or "agreed") not in ("agreed", "anticipated", "market")], f"{len(contracts)} sources")
    say("every source a quantity is planned against has a lead time", "expected",
        [c["contract_code"] for c in typed_on if (c.get("lead_periods") or "") == ""], f"{len(typed_on)} sources planned against")
    say("every key material held has an open-market source", "expected",
        sorted({i for i, _ in held} - {c["input_code"] for c in contracts if c.get("kind") == "market"}), "one each; with none, the balance gives one at the price in force")
    # which of a source's attributes the ERP holds and which planning keeps (ambiguity #329 (a), #334 (a)): every one declared, once
    holder = [r for r in R("ref_attribute_holder") if r.get("kind") == "source"]
    keep = {"contract_code", "status", "set_by", "set_on", "state", "matched_to", "arrives_on", "scope", "request_ref", "yield_assumption", "source_file", "file_row_number", "_file"}
    attrs = ({k for c in contracts for k in c} - keep) | {"plants"}
    seen = defaultdict(set)
    for r in holder:
        seen[r["attribute"]].add(r.get("held_by"))
    say("every attribute of a source is declared the ERP's or planning's, once", "required",
        sorted(a for a in attrs if len(seen.get(a, set())) != 1 or not seen[a] <= {"erp", "planning"}), f"{len(attrs)} attributes declared")
    std = {r.get("setting") for r in R("ref_supplier_standard") if (r.get("value") or "") != ""}
    say("the business declares in full's tolerance and the level a supplier is expected to reach", "required",
        sorted({"in_full_tolerance_pct", "expected_level_pct"} - std), "both declared")
    # ── a gap: the classes the cut runs through, its order, the limits by fact, the cover (ambiguity #343 (b)-(e), #383) ───
    classes = ("A", "B", "C", "D")
    ccls = {r["account_code"]: r.get("customer_class") for r in R("ref_customer_class")}
    say("every customer has a class, A to D", "required",
        sorted(a["account_code"] for a in R("dim_account") if ccls.get(a["account_code"]) not in classes), f"{len(ccls)} customers classed")
    pcls = {r["material_code"]: r.get("product_class") for r in R("ref_product_class")}
    say("every product has a class, A to D", "required",
        sorted(m["material_code"] for m in R("dim_material") if pcls.get(m["material_code"]) not in classes), f"{len(pcls)} products classed")
    cut = R("ref_cut_order")
    say("the order of the cut names attributes the cut reads, each once", "required",
        [c.get("attribute") or "" for c in cut if c.get("attribute") not in CUT_ATTRIBUTES] + (["nothing declared"] if not cut else [])
        + sorted({c["attribute"] for c in cut if sum(1 for x in cut if x.get("attribute") == c.get("attribute")) > 1}), f"{len(cut)} steps")
    lim = {r["fact"]: r for r in R("ref_delegation_limit")}
    def _n(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return None
    # the facts a gap is judged on (ambiguity #383 (e)): every fact for consumption a kind of gap is worked as (#407 (d)), and every fact a response to
    # a gap commits money in — read from the build's registers (models/dims/ref_fact.sql, ref_response.sql)
    dims_dir = BUILD / "models" / "dims"
    # finished stock passing its life (#384 (e)) is an outcome with a kind of its own that no object of the graph judges: no
    # limits until the world supplies them, so it is not asked for any
    from calc.gaps import KINDS
    judged = sorted(set(f for f, k in re.findall(r"^\s*\('([a-z_]+)',\s*'consumption',\s*(?:NULL|'[^']*'),\s*(?:NULL|'[^']*'),\s*'[a-z_]+',\s*'([a-z_]+)',", (dims_dir / "ref_fact.sql").read_text(), flags=re.M) if k in KINDS)
                    | set(re.findall(r",\s*\d+,\s*'([a-z_]+)'\)", (dims_dir / "ref_response.sql").read_text())))
    say("every fact a gap is judged on has its limits, its review's above its owner's", "required",
        [f for f in judged if f not in lim or _n(lim[f].get("owner_up_to")) is None or _n(lim[f].get("review_up_to")) is None
         or _n(lim[f]["review_up_to"]) < _n(lim[f]["owner_up_to"])], f"{len(lim)} facts with limits")
    cov = {(r["input_code"], r["plant_code"]) for r in R("ref_cover_held") if _n(r.get("periods_of_use")) is not None}
    say("every key material held declares the cover above which it is held above cover", "expected",
        sorted(f"{i} at {pl}" for i, pl in {(r["input_code"], r["plant_code"]) for r in buy} - cov
               if i not in {b["output_code"] for b in making}), f"{len(cov)} declared")          # what a crop is made into for the year may declare none (ambiguity #470)
    codes_src = {c["contract_code"] for c in contracts}
    orders = R("ref_open_order")
    say("every open order names a key material at a plant and a source on file", "expected",
        sorted({f"{o['order_no']}: {o['input_code']} at {o['plant_code']} from {o.get('source_code') or 'none'}" for o in orders
                if (o["input_code"], o["plant_code"]) not in held | {(r["input_code"], r["plant_code"]) for r in buy if r["input_code"] in sold} or (o.get("source_code") and o["source_code"] not in codes_src)}), f"{len({o['order_no'] for o in orders})} orders")

    # ── the file of arrivals a demonstration reads ─────────────────────────────────────────────────────────────────────
    if arrivals and arrivals.exists():
        import yaml
        d = yaml.safe_load(arrivals.read_text(encoding="utf-8")) or {}
        regions = {e.get("region") for e in elements}
        bad = []
        for a in d.get("arrivals") or []:
            ch = (a or {}).get("change") or {}
            if ch.get("kind") not in ARRIVAL_KINDS:
                bad.append(f"{a.get('key')}: kind {ch.get('kind')!r}")
            elif ch.get("kind") == "estimate" and ch.get("region") not in regions:
                bad.append(f"{a.get('key')}: no element is grown in {ch.get('region')!r}")
        say(f"every arrival in {arrivals.name} is of a known kind", "expected", bad, f"{len(d.get('arrivals') or [])} arrivals")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="data/generated")
    ap.add_argument("--landing", default="data/landing")
    a = ap.parse_args(argv)
    return report(Path(a.root), Path(a.landing))


def report(root: Path, landing: Path) -> int:
    """Each statement said; 1 where a required one fails."""
    from ingest import showing
    arrivals = showing.story_path(BUILD)                 # the story in force: the showing's, else the one the face was given
    res = check(root, landing, arrivals)
    for r in res:
        print(f"{'ok  ' if r['ok'] else ('FAIL' if r['level'] == 'required' else 'note')}  {r['what']} — {r['says']}")
    failing = [r for r in res if not r["ok"] and r["level"] == "required"]
    print(f"supplied: {len(res) - len(failing)} of {len(res)} hold" + (f"; {len(failing)} required failing — the run stops" if failing else ""))
    return 1 if failing else 0


if __name__ == "__main__":
    raise SystemExit(main())
