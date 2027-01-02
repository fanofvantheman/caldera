"""Finance's plan at its grain — account × material × period: volume, list price, what each kind of terms and of promotional
funding takes on its own basis, and the two revenues, each listed apart with the demand plan beneath, and no net price (caldera
ambiguity #462 (e), #476 (g)); cost of goods and margin where a planned unit cost per case is known.

Written once, called from two places:

- the run (`models/plan/finance_plan.py`) starts each fed cell at the demand plan valued and replays every figure on
  file, in the order typed;
- the face (`face/finance_live.py`) applies one figure to a person's working copy the moment it is typed.

Both go through `Grid.type` (a figure typed at a node, spread to the cells beneath it) and `Grid.put` (a value at the
grain), so what the grid shows before a save is what the run makes of it after. A figure typed above the grain is
spread at the moment of typing and kept as that spread: the parent is then the sum of its children, a later figure
anywhere beneath or above simply overwrites the cells it reaches, and the mix is fixed as it was when typed.

A volume typed over the demand plan is Finance's adjustment to it, kept as the difference from the demand plan at that
cell when it was typed: the total is the original plus the adjustment, so the figure reads as typed while the demand
plan stands and moves with it when it moves (`Grid.reads`; the measure's `kept` in the register). The cell carries the
adjustment as a figure of its own (`cases_adjustment`). A list price, a rate, an amount, and anything typed on a cell
nothing feeds, stands as typed; a volume typed holds the price and the rates, so their money moves with it, and the amounts as they are.

A version's actual periods — up to its from point — take nothing: given the from point (`actual_through`), the grid
writes no figure into one, whoever asks and at whatever node, so a figure typed above the grain reaches plan periods only.

The rules are a register, `plan.ref_grid_measure`, which both callers read from the warehouse and hand to the grid
(`rules_from`). The grid obeys its settings — how a figure reads at a total (`rollup`), how one typed at a total spreads
(`breakback`) and so which figures are typed — and keeps no copy of them. The formulas are not read from the register:
they are written below, in `_revalue`; the register says each in words.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Callable, Iterable

ROLLUPS = ("sum", "ratio")
BREAKBACKS = ("source_shape", "proportional", None)
NEGLIGIBLE = {"count": 0.5, "rate": 0.005, "share": 0.00005, "money": 0.005}    # half a case, half a cent, half a hundredth of a per cent: a figure that changes nothing

# what takes gross revenue to net, each a fact of its own basis (caldera ambiguity #462 (e), (i), (j), #476 (g)). Those that are a rate:
# the money → the rate typed, and what the rate is on — terms on the list price a share of gross revenue, promotional funding a figure a
# case, terms on what is invoiced a share of that; and what is nobody's to type, returns and claims, a share of gross revenue.
# Those that are an amount have no rate and are typed as the dollars
RATED = {"terms_on_list": ("terms_list_rate", "gross_sales"), "funding_per_case": ("funding_case", "cases"), "terms_on_invoice": ("terms_invoice_rate", "invoiced"),
         "returns_claims": ("returns_rate", "gross_sales")}
AMOUNTS = ("terms_as_amounts", "funding_amounts")
TAKEN = (*RATED, *AMOUNTS)
RATES = [x for x, _ in RATED.values()]
DEMAND = ["cases", "gross_sales", "terms_on_list", "funding_per_case", "invoiced", "terms_on_invoice", "terms_as_amounts", "funding_amounts", "returns_claims", "net_sales"]      # what a fed cell starts from: the demand plan's own
EDITED = ["volume", "list_price", "terms_list_rate", "funding_case", "terms_invoice_rate", "terms_as_amounts", "funding_amounts"]      # the measures a person types, each naming its last figure
COLUMNS = ["version_id", "account_code", "material_code", "period", "fiscal_year", "source",
           *[f"source_{c}" for c in DEMAND], "source_list_price", *[f"source_{x}" for x in RATES],
           "cases", "list_price", "gross_sales", "invoiced", *TAKEN, *RATES, "net_sales", "unit_cost", "cogs", "margin",
           *[f"{m}_edit_id" for m in EDITED], "cases_adjustment",
           "uc_material", "uc_labour", "uc_variable", "uc_fixed", "cogs_material", "cogs_labour", "cogs_variable", "cogs_fixed"]
# the planned unit cost's four components (DEC-20261115-04 point 4, DEC-20261116-02): each a figure per case, and its
# amount — volume × it — carried on the cell, so a node reads each per case as its amount ÷ volume, as a list price is gross revenue ÷ volume
COMPONENTS = {"uc_material": "cogs_material", "uc_labour": "cogs_labour", "uc_variable": "cogs_variable", "uc_fixed": "cogs_fixed"}
# the standard set on the business plan of the year, per case and as cost (volume × it), and the planned unit cost against
# it — each line of the variance per case and in money (DEC-20261116-02 points 1, 5): read from the models, carried on the
# cell like the four, so a node reads each per case as its amount ÷ volume and a typed volume moves the money
STANDARD = {"std_cost": "cogs_std", "std_material": "cogs_std_material", "std_labour": "cogs_std_labour", "std_variable": "cogs_std_variable",
            "std_fixed": "cogs_std_fixed"}
# material reads bill, price and usage, labour bill, mix, rate and efficiency, and the bill's two parts are one figure for
# the choice of bill (caldera ambiguity #367)
AGAINST = {"vs_material": "vsm_material", "vs_labour": "vsm_labour", "vs_mat_bill": "vsm_mat_bill", "vs_mat_price": "vsm_mat_price", "vs_mat_usage": "vsm_mat_usage",
           "vs_lab_bill": "vsm_lab_bill", "vs_lab_mix": "vsm_lab_mix", "vs_lab_rate": "vsm_lab_rate", "vs_lab_eff": "vsm_lab_eff", "vs_bill": "vsm_bill",
           "vs_var_oh": "vsm_var_oh", "vs_fixed_oh": "vsm_fixed_oh", "vs_total": "vsm_total"}
CARRIED = {**COMPONENTS, **STANDARD, **AGAINST}
COLUMNS += [c for kv in list(STANDARD.items()) + list(AGAINST.items()) for c in kv]


def cost_sql(planned: str, variance: str, where: str = "") -> str:
    """The figures per case a cell is made with, by version × material × period: the planned unit cost and its four, the
    standard and its four, and each line against it — one query for the run's grid and the face's."""
    return f"""select u.version_id, u.material_code, u.period, u.unit_cost, u.material_cost as uc_material, u.labour_cost as uc_labour,
                      u.variable_overhead as uc_variable, u.fixed_overhead as uc_fixed,
                      v.std_cost, v.std_material, v.std_labour, v.std_variable, v.std_fixed,
                      v.var_material as vs_material, v.var_labour as vs_labour, v.mat_bill as vs_mat_bill, v.mat_price as vs_mat_price, v.mat_usage as vs_mat_usage,
                      v.lab_bill as vs_lab_bill, v.lab_mix as vs_lab_mix, v.lab_rate as vs_lab_rate, v.lab_eff as vs_lab_eff, v.var_bill as vs_bill,
                      v.var_oh as vs_var_oh, v.fixed_oh as vs_fixed_oh, v.var_total as vs_total
               from {planned} u left join {variance} v using (version_id, material_code, period) where u.complete {where}"""


PER_CASE_KEYS = ["unit_cost", *CARRIED]

Key = tuple   # (version, account, material, period)
Rules = dict  # measure → its register row


def rules_from(rows: Iterable[dict], grid: str = "finance") -> Rules:
    """The register's rows for one grid, in order, keyed by measure — checked for settings the grid knows."""
    out = {r["measure"]: dict(r) for r in sorted((r for r in rows if r["grid"] == grid), key=lambda r: r["ord"])}
    for m, r in out.items():
        if r["rollup"] not in ROLLUPS or r["breakback"] not in BREAKBACKS:
            raise ValueError(f"{grid}.{m}: roll-up {r['rollup']!r} / spread {r['breakback']!r} is not one the calculation knows")
        if r["rollup"] == "ratio" and (r["rollup_num"] not in out or r["rollup_den"] not in out):
            raise ValueError(f"{grid}.{m}: a ratio of {r['rollup_num']} ÷ {r['rollup_den']}, which are not measures of the grid")
    if not out:
        raise ValueError(f"no measures registered for the {grid} grid")
    return out


def typed(rules: Rules) -> list[str]:
    """The measures a person types: those with a spread."""
    return [m for m, r in rules.items() if r["breakback"]]


def divided(cells: Iterable[dict], measure: str, rules: Rules) -> list[dict]:
    """The cells a ratio is read over. What was invoiced in an actual period is held gross and net, not by what took the one to
    the other (`undivided` carries the difference), so a rate is read over the cells that say it."""
    num = rules[measure]["rollup_num"]
    return [c for c in cells if num not in TAKEN or c.get("undivided") is None]


def aggregate(cells: Iterable[dict], measure: str, rules: Rules, source: bool = False) -> float | None:
    """A measure read at a node: the cells beneath it rolled up by the measure's registered rule."""
    r = rules[measure]
    cells = cells if isinstance(cells, list) else list(cells)
    if r["rollup"] == "sum":
        f = r["source_field" if source else "field"]
        if not f:
            return None
        vals = [c[f] for c in cells if c.get(f) is not None]
        return sum(vals) if vals else None
    cells = divided(cells, measure, rules)
    a, b = aggregate(cells, r["rollup_num"], rules, source), aggregate(cells, r["rollup_den"], rules, source)
    return a / b if a is not None and b not in (None, 0) else None


class Grid:
    """The cells of Finance's plan and the two operations on them. A copy shares its cells with the grid it was copied
    from until it writes one — a person's working copy costs only the cells they have changed."""

    def __init__(self, accounts_under: dict[str, set], materials_under: dict[str, set], source_of: Callable[[str, str], str],
                 fy_of: dict[str, int], rules: Rules, actual_through: dict[str, str] | None = None, standard: dict | None = None):
        self.accounts_under, self.materials_under, self.source_of, self.fy_of = accounts_under, materials_under, source_of, fy_of
        self.rules = rules
        self.standard = dict(standard or {})                            # (version, material, period) → the standard per case: its sum, or {unit_cost, the four}
        self.actual_through = dict(actual_through or {})                # version → its from point: the last actual period
        self.cells: dict[Key, dict] = {}
        self.by_period: dict[tuple, list[Key]] = defaultdict(list)    # (version, period) → its cells, for scope matching
        self._owned: set | None = None                                  # None: every cell is this grid's own

    # ---- building ----
    def start(self, key: Key, src: str, source: dict | None = None, **now) -> dict:
        """A cell. Fed: `source` is the demand plan valued (DEMAND) and the cell starts as it — none beneath it where the demand
        plan has nothing there. Built: no source. The planned unit
        cost per case comes from the cost of goods step's source — the planned unit cost (plan.planned_unit_cost) — none where it
        has none."""
        s = {c: (source or {}).get(c, 0.0) if src == "fed" else None for c in DEMAND}
        def over(x, y):
            return x / y if x is not None and y not in (None, 0) else None
        c = {"version_id": key[0], "account_code": key[1], "material_code": key[2], "period": key[3], "fiscal_year": self.fy_of.get(key[3]),
             "source": src, **{f"source_{c}": x for c, x in s.items()}, "source_list_price": over(s["gross_sales"], s["cases"]),
             **{f"source_{rate}": over(s[m], s[on]) for m, (rate, on) in RATED.items()},
             **s, "cases": s["cases"] if src == "fed" else 0.0, "list_price": over(s["gross_sales"], s["cases"]),
             **{rate: over(s[m], s[on]) for m, (rate, on) in RATED.items()},
             "unit_cost": None, "cogs": None, "margin": None, **{f"{m}_edit_id": None for m in EDITED}, "cases_adjustment": None,
             **{k: None for k in CARRIED}, **{k: None for k in CARRIED.values()}}
        std = self.standard.get((key[0], key[2], key[3]))
        c.update(std if isinstance(std, dict) else {"unit_cost": std})
        c.update(now)
        self.cells[key] = c
        if self._owned is None:
            self.by_period[(key[0], key[3])].append(key)
        else:                                                           # never append to a list the base still shares
            self.by_period[(key[0], key[3])] = self.by_period.get((key[0], key[3]), []) + [key]
            self._owned.add(key)
        self._revalue(c)
        return c

    def from_source(self, rows: Iterable[tuple]) -> "Grid":
        """The run's start: (version, account, material, period, then DEMAND) of the demand plan valued — every fed cell."""
        for v, a, m, p, *s in rows:
            if self.source_of(a, m) == "fed":
                self.start((v, a, m, p), "fed", {c: float(x or 0) for c, x in zip(DEMAND, s)})
        return self

    def from_plan(self, rows: Iterable[dict]) -> "Grid":
        """The face's start: Finance's plan as the last run left it, cell for cell."""
        for r in rows:
            key = (r["version_id"], r["account_code"], r["material_code"], r["period"])
            c = dict(r)
            self.cells[key] = c
            self.by_period[(key[0], key[3])].append(key)
        return self

    def copy(self) -> "Grid":
        g = Grid(self.accounts_under, self.materials_under, self.source_of, self.fy_of, self.rules, self.actual_through, self.standard)
        g.cells, g.by_period, g._owned = dict(self.cells), dict(self.by_period), set()
        return g

    # ---- the two operations ----
    def scope(self, version: str, customer: str, material: str, period: str) -> list[Key]:
        A, M = self.accounts_under.get(customer, ()), self.materials_under.get(material, ())
        return [k for k in self.by_period.get((version, period), ()) if k[1] in A and k[2] in M]

    def actual(self, version: str, period: str) -> bool:
        """An actual period of the version: at or before its from point. Nothing is written into one."""
        return period <= self.actual_through.get(version, "")

    def at_grain(self, customer: str, material: str) -> bool:
        return customer in self.accounts_under.get(customer, ()) and material in self.materials_under.get(material, ())

    def type(self, version: str, customer: str, material: str, period: str, measure: str, value: float, edit_id: str) -> list[tuple[Key, float]]:
        """A figure typed at a node: spread to every cell beneath it by the measure's breakback, and kept as that spread.
        At the grain, where nothing is yet, the cell is started — a built material, or a fed one the demand plan lacks.
        Returns the cells written and the value each now holds; none where the node has nothing in that period, and none in
        an actual period of the version."""
        if self.actual(version, period):
            return []
        if self.at_grain(customer, material) and (version, customer, material, period) not in self.cells:
            self.start((version, customer, material, period), self.source_of(customer, material))
        keys = self.scope(version, customer, material, period)
        values = self.breakback(keys, measure, value)
        for k, x in zip(keys, values):
            self.put(k, measure, x, edit_id)
        return list(zip(keys, values))

    def breakback(self, keys: list[Key], measure: str, value: float) -> list[float]:
        r = self.rules[measure]
        rule, f = r["breakback"], r["field"]
        cells = [self.cells[k] for k in keys]
        if not cells:
            return []
        if rule is None:
            raise ValueError(f"{measure} is not typed")
        if rule == "source_shape" or (rule == "proportional" and r["rollup"] == "sum"):
            # by the source's figures beneath (the cell's own where nothing feeds it), or proportionally — by the figures
            # standing now; evenly where they are all zero
            sf = r["source_field"] if rule == "source_shape" else None
            w = [max(((c[sf] if (sf and c["source"] == "fed") else c[f]) or 0.0), 0.0) for c in cells]
            W = sum(w)
            return [value * (wi / W if W > 0 else 1 / len(cells)) for wi in w]
        # proportional on a ratio: num ÷ den at the node, so den weighs each cell; one factor moves every figure beneath
        df = self.rules[r["rollup_den"]]["field"]
        priced = [c for c in cells if c[f] is not None]
        wd = sum(c[df] or 0.0 for c in priced)
        wn = sum((c[df] or 0.0) * c[f] for c in priced)
        k = value * wd / wn if wd > 0 and wn > 0 else None
        return [c[f] * k if (k is not None and c[f] is not None) else value for c in cells]

    def reads(self, key: Key, measure: str, value: float, then: float | None) -> float:
        """What a figure put at a cell reads now. A measure kept as a difference (the register's `kept`) was typed over the
        source as it stood then — `then` — and is the source as it stands now plus that difference: the total is the
        original plus the adjustment. Anything else reads as typed: a measure kept as typed, a cell nothing feeds, a figure
        with no source on record."""
        c, r = self.cells.get(key), self.rules[measure]
        if r.get("kept") != "difference" or then is None or c is None or c["source"] != "fed":
            return value
        return value + ((c[r["source_field"]] or 0.0) - then)

    def put(self, key: Key, measure: str, value: float, edit_id: str) -> dict:
        """A value at the grain: it stands, and the calculated measures follow."""
        c = self._own(key)
        c[self.rules[measure]["field"]] = value
        c[f"{measure}_edit_id"] = edit_id
        self._revalue(c)
        return c

    def replay(self, figures: Iterable[dict], on_record: dict[str, list[tuple]]) -> None:
        """Every figure on file, in the order typed. A figure whose spread is on record puts it, cell by cell — each cell
        (account, material, value, and the source there when it was typed), read as `reads` makes it now; one saved before
        spreads were recorded is spread now, by the same rule, its node's figure read the same way."""
        for e in figures:
            cells = on_record.get(e["edit_id"])
            if self.actual(e["version_id"], e["period"]):
                continue                                               # an actual period takes nothing, as when typed
            if cells:
                for a, m, x, *then in cells:
                    key = (e["version_id"], a, m, e["period"])
                    if key not in self.cells:                          # nothing feeds it now: started, as when it was typed
                        self.start(key, self.source_of(a, m))
                    self.put(key, e["measure"], self.reads(key, e["measure"], x, then[0] if then else None), e["edit_id"])
            else:
                value, then = e["value"], e.get("source_at_entry")
                if self.rules[e["measure"]].get("kept") == "difference" and then is not None:
                    fed = [self.cells[k] for k in self.scope(e["version_id"], e["scope_customer"], e["scope_material"], e["period"]) if self.cells[k]["source"] == "fed"]
                    value += (aggregate(fed, e["measure"], self.rules, source=True) or 0.0) - then      # what the source at the node has moved since
                self.type(e["version_id"], e["scope_customer"], e["scope_material"], e["period"], e["measure"], value, e["edit_id"])

    # ---- inside ----
    def _own(self, key: Key) -> dict:
        if self._owned is not None and key not in self._owned:
            self.cells[key] = dict(self.cells[key])
            self._owned.add(key)
        return self.cells[key]

    @staticmethod
    def _revalue(c: dict) -> None:
        """The formulas — written here, once; the register states each in words (formula_says). Gross revenue = volume × list price.
        Off it, in order: terms on the list price = gross revenue × their rate; promotional funding = volume × the figure a case; what is
        invoiced = gross revenue less those terms and the part of the funding taken on the invoice — the demand plan's own part, and all of it
        where nothing feeds the cell; terms on invoiced value = that × their rate; the amounts, as the demand plan has them or as typed;
        returns and claims = gross revenue × their share. Net revenue is what is left — except that a fed cell nothing has been typed on is exactly
        the demand plan valued, even where it has no cases. Cost of goods = volume × planned unit cost; each component's cost =
        volume × its figure per case; margin = net revenue − cost of goods. Finance's adjustment to the volume = the volume − the
        demand plan's, on a fed cell a volume has been typed on; none anywhere else."""
        if c["source"] == "fed" and all(c.get(f"{m}_edit_id") is None for m in EDITED):
            for f in DEMAND:
                c[f] = c[f"source_{f}"]
        else:
            g = c["gross_sales"] = c["cases"] * c["list_price"] if c["cases"] is not None and c["list_price"] is not None else None
            if g is None:
                c.update({x: None for x in (*RATED, "invoiced", "net_sales")})
            else:
                c["terms_on_list"] = g * (c["terms_list_rate"] or 0.0)
                c["funding_per_case"] = c["cases"] * (c["funding_case"] or 0.0)
                fed = c.get("source_funding_per_case") or 0.0
                on = (c["source_gross_sales"] - c["source_terms_on_list"] - c["source_invoiced"]) / fed if fed else 1.0
                c["invoiced"] = g - c["terms_on_list"] - c["funding_per_case"] * on
                c["terms_on_invoice"] = c["invoiced"] * (c["terms_invoice_rate"] or 0.0)
                c["returns_claims"] = g * (c["returns_rate"] or 0.0)
                c["net_sales"] = g - sum(c[x] or 0.0 for x in TAKEN)
        c["cases_adjustment"] = (c["cases"] - (c["source_cases"] or 0.0)
                                 if c["source"] == "fed" and c.get("volume_edit_id") is not None and c["cases"] is not None else None)
        std = c.get("unit_cost")
        c["cogs"] = c["cases"] * std if std is not None and c["cases"] is not None else None
        for per_case, amount in CARRIED.items():                       # each figure's money: volume × its figure per case
            x = c.get(per_case)
            c[amount] = c["cases"] * x if x is not None and c["cases"] is not None else None
        c["margin"] = c["net_sales"] - c["cogs"] if c["net_sales"] is not None and c["cogs"] is not None else None
