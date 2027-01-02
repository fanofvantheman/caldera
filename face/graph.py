"""The planning graph: the same plan read as a graph — flows, balances and the assumptions they are made from, joined by
what passes between them. A second way into the work the pages already do; nothing is calculated here.

The first build is one slice, for the key raw materials, each one stock position across the network — all of them, or one chosen in the graph: production quantities → material requirements →
the material balance, with the production assumptions and the bill on the way in and the opening balance and the
material's assumptions on the balance. The graph is declared below (NODES, LINKS); every figure is read from the model
that already holds it. The lenses choose what each node shows; they act in the page, on figures sent once.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

import json

from chassis.warehouse import Busy, q

from . import reads

# ---- the graph, declared: a node's kind is its shape — a flow (circle) and a balance (hexagon) hold a series by period;
# an assumption (square) holds values that are not a series over the horizon. x, y are its centre on a 1000 × 500 page.
NODES = [
    {"key": "production", "kind": "flow", "label": "Production quantities", "x": 130, "y": 260},
    {"key": "balance", "kind": "balance", "label": "Material balance", "x": 740, "y": 260},
    {"key": "prod_assumptions", "kind": "assumption", "label": "Production assumptions", "x": 330, "y": 90},
    {"key": "bom", "kind": "assumption", "label": "Bills of materials", "x": 380, "y": 430},
    {"key": "opening", "kind": "assumption", "label": "Opening balance", "x": 640, "y": 70},
    {"key": "material_assumptions", "kind": "assumption", "label": "Material assumptions", "x": 880, "y": 80},
    # illustrative — before production and after the balance, to give the ribbon a distance to move over. They hold no
    # figure and open nothing (`ghost`); each says "illustrative" on the graph.
    {"key": "g_market", "kind": "assumption", "label": "Market assumptions", "x": -1180, "y": 80, "ghost": True},
    # innovation: the pipeline of launches and what it is planned on, feeding the demand plan from below the main line
    {"key": "g_launch", "kind": "assumption", "label": "Launch assumptions", "x": -1650, "y": 80, "ghost": True},
    {"key": "g_pipeline", "kind": "flow", "label": "Innovation pipeline", "x": -1390, "y": 80, "ghost": True},
    # what demand is built from, read from the plan's own demand layers: the fitted baseline, and what promotions add to it
    {"key": "g_base", "kind": "flow", "label": "Statistical baseline", "x": -1390, "y": 260, "ghost": True, "live": "baseline"},
    {"key": "g_promo", "kind": "flow", "label": "Trade promotions", "x": -1180, "y": 420, "ghost": True, "live": "promos"},
    {"key": "g_demand", "kind": "flow", "label": "Demand", "x": -1010, "y": 260, "ghost": True, "live": "demand"},
    # a review: the point in the flow at which what feeds it is taken as agreed — a fourth kind, drawn as a diamond
    # the review hangs off demand and stands between nothing: one object, a process — its pack, its meeting, its outcomes inside it
    {"key": "g_review", "kind": "review", "label": "Demand Review", "x": -820, "y": 80, "ghost": True},
    # distribution, as three concepts: demand (the review), the policies, and the inventory held across the network. The
    # inventory is one balance stacked by location (`live`: which reading); the policies one square stacked by policy
    # (`pal`: what they come to; `pals`: the list behind each layer). Logistics is not drawn yet.
    {"key": "g_policy", "kind": "assumption", "label": "Stock policies", "x": -440, "y": 430, "ghost": True, "pal": "policy",
     "pals": {"Service levels": "service", "Demand variability": "variability", "Replenishment cycle": "cycle"}},
    # what turns demand into money: the price lists and the terms and rebates, shown under Financial only. One square stacked by its
    # parts; in total it says what the plan's demand comes to, gross to net
    {"key": "g_pricing", "kind": "assumption", "label": "Pricing and rebates", "x": -1010, "y": 430, "ghost": True, "pal": "pricing",
     "pals": {"Price lists": "prices", "Terms and rebates": "terms"}, "basis": "fin"},
    {"key": "g_routing", "kind": "assumption", "label": "Routings", "x": -820, "y": 430, "ghost": True, "pal": "serving"},
    {"key": "g_drp", "kind": "flow", "label": "DRP", "x": -630, "y": 260, "ghost": True, "live": "replen"},
    # the distribution plan: a branch off DRP that ends there. DRP says what has to move; this says whether each location
    # has the resources to move it — six resources in the one object, read by the tightest, never averaged together
    {"key": "g_dist", "kind": "flow", "label": "Local Logistics", "x": -470, "y": 75, "ghost": True, "live": "distplan"},
    {"key": "g_goods", "kind": "balance", "label": "Inventory", "x": -250, "y": 260, "ghost": True, "live": "network"},
    # storage: what is held, in pallets, against the space there is — by location, the storage class within it. Read from the plan's storage load (`store`:
    # which pallets); it does not open like the first slice's objects
    {"key": "storage", "kind": "balance", "label": "Storage", "x": -250, "y": 80, "ghost": True, "store": "all"},
    # the material master: one object for what is kept about each item. Storage draws on two of its attributes — what a
    # pallet holds and the storage class — and the object says so; a single attribute is not an object of its own
    {"key": "pallet", "kind": "assumption", "label": "Material master", "x": -10, "y": 70, "ghost": True, "pal": "all", "shared": True},      # `shared`: reference content many objects draw on — not on the graph, shown beside an object that draws on it when that object is opened
    # `basis`: the one measurement basis an object belongs to — under the other it is not shown, nor its connections.
    # Presentation only.
    {"key": "g_receipts", "kind": "flow", "label": "Purchase receipts", "x": 1150, "y": 260, "ghost": True},
    {"key": "g_supplier", "kind": "assumption", "label": "Supplier terms", "x": 1000, "y": 440, "ghost": True},
    {"key": "g_payables", "kind": "balance", "label": "Trade payables", "x": 1560, "y": 260, "ghost": True, "basis": "fin"},
    {"key": "g_payment", "kind": "assumption", "label": "Payment terms", "x": 1570, "y": 90, "ghost": True, "basis": "fin"},
    {"key": "g_cash", "kind": "flow", "label": "Cash paid", "x": 1970, "y": 260, "ghost": True, "basis": "fin"},
]
# a connection: from, to, and — where it is named — the key and label of what passes along it. What passes shows
# no figure on the graph: it has a name, and a click opens it like a node. `on` hangs an assumption on a connection (at that x
# along it) and not on a node
LINKS = [
    {"key": "requirements", "from": "production", "to": "balance", "label": "Material requirements"},
    {"from": "prod_assumptions", "on": "requirements", "at": 330},
    {"from": "bom", "on": "requirements", "at": 380},
    {"from": "opening", "to": "balance"},
    {"from": "material_assumptions", "to": "balance"},
    {"from": "g_base", "to": "g_demand"}, {"from": "g_base", "to": "g_promo"}, {"from": "g_promo", "to": "g_demand"}, {"from": "g_market", "to": "g_demand"}, {"from": "g_launch", "to": "g_pipeline"}, {"from": "g_pipeline", "to": "g_demand"},
    {"from": "g_pricing", "to": "g_demand"}, {"from": "g_demand", "to": "g_review"}, {"ck": "c_dem_drp", "from": "g_demand", "to": "g_drp"}, {"ck": "c_drp_inv", "from": "g_drp", "to": "g_goods"}, {"from": "g_drp", "to": "g_dist"},
    {"from": "g_policy", "on": "c_drp_inv", "at": -440}, {"from": "g_routing", "on": "c_dem_drp", "at": -820}, {"from": "g_goods", "to": "production"},
    {"from": "g_goods", "to": "storage"}, {"from": "pallet", "to": "storage", "label": "what a pallet holds, storage class"}, {"from": "pallet", "to": "g_dist", "label": "what a pallet holds"},      # the raw materials of the material balance are in it too: not drawn, it would cross the whole slice
    {"from": "balance", "to": "g_receipts"}, {"from": "g_supplier", "to": "g_receipts"}, {"from": "g_receipts", "to": "g_payables"},
    {"from": "g_payment", "to": "g_payables"}, {"from": "g_payables", "to": "g_cash"},
]
# the parts of the plan, for finding one's way along the ribbon: a name and the objects that make it up. Where a part
# stands is the middle of its objects, so nothing here is a position; one whose objects are not shown is not named
PROCESSES = [
    {"label": "Innovation", "of": ["g_launch", "g_pipeline"]},
    {"label": "Demand", "of": ["g_base", "g_promo", "g_demand", "g_market", "g_pricing", "g_review"]},
    {"label": "Distribution", "of": ["g_routing", "g_drp", "g_dist", "g_policy", "g_goods", "storage"]},
    {"label": "Supply", "of": ["production", "prod_assumptions", "bom"]},
    {"label": "Materials", "of": ["balance", "opening", "material_assumptions", "g_receipts", "g_supplier"]},
    {"label": "Financial", "of": ["g_payables", "g_payment", "g_cash"]},
]
# the facts an object includes (ambiguity #368): an object on the graph includes one or more facts of the plan, named here
# by the object as a screen names the facts it works on (face/__init__.py). A fact is included in one object: where
# another object shows it, that is a use (dims.ref_fact_relation), not a second place. What passes along a named
# connection is an object for this. Placed so far for Supply and Materials, in the order the facts are numbered along
# the graph (ambiguity #354) — an object includes a fact whether or not its figures are on it yet. An object not named
# here includes none yet, and says so when it is opened: most of the graph, so not refused. A review is a process.
# Production assumptions is one: the usage against the bill it shows is no fact of the register, and the labour facts are
# worked into the overhead forecast alone, so no line from it could stand on them (ambiguity #370 (e)).
# Only worked-from is a line (ambiguity #370): the lines drawn (LINKS) and what the facts are worked from must agree
# wherever both ends of a line include facts — `lines_wrong` says where they do not, and the graph is refused.
INCLUDES = {
    "production": ("production_quantities", "lost_sales_production"),
    "bom": ("bills_of_materials",),
    "requirements": ("raw_material_requirements", "planned_requirement"),      # both pass along the Material requirements connection (#387 (c))
    "balance": ("purchases_under_contract", "purchases_open_market", "material_transfers", "transfer_freight", "supply_allocation",
                "lost_sales_material", "excess_material_write_off", "stock_above_cover"),
    "material_assumptions": ("purchase_prices", "supply_contracts", "expected_supply", "material_write_offs", "freight_rates"),
    "g_pricing": ("sales_prices", "terms_on_list", "terms_on_invoice", "terms_as_amounts"),
    "g_promo": ("promo_volume", "promo_funding_per_case", "promo_funding_amounts"),
}
# what may be done from a node: asked for by a right-click on it, then guided step by step. `fence` and `uplift` are
# the values the guide opens on — the time fence is an assumption not yet declared anywhere, so a stand-in.
# `plain` — an action with nothing to choose: it acts on what is declared and says what it did. "*" is the graph itself.
# The distribution plan's resources: what drives each, the rate that turns movement into a requirement, and the unit it is
# planned in. Illustrative — declared here until the plan holds them as assumptions of its own. `i`/`o` are pallets in
# and out in a week, `c` the cases out.
DIST_RES = [("Receiving", "hours", lambda i, o, c: i * 0.10), ("Picking and packing", "hours", lambda i, o, c: c / 250.0), ("Dispatch", "hours", lambda i, o, c: o * 0.08),
            ("Material handling", "forklift hours", lambda i, o, c: (i + o) * 0.12), ("Labour", "hours", lambda i, o, c: (i * 0.10 + c / 250.0 + o * 0.08) / 0.85), ("Delivery", "loads", lambda i, o, c: o / 22.0)]
# what each location can do in a week, in the order of DIST_RES
DIST_CAP = {"ADL": (30, 160, 24, 60, 228, 10), "BNE": (30, 170, 24, 60, 266, 14), "MEL": (60, 360, 50, 120, 494, 26), "SYD": (60, 340, 50, 120, 494, 24),
            "ECH": (120, 680, 100, 240, 950, 50), "LOX": (60, 420, 50, 120, 570, 26)}
# "Balance the plan" for every material at once went with the gaps (ambiguity #343 (m)): buying is offered from a gap, for that gap
ACTIONS = [{"key": "propose_purchases", "label": "Propose purchases", "on": ["balance"], "fence": 2, "uplift": 5}]
SOURCE_SAYS = {"contract": "bought on contract", "spot": "bought spot", "campaign": "taken in over the campaign"}

PAGE = """<style>
.shell{display:block}.shell>aside.side{display:none}
g.unerp rect{fill:var(--panel,#fff);stroke:var(--ink);stroke-width:1.2;stroke-dasharray:2.4 1.6}foreignObject.againat{overflow:visible}.againbox{display:flex;align-items:center;justify-content:center;width:22px;height:22px}.againbox .again{margin:0}
.pg-side[hidden],.pg-crumb[hidden],.pg-tol[hidden]{display:none}

.pg-below[hidden],.pg-menu[hidden]{display:none}
.pg-below{margin-top:1rem;padding:.9rem 1.1rem;overflow-x:auto}.pg-below h3{margin:0 0 .5rem;font-family:var(--serif)}
.pg-below table{border-collapse:collapse;font-size:.78rem;width:100%}
.pg-below th,.pg-below td{padding:.22rem .45rem;border-bottom:1px solid var(--rule);text-align:right;white-space:nowrap}
.pg-below th:first-child,.pg-below td:first-child{text-align:left;position:sticky;left:0;background:var(--panel)}
.pg-below .fenced{color:var(--faint)}.pg-below tr.new td{font-weight:600;background:var(--soft)}.pg-below tr.new td:first-child{background:var(--soft)}
.pg-below tr[data-focus]{cursor:pointer}
.pg-menu{position:absolute;z-index:20;background:var(--panel);border:1px solid var(--ink);border-radius:var(--radius-s);box-shadow:var(--shadow);min-width:11rem;padding:.25rem}
.pg-menu button{display:block;width:100%;text-align:left;border:0;background:none;font:inherit;font-size:.85rem;padding:.4rem .6rem;cursor:pointer;border-radius:6px;color:var(--ink)}
.pg-menu button:hover{background:var(--hover)}
.pg-menu .mh{font-size:.66rem;letter-spacing:.09em;text-transform:uppercase;color:var(--muted);margin:.35rem .6rem .15rem}.pg-menu button small{display:block;color:var(--muted);font-size:.74rem;font-weight:400}
.pg-menu button.cur{font-weight:600}.pg-menu button.rs{border-top:1px solid var(--line,#ddd);border-radius:0 0 6px 6px;margin-top:.25rem;color:var(--muted)}
.pg-guide .step{font-size:.7rem;letter-spacing:.07em;text-transform:uppercase;color:var(--muted)}
.pg-guide p{font-size:.88rem;margin:.5rem 0}.pg-guide label{display:block;font-size:.88rem;margin:.35rem 0}
.pg-guide input[type=number]{width:3.6rem;text-align:right;font:inherit;padding:.2rem .35rem;border:1px solid var(--rule);border-radius:6px}
.pg-guide select{font:inherit;font-size:.85rem;padding:.2rem .35rem;border:1px solid var(--rule);border-radius:6px;max-width:100%}
.pg-guide .go{margin-top:.9rem;display:flex;gap:.5rem}
.pg-guide .go button{font:inherit;font-size:.85rem;padding:.35rem .8rem;border-radius:var(--radius-s);border:1px solid var(--ink);background:var(--panel);color:var(--ink);cursor:pointer}
.pg-guide .go button.main{background:var(--ink);color:var(--paper)}
.pg-wrap.alone{grid-template-columns:1fr}
.pg-x{float:right;border:0;background:none;font-size:1.1rem;line-height:1;color:var(--muted);cursor:pointer}
.pg-wrap{position:relative}
@media(max-width:1100px){.pg-wrap{grid-template-columns:1fr}}
.pg-canvas{background:linear-gradient(rgba(var(--ink-rgb),.03),rgba(var(--ink-rgb),.03)),var(--panel);border:1px solid var(--rule);border-radius:var(--radius)}
.pg svg{display:block;width:100%;height:auto}
.pg .link{stroke:var(--faint);stroke-width:1;fill:none}
.pg .shape{fill:var(--panel);stroke:rgba(var(--ink-rgb),.45);stroke-width:.9;filter:drop-shadow(0 1px 1px rgba(var(--ink-rgb),.06)) drop-shadow(0 6px 10px rgba(var(--ink-rgb),.07))}
.pg .k-assumption .shape{fill:var(--soft);stroke:var(--rule);filter:none;rx:6px}
.pg .n{cursor:pointer}.pg .n:hover .shape{stroke:var(--ink)}.pg .n.sel .shape{stroke:var(--ink);stroke-width:1.8}
.pg text{fill:var(--ink);font-family:var(--sans)}
.pg .name{font-size:8.5px;font-weight:500;letter-spacing:.11em;text-transform:uppercase;fill:var(--muted)}
.pg .k-assumption .name{font-size:8.5px}
.pg .fig{font-size:27px;font-weight:600;font-family:var(--serif);letter-spacing:-.01em}.pg .fig.long{font-size:15px}
.pg .sub{font-size:9.5px;fill:var(--muted)}.pg .via{font-size:9.5px;fill:var(--muted);letter-spacing:.04em}.pg .hit{stroke:transparent;stroke-width:22;pointer-events:stroke}.pg .n:hover .via,.pg .n.sel .via{fill:var(--ink)}.pg .n.sel .link{stroke:var(--ink)}
.pg .spark{fill:none;stroke:var(--ink);stroke-width:1}.pg .zero{stroke:var(--faint);stroke-width:.6;stroke-dasharray:2 2}
.pg .dot{fill:var(--faint)}.pg .mark{fill:var(--ink)}
.pg .back.link,.pg .back .link,.pg .back.dot{opacity:.45}.pg .n.back:hover{opacity:.85}
.pg .n.big{cursor:default}.pg .n.big .shape,.pg .n.big:hover .shape{stroke:rgba(var(--ink-rgb),.45);stroke-width:.4}
.pg-fo{animation:pg-in .25s .28s both}@keyframes pg-in{from{opacity:0}to{opacity:1}}
.pg-in{height:100%;overflow:auto;font-size:9.5px;color:var(--ink);scrollbar-width:none}.pg-in::-webkit-scrollbar{display:none}
.pg-in .more{position:sticky;bottom:0;height:22px;margin-top:-8px;display:flex;align-items:flex-end;justify-content:center;font-size:11px;line-height:1;color:var(--muted);background:linear-gradient(rgba(255,255,255,0),var(--panel) 70%);pointer-events:none;transition:opacity .15s}.pg-in.end .more{opacity:0}
.pg-in h3{margin:0;font-family:var(--serif);font-size:15px;text-align:center}.pg-in .what{display:none}
.pg-in .fig{margin:.1rem 0 .45rem;text-align:center;font-family:var(--serif);font-size:13px;font-weight:600}.pg-in .fig span{font-family:var(--sans);font-size:9px;font-weight:400;color:var(--muted)}
.pg-in table{width:100%;border-collapse:collapse}.pg-in th{font-size:7.5px;letter-spacing:.07em;text-transform:uppercase;color:var(--muted);font-weight:500}
.pg-in th,.pg-in td{padding:1.5px 4px;border-bottom:1px solid var(--rule);text-align:right}.pg-in th:first-child,.pg-in td:first-child{text-align:left}
.pg-in table.pick th:nth-child(3),.pg-in table.pick td:nth-child(3){display:none}.pg-in table.pick tbody tr{cursor:pointer}.pg-in table.pick tbody tr:hover td{background:var(--hover)}
.pg-in tfoot td{font-weight:600}.pg-in thead{display:none}.pg-in tr.on td{background:var(--soft);font-weight:600}.pg-in .part{margin:6px 0 2px;font-size:7px;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);border-bottom:1px solid var(--rule);padding-bottom:1px}.pg-in h3+.part{margin-top:3px}.pg-in .line{margin:1px 0;font-size:9.5px}.pg-in .line span{color:var(--muted);font-size:8.5px}.pg-in .fig{text-align:left;margin:.1rem 0 0}.pg-in .acts{display:flex;gap:4px;margin:3px 0}.pg-in .acts button{font:inherit;font-size:8.5px;padding:2px 7px;border-radius:5px;border:1px solid var(--rule);background:var(--panel);color:var(--ink);cursor:pointer}.pg-in .acts button:hover,.pg-in .acts button.on{border-color:var(--ink)}.pg-in a{color:inherit}.pg-in td{font-size:9.5px;line-height:1.25}.pg-in td:not(:first-child){white-space:nowrap}.pg-in table{font-size:9.5px}
.pg .pill{fill:var(--panel);stroke:var(--ink);stroke-width:1.6}
.pg-side{position:absolute;top:14px;right:14px;z-index:10;width:380px;max-width:calc(100% - 28px);max-height:calc(100vh - 9rem);overflow:auto;background:var(--panel);border:1px solid var(--ink);border-radius:var(--radius);box-shadow:0 12px 40px -12px rgba(var(--ink-rgb),.35);padding:.85rem 1.05rem}
.pg-side h3{cursor:move;user-select:none}.pg-guide p{margin:.4rem 0}.pg-guide .what{margin-left:.3rem}.pg-chips{display:flex;flex-direction:column;gap:.2rem;margin:.4rem 0 .6rem}
.pg-chips button{text-align:left;font:inherit;font-size:.8rem;padding:.25rem .55rem;border:1px solid var(--rule);border-radius:6px;background:var(--panel);color:var(--faint);cursor:pointer;text-decoration:line-through}
.pg-chips button.on{color:var(--ink);border-color:var(--ink);text-decoration:none}
.pg-guide .tot{margin-top:.7rem;padding-top:.6rem;border-top:1px solid var(--rule);font-size:1rem}
.pg-side h3{margin:0 0 .15rem;font-family:var(--serif)}.pg-side .what{font-size:.8rem;color:var(--muted);margin:0 0 .7rem}
.pg-side table{width:100%;border-collapse:collapse;font-size:.8rem}
.pg-side th,.pg-side td{padding:.22rem .35rem;border-bottom:1px solid var(--rule);text-align:right;white-space:nowrap}
.pg-side th:first-child,.pg-side td:first-child{text-align:left}
.pg-side tr.out td{font-weight:600}.pg-side tr.out td:first-child::after{content:" ●";font-size:.6rem}
.pg-side tfoot td{border-top:1.5px solid var(--ink);font-weight:600}
.pg-side .acts{margin-top:.9rem;padding-top:.7rem;border-top:1px solid var(--rule);font-size:.8rem;color:var(--muted)}
.pg-crumb{position:relative;z-index:3;padding:.6rem .9rem;border-bottom:1px solid var(--rule);font-size:.85rem;color:var(--muted)}.pg-crumb b{color:var(--ink)}
/* no frame: the page beneath the top bar is the workspace — edge to edge (set in fit()), no border or ground of its own;
   an alternative version tints the page itself */
.pg-wrap>.pg-canvas{position:relative;border:0;border-radius:0;background:none;overflow:hidden}
body::before{content:"";position:fixed;inset:0;z-index:-1;background-color:var(--pg-tint,#b98a2e);opacity:0;transition:opacity .45s,background-color .45s;pointer-events:none}body.pg-alt::before{opacity:.12}
.pg-wrap>.pg-canvas>svg{height:100%}.pg-wrap>.pg-canvas>.pg-crumb{position:absolute;top:var(--int,0px);left:var(--inl,0px);right:var(--inl,0px)}.pg-wrap>.pg-canvas>svg{position:relative;z-index:1}
.pg-demo{position:absolute;right:1.4rem;top:calc(var(--int,0px) + .9rem);z-index:5;font-size:.78rem;color:var(--muted);opacity:.75}.pg-demo a{color:inherit}.pg-demo:hover{opacity:1}.pg-demo .seen{margin:.3rem 0 0;max-width:30rem;text-align:right}
.pg-mark{position:absolute;left:calc(var(--inl,0px) + 1.5rem);top:calc(var(--int,0px) + 1.15rem);z-index:2;pointer-events:none;user-select:none;line-height:1.05;}
.pg-crumb:not([hidden])~.pg-mark{top:calc(var(--int,0px) + 3.6rem)}
/* the drawing gives way to the context column: it is masked out behind the column — to the column's right side (--vr) and
   down to its foot (--vb), set from where the column stands — so what shows there is the canvas itself, tint and all. And everything drawn —
   connections as well as nodes — runs out to nothing towards the edges of the window (the first two layers) */
.pg-wrap>.pg-canvas>svg{-webkit-mask-image:linear-gradient(to right,transparent 0,#000 9rem,#000 calc(100% - 9rem),transparent 100%),linear-gradient(to bottom,transparent 0,#000 2.5rem,#000 calc(100% - 2.5rem),transparent 100%),linear-gradient(to right,transparent var(--vr,0px),#000 calc(var(--vr,0px) + 70px)),linear-gradient(to bottom,transparent var(--vb,0px),#000 calc(var(--vb,0px) + 50px));-webkit-mask-composite:source-in,source-in,source-over;
  mask-image:linear-gradient(to right,transparent 0,#000 9rem,#000 calc(100% - 9rem),transparent 100%),linear-gradient(to bottom,transparent 0,#000 2.5rem,#000 calc(100% - 2.5rem),transparent 100%),linear-gradient(to right,transparent var(--vr,0px),#000 calc(var(--vr,0px) + 70px)),linear-gradient(to bottom,transparent var(--vb,0px),#000 calc(var(--vb,0px) + 50px));mask-composite:intersect,intersect,add}
.pg-wrap>.pg-canvas>svg.open{-webkit-mask-image:none;mask-image:none}
.pg-mark>small{position:relative;z-index:0;opacity:.55;display:block;margin-bottom:1.3rem;font-size:1.5rem;font-weight:700;letter-spacing:.24em;text-transform:uppercase;color:var(--ink)}
.pg-ctl{position:relative;z-index:0;pointer-events:auto;margin-bottom:1.2rem;cursor:pointer;width:fit-content}.pg-ctl>*{transition:opacity .2s}.pg-ctl>b{opacity:.2}.pg-ctl>span{opacity:.42}.pg-ctl.near>b{opacity:.55}.pg-ctl.near>span{opacity:.75}.pg-ctl.open,.pg-ctl.edit{z-index:6}.pg-ctl.open>*,.pg-ctl.edit>*{opacity:.92}.pg-ctl[hidden]{display:none}
.pg-ctl>span{display:block;margin-bottom:.1rem;font-size:1.1rem;letter-spacing:.14em;text-transform:uppercase;color:var(--muted)}
.pg-ctl>b{display:inline-block;font-family:var(--serif);font-size:4.8rem;letter-spacing:-.02em;white-space:nowrap;font-weight:500;color:var(--ink);outline:0;min-width:1ch}
/* while an object is open the context is a short list in the corner — the values, small — and the drill has the width */
.pg-mark>small{pointer-events:auto;cursor:pointer;width:fit-content}.pg-mark>small:hover,.pg-mark>small.open{opacity:.92}
.pg-mark>small .pres{display:none}.pg-mark>small.open .pres{display:block;margin-top:.7rem}
.pg-mark>small .pres a{display:block;margin-bottom:.6rem;font-size:1.05rem;color:var(--muted);text-decoration:none}.pg-mark>small .pres a:hover{color:var(--ink)}
.pg-mark>small .pres a>i{display:block;margin-top:.2rem;font-size:.8rem;font-style:normal;font-weight:400;letter-spacing:.04em;text-transform:none}
.pg-mark>.pg-noplan{max-width:17rem;margin:-.9rem 0 1.2rem;font-size:.8rem;line-height:1.35;color:var(--muted)}.pg-canvas.drill .pg-mark>.pg-noplan{display:none}
.pg-canvas.drill .pg-mark>small .pres a{font-size:.8rem}
.pg-mark>small>i{display:block;margin-top:.35rem;font-size:.8rem;font-style:normal;font-weight:400;letter-spacing:.04em;text-transform:none}
.pg-canvas.drill .pg-mark>small{font-size:.8rem;margin-bottom:.5rem}.pg-canvas.drill .pg-mark>small>i{font-size:.72rem;margin-top:.15rem}.pg-canvas.drill .pg-ctl{margin-bottom:.3rem}.pg-canvas.drill .pg-ctl>span{display:none}
.pg-canvas.drill .pg-ctl>b{font-size:1.45rem;opacity:.38}.pg-canvas.drill .pg-mark>small{opacity:.4}.pg-canvas.drill .pg-ctl.near>b{opacity:.8}.pg-canvas.drill .pg-ctl .alts{margin:.3rem 0 .8rem;gap:.3rem}.pg-canvas.drill .pg-ctl .alts a{font-size:1.2rem}
.pg-ctl>b[contenteditable=true]{cursor:text;text-decoration:none;border-bottom:1px solid var(--ink)}
.pg-ctl .alts{animation:pg-alts .24s ease-out both;display:flex;flex-direction:column;align-items:flex-start;gap:.55rem;margin:.7rem 0 2.2rem;line-height:1.1}
.pg-ctl .alts a{font-family:var(--serif);font-size:2.6rem;white-space:nowrap;letter-spacing:-.01em;color:var(--muted);text-decoration:none;cursor:pointer}.pg-ctl .alts a:hover{color:var(--ink)}
.pg-ctl .alts a.do{font-family:var(--sans);font-size:1.2rem;margin-top:.3rem}.pg-ctl .alts .note{font-style:normal;font-size:1rem;color:var(--muted)}
.pg-ctl .alts a.st,.pg-ctl .alts .df{font-family:var(--sans);font-size:1.15rem;letter-spacing:0;white-space:normal;max-width:30rem;line-height:1.25;color:var(--ink)}.pg-ctl .alts a.st i,.pg-ctl .alts .df i{font-style:normal;color:var(--muted);margin-left:.5rem;font-size:.95rem}
.pg-ctl .alts a.st.ahead{color:var(--muted)}.pg-ctl .alts .strow{display:flex;align-items:baseline;gap:1rem}.pg-ctl .alts a.fk{font-family:var(--sans);font-size:.85rem;letter-spacing:0;color:var(--muted);text-decoration:underline;text-underline-offset:2px;white-space:nowrap}.pg-ctl .alts a.st i.tg{color:var(--ink);border:1px solid rgba(var(--ink-rgb),.35);border-radius:999px;padding:0 .5rem;font-size:.8rem}
.pg-ctl .alts .refset{display:flex;align-items:baseline;gap:.7rem;margin-top:.3rem}.pg-ctl .alts .refset a.do{margin-top:0}.pg-ctl .alts .refset input{font:inherit;font-family:var(--sans);font-size:1rem;width:11rem;padding:.15rem .4rem;border:0;border-bottom:1px solid rgba(var(--ink-rgb),.4);background:none;color:var(--ink);user-select:text}.pg-ctl .alts a.st.here{font-weight:700;cursor:default}.pg-ctl .alts a.st.here::before{content:"● ";font-size:.7em;vertical-align:.15em}.pg-ctl .alts .df b{font-weight:600}
.pg-canvas.drill .pg-ctl .alts a.st,.pg-canvas.drill .pg-ctl .alts .df{font-size:.95rem}
.pg-look{position:relative;z-index:0;pointer-events:auto;margin:-.6rem 0 1.1rem;font-size:.95rem;color:var(--ink);max-width:30rem;line-height:1.35}.pg-look i{font-style:normal;color:var(--muted);margin:0 .6rem 0 .4rem;font-size:.85rem}.pg-look a{cursor:pointer;text-decoration:underline;text-underline-offset:2px;white-space:nowrap}.pg-canvas.drill .pg-look{font-size:.8rem;margin:0 0 .4rem}
.pg-look .lead{display:flex;gap:.45rem;margin-bottom:.5rem}.pg-look a.lb{font-size:.9rem;font-weight:600;text-decoration:none;border:1px solid rgba(var(--ink-rgb),.55);border-radius:999px;padding:.28rem .95rem;color:var(--ink);background:var(--panel)}.pg-look a.lb.main{background:var(--ink);color:var(--panel)}.pg-look a.lb.off{opacity:.3;cursor:default}.pg-look b{font-weight:600}
.pg-canvas.drill .pg-look a.lb{font-size:.75rem;padding:.15rem .6rem}
.pg-ctl .alts .rail{position:relative;display:flex;flex-direction:column;align-items:flex-start;padding-left:1.6rem;max-width:30rem}.pg-ctl .alts .rail::before{content:"";position:absolute;left:.45rem;top:.7rem;bottom:.7rem;width:1.5px;background:rgba(var(--ink-rgb),.5)}
.pg-ctl .alts .rail a{position:relative;font-family:var(--sans);font-size:1.1rem;letter-spacing:0;white-space:normal;line-height:1.25;color:var(--ink);padding:.32rem 0}.pg-ctl .alts .rail a i{display:block;font-style:normal;color:var(--muted);font-size:.88rem}
.pg-ctl .alts .rail a em{font-style:normal;font-family:var(--sans);font-weight:400;font-size:.7rem;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);margin-left:.6rem;white-space:nowrap}
.pg-ctl .alts .rail a.rw::before{content:"";position:absolute;left:-1.42rem;top:.68rem;width:.5rem;height:.5rem;border-radius:50%;border:1.5px solid var(--ink);background:var(--panel);box-sizing:border-box}
.pg-ctl .alts .rail a.rw.here{font-weight:700;cursor:default}.pg-ctl .alts .rail a.rw.here i,.pg-ctl .alts .rail a.rw.here em{font-weight:400}.pg-ctl .alts .rail a.rw.here::before{left:-1.6rem;top:.5rem;width:.86rem;height:.86rem;background:var(--ink)}
.pg-ctl .alts .rail a.rw.ahead,.pg-ctl .alts .rail a.nt.ahead{color:var(--muted)}.pg-ctl .alts .rail a.rw.ahead::before{border-style:dashed;border-color:var(--muted)}
.pg-ctl .alts .rail a.nt{font-family:var(--serif);font-weight:700;font-size:1.15rem;padding:.25rem 0 .05rem}.pg-ctl .alts .rail a.nt::before{content:"";position:absolute;left:-1.62rem;top:55%;width:.95rem;height:3px;background:var(--ink)}
.pg-ctl .alts .rail a.sb{font-style:italic;font-size:1rem;color:var(--muted);padding:.2rem 0 .2rem .25rem}.pg-ctl .alts .rail a.sb:hover{color:var(--ink)}.pg-ctl .alts .rail a.sb::before{content:"";position:absolute;left:-1.12rem;top:50%;width:1.15rem;height:1.5px;background:var(--muted)}
.pg-ctl .alts .rail .rr{display:flex;flex-direction:column;align-items:flex-start}.pg-ctl .alts .rail a.nt{cursor:default}.pg-ctl .alts .rail a.nt.base{margin-top:.2rem}
.pg-ctl .alts .rail .acts{display:none;gap:.9rem;flex-wrap:wrap;margin:-.15rem 0 .2rem}.pg-ctl .alts .rail .rr.hv .acts,.pg-ctl .alts .rail .rr:hover .acts,.pg-ctl .alts .rail .rr.hereat .acts{display:flex}
.pg-ctl .alts .rail .acts a{font-size:.85rem;color:var(--muted);text-decoration:underline;text-underline-offset:2px;padding:0}.pg-ctl .alts .rail .acts a:hover{color:var(--ink)}
.pg-ctl .alts .rail .refset{margin:.1rem 0 .2rem;align-items:center}.pg-ctl .alts .rail .refset input{border:1px solid var(--ink);border-radius:8px;background:var(--panel);padding:.2rem .5rem;font-size:.95rem}.pg-ctl .alts .rail .refset i{font-style:normal;font-size:.8rem;color:var(--muted)}
.pg-ctl .alts .rail .mv{font-family:var(--sans);font-size:.8rem;letter-spacing:0;color:var(--muted);line-height:2;white-space:normal;max-width:28rem}.pg-ctl .alts .rail .mv a.mvn{display:inline-block;border:1px solid rgba(var(--ink-rgb),.35);border-radius:999px;padding:0 .6rem;font-family:var(--serif);font-size:.9rem;line-height:1.5;margin-right:.3rem}.pg-ctl .alts .rail .mv a.mvn:hover{border-color:var(--ink)}
.pg-vs{position:relative;z-index:0;margin:-.7rem 0 1.1rem;font-size:.9rem;color:var(--muted);max-width:30rem}.pg-vs b{color:var(--ink);font-weight:600}.pg-canvas.drill .pg-vs{font-size:.8rem;margin:0 0 .4rem}
.pg-ctl .alts .rail a.fd{font-size:.9rem;color:var(--muted);text-decoration:underline;text-underline-offset:2px}.pg-ctl .alts .rail .hint{font-style:italic;font-size:.9rem;color:var(--muted);padding:.2rem 0}
.pg-canvas.drill .pg-ctl .alts .rail a{font-size:.9rem;padding:.2rem 0}
/* while an object is open the drawing has the width, so a list opened from the column is a card over it, never text under it */
.pg-canvas.drill .pg-ctl.open .alts{animation:none;opacity:1;background:var(--panel);border:1px solid var(--rule);border-radius:10px;padding:.7rem 1rem .8rem;box-shadow:0 10px 30px -14px rgba(var(--ink-rgb),.4);max-height:60vh;overflow:auto}
.pg-ctl .alts .vrow{display:flex;align-items:baseline;gap:.8rem;margin:-.25rem 0 0 1.4rem;font-family:var(--sans);font-size:1rem}.pg-ctl .alts .vrow.cur{margin:0 0 .3rem 0;font-size:1.1rem}.pg-ctl .alts .vrow i{font-style:normal;color:var(--muted);font-size:.85rem}
.pg-ctl .alts .vrow a.vr{font-family:var(--sans);font-size:1rem;letter-spacing:0;color:var(--ink)}.pg-ctl .alts .vrow a.vr::before{content:"↳ ";color:var(--muted)}.pg-ctl .alts .vsw{display:inline-block;width:.6rem;height:.6rem;border-radius:50%;border:1px solid rgba(var(--ink-rgb),.3);align-self:center}
.pg-ctl .alts .vrow input{font:inherit;font-size:1rem;width:11rem;padding:.1rem .3rem;border:0;border-bottom:1px solid rgba(var(--ink-rgb),.4);background:none;color:var(--ink);user-select:text}
.pg-in table.cmpt thead{display:table-header-group}.pg-in table.cmpt th{white-space:normal;vertical-align:bottom;letter-spacing:.04em;line-height:1.2}.pg-in table.cmpt th,.pg-in table.cmpt td{padding:1.5px 3px}.cbar{display:flex;flex-wrap:wrap;align-items:center;gap:3px;margin:.3rem 0 .4rem;font-size:.72rem}.cbar .lab{color:var(--muted);letter-spacing:.08em;text-transform:uppercase;font-size:.62rem;margin-right:3px}.cbar a,.cbar b{font-weight:400;padding:1px 7px;border:1px solid var(--rule);border-radius:999px;color:var(--muted);cursor:pointer;text-decoration:none;white-space:nowrap}.cbar .on{color:var(--ink);border-color:var(--ink)}.cbar .fx{cursor:default;opacity:.75}.cbar .seg{margin-left:6px;display:inline-flex}.cbar .seg a{border-radius:0}.cbar .seg a:first-child{border-radius:999px 0 0 999px}.cbar .seg a:last-child{border-radius:0 999px 999px 0;margin-left:-1px}td.cv{color:var(--muted)}td.cv.none{color:var(--faint)}td.cv.worse{color:var(--ink);font-weight:600}td.cv.worse::after,td.cv.better::after{content:'';display:inline-block;width:6px;height:6px;border-radius:50%;margin-left:5px;border:1.2px solid var(--muted)}td.cv.worse::after{background:var(--ink);border-color:var(--ink)}.pg-below tr.sub td{font-size:.72rem;border-bottom:0;padding-top:.08rem;padding-bottom:.08rem;background:rgba(var(--ink-rgb),.035)}.pg-below tr.sub td:first-child{padding-left:1.1rem;color:var(--muted);font-style:italic;background:var(--panel)}.pg-below .note{font-size:.72rem;color:var(--muted);margin:.4rem 0 0}
.pg-ctl input{width:7rem;font:inherit;color:inherit;background:none;border:0;border-bottom:1px dotted var(--muted);padding:0;outline:0;text-align:left;-moz-appearance:textfield}
.pg-ctl input::-webkit-inner-spin-button{display:none}

.pg .n.far .sub,.pg .n.far .spark,.pg .n.far .zero,.pg .n.far .mark{display:none}.pg .n.ghost{cursor:pointer}.pg-canvas.drag,.pg-canvas.drag *{cursor:grabbing!important}
.pg a.toscreen{cursor:pointer;display:inline-block;vertical-align:-.15em;margin-left:.3em}.pg a.toscreen svg{width:1.05em;height:1.05em;display:block}.pg a.toscreen rect{fill:var(--panel);stroke:var(--ink);stroke-width:.9}.pg a.toscreen path{fill:none;stroke:var(--ink);stroke-width:1.25;stroke-linecap:round;stroke-linejoin:round}.pg a.toscreen:hover rect{fill:var(--ink)}.pg a.toscreen:hover path{stroke:var(--panel)}
.pg .sync{cursor:help}.pg .sync circle{fill:var(--panel);stroke:rgba(var(--ink-rgb),.7);stroke-width:.9;filter:none}.pg .sync path{fill:none;stroke:var(--ink);stroke-width:1.25;stroke-linecap:round;stroke-linejoin:round}
.pg .sync.me circle,.pg .sync.push circle{fill:var(--ink);stroke:var(--ink)}.pg .sync.me path,.pg .sync.push path{stroke:var(--panel)}.pg .sync.me .d{fill:var(--panel);stroke:none}.pg .sync.pull,.pg .sync.push{cursor:pointer}.pg .sync.push.idle circle{fill:var(--panel);stroke:rgba(var(--ink-rgb),.3)}.pg .sync.push.idle path{stroke:rgba(var(--ink-rgb),.38)}.pg .sync:hover circle{stroke-width:2}
.pg-in .ops{margin:4px 0 2px}.pg-in a[data-c],.pg-in a[data-mv],.pg-in a[data-take]{color:var(--ink);cursor:pointer;text-decoration:underline;text-underline-offset:2px}.pg-in .off{color:var(--faint)}.pg-in .sim{margin-top:5px;color:var(--muted);font-size:8px}.pg-in .sim a{color:var(--muted)}
.pg-in .line.ask{font-weight:600}.pg-side .pr td,.pg-side .pr th{text-align:left;white-space:normal}.pg-side .rec{font-size:.75rem;color:var(--muted);margin-top:.6rem}
.pg .due{cursor:help}.pg .due rect{fill:#8d8c86}.pg .due.going rect{fill:#4f78a8}.pg .due.soon rect{fill:#c0862a}.pg .due.late rect{fill:#b5483f}.pg .due.done rect{fill:#4d8a66}
.pg .due text{font-size:6.6px;font-weight:600;letter-spacing:.03em;fill:#fff}.pg .due path{fill:none;stroke:#fff;stroke-width:1;stroke-linecap:round;stroke-linejoin:round}.pg-goto{position:absolute;left:1.6rem;right:1.6rem;bottom:.9rem;z-index:5;display:flex;justify-content:space-between;pointer-events:none;font-family:var(--serif);font-size:.95rem}.pg-goto a{pointer-events:auto;color:var(--muted);text-decoration:none;margin-right:1.4rem}.pg-goto span:last-child a{margin:0 0 0 1.4rem}.pg-goto a:hover{color:var(--ink)}
.pg .shape.lay{cursor:pointer;stroke:rgba(var(--ink-rgb),.3);filter:none;vector-effect:non-scaling-stroke;transform-box:fill-box;transform-origin:center;transition:translate .3s cubic-bezier(.3,.7,.2,1) .25s,scale .3s cubic-bezier(.3,.7,.2,1) .25s}
.pg .n:hover .shape.lay{transition-delay:.42s;stroke:rgba(var(--ink-rgb),.55)}.pg .n:hover .shape.lay:hover{stroke:var(--ink)}
.pg .curr.miss .cl{fill:#b5483f}.pg .curr .cl{font-size:5.8px;letter-spacing:.1em;text-transform:uppercase;fill:var(--muted)}.pg .curr .cv{font-size:10px;font-weight:600;font-family:var(--serif);letter-spacing:-.01em;text-transform:uppercase}
@keyframes pgctx{0%{stroke:var(--ink);stroke-width:2.6px}100%{}}.pg .n.ctx .shape:not(.lay){animation:pgctx .9s ease-out}
.pg .n:hover .lay1{translate:15px -15px}.pg .n:hover .lay2{translate:30px -30px}.pg .n:hover .lay3{translate:45px -45px}
.pg .n.fl:hover .lay1{translate:-15px -15px}.pg .n.fl:hover .lay2{translate:-30px -30px}.pg .n.fl:hover .lay3{translate:-45px -45px}
.pg svg.moving .n:hover .lay1,.pg svg.moving .n:hover .lay2,.pg svg.moving .n:hover .lay3{translate:none}.pg svg.moving .n:hover .laylab.side{opacity:0}
.pg .laylab{cursor:pointer;font-size:5.1px;font-weight:500;letter-spacing:.16em;text-transform:uppercase;fill:var(--muted);transition:translate .3s cubic-bezier(.3,.7,.2,1) .25s,opacity .2s .25s}.pg .n:hover .laylab{transition-delay:.42s}
.pg .laylab tspan{letter-spacing:.04em;text-transform:none;font-weight:700;fill:var(--ink)}.pg .laylab:hover{fill:var(--ink)}.pg .laylab.side{opacity:0;paint-order:stroke;stroke:var(--paper);stroke-width:3px}.pg .n:hover .laylab.side{opacity:1}
.pg .cyc path{fill:none;stroke:rgba(var(--ink-rgb),.4);stroke-width:1.2;stroke-linecap:round;stroke-linejoin:round}.pg .cyc .tap{fill:transparent;cursor:pointer}.pg .cyc g:hover path{stroke:var(--ink);stroke-width:1.6}.pg .n.far .cyc{display:none}
.pg .layer{font-size:6.2px;letter-spacing:.14em;text-transform:uppercase;fill:var(--muted)}.pg .n.far .laylab,.pg .n.far .layer,.pg .n.far .shape.lay{display:none}
.pg .band .near{fill:#1c1b19;opacity:.06}.pg .band .fence{stroke:#1c1b19;stroke-width:.4;stroke-dasharray:1.2 1;opacity:.6}.pg .band .up{fill:#8d8a80}.pg .band .dn{fill:#b5483f}.pg .band .zero{stroke:var(--ink,#1c1b19);stroke-width:.5}.pg .bandbig{width:100%;max-width:320px;display:block;margin:.2rem 0 .6rem}.pg .bandbig text{font-size:7px;fill:var(--muted)}.pg .bandbig .zero{stroke-width:.6}
.pg .pie .in{fill:#4d8a66}.pg .pie .out{fill:#b5483f;cursor:pointer}.pg .pie .out:hover{fill:#9c3a32}.pg .pie .pct{font-size:13px;font-weight:600;font-family:var(--serif);letter-spacing:-.01em}.pg .pie .pctl{font-size:5.8px;letter-spacing:.1em;text-transform:uppercase;fill:var(--muted)}.pg .n.far .pie text{display:none}
.pg-in svg.sp{display:block;width:62%;height:auto;margin:0 auto .3rem}.pg-in svg.hp{width:20px;height:20px;vertical-align:-6px;margin-right:5px}.pg-in .line.hl b{font-family:var(--serif);font-size:13px}
@keyframes pg-alts{from{opacity:0;transform:translateY(-.4rem)}}@keyframes pg-set{from{opacity:.92}}.pg-ctl.set>b{animation:pg-set .8s ease-out}
.pg-side table.pick td:first-child{white-space:normal}.pg-side table.pick tbody tr{cursor:pointer}.pg-side table.pick tbody tr:hover td{background:var(--hover)}
.pg-key{display:flex;gap:1.2rem;font-size:.75rem;color:var(--muted);padding:.5rem .9rem;border-top:1px solid var(--rule)}
.pg-key svg{width:14px;height:14px;display:inline-block;vertical-align:-2px;margin-right:.3rem}
.pg .badge .fig{font-size:22px}.pg .badge .pickw{text-decoration:underline;text-decoration-color:rgba(var(--ink-rgb),.35);cursor:pointer}.pg .badge .pickw:hover{fill:var(--ink)}
.pg .badge .pq{fill:var(--rule)}.pg .badge .pq.ink{fill:var(--ink)}.pg .badge .pbase{stroke:var(--rule);stroke-width:.6}.pg .badge .pfy{stroke:var(--muted);stroke-width:.6;stroke-dasharray:1.5 1.5}
.pg .badge .lvl{font-size:10px;font-weight:500;fill:var(--ink)}.pg .badge .imp{font-size:7.5px}.pg .n.moved .badge .imp{fill:var(--ink);font-weight:600}.pg .badge .on{font-size:7px}.pg .badge .rsp{text-decoration:underline;cursor:pointer}.pg .badge .rsp:hover{fill:var(--ink)}.pg .carry{font-size:8px;font-style:italic}
.pg .n.gl .badge .fig,.pg .n.g0 .badge .fig{font-weight:400;fill:var(--muted)}.pg .n.gl .badge .lvl{font-weight:400;fill:var(--muted)}
.pg .n.g1 .shape:not(.lay){stroke:var(--ink);stroke-width:2.4}.pg .n.g2 .shape:not(.lay){stroke:var(--ink);stroke-width:4.5}.pg .n.g2 .badge .fig{font-weight:700}.pg .n.g2 .badge .lvl{font-weight:700}
.pg-gaps[hidden]{display:none}.pg-gaps{position:absolute;right:calc(var(--inl,0px) + 1.4rem);top:calc(var(--int,0px) + 2.6rem);z-index:5;width:17rem;max-height:calc(100% - 6rem);overflow-y:auto;background:var(--panel);border:1px solid var(--rule);border-radius:var(--radius-s);padding:.5rem .6rem;font-size:.8rem}
.pg-gaps .mh{font-size:.62rem;letter-spacing:.09em;text-transform:uppercase;color:var(--muted);margin:0 0 .3rem}.pg-gaps .ob{margin:.2rem 0;font-weight:600}.pg-gaps .ob span{font-weight:400;color:var(--muted);font-size:.7rem}
.pg-gaps a{display:block;padding:.18rem .3rem;line-height:1.25;border-radius:6px;color:var(--ink);text-decoration:none}.pg-gaps a:hover,.pg-gaps a.on{background:var(--hover)}.pg-gaps a small{display:block;color:var(--muted);font-size:.7rem}.pg-gaps a.ask{display:inline-block;margin:0 0 .25rem .3rem;padding:0 .3rem;font-size:.68rem;color:var(--muted);text-decoration:underline}
</style>
{% if not d %}<p class="lede">No key raw material stands on this plan yet.</p>{% else %}
<div class="pg-wrap pg" id="pg-wrap">
  <div class="pg-canvas" id="pg-canvas"><div class="pg-crumb" id="pg-crumb" hidden></div><div class="pg-demo" id="pg-demo"></div><div class="pg-gaps" id="pg-gaps" hidden></div><div class="pg-goto" id="pg-goto"></div><div class="pg-mark" id="pg-mark"><small id="pg-pres" title="Choose what the graph presents: the main plan, its Reference — the plan of the cycle before, as it closed — or a plan of your own that reads it">{{ d.heading[0] }}<i>{{ d.heading[1] or "" }}</i>{% if d.choices|length > 1 %}<span class="pres">{% for c in d.choices %}{% if c.key != d.presents %}<a href="?presents={{ c.key|urlencode }}">{{ c.kind }}<i>{{ c.name }}</i></a>{% endif %}{% endfor %}</span>{% endif %}</small>{% if d.noplan %}<p class="pg-noplan">{{ d.noplan }}</p>{% endif %}<div class="pg-ctl pg-recalc" id="pg-recalc" hidden><span>Out of step</span><b></b></div><div id="pg-ctls"></div></div><svg id="pg-svg" viewBox="-170 0 1340 500" role="img" aria-label="the planning graph"></svg></div>
  <div class="pg-side" id="pg-side" hidden></div>
</div>
<div class="pg-below pg-canvas" id="pg-below" hidden></div>
<div class="pg-menu" id="pg-menu" hidden></div>
<script src="{{ url_for('plan.history_js') }}"></script>
<script>
(function(){
const D = {{ d|tojson }};
const LOOK = !!D.look;                         // the IBP plan presenting: looked at only — nothing is moved, pulled, proposed or named (ambiguity #338 (b))
if (LOOK) D.actions = [];
const M = D.members, META = M[0].series;
const NS = "http://www.w3.org/2000/svg";
const svg = document.getElementById("pg-svg"), side = document.getElementById("pg-side"), crumb = document.getElementById("pg-crumb");
let S = {view: "plan", basis: "phys", expr: "value", temporal: "total", sel: null, focus: null, pan: 500, zoom: 1};
try { Object.assign(S, JSON.parse(localStorage.getItem("pg-lens") || "null") || {}); } catch (e) {}
if (S.sel && !META[S.sel] && !M[0].assumptions[S.sel]) S.sel = null;
S.sel = null; S.big = null; S.pan = 500; S.zoom = 1;                    // the graph opens with nothing open and nothing brought forward
const below = document.getElementById("pg-below"), menu = document.getElementById("pg-menu");
const T = () => S.view === "var" ? S.temporal : "total", E = () => S.view === "var" ? S.expr : "value";   // a lens shown only on Variance is in force only there
let P = null;                                  // the proposal shown: scope (a material's key, or null for all), fence, uplift
let G = null;                                  // the guide in progress: action, step, scope, fence, uplift
// purchases proposed for one material: nothing inside the fence; after it, what brings each closing up to the cover planned
// for; priced at the uplift over the average cost in the first period with planned receipts
function propose(m, fence, uplift, cpi){
  if (cpi === undefined) cpi = P && P.cpi;
  const mv = m.moves, q = [], close = [], cum = [], val = [], cumval = [];
  let first = mv.contracted.findIndex((c, i) => (c || 0) + (mv.additional[i] || 0) > 0); if (first < 0) first = 0;
  // one price, or — moved with CPI — the price of that first period carried forward at the annual rate, a twelfth a period
  let pr0 = (mv.cost[first] || 0) * (1 + uplift / 100), carry = 0, cv = 0;
  const price = D.periods.map((_, i) => { if (cpi && i > first) pr0 *= Math.pow(1 + (D.cpi[i] || 0), 1 / 12); return pr0; });
  D.periods.forEach((_, i) => { const base = (mv.closing[i] || 0) + carry, add = i >= fence ? Math.max(0, (mv.cover[i] || 0) - base) : 0;
    carry += add; cv += add * price[i]; q.push(add); close.push(base + add); cum.push(carry); val.push(add * price[i]); cumval.push(cv); });
  return {q: q, close: close, cum: cum, val: val, cumval: cumval, price: price, first: first, total: carry, value: cv};
}
// in the proposal: every material, the one chosen, or — P.set — the ones left switched on
// ---- My plan and its versions. Simulated: the versions and the action shown on each are kept in this browser, by plan —
// nothing is written to the warehouse. A version holds the action shown on it (P); the figures beneath are the same plan.
const VKEY = "pg-versions:" + {{ plan_code|tojson }} + (D.vkey ? ":" + D.vkey : "");      // each plan of one's own keeps its own (ambiguity #338 (c))
let V = {cur: "base", list: [{id: "base", name: "Base"}], p: {}, n: 0};
let AGAINST = "ref", KEPT = null, VFROM = {};      // what differences are measured from, chosen on the History chain; the version a left course was just kept as; a new version's origin, until the server has it
// A person's own state has its home on the server (`D.mine`): the page opens from it. The browser's copy only stands in
// where the server holds none yet. It is sent back a moment after each change.
try { const v = LOOK ? null : (D && D.mine) || JSON.parse(localStorage.getItem(VKEY) || "null"); if (v && v.list && v.list.some(x => x.id === v.cur)) V = v; } catch (e) {}
// A page only opened sends nothing (ambiguity #466): until the person touches it, what it draws is what it opened with.
let vsent = "", vt = 0, TOUCHED = false;
["pointerdown", "keydown", "wheel"].forEach(e => addEventListener(e, () => { TOUCHED = true; }, {capture: true, once: true, passive: true}));
const vhome = () => { if (LOOK) return; if (!TOUCHED){ vsent = JSON.stringify({v: V, presents: D.presents}); return; } clearTimeout(vt); vt = setTimeout(() => { const body = JSON.stringify({v: V, presents: D.presents}); if (body === vsent) return; vsent = body;
  fetch("graph/mine", {method: "POST", headers: {"Content-Type": "application/json"}, body: body, keepalive: body.length < 60000}).catch(() => { vsent = ""; }); }, 700); };
// each alternative has a tint of its own, given when it is made: the first of these not in use, then round again
const TINTS = ["#b98a2e", "#4f8f7a", "#5f7fb5", "#b0607a", "#8670b0", "#3f95a3", "#b8704a", "#8a9440"];
const tint = () => TINTS.find(t => !V.list.some(x => x.tint === t)) || TINTS[V.list.length % TINTS.length];
V.list.forEach(x => { if (x.id !== "base" && !x.tint) x.tint = tint(); });
V.cur = "base";                                // one position in a plan: versions kept before are not shown, nor gone to
const packP = () => P ? {action: P.action.key, scope: P.scope, fence: P.fence, uplift: P.uplift, cpi: P.cpi, set: P.set || null} : null;
// The purchases proposed are a fact of the person's own on the server, changed by a recorded act: a change that has stood a
// moment, the guided proposal no longer open, is sent as one step. `LASTP`: the proposal as the server last had it.
const pk = x => x ? JSON.stringify([x.action && (x.action.key || x.action), x.scope || null, x.fence, x.uplift, !!x.cpi, x.set || null]) : "null";
let LASTP = null, PT = 0;                      // null until the page knows what the server holds
function syncP(){ if (LASTP === null || LOOK) return; const now = pk(P); if (now === LASTP){ clearTimeout(PT); PT = 0; return; } if (G) return;
  clearTimeout(PT); PT = setTimeout(() => { PT = 0; if (G || pk(P) === LASTP) return; LASTP = pk(P); act({act: "move", kind: "proposal", p: packP()}); }, 900); }
function unpackP(x){ const a = x && D.actions.find(y => y.key === x.action); if (!a) return null;
  if (x.scope && !M.some(m => m.key === x.scope)) return null;
  return {action: a, scope: x.scope, fence: x.fence, uplift: x.uplift, cpi: x.cpi, set: x.set || undefined}; }
const vcur = () => V.list.find(x => x.id === V.cur);
function vkeep(){ V.p[V.cur] = packP(); try { localStorage.setItem(VKEY, JSON.stringify(V)); } catch (e) {} vhome(); }
// to another version: what is shown on it comes with it; the lenses, the material followed and the node open stay
function vswitch(id){ if (!V.list.some(x => x.id === id)) return; vkeep(); V.cur = id; P = unpackP(V.p[id]); G = null;
  if (P && P.set && S.focus && !P.set[S.focus]) S.focus = null; draw(); }
// a version is made only from a step in History ("New version from here"); it is renamed and discarded there too
function vdrop(id){ id = id || V.cur; if (id === "base") return; V.list = V.list.filter(x => x.id !== id); delete V.p[id]; if (V.c) delete V.c[id];
  if (V.cur === id){ V.cur = "base"; P = unpackP(V.p.base); G = null; } draw(); }
let NAMING = null;                             // the step a name is being typed for, on the History chain
let FOLD = true;                               // History folds what came before the named point in force
let RENAME = null;                             // the version whose name is being written, in History
function vrename(id){ id = id || V.cur; if (id === "base" || !V.list.some(x => x.id === id)) return; RENAME = id; OPEN = "history"; menu.hidden = true; controls();
  const b = document.querySelector("#pg-ctls [data-vname]"); if (b){ b.focus(); b.select(); } }
function vnamed(b, keep){ const x = V.list.find(v => v.id === b.dataset.vname), t = b.value.replace(/ +/g, " ").trim().slice(0, 40); RENAME = null; if (keep && x && t) x.name = t; draw(); }
// ---- the controls, one column under My plan: the version, then the lenses. Each shows what is chosen; a click writes its
// other values beneath it, in place. The lenses are independent of one another; one that does not apply is not shown.
const onVar = () => S.view === "var";
const LENS = {      // the page stands in Plan: there is no control for it, and a variance is read in a report
  basis: {label: "Measurement basis", opts: [["phys", "Physical"], ["fin", "Financial"]]},
  expr: {label: "Expression", opts: [["value", "Value"], ["pct", "Percentage"]], when: onVar}};
let SET = null;                                // the control whose value was just taken: it settles back, once
let OPEN = null;                               // the control open: a lens or History
function controls(){
  if (document.activeElement && document.activeElement.matches("[data-refname]") && document.activeElement.value) return;      // a name being typed is not written over
  if (RENAME && document.activeElement && document.activeElement.matches("[data-vname]")) return;
  const c = vcur();
  const ctl = (key, label, value, alts, id) => "<div class='pg-ctl" + (alts ? " open" : "") + (SET === key ? " set" : "") + "' data-ctl='" + key + "'><span>" + label + "</span><b" + (id ? " id='" + id + "'" : "") + ">" + esc(value) + "</b>" + (alts ? "<div class='alts'>" + alts + "</div>" : "") + "</div>";
  let h = "";
  // History, drawn by the one script both pages load (face/history.py, /history.js): the bar that says where you stand, and the chain
  const H = D.hist, out = OPEN === "history" ? (D.calcs || []).filter(k => sinceOf(k).length > 0).length : 0;
  const HC = window.HistoryChain.draw(H, {naming: NAMING, fold: FOLD, against: AGAINST, kept: KEPT, base: "Main plan", baseLower: "the main plan",
    note: (H && H.graph_note ? H.graph_note + " " : "") + (out ? out + " figure" + (out === 1 ? " is" : "s are") + " out of step with your plan. Recalculate first, or a reference point set now keeps " + (out === 1 ? "it as it is" : "them as they are") + "." : "")});
  AGAINST = HC.against; CMPNAME = HC.cmpname; h += HC.look;
  if (H && ((H.steps || []).length || (H.lines || []).length)){ const n = HC.n, i = HC.i;
    if (NAMING && !(H.steps || []).some(x => x.id === NAMING)) NAMING = null;
    h += ctl("history", "History", i > 0 ? "Step " + (n - i) + " of " + n : !n ? "As opened" : n + (n === 1 ? " step" : " steps"), OPEN !== "history" ? null : HC.rail);
    if (HC.can) h += "<div class='pg-vs'>compared with <b>" + esc(HC.name) + "</b></div>"; }
  for (const k in LENS){ const L = LENS[k]; if (L.when && !L.when()) continue;
    const cur = L.opts.find(o => o[0] === S[k]) || L.opts[0];
    h += ctl(k, L.label, cur[1], OPEN === k ? L.opts.filter(o => o !== cur).map(o => "<a data-pick='" + o[0] + "'>" + esc(o[1]) + "</a>").join("") : null); }
  document.getElementById("pg-ctls").innerHTML = h; SET = null;
  if (NAMING){ const inp = document.querySelector("#pg-ctls [data-refname]"); if (inp) inp.focus(); }
  const mk = document.getElementById("pg-mark"); document.getElementById("pg-canvas").style.minHeight = (mk.offsetTop + mk.offsetHeight + 20) + "px"; colbox(); }   // the canvas is never shorter than its column
function vmark(){ document.getElementById("pg-canvas").classList.toggle("alt", V.cur !== "base"); document.body.classList.toggle("pg-alt", V.cur !== "base");
  if (V.cur !== "base") document.body.style.setProperty("--pg-tint", vcur().tint || TINTS[0]); controls(); }
(function(){ const mk = document.getElementById("pg-mark"), cv = document.getElementById("pg-canvas"), editing = () => false;
  // the column lies behind the drawing: what is pointed at through an empty part of the drawing is the control beneath
  const under = e => e.target === svg ? document.elementsFromPoint(e.clientX, e.clientY).find(x => x !== mk && mk.contains(x)) || null : (mk.contains(e.target) && e.target !== mk ? e.target : null);
  const click = t => { menu.hidden = true; if (editing()) return; 
    if (t.closest("#pg-pres")){ const a = t.closest("a[href]"); if (a) location.href = a.href; else t.closest("#pg-pres").classList.toggle("open"); return; }      // what the graph presents (ambiguity #328)
    if (t.closest("#pg-recalc")){ act({act: "recalc", item: "all"}); return; }
    if (t.matches("[data-refname],[data-vname]")){ t.focus(); return; }
    const a = t.closest("[data-fold],[data-pick],[data-ver],[data-vren],[data-vdrop],[data-go],[data-against],[data-mark],[data-fork],[data-name]"), c = t.closest("[data-ctl]");
    if (a && a.dataset.name !== undefined){ NAMING = a.dataset.name; controls(); return; }
    if (a && a.dataset.fold !== undefined){ FOLD = a.dataset.fold === "1"; controls(); return; }
    if (a && a.dataset.vren !== undefined){ vrename(a.dataset.vren); return; }
    if (a && a.dataset.vdrop !== undefined){ vdrop(a.dataset.vdrop); return; }      // History stays open
    if (a && a.dataset.fork !== undefined){ OPEN = null; vfork(a.dataset.fork); return; }
    if (a && a.dataset.go !== undefined){ act({act: "go", id: a.dataset.go}); return; }      // the list stays open: steps are walked back and forward
    if (a && a.dataset.against !== undefined){ AGAINST = a.dataset.against; controls(); act({act: "none"}); return; }      // what the tables compare with follows: the server says how the point stood
    if (a && a.dataset.mark !== undefined){ const at = a.dataset.at; NAMING = null; AGAINST = "ref"; D.since = null; act({act: "mark", id: a.dataset.mark, at: at}); return; }      // a name already given, moved to this point
    if (a){ OPEN = null; const d = a.dataset;
      if (d.pick !== undefined){ S[c.dataset.ctl] = d.pick; SET = c.dataset.ctl; draw(); } else if (d.ver !== undefined){ SET = "history"; vswitch(d.ver); }
      return; }
    if (c){ OPEN = OPEN && OPEN.replace("!", "") === c.dataset.ctl ? null : c.dataset.ctl; controls(); } };
  cv.addEventListener("click", e => { const t = under(e); if (!t) return; e.stopPropagation(); click(t); }, true);
  cv.addEventListener("keydown", e => { const b = e.target.closest && e.target.closest("[data-vname]"); if (!b) return;
    if (e.key === "Enter"){ e.preventDefault(); vnamed(b, true); } else if (e.key === "Escape"){ e.preventDefault(); vnamed(b, false); } });
  cv.addEventListener("keydown", e => { const b = e.target.closest && e.target.closest("[data-refname]"); if (!b || !NAMING) return;
    if (e.key === "Enter"){ e.preventDefault(); const at = NAMING, nm = b.value; b.value = ""; NAMING = null; AGAINST = "ref"; D.since = null; act({act: "mark", name: nm, at: at}); }
    else if (e.key === "Escape"){ e.preventDefault(); b.value = ""; NAMING = null; controls(); } });
  cv.addEventListener("focusout", e => { const b = e.target.closest && e.target.closest("[data-vname]"); if (b && RENAME === b.dataset.vname) vnamed(b, true); });
  cv.addEventListener("mousemove", e => { const t = under(e), c = t && t.closest(".pg-ctl");      // each control comes forward by itself
    mk.querySelectorAll(".pg-ctl.near").forEach(x => { if (x !== c) x.classList.remove("near"); }); if (c) c.classList.add("near");
    const r = t && t.closest(".rail .rr"); mk.querySelectorAll(".rail .rr.hv").forEach(x => { if (x !== r) x.classList.remove("hv"); }); if (r) r.classList.add("hv");
    svg.style.cursor = c && e.target === svg ? "pointer" : ""; });
  cv.addEventListener("mouseleave", () => { mk.querySelectorAll(".pg-ctl.near").forEach(x => x.classList.remove("near")); svg.style.cursor = ""; });
  document.addEventListener("click", () => { if (OPEN){ OPEN = null; controls(); } });
})();
// ---- content: My plan against the main plan. Simulated, in this browser, by plan: the main plan's content is a revision
// number an object (and, for purchase receipts, the purchases promoted to it); a version of My plan holds, an object, the
// revision it last pulled and whether it is changed here. Nothing is written to the warehouse; rights are acted from who
// is acting. `deps` — what an object is worked from — is followed upstream at promotion; `derived` is calculated, never promoted.
const ME = {{ me|tojson }} || "", MEN = ME.split("@")[0];
const OBJ = {
  g_demand: {label: "Demand", what: "adjustments", calcsay: "Demand is put together from the baseline, what promotions add and these adjustments, in your plan as you hold it.", deps: ["g_base", "g_promo", "g_market", "g_pipeline"]},
  g_base: {label: "Statistical baseline", deps: []}, g_promo: {label: "Trade promotions", what: "promotion rates", calcsay: "What the promotions add is worked from the baseline you hold, at each promotion's rate on it.", deps: ["g_base"]},
  g_pipeline: {label: "Innovation pipeline", deps: ["g_launch"]},
  g_launch: {label: "Launch assumptions", deps: []},
  // a review holds no content of its own: it shows what feeds it, and how much of that is ready
  g_review: {label: "Demand Review", review: true, meet: true, derived: true, deps: ["g_demand", "g_base", "g_promo", "g_market", "g_pipeline", "g_launch"]},
  production: {label: "Production quantities", deps: ["g_demand"]},
  prod_assumptions: {label: "Production assumptions", deps: []},
  bom: {label: "Bills of materials", deps: []},
  opening: {label: "Opening balance", deps: [], note: "It says which position the plan opens on; the transactions behind it are never pushed."},
  material_assumptions: {label: "Material assumptions", deps: []},
  g_receipts: {label: "Purchase receipts", derived: true, deps: ["balance"]},
  // the rest of the illustrative objects, so the marks can be seen along the whole ribbon
  g_market: {label: "Market assumptions", deps: []},
  g_policy: {label: "Stock policies", deps: []},
  g_routing: {label: "Routings", deps: []},
  g_pricing: {label: "Pricing and rebates", deps: []},
  g_drp: {label: "DRP", derived: true, deps: ["g_demand", "g_policy", "g_routing"]},
  g_goods: {label: "Inventory", derived: true, deps: ["g_drp"]}, g_dist: {label: "Local Logistics", what: "capacity", calcsay: "The utilisation is worked from DRP's movements against this capacity, in your plan as you hold it.", deps: ["g_drp", "pallet"], note: "Its capacity is yours to push; the utilisation is calculated, never sent."},
  storage: {label: "Storage", derived: true, deps: ["g_goods", "balance", "pallet"]}, pallet: {label: "Material master", deps: []},
  g_supplier: {label: "Supplier terms", deps: []},
  g_payment: {label: "Payment terms", deps: []},
  g_payables: {label: "Trade payables", derived: true, deps: ["g_receipts", "g_payment"]},
  g_cash: {label: "Cash paid", derived: true, deps: ["g_payables"]},
  // ours in the example, whoever is acting: what is promoted from it is the purchases in it — the balance itself is recalculated
  balance: {label: "Material balance", deps: ["production", "bom", "prod_assumptions", "opening", "material_assumptions"],
    what: "purchases", note: "The balance itself is never sent — the main plan recalculates it."}};
// who answers for an object and who may push it are read from the facts it includes (ambiguity #401): the owner of each in the
// plan's process, and whether the person prepares it anywhere — worked on the server. A review is a process: whoever may close
// it runs it. An object that includes no fact names nobody and offers no push.
const FOF = k => (D.facts || {})[k] || [], isReview = k => { const n = D.nodes.find(x => x.key === k); return !!(n && n.kind === "review"); };
const owners = k => isReview(k) ? (D.review_by ? [D.review_by] : []) : [...new Set(FOF(k).map(f => f.owner).filter(x => x))], ownSay = k => owners(k).join(", ");
const can = k => isReview(k) ? !!D.closes : FOF(k).some(f => f.mine);
const factList = fs => fs.map(f => f.name.toLowerCase()).join(", ");
const theirs = k => FOF(k).filter(f => !f.mine), notCarried = k => theirs(k).length ? "not carried: " + theirs(k).map(f => f.name.toLowerCase() + " (" + (f.owner || "nobody yet") + ")").join(", ") : "";
const pushSay = k => (theirs(k).length ? "You may push " + factList(FOF(k).filter(f => f.mine)) + "; " + notCarried(k) + "." : "You may push this.") + (OBJ[k].note ? " " + OBJ[k].note : "");
const MKEY = "pg-main:" + {{ plan_code|tojson }};
let MAIN = {rev: {}, by: {}, receipts: null, log: []};
try { const x = JSON.parse(localStorage.getItem(MKEY) || "null"); if (x && x.rev) MAIN = x; } catch (e) {}
if (!MAIN.byv){ MAIN.by = {}; MAIN.byv = 1; }      // who pushed was once typed with the object; now read from its facts (ambiguity #401)
const msave = () => { try { localStorage.setItem(MKEY, JSON.stringify(MAIN)); } catch (e) {} };
// so the four states are there to be seen on arrival, the acted main plan starts a step ahead on three objects and Base
// starts changed on several: demand plan and bill of materials ↓, material assumptions !, production quantities ↓ ! — and
// a scatter on the illustrative objects either side
if ((MAIN.seed || 0) < 3){ MAIN.seed = 3;
  // the material balance, ours in this example: newer purchases in the main plan, and — the plan balanced, shown on Base — changed here
  if ((MAIN.rev.balance || 1) < 2 && !MAIN.receipts){ MAIN.rev.balance = 2; MAIN.by.balance = "another planner" + (ownSay("balance") ? ", " + ownSay("balance") : ""); MAIN.receipts = {action: "propose_purchases", scope: null, fence: 2, uplift: 5, cpi: false, set: null}; }
  if (!V.p.base) V.p.base = {action: "propose_purchases", scope: null, fence: 2, uplift: 5, cpi: false, set: null}; ["g_demand", "bom", "production", "g_market", "g_payment"].forEach(k => { MAIN.rev[k] = Math.max(MAIN.rev[k] || 1, 2); MAIN.by[k] = MAIN.by[k] || "another planner" + (ownSay(k) ? ", " + ownSay(k) : ""); });
  V.c = V.c || {}; const b = V.c.base = V.c.base || {pulled: {}, mod: {}, base: null}; b.mod.material_assumptions = true; b.mod.production = true; b.mod.g_policy = true; b.mod.g_supplier = true; b.mod.g_payment = true;
  try { localStorage.setItem(MKEY, JSON.stringify(MAIN)); localStorage.setItem(VKEY, JSON.stringify(V)); } catch (e) {} vhome(); }
// (what was first kept against purchase receipts is the material balance's)
if (MAIN.rev.g_receipts){ MAIN.rev.balance = Math.max(MAIN.rev.balance || 1, MAIN.rev.g_receipts); MAIN.by.balance = MAIN.by.g_receipts; delete MAIN.rev.g_receipts; delete MAIN.by.g_receipts;
  Object.values(V.c || {}).forEach(c => { if (c.pulled.g_receipts){ c.pulled.balance = c.pulled.g_receipts; delete c.pulled.g_receipts; } }); }
const rev = k => MAIN.rev[k] || 1, same = (a, b) => JSON.stringify(a || null) === JSON.stringify(b || null);
function vc(){ V.c = V.c || {}; return V.c[V.cur] = V.c[V.cur] || {pulled: {}, mod: {}, base: null}; }
const upstream = k => { const out = []; (function go(x){ OBJ[x].deps.forEach(d => { if (out.indexOf(d) < 0){ out.push(d); go(d); } }); })(k); return out; };
// an object's state: newer content in the main plan (up), changed here (mod). A calculated object shows what its inputs show
// ---- a planner's own state of the plan's inputs, held on the server as versions of facts
// The server keeps which version of each fact this state holds; a change writes a new version of the facts it touches,
// against the committed version they stand on. The page asks for one act at a time (`act`) and is told the state's reading
// after it: the distribution side worked again, what is moved here (`D.mv`), and how each object stands against the committed
// plan (`D.own`). Nothing of it is kept in the browser.
const DKEYS = ["replen", "network", "distplan", "dc_demand", "dc_stock", "plant_goods", "baseline", "promos", "demand"];
let ACTING = 0, DSTATE = D.sstate || "base", DASK = null;
// a version started on purpose from a step: the store starts it there, then the person is taken to it — the one they were in is not moved
function vfork(sid){ vkeep(); const id = "v" + Date.now().toString(36), from = V.cur; V.n = (V.n || 0) + 1;
  act({act: "fork", id: sid, to: id}).then(() => { V.list.push({id: id, name: "Version " + V.n, tint: tint()}); V.p[id] = V.p[from]; V.c = V.c || {}; V.c[id] = JSON.parse(JSON.stringify(vc())); V.cur = id; G = null; draw(); vrename(); }); }
function keepV(id){ V.n = (V.n || 0) + 1; const nm = "Version " + V.n; V.list.push({id: id, name: nm, tint: tint()}); V.p[id] = V.p[V.cur]; V.c = V.c || {}; V.c[id] = JSON.parse(JSON.stringify(vc())); KEPT = nm; vkeep(); }
function act(a){ if (D.presents === "reference" || (LOOK && ["none", "arrive"].indexOf(a.act) < 0)) return Promise.resolve();      // looked at only: the server refuses it too
  const body = Object.assign({state: V.cur, periods: D.periods, cmp: AGAINST, presents: D.presents}, a), n = ++ACTING; if (VFROM[body.state]) body.from = VFROM[body.state];
  return fetch("graph/act", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)}).then(r => r.json()).then(j => { if (n !== ACTING || j.busy || j.conflict) return;
    DKEYS.forEach(k => { if (j[k] && D.live[k]) D.live[k].by = j[k].by; }); if (j.mv) D.mv = j.mv; if (j.own) D.own = j.own; if (j.calc) D.calc = j.calc; if ("cmpat" in j) D.cmpat = j.cmpat; DSTATE = body.state; DASK = null;
    if ("prop" in j){ const s = pk(j.prop);      // the proposal as the state now stood in holds it — unless a change made here has still to be sent
      if (PT || a.kind === "proposal") LASTP = PT ? s : pk(P); else { if (s !== pk(P)){ P = unpackP(j.prop); G = null; } LASTP = pk(P); } }
    if (j.hist){ D.hist = j.hist; if (a.act !== "none" && a.act !== "go") KEPT = null; if (j.hist.kept) KEPT = true; } D.since = j.since || null; delete VFROM[body.state]; flags(); draw(); }).catch(() => { DASK = null; }); }
const flags = () => {};                       // how an object stands is the server's to say (`D.own`, `D.calc`), not kept here
// facts held on the server (`OWNS`) and what is calculated from them there (`CALCD`). A fact's marks are measured against the
// main plan: newer there (up), changed here (mod). A calculated object's "!" is measured against this plan alone: what it is
// worked from here has changed since it was last worked. It carries no arrow and is never pulled: it is worked again.
const OWNS = k => !!(D.own && D.own[k]), CALCD = k => (D.calcs || []).indexOf(k) >= 0;
const sinceOf = k => ((D.calc || {})[k] || {}).since || [], lab = i => i === "other" ? "other inputs" : OBJ[i].label;
const sinceSay = (k, f) => sinceOf(k).map(d => d === k ? "its own " + (OBJ[k].what || "content") : f(lab(d))).join(", ");
const newerOf = k => upstream(k).filter(d => OWNS(d) && D.own[d].behind);
const pct1 = x => (Math.round(x * 1000) / 10) + "%";
const stoodAt = k => { const o = D.own && D.own[k], t = o && o.at; return t ? new Date(t).toLocaleString("en-AU", {day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit"}) : ""; };
function movePart(k){ if (!D.moves || (k !== "g_demand" && k !== "g_policy" && k !== "g_dist")) return "";
  if (LOOK) return "<p class='part'>Change here</p><p class='line'><span>" + esc(D.looksay || "") + "</span></p>"; const m = D.mv || {}, a = (kind, id, by, t) => "<a href='#' data-mv='" + kind + "' data-id='" + esc(id) + "' data-by='" + by + "'>" + t + "</a>";
  return "<p class='part'>Change here</p><table><tbody>" + (k === "g_dist" ? D.moves.capacity.map((c, j) => { const v = (m.capacity || {})[j] || 0;
      return "<tr><td>" + esc(c) + " capacity</td><td>" + (v ? "<b>" + (v > 0 ? "+" : "−") + Math.abs(v) + "%</b>" : "as committed") + "</td><td>" + a("capacity", j, -5, "−5%") + " · " + a("capacity", j, 5, "+5%") + "</td></tr>"; })
    : k === "g_demand" ? D.moves.demand.map(c => { const v = (m.demand || {})[c] || 0;
      return "<tr><td>" + esc(c) + "</td><td>" + (v ? "<b>" + (v > 0 ? "+" : "−") + Math.abs(v) + "%</b>" : "as committed") + "</td><td>" + a("demand", c, -5, "−5%") + " · " + a("demand", c, 5, "+5%") + "</td></tr>"; })
    : Object.keys(D.moves.service).map(c => { const base = D.moves.service[c], v = (m.service || {})[c];
      return "<tr><td>Class " + esc(c) + " service level</td><td>" + (v != null ? "<b>" + pct1(v) + "</b> · committed " + pct1(base) : pct1(base)) + "</td><td>" + a("service", c, -1, "−1 pt") + " · " + a("service", c, 1, "+1 pt") + "</td></tr>"; })).join("") + "</tbody></table>" +
    "<p class='line'><span>" + (k === "g_dist" ? "What every location can do of a resource, in your plan only." : k === "g_demand" ? "An adjustment to a product category's demand, as a rate on its baseline, in your plan only." : "A class's service level, in your plan only.") + " What is calculated from it is marked until you work it again.</span></p>" +
    (stoodAt(k) ? "<p class='line'><span>Yours stands on the committed plan's of " + esc(stoodAt(k)) + "." + (D.own[k].behind ? " <b>The committed plan has moved on since.</b>" : "") + " <a href='#' data-take='" + k + "'>Take the committed plan's</a> — your changes to it are dropped.</span></p>" : ""); }
document.addEventListener("click", e => { const t = e.target.closest("[data-mv]"); if (!t) return; e.preventDefault(); e.stopPropagation(); act({act: "move", kind: t.dataset.mv, id: t.dataset.id, by: +t.dataset.by}); });
document.addEventListener("click", e => { const t = e.target.closest("[data-take]"); if (!t) return; e.preventDefault(); e.stopPropagation(); doPull(t.dataset.take); draw(); });
function cstate(k){ const o = OBJ[k]; if (OWNS(k)) return {up: !!D.own[k].behind, mod: !!D.own[k].changed};
  if (CALCD(k)) return {up: false, mod: sinceOf(k).length > 0};
  if (o.derived){ const ds = o.deps.map(cstate); return {up: ds.some(d => d.up), mod: ds.some(d => d.mod)}; }
  return {up: (vc().pulled[k] || 1) < rev(k), mod: k === "balance" ? !same(packP(), vc().base) : !!vc().mod[k]}; }
const says = st => st.up && st.mod ? "newer content available, and changed here" : st.up ? "newer content available" : st.mod ? "changed here" : "current";
function csum(k){ const o = OBJ[k], st = cstate(k);
  if (CALCD(k) && !OWNS(k)) return o.label + " — calculated in your plan" + (st.mod ? "; ! out of step with it: " + sinceSay(k, x => x) + " changed here since it was worked" : "") + ".";
  if (OWNS(k)) return o.label + " — " + (st.up ? "↓ newer content is in the main plan. " : "") + (st.mod ? "! changed here, not in the main plan. " : "") + (CALCD(k) && sinceOf(k).length ? "Its calculation is out of step with your plan: " + sinceSay(k, x => x) + " changed here since it was worked." : "") + (!st.up && !st.mod && !(CALCD(k) && sinceOf(k).length) ? "current." : "");
  if (o.derived) return o.label + " — calculated here from content that differs from the main plan: " + o.deps.filter(d => { const x = cstate(d); return x.up || x.mod; }).map(d => OBJ[d].label + " (" + says(cstate(d)) + ")").join("; ") + ".";
  return o.label + " — " + (st.up ? "↓ newer content is in the main plan (version " + rev(k) + (MAIN.by[k] ? ", " + MAIN.by[k] : "") + "); you hold version " + (vc().pulled[k] || 1) + ". " : "") + (st.mod ? "! changed here, not in the main plan." : ""); }
let ASK = null, PR = null;                     // a pull or reset waiting to be confirmed; the promotion dialogue open
function doPull(k){ if (OWNS(k)){ act({act: "pull", item: k}); return; } vc().pulled[k] = rev(k); delete vc().mod[k]; if (k === "opening") delete vc().open; if (k === "balance"){ vc().base = MAIN.receipts; P = unpackP(MAIN.receipts); G = null; } }
function doReset(k){ if (OWNS(k)){ act({act: "revert", item: k}); return; } delete vc().mod[k]; if (k === "opening") delete vc().open; if (k === "balance"){ P = unpackP(vc().base); G = null; } }
function publish(k){ MAIN.rev[k] = rev(k) + 1; MAIN.by[k] = "another planner" + (ownSay(k) ? ", " + ownSay(k) : ""); if (k === "opening") MAIN.open = latest(MAIN.open.ok);
  if (k === "balance") MAIN.receipts = MAIN.receipts ? null : {action: "propose_purchases", scope: null, fence: 2, uplift: 5, cpi: false, set: null}; }
// promotion: prevented without the right; a newer revision of the same object settled first; a difference upstream warned of
function promote(k){ const st = cstate(k); if (!can(k) || !st.mod) return;
  if (MAIN.proc[k] && MAIN.proc[k].locked){ PR = {k: k, kind: "locked"}; return; }
  if (st.up){ PR = {k: k, kind: "conflict"}; return; }
  const div = upstream(k).filter(d => { const x = cstate(d); return x.up || x.mod; });
  if (div.length){ PR = {k: k, kind: "warn", div: div}; return; }
  doPromote(k, false); }
function doPromote(k, warned){ const deps = upstream(k).map(d => ({k: d, held: vc().pulled[d] || 1, main: rev(d), state: says(cstate(d))}));
  MAIN.rev[k] = rev(k) + 1; MAIN.by[k] = MEN; vc().pulled[k] = rev(k); delete vc().mod[k];
  if (k === "opening" && vc().open){ Object.assign(MAIN.open.src, vc().open.src); delete vc().open; }
  let did = "The main plan is now at version " + rev(k) + " of " + OBJ[k].label.toLowerCase() + ".";
  if (k === "balance"){ MAIN.receipts = packP(); vc().base = packP();
    const ms = P ? M.filter(inP) : [], prs = ms.map(x => propose(x, P.fence, P.uplift));
    did = "The purchases in it were pushed (version " + rev(k) + ")."; did += !P ? " The main plan recalculated the balance without the purchases that had been there." : " The main plan recalculated the balance: " + prs.reduce((t, r) => t + r.q.filter(x => x > 0).length, 0) + " receipts worth " + num(prs.reduce((t, r) => t + r.value, 0), "$") + " added, on " + ms.length + " of " + M.length + " materials."; }
  else did += " What is calculated from it was recalculated there.";
  if (theirs(k).length) did += " It carried " + factList(FOF(k).filter(f => f.mine)) + "; " + notCarried(k) + ".";
  const rec = {who: ME, what: k, rev: rev(k), when: new Date().toISOString(), deps: deps, warned: !!warned}; MAIN.log.push(rec);
  PR = {k: k, kind: "done", did: did, rec: rec}; }
function promo(){ const k = PR.k, o = OBJ[k], go = b => "<div class='go'>" + b.map(x => "<button type='button' data-c='" + x[0] + "' data-k='" + k + "' class='" + (x[2] ? "main" : "") + "'>" + x[1] + "</button>").join("") + "</div>";
  let h = "<div class='pg-guide pr'><h3>" + (PR.kind === "done" ? "Pushed: " : "Push ") + esc(o.label) + "</h3>";
  if (PR.kind === "locked") return h + "<p>" + esc(o.label) + " is locked in the main plan for this cycle: nothing more is pushed until it is unlocked.</p><p>What you have changed stays in My plan, and you can go on working on it.</p>" + go([["pr-close", "Close", 1]]) + "</div>";
  if (PR.kind === "conflict") return h + "<p>The main plan holds newer " + esc(o.what || o.label.toLowerCase()) + " than you pulled — version " + rev(k) + ", " + esc(MAIN.by[k] || "") + "; you hold version " + (vc().pulled[k] || 1) + ". Pushing yours would replace it.</p><p>Settle that first.</p>" +
    go([["pr-cancel", "Cancel"], ["pr-pull", "Take theirs, discard mine"], ["pr-over", "Replace theirs with mine", 1]]) + "</div>";
  if (PR.kind === "warn") return h + "<p>Some of what this was worked from differs from the main plan.</p><table><thead><tr><th>Dependency</th><th>State</th></tr></thead><tbody>" +
    PR.div.map(d => "<tr><td>" + esc(OBJ[d].label) + "</td><td>" + esc(says(cstate(d))) + "</td></tr>").join("") + "</tbody></table>" +
    "<p>Your " + esc(o.what || o.label.toLowerCase()) + " rest on content that differs from the main plan. Pushing may give different outcomes there.</p><p>Do you still wish to push?</p>" +
    go([["pr-cancel", "Cancel"], ["pr-review", "Review dependencies"], ["pr-go", "Push anyway", 1]]) + "</div>";
  const r = PR.rec; return h + "<p>" + esc(PR.did) + "</p><p class='rec'>Recorded: " + esc(r.who) + ", " + esc(new Date(r.when).toLocaleString("en-AU", {dateStyle: "medium", timeStyle: "short"})) + " · worked from " +
    (r.deps.length ? r.deps.map(d => esc(OBJ[d.k].label) + " rev " + d.held + (d.state === "current" ? "" : " (" + esc(d.state) + ")")).join(", ") : "nothing upstream") +
    " · " + (r.warned ? "a difference was shown and accepted" : "nothing differed") + ".</p>" + go([["pr-close", "Close", 1]]) + "</div>"; }
// ---- readiness: when an object's content is due in this process and cycle, and where it stands. Acted, like the content
// above — set up for the demonstration, not read from any act. started / done / locked / ratified are kept apart.
if (MAIN.proc && MAIN.proc.g_receipts){ MAIN.proc.balance = MAIN.proc.balance || MAIN.proc.g_receipts; delete MAIN.proc.g_receipts; }
if (!MAIN.proc){ const inH = h => new Date(Date.now() + h * 36e5).toISOString();
  MAIN.proc = {g_market: {due: inH(-26), started: 1}, g_demand: {due: inH(22), started: 1},
    g_policy: {due: inH(-40), started: 1, done: inH(-44)}, production: {due: inH(74), started: 1}, prod_assumptions: {due: inH(-30), started: 1, done: inH(-48), locked: 1, ratified: 1},
    bom: {due: inH(-30), started: 1, done: inH(-52), locked: 1}, material_assumptions: {due: inH(2.4), started: 1}, balance: {due: inH(120), started: 1}, g_supplier: {due: inH(98)},
    g_payment: {due: inH(-3.2), started: 1}}; msave(); }
{ const inH = h => new Date(Date.now() + h * 36e5).toISOString(), more = {g_base: {due: inH(-90), started: 1, done: inH(-96), locked: 1}, g_promo: {due: inH(30), started: 1}, g_review: {due: inH(70), started: 1}, g_pipeline: {due: inH(-8), started: 1, done: inH(-20)}, g_launch: {due: inH(20)}};
  let n = 0; for (const k in more) if (!MAIN.proc[k]){ MAIN.proc[k] = more[k]; n++; }
  if (n){ MAIN.rev.g_pipeline = Math.max(rev("g_pipeline"), 2); MAIN.by.g_pipeline = "another planner"; V.c = V.c || {}; (V.c.base = V.c.base || {pulled: {}, mod: {}, base: null}).mod.g_launch = true; msave(); } }
const lead = () => !!D.closes;      // locking and ratifying fall to whoever may close the review (ambiguity #401 (c))
const fmtD = d => new Date(d).toLocaleDateString("en-AU", {day: "2-digit", month: "short"}), fmtDT = d => new Date(d).toLocaleString("en-AU", {day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit"});
function pstate(k){ const p = MAIN.proc[k]; if (!p) return null; const now = Date.now(), due = +new Date(p.due), h = (due - now) / 36e5; let tone, says, text;
  if (p.done){ tone = "done"; says = p.ratified ? "ratified" : p.locked ? "completed and locked" : "completed"; text = fmtD(p.due); }
  else if (h < 0){ tone = "late"; says = "overdue, not complete"; text = (h <= -24 ? Math.floor(-h / 24) + "d" : Math.max(1, Math.floor(-h)) + "h") + " overdue"; }
  else { tone = h <= 36 ? "soon" : p.started ? "going" : "idle"; says = (p.started ? "in progress" : "not started") + (h <= 36 ? ", due soon" : "");
    text = h <= 6 ? (h >= 1 ? Math.floor(h) + "h" : Math.max(1, Math.floor(h * 60)) + "m") + " remaining" : h <= 36 ? (new Date(due).getDate() === new Date(now).getDate() ? "Today" : "Tomorrow") : fmtD(p.due); }
  return {p: p, tone: tone, says: says, text: text}; }
// hover explains, focus reveals: a tip says what the state means, never the dates and names behind it — those are in the object's Process part
const PTIP = {done: "Completed: the people accountable have finished this step for the cycle, so what depends on it can rely on it.", late: "Overdue: this step was due and is not complete, so everything that depends on it is working from last cycle's position.",
  soon: "Due soon: this step is not yet complete and its time is nearly up.", going: "In progress: this step is being worked on and is not yet something to rely on.", idle: "Not started: nobody has begun this step for the cycle yet."};
const ptip = k => { const s = pstate(k); return "Readiness — where this step of the planning cycle stands. " + PTIP[s.tone] + (s.p.ratified ? " Ratified: it is the agreed position." : s.p.locked ? " Locked: it is held as it stands; nothing more is pushed into it until it is unlocked." : ""); };
// the badge: a small pill on the outline at the top centre — the date, or how near or how late; a padlock when locked, a tick when ratified
function pill(s, x, y, scale, anchor, lead0, tail){ const text = (lead0 || "") + s.text + (tail || ""), tw = text.length * 3.45, w = tw + 10 + (s.p.locked ? 8 : 0) + (s.p.ratified ? 8 : 0);
  const x0 = anchor === "start" ? 0 : anchor === "end" ? -w : -w / 2, t = el("g", {class: "due " + s.tone, transform: "translate(" + x.toFixed(1) + " " + y.toFixed(1) + ")" + (scale ? " scale(" + scale + ")" : "")});
  t.appendChild(el("rect", {x: x0, y: -6, width: w, height: 12, rx: 6})); t.appendChild(el("text", {x: x0 + 5, y: 2.4}, text)); let gx = x0 + 5 + tw + 5;
  if (s.p.locked){ t.appendChild(el("path", {d: "M-2.5,-.4h5v3.8h-5zM-1.6,-.4v-1.3a1.6,1.6 0 0 1 3.2,0v1.3", transform: "translate(" + gx + " 0)"})); gx += 8; }
  if (s.p.ratified) t.appendChild(el("path", {d: "M-2.4,.4l1.7,1.8l3.2,-3.8", transform: "translate(" + gx + " 0)"}));
  return t; }
function procPart(k){ const s = pstate(k); if (!s) return ""; const o = OBJ[k], p = s.p, line = t => "<p class='line'><span>" + t + "</span></p>", a = (c, t) => "<a href='#' data-c='" + c + "' data-k='" + k + "'>" + t + "</a>";
  let h = "<p class='part'>Process</p>" + line("Integrated business planning, this cycle · <b>" + esc(s.says) + "</b>") + line("Due " + fmtDT(p.due) + " · accountable: " + esc(ownSay(k) || "nobody yet — it includes no fact")) +
    (p.done ? line("Completed " + fmtDT(p.done) + (p.ratified ? " · ratified" : "")) : "") + (p.locked ? line("<b>Locked</b>: nothing more is pushed to the main plan until it is unlocked. Work in My plan goes on.") : "");
  const ops = [];
  if (can(k)) ops.push(p.done ? (p.locked ? "<span class='off'>Reopen</span>" : a("p-reopen", "Reopen")) : a("p-done", "Mark complete"));
  if (lead()){ ops.push(p.locked ? a("p-unlock", "Unlock") : a("p-lock", "Lock")); if (p.done && p.locked && !p.ratified) ops.push(a("p-ratify", "Ratify")); }
  return h + "<p class='line ops'>" + (ops.length ? ops.join(" · ") : "<span class='off'>You hold no process rights here.</span>") + "</p>"; }
// the Content part of an object brought forward: the same place and the same three operations on every object
function content(k){ const o = OBJ[k]; if (!o || LOOK) return ""; const st = cstate(k), line = t => "<p class='line'><span>" + t + "</span></p>", a = (c, t) => "<a href='#' data-c='" + c + "' data-k='" + k + "'>" + t + "</a>";
  let h = "<p class='part'>Content</p>";
  // what is calculated in an object: how it stands against this plan, and the one act on it. An object that also holds facts
  // of its own (Local Logistics: its capacity) shows this beside them.
  const calcPart = () => { const c = (D.calc || {})[k], nw = newerOf(k).map(d => "<b>" + esc(lab(d)) + "</b>").join(", "), out = sinceOf(k).length > 0;
    return line(out ? "<b>! Out of step with your plan</b>: " + sinceSay(k, x => "<b>" + esc(x) + "</b>") + " changed here since it was worked." : "In step with your plan" + (c && c.at ? ", worked " + esc(fmtDT(c.at)) : "") + ".") +
      (c && c.rule ? line("The calculation itself has changed since; working it again uses it as it now is.") : "") + (nw ? line("The main plan holds newer " + nw + " — taken there, not here.") : "") +
      "<p class='line ops'>" + (out ? a("recalc", "Recalculate") : "<span class='off'>Recalculate</span>") + "</p>"; };
  if (CALCD(k) && !OWNS(k)) return h + line("Calculated — worked from your plan as you hold it. It is never pulled and never pushed.") + calcPart();
  if (o.derived){ const ds = o.deps.filter(d => { const x = cstate(d); return x.up || x.mod; });
    return h + line(o.review ? "A review holds no content of its own: it takes what feeds it." : "Calculated — never pulled and never pushed: it is worked again from what you hold, and the main plan recalculates it from what is pushed.") + (ds.length ? line("Differs from the main plan through " + ds.map(d => "<b>" + esc(OBJ[d].label) + "</b> (" + says(cstate(d)) + ")").join(", ") + ".") : line("As the main plan has it.")); }
  h += line(OWNS(k) ? "Yours stands on the main plan's" + (stoodAt(k) ? " of " + esc(stoodAt(k)) : "") + (st.up ? " · <b>↓ the main plan has moved on since</b>" : " · the latest")
    : "From the main plan, version " + (vc().pulled[k] || 1) + (st.up ? " · <b>↓ version " + rev(k) + " is there now</b>, " + esc(MAIN.by[k] || "") : " · the latest"));
  if (k === "opening"){ const mine = (vc().open && vc().open.src) || {};
    h += "<table class='pick src'><thead><tr><th>Source</th><th>As at</th><th>Refreshed</th><th></th></tr></thead><tbody>" + SOURCES.map(x => { const e = osrc(x); return "<tr><td>" + esc(x) + "</td><td>" + (e ? esc(dm(e.asat)) : "<b>not loaded</b>") + "</td><td>" + (e ? esc(fmtDT(e.ref)) : "–") + "</td><td>" + (x in mine ? "my plan" : "main plan") + "</td></tr>"; }).join("") + "</tbody></table>";
    h += line((MAIN.open.ok ? "The main plan's position is reconciled and validated" : "The main plan's position is not yet reconciled and validated") + (ownSay(k) ? " by " + esc(ownSay(k)) : "") + "." + (can(k) ? " " + a("valid", MAIN.open.ok ? "Withdraw" : "Mark validated") : "")); }
  if (st.mod) h += line("<b>! Changed here</b>" + (k === "balance" ? (P ? ": " + (P.action.plain ? "the plan balanced" : "purchases proposed") : ": what was pulled is removed") : "") + ", not in the main plan.");
  h += line(o.fixed ? esc(o.fixed) : can(k) ? esc(pushSay(k)) : owners(k).length ? "Pushed by " + esc(ownSay(k)) + "; you may pull and reset." : "It includes no fact yet, so nobody pushes it; you may pull and reset.");
  if (ASK === "pull:" + k || ASK === "reset:" + k) return h + "<p class='line ask'>" + (ASK[0] === "p" ? "Pulling" : "Resetting") + " discards what is changed here. " + a(ASK[0] === "p" ? "pull!" : "reset!", ASK[0] === "p" ? "Pull" : "Reset") + " · " + a("no", "Keep mine") + "</p>";
  h += "<p class='line ops'>" + (k === "opening" ? a("refresh", "Refresh" + (S.layer.opening ? " " + esc(S.layer.opening) : " every source")) + " · " : "") + (st.up ? a("pull", "Pull") : "<span class='off'>Pull</span>") + " · " + (st.mod ? a("reset", "Reset") : "<span class='off'>Reset</span>") + " · " + (can(k) && st.mod ? a("promote", "Push") : "<span class='off'>Push</span>") + "</p>";
  if (OWNS(k)) return h + (arrivalsOf(k).length ? "<p class='line sim'>Demonstration: " + arrivalsOf(k).map(x => "<a href='#' data-arrive='" + esc(x.key) + "'>" + esc(x.label) + "</a>").join(" · ") + "</p>" + seenIn(k) : "") +
    (CALCD(k) ? "<p class='part'>Calculated from it</p>" + line(esc(o.calcsay || "Worked from your plan as you hold it.")) + calcPart() : "");
  return h + (o.fixed ? "" : "<p class='line sim'>Simulate: " + a("pub", "another planner publishes newer content") + (k === "balance" ? " · to change it, ask an action of it (right-click)" : " · " + a("mod", "change it here")) + (k === "opening" ? " · " + a("miss", MAIN.open.src["Legacy ERP"] ? "Legacy ERP fails to load" : "Legacy ERP loads") : "") + "</p>"); }
document.addEventListener("click", e => { const t = e.target.closest("[data-c]"); if (!t) return; e.preventDefault(); const k = t.dataset.k, c = t.dataset.c;
  if (c === "recalc") act({act: "recalc", item: k});
  else if (c === "pull" || c === "reset"){ if (cstate(k).mod && c === "pull" || c === "reset") { ASK = c + ":" + k; } else doPull(k); }
  else if (c === "pull!"){ ASK = null; doPull(k); } else if (c === "reset!"){ ASK = null; doReset(k); } else if (c === "no") ASK = null;
  else if (c === "refresh"){ const o = vc().open = vc().open || {src: {}}; (S.layer.opening ? [S.layer.opening] : SOURCES).forEach(x => { o.src[x] = {asat: iso(1), ref: iso(0)}; }); vc().mod.opening = true; }
  else if (c === "miss"){ MAIN.open.src["Legacy ERP"] = MAIN.open.src["Legacy ERP"] ? null : {asat: iso(6), ref: iso(4)}; } else if (c === "valid") MAIN.open.ok = !MAIN.open.ok;
  else if (c === "pub") publish(k); else if (c === "mod") vc().mod[k] = true; else if (c === "promote") promote(k);
  else if (c === "pr-cancel" || c === "pr-close") PR = null; else if (c === "pr-go") doPromote(k, true);
  else if (c === "pr-pull"){ PR = null; doPull(k); } else if (c === "pr-over"){ PR = null; vc().pulled[k] = rev(k); promote(k); }
  else if (c.slice(0, 2) === "p-"){ const q = MAIN.proc[k]; if (c === "p-done"){ q.started = 1; q.done = new Date().toISOString(); } else if (c === "p-reopen"){ delete q.done; delete q.ratified; }
    else if (c === "p-lock") q.locked = 1; else if (c === "p-unlock"){ delete q.locked; delete q.ratified; } else if (c === "p-ratify") q.ratified = 1; }
  else if (c === "pr-review"){ const d = PR.div[0]; PR = null; S.big = d; S.sel = null; }
  msave(); draw(); });
// ---- stacks: an object's composition by a dimension, as layers of its own shape. One so far: production by plant.
const PLANTS = [...new Set(M.flatMap(m => (m.plants || []).map(p => p.label)))].sort();
// a stack is by the dimension the object is naturally made up of — not always the organisation: the opening balance is by data source
const SOURCES = ["SAP", "Dynamics", "Legacy ERP"];
const STACK = Object.assign(PLANTS.length < 2 ? {} : {production: {dim: "plant", members: PLANTS}, balance: {dim: "plant", members: PLANTS}}, {opening: {dim: "source", members: SOURCES}},
  D.storage && D.storage.sites.length ? {storage: {dim: "location", members: D.storage.sites}} : {});
const palOf = n => (n.pals && S.layer[n.key] && n.pals[S.layer[n.key]]) || n.pal;
for (const n of D.nodes) if (n.pals) STACK[n.key] = {dim: n.palsdim || "policy", members: Object.keys(n.pals)};
for (const n of D.nodes) if (n.live && D.live && D.live[n.live] && D.live[n.live].members.length > 1) STACK[n.key] = {dim: D.live[n.live].dim, members: D.live[n.live].members};
// ---- a reading of the plan's distribution: one member's figures, or the total's
// a live object's financial measure is the person's own choice where it has more than one (kept in the browser, like the others)
let LPICK = {}; try { LPICK = JSON.parse(localStorage.getItem("pg-lmeas") || "{}") || {}; } catch (e){ LPICK = {}; }
// ---- what a reported figure is compared with. A figure standing alone reads against its declared default (Target); where
// figures sit in a table, the table carries the one standard below. Prior plan and Prior year are offered only where the
// plan sends them (`cmp`); since the point compared with, only where the figure is worked from the person's own state
// (`D.cmpat`, the point chosen on the History chain).
const CORDER = ["since", "target", "prior_plan", "prior_year"], CFIX = {target: 1};
const CMPW = {since: ["Since", "since", "the plan as it stood at the point compared with"], target: ["Target", "to target", "the target (the budget)"], prior_plan: ["Prior plan", "to prior plan", "the prior plan, as the last cycle left it"],
  prior_year: ["Prior year", "to prior year", "the same quarter a year earlier, as it happened"]};
const CMP0 = "target";                         // the default, declared with the figure: never hidden, and what a figure opens against
let CMPNAME = "the main plan";                 // the point compared with, as the History chain names it
function cmps(L0){ if (!L0) return []; const c = Object.assign({}, L0.cmp || {}); if (L0 === (D.live || {}).network && D.cmpat && D.cmpat.inv) c.since = {by: D.cmpat.inv};
  return CORDER.filter(k => c[k] && c[k].by).map(k => ({k: k, name: k === "since" ? "Since " + CMPNAME : CMPW[k][0], word: k === "since" ? "since " + CMPNAME : CMPW[k][1], what: k === "since" ? CMPNAME + " as it stood" : CMPW[k][2], by: c[k].by})); }
// ---- comparators on a table: one standard, for every table that carries one. One order: the plan, then since the point
// compared with, then Target, Prior plan, Prior year. Each is shown or hidden, and all are shown as an amount or as a
// percentage of the comparator, never both: the person's choice, kept in the browser and the same on every table. The
// plan and Target cannot be hidden. A comparator that cannot answer on a table is not offered there; one that answers for
// some figures leaves the others blank. A comparator shows as its difference from the plan; pointing at it gives its own
// value and the other form. Where periods run across, comparators are rows under each measure; where a row is one
// figure, they are columns
const CS = (function(){ let s = null; try { s = JSON.parse(localStorage.getItem("pg-cmp") || "null"); } catch (e){ s = null; }
  s = s && s.show ? s : {show: {since: true, target: true, prior_plan: false, prior_year: false}, pct: false};
  const keep = () => { try { localStorage.setItem("pg-cmp", JSON.stringify(s)); } catch (e){} };
  const on = av => av.filter(c => CFIX[c.k] || s.show[c.k]);
  return {on: on,
    // the choice, above the table: Plan, then a button for each comparator the table can offer, then amount or percent
    bar: av => "<p class='cbar'><span class='lab'>Show</span><b class='on fx'>Plan</b>" + av.map(c => (CFIX[c.k] ? "<b class='on fx'>" : "<a data-cs='" + c.k + "' class='" + (s.show[c.k] ? "on" : "") + "'>") + esc(c.name) + (CFIX[c.k] ? "</b>" : "</a>")).join("") +
      "<span class='seg'><a data-cpct='0' class='" + (s.pct ? "" : "on") + "'>Amount</a><a data-cpct='1' class='" + (s.pct ? "on" : "") + "'>%</a></span></p>",
    // one comparator's figure, as its difference from the plan; marked better or worse from the measure's declared direction
    cell: (plan, comp, ms, f, nm) => { if (comp == null || plan == null || !isFinite(comp) || !isFinite(plan)) return "<td class='cv none'></td>";
      const v = plan - comp; if (Math.abs(v) < 1e-9) return "<td class='cv none' title='" + esc(nm + ": " + f(comp)) + "'>·</td>";
      const can = !!ms.pct && comp > 0, amt = (v > 0 ? "+" : "−") + f(Math.abs(v)), per = can ? (v > 0 ? "+" : "−") + Math.abs(v / comp * 100).toFixed(1) + "%" : null;
      return "<td class='cv" + (ms.dir ? ((v > 0) === (ms.dir > 0) ? " better" : " worse") : "") + "' title='" + esc(nm + ": " + f(comp) + " · " + amt + (can ? " · " + per : " · no percentage for this measure")) + "'>" + (s.pct && can ? per : amt) + "</td>"; },
    toggle: k => { if (!CFIX[k]){ s.show[k] = !s.show[k]; keep(); } }, pct: x => { s.pct = !!x; keep(); }}; })();
// each measure a table carries: which way is better (1 up, −1 down, 0 neither) and whether a percentage of the comparator
// means anything for it. No better direction is declared yet for the material balance or for inventory value: nothing is marked
const CMEAS = {inv_value: {dir: 0, pct: true}, opening: {dir: 0, pct: true}, consumption: {dir: 0, pct: true}, contracted: {dir: 0, pct: true}, additional: {dir: 0, pct: true},
  proposed: {dir: 0, pct: true}, price: {dir: 0, pct: true}, closing: {dir: 0, pct: true}, cover: {dir: 0, pct: true}};
document.addEventListener("click", e => { const b = e.target.closest && e.target.closest("[data-cs],[data-cpct]"); if (!b) return; e.stopPropagation(); e.preventDefault();
  if (b.dataset.cs) CS.toggle(b.dataset.cs); else CS.pct(b.dataset.cpct === "1"); draw(); }, true);
const cmpOf = L0 => { const cs = cmps(L0); return cs.find(c => c.k === CMP0) || cs[0] || null; };   // a figure standing alone reads against its declared default; the others are columns where it is tabled
const money = x => Math.abs(x) >= 1e6 ? "$" + (x / 1e6).toFixed(1) + "M" : "$" + Math.round(x / 1e3).toLocaleString("en-AU") + "k";
const sgn = x => (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toFixed(0) + "%";
// a balance is read at the end of each quarter — the closing figure of its last period — because it is not added over periods
function quarters(){ const last = {}; D.periods.forEach((p, i) => { last["FY" + p.slice(2, 4) + " Q" + (Math.floor((+p.slice(-2) - 1) / 3) + 1)] = i; }); return last; }
// one scope's variance to one comparator, quarter by quarter, over the quarters both hold: a quarter it does not reach is blank and counted, never nought
function vbq(plan, comp){ const Q = quarters(), labels = Object.keys(Q), s = [], out = [];
  labels.forEach(l => { const i = Q[l], a = plan[i], b = comp ? comp[i] : null; if (!b || a == null){ s.push(null); out.push(l); } else s.push(Math.round((a - b) / b * 1000) / 10); });
  const pct = s.filter(x => x != null), avg = pct.length ? pct.reduce((t, x) => t + x, 0) / pct.length : 0;
  return {fig: pct.length ? sgn(avg) : "–", s: s, labels: labels, n: pct.length, left_out: out, line: pct.length ? pct.length + " of " + labels.length + " quarters compared" : "none of these quarters to compare with",
    lah: pct.length ? [sgn(Math.min(...pct)), sgn(avg), sgn(Math.max(...pct))] : []}; }
// the value a live object holds at standard cost, where it carries one (`v`, the plan as the person holds it)
function finOf(L0){ if (!L0 || !L0.cmp) return null; const by = {};
  for (const lab in L0.by){ const v = L0.by[lab].v; if (v) by[lab] = {s: v, fig: money(v.reduce((t, x) => t + (x || 0), 0) / v.length), line: "at standard cost"}; }
  return {name: "Inventory value", sub: "inventory value at period end", by: by}; }
const distOn = n => { const L0 = D.live && D.live[n.live]; return !!(L0 && cmpOf(L0) && S.basis === "fin" && LPICK[n.key] !== "fin"); };
// the inventory value table: a row a quarter end, the plan and then a column a comparator shown, under the one standard
function cmpTable(L0, lab){ const e = L0.by[lab || ""] || L0.by[""], av = cmps(L0), cs = CS.on(av), Q = quarters(), ql = Object.keys(Q);
  if (!e || !e.v || !av.length) return "";
  const col = c => c.by[lab || ""] || (lab ? [] : c.by[""]) || [];
  let h = "<p class='part'>Quarter by quarter</p>" + CS.bar(av) + "<table class='cmpt'><thead><tr><th>Quarter end</th><th>Plan</th>" + cs.map(c => "<th>" + esc(c.name) + "</th>").join("") + "</tr></thead><tbody>" +
    ql.map(l => { const i = Q[l], a = e.v[i]; return "<tr><td>" + esc(l) + "</td><td>" + money(a || 0) + "</td>" + cs.map(c => CS.cell(a || 0, col(c)[i] || null, CMEAS.inv_value, money, c.name)).join("") + "</tr>"; }).join("") + "</tbody></table>";
  cs.forEach(c => { const n = ql.filter(l => !col(c)[Q[l]]).length; if (n) h += "<p class='line'><span>" + esc(c.name) + " does not reach " + n + " of the " + ql.length + " quarters: left blank, not counted.</span></p>"; });
  return h; }
function lv(n, lab){ const L0 = D.live && D.live[n.live];
  if (distOn(n)){ const c = cmpOf(L0), e = L0.by[lab || ""] || L0.by[""], d = Object.assign(vbq((e && e.v) || [], c.by[lab || ""] || (lab ? null : c.by[""])), {c: c});
    return {own: [], peak: d.n ? 1 : 0, fig: d.fig, sub: d.n ? "average variance " + c.word : "nothing to compare with here", line: d.line, qs: d.s, d: d,
      tip: "Inventory compared quarter by quarter — the value held at the end of each quarter against " + c.what + ", the same quarter. A bar a quarter: up where the plan holds more, down where it holds less. The figure is the average, " + c.word + ".",
      says: "Each quarter's closing stock, valued at standard cost, against " + c.what + " at the same quarter end and the same scope."}; }
  const F = L0 && S.basis === "fin" ? finOf(L0) : null, L = F || L0, e = L && (L.by[lab || ""] || L.by[""]); if (!e) return {own: [], peak: 0, fig: "–", sub: "not in this plan", line: ""};
  return {own: e.s, peak: Math.max(0, ...e.s), fig: e.fig, sub: L.sub, line: e.top ? e.top + " · " + e.line : e.line, short: e.line, rows: e.rows}; }
// ---- storage: the pallets of one kind held each period, for one class or all; and how full the space is, which both kinds share
function store(kind, lab){ const B = D.storage.by[lab || ""] || D.storage.by[""] || {raw: {}, fin: {}, cap: {}, end: {}}, cs = D.storage.classes, col = (k, c) => D.periods.map((_, i) => ((B[k][c] || [])[i] || 0)), sum = k => D.periods.map((_, i) => cs.reduce((t, c) => t + ((B[k][c] || [])[i] || 0), 0));
  const all = sum("raw").map((x, i) => x + sum("fin")[i]), own = kind === "all" ? sum("end") : sum(kind), cap = sum("cap"), peak = Math.max(0, ...own), avg = a => a.length ? a.reduce((t, x) => t + x, 0) / a.length : 0, full = Math.max(0, ...all.map((x, i) => cap[i] ? x / cap[i] : 0));
  // one level below the location: each storage class it has space for — the most it holds, and how full that makes the class's space
  const cls = cs.map(c => { const h = col("raw", c).map((x, i) => x + col("fin", c)[i]), k = col("cap", c); return {c: c, end: avg(col("end", c)), use: avg(col("end", c).map((x, i) => k[i] ? x / k[i] : 0)), peak: Math.max(0, ...h), cap: Math.max(0, ...k), full: Math.max(0, ...h.map((x, i) => k[i] ? x / k[i] : 0))}; }).filter(x => x.cap > 0 || x.peak > 0);
  return {own: own, peak: peak, full: full, cls: cls, raw: Math.max(0, ...sum("raw")), fin: Math.max(0, ...sum("fin")), held: avg(own), use: own.map((x, i) => cap[i] ? x / cap[i] : 0), space: Math.max(0, ...cap),
    fig: peak > 0 ? Math.round(avg(own.map((x, i) => cap[i] ? x / cap[i] : 0)) * 100) + "%" : "–", sub: peak > 0 ? "of space used at period end" : "nothing held"}; }
const STIP = "Storage — how much of the space is used: the pallets held at the end of each period, raw materials and finished goods together, over the space there is. The two share one space, so they are counted as one; the raw materials come from the material balance, though no line is drawn from it.";
// ---- how current the opening position is: for each source, the date its stock position is of and when it was last brought in.
// Acted: no model holds either, so the main plan's are staged once and a refresh moves only the dates. A source not loaded is null.
const iso = back => new Date(Date.now() - back * 864e5).toISOString();
function latest(ok){ const a = {}; SOURCES.forEach(x => { a[x] = {asat: iso(1), ref: iso(0)}; }); return {src: a, ok: !!ok}; }
if (!MAIN.open || !MAIN.open.src){ MAIN.open = {src: {"SAP": {asat: iso(4), ref: iso(2)}, "Dynamics": {asat: iso(4), ref: iso(3)}, "Legacy ERP": {asat: iso(6), ref: iso(4)}}, ok: false}; msave(); }
Object.values(V.c || {}).forEach(c => { if (c.open && !c.open.src) delete c.open; });
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], dm = x => { const d = new Date(x); return d.getDate() + " " + MON[d.getMonth()]; }, dtm = x => dm(x) + " " + new Date(x).toTimeString().slice(0, 5);
// a source as my plan has it: mine where I have refreshed it, the main plan's otherwise
const osrc = x => { const mine = vc().open && vc().open.src; return mine && x in mine ? mine[x] : MAIN.open.src[x]; };
// one source, or the total: the oldest as-at and the oldest refresh across the sources, and how many have not loaded
function curr(lab){ if (lab){ const e = osrc(lab); return e ? {as: dm(e.asat), ref: dtm(e.ref), miss: 0} : {as: "not loaded", ref: "–", miss: 1}; }
  const es = SOURCES.map(osrc), ok = es.filter(Boolean), old = f => ok.map(e => e[f]).sort()[0];
  return {as: ok.length ? dm(old("asat")) : "–", ref: ok.length ? dtm(old("ref")) : "–", miss: es.length - ok.length}; }
const CTIP = {as: "As at — the date the stock position is of: what was on hand at the close of that day. On the total it is the oldest across the sources, so the total is never shown as more current than its oldest part; a source that has not loaded is said.",
  ref: "Refreshed — when the position was last brought in. On the total it is the oldest across the sources, which may not be the source the as-at date comes from. A recent refresh does not make the position current: it can bring in a position that is itself days old."};
// ---- the health pie and its measures went with the gaps (ambiguity #343 (j)): the balance's face is the badge below
// the bars of it, inside a box w wide and h either side of the zero line at (x, y)
const bars = (b, x, y, w, h) => { const n = b.up.length, s = w / n, bw = s * .62; let o = "";
  b.up.forEach((u, i) => { const d = b.dn[i], bx = (x - w / 2 + i * s + (s - bw) / 2).toFixed(2);
    if (u) o += "<rect class='up' x='" + bx + "' y='" + (y - u / b.max * h).toFixed(2) + "' width='" + bw.toFixed(2) + "' height='" + (u / b.max * h).toFixed(2) + "'/>";
    if (d) o += "<rect class='dn' x='" + bx + "' y='" + y + "' width='" + bw.toFixed(2) + "' height='" + (d / b.max * h).toFixed(2) + "'/>"; });
  const fn = Math.min(n, P && P.fence != null ? P.fence : 2), fx = x - w / 2 + fn * s;
  if (fn > 0) o = "<rect class='near' x='" + (x - w / 2) + "' y='" + (y - h - 1) + "' width='" + (fn * s).toFixed(2) + "' height='" + (2 * h + 2) + "'/>" + o + "<line class='fence' x1='" + fx.toFixed(2) + "' x2='" + fx.toFixed(2) + "' y1='" + (y - h - 2) + "' y2='" + (y + h + 2) + "'/>";
  return o + "<line class='zero' x1='" + (x - w / 2 - 2) + "' x2='" + (x + w / 2 + 2) + "' y1='" + y + "' y2='" + y + "'/>"; };
const short = (x, u) => { const a = Math.abs(x), t = a >= 1e9 ? [1e9, "B"] : a >= 1e6 ? [1e6, "M"] : a >= 1e3 ? [1e3, "k"] : [1, ""], v = a / t[0]; return (u || "") + (v >= 100 || !t[1] ? Math.round(v) : v.toFixed(1)) + t[1]; };
// choosing a member of a stack is choosing it for the business: every object whose stack is by the same dimension and has that
// member brings it forward too (Total, on all of them). The scope is the dimension the stacks declare, not a rule between two objects.
let CTX = {};
// ---- the gaps (ambiguity #343, #344): what is still at stake on the Material balance, net of what is planned, and whose
// decision it is. Worked on the server (`face/gaps.py`), one figure a period in each measure; here only read and summed.
// A badge offers its own object's facts, each in the measure it is valued in; only the window is shared (ambiguity #382 (a)).
// Both are held in the address; a gap followed marks the chain. Impact is each gap against the plan's Reference (#382 (c)).
const GZ = D.gaps || {gaps: [], measures: [], facts: [], windows: {}, levels: [], fy_end: []};
const GFK = {balance: ((GZ.fact || "").split(",").find(f => (GZ.facts || []).some(x => x.fact === f)) || ((GZ.facts || [])[0] || {}).fact)};
let GW = GZ.window || "year", GF = null, RSP = null;
const gfx = f => (GZ.facts || []).find(x => x.fact === f) || {fact: f, name: f || "", measure: "gross_profit"};
const WINS = [["month", "next month"], ["half", "next half"], ["year", "financial year"], ["total", "total"]];
const KINDW = {short: "shortage", excess: "excess", above_cover: "stock above cover"};
const gmeas = k => GZ.measures.find(m => m.measure === k) || {name: k, stock: false};
const gjud = f => (GZ.judged || {})[f] || {name: f || ""};          // a fact a gap is judged on: its name, measure and limits (#383)
const gover = (xs, idx, stock) => { const v = idx.map(i => xs[i] || 0); return !v.length ? 0 : stock ? v.reduce((a, b) => Math.abs(b) > Math.abs(a) ? b : a, 0) : v.reduce((a, b) => a + b, 0); };
const gfig = (g, m, w) => gover(g.by[m] || [], GZ.windows[w || GW] || [], gmeas(m).stock);
const gown = (g, w) => gfig(g, gfx(g.fact).measure, w);          // a gap in the measure its fact is valued in
// the movements against the Reference over the window, grown and shrunk apart, never netted (#382 (c))
function gmv(gs, w){ const idx = GZ.windows[w || GW] || []; let up = 0, dn = 0;
  gs.forEach(g => { if (!g.moved) return; const st = gmeas(gfx(g.fact).measure).stock; up += gover(g.moved.up, idx, st); dn += gover(g.moved.down, idx, st); }); return {up: up, dn: dn}; }
const gamt = x => gmoney(Math.abs(x)).replace(/^[+−]/, "");
function gimp(gs){ if (!GZ.reference) return ""; const m = gmv(gs), u = m.up >= .5, d = m.dn <= -.5;
  return !u && !d ? "unchanged since " + GZ.reference_name : (u ? "↑ " + gamt(m.up) + " more" : "") + (u && d ? " · " : "") + (d ? "↓ " + gamt(m.dn) + " less" : "") + " since " + GZ.reference_name; }
const gname = g => g.label + " · " + g.plant_name + " " + KINDW[g.kind];
// the gaps in view on the Material balance: the material followed and the plant stepped to, or every one
function gapsIn(lab){ return GZ.gaps.filter(g => (!S.focus || g.material === S.focus) && (!lab || g.plant_name === lab)); }
function gmoney(x){ const a = Math.abs(x), s = x < -0.5 ? "−" : x > 0.5 ? "+" : "";
  return s + "$" + (a >= 1e6 ? (a / 1e6).toFixed(a >= 1e7 ? 0 : 1) + "M" : a >= 1e3 ? Math.round(a / 1e3) + "k" : Math.round(a)); }
// the link at the foot: the responses planned and open, counted across the gaps in view
function gresp(gs){ const p = gs.reduce((t, g) => t + g.responses.filter(r => r.planned).length, 0), o = gs.reduce((t, g) => t + g.responses.filter(r => !r.planned).length, 0);
  return p && o ? p + " planned · " + o + " open" : p ? p + " planned response" + (p > 1 ? "s" : "") : o + " response" + (o > 1 ? "s" : "") + " open"; }
// the address keeps each object's fact and the window (ambiguity #382 (a)), as it keeps what presents
function gaddr(){ try { const u = new URL(location.href); u.searchParams.delete("measure"); u.searchParams.set("fact", Object.values(GFK).join(",")); u.searchParams.set("window", GW); history.replaceState(null, "", u); } catch (e) {} }
function gpick(kind){ return e => { e.preventDefault(); e.stopPropagation(); clearTimeout(clickT);
  const same = GZ.windows.half && GZ.windows.year && GZ.windows.half.join() === GZ.windows.year.join();
  menu.innerHTML = kind === "m" ? "<p class='mh'>Fact</p>" + (GZ.facts || []).map(f => "<button type='button' data-gk='" + f.fact + "'" + (f.fact === GFK.balance ? " class='cur'" : "") + ">" + esc(f.name) + "<small>in " + esc(gmeas(f.measure).name) + "</small></button>").join("")
    : "<p class='mh'>Window</p>" + WINS.map(w => "<button type='button' data-gw='" + w[0] + "'" + (w[0] === GW ? " class='cur'" : "") + ">" + esc(w[1]) + (same && (w[0] === "half" || w[0] === "year") ? "<small>the same periods as the " + (w[0] === "half" ? "financial year" : "next half") + "</small>" : "") + "</button>").join("");
  menu.style.left = e.pageX + "px"; menu.style.top = e.pageY + "px"; menu.hidden = false; }; }
// the badge (ambiguity #343 (h), (j)): the figure in front over the window, the measure and the window in words, a mark a rolling
// quarter, whose decision it is, and the responses. Emphasis — the outline and the figure heavier at each level — on the person's own gaps only
function badge(g, n, lab){ const all = gapsIn(lab), fx = gfx(GFK.balance), of = all.filter(q => q.fact === fx.fact), gs = of.filter(q => !q.gone), x = n.x, y = n.y;
  g.appendChild(el("text", {class: "name", x: x, y: y - 46, "text-anchor": "middle"}, n.label));
  if (!all.length){ g.appendChild(el("text", {class: "sub", x: x, y: y + 2, "text-anchor": "middle"}, "holds")); return; }
  if (GZ.reference){ const m = gmv(all); if (m.up >= .5 || m.dn <= -.5) g.classList.add("moved"); }      // its facts moved since the Reference: it draws attention
  const own = gs.filter(q => q.mine), lv = gs.length ? Math.max(...gs.map(q => q.level)) : 0, olv = own.length ? Math.max(...own.map(q => q.level)) : -1;
  g.classList.add(olv < 0 ? "gl" : "g" + olv);
  const v = gs.reduce((t, q) => t + gown(q), 0), b = el("g", {class: "badge"});
  b.appendChild(el("title", {}, gs.length === 1 ? gname(gs[0]) + " — " + gs[0].says + ". What is still at stake, as the plan stands; the local reading: settled here, with nothing else in the plan moved." :
    gs.length + " gaps here, each counted once. What is still at stake, as the plan stands; the local reading: each settled here, with nothing else in the plan moved."));
  b.appendChild(el("text", {class: "fig", x: x, y: y - 20, "text-anchor": "middle"}, gs.length ? gmoney(v) : "holds"));
  const mw = el("text", {class: "sub mw", x: x, y: y - 6, "text-anchor": "middle"}), t1 = el("tspan", {class: "pickw"}, fx.name), t2 = el("tspan", {class: "pickw"}, (WINS.find(w => w[0] === GW) || WINS[2])[1]);
  t1.addEventListener("click", gpick("m")); t2.addEventListener("click", gpick("w")); mw.appendChild(t1); mw.appendChild(el("tspan", {}, " · ")); mw.appendChild(t2); b.appendChild(mw);
  if (GZ.reference) b.appendChild(el("text", {class: "sub imp", x: x, y: y + 3, "text-anchor": "middle"}, gimp(of)));     // impact: what moved since the Reference
  // the profile: a mark a run of three periods from the first, the financial year's ends ruled, the window in ink
  const st = gmeas(fx.measure).stock, np = (GZ.periods || []).length, nq = Math.ceil(np / 3), qv = [], win = new Set(GZ.windows[GW] || []);
  for (let i = 0; i < nq; i++){ const idx = [i * 3, i * 3 + 1, i * 3 + 2].filter(k => k < np); qv.push({v: gs.reduce((t, q) => t + gover(q.by[fx.measure] || [], idx, st), 0), ink: idx.some(k => win.has(k))}); }
  const mx = Math.max(1, ...qv.map(q => Math.abs(q.v))), W = 80, bw = W / Math.max(1, nq), x0 = x - W / 2, base = y + 17;
  qv.forEach((q, i) => { const h = Math.max(q.v ? 1 : .6, Math.abs(q.v) / mx * 12); b.appendChild(el("rect", {class: "pq" + (q.ink ? " ink" : ""), x: x0 + i * bw + .6, y: base - h, width: Math.max(1, bw - 1.2), height: h})); });
  b.appendChild(el("line", {class: "pbase", x1: x0, x2: x0 + W, y1: base + .5, y2: base + .5}));
  (GZ.fy_end || []).forEach(p => { const xx = x0 + p / 3 * bw; b.appendChild(el("line", {class: "pfy", x1: xx, x2: xx, y1: base - 13, y2: base + 2})); });
  // whose decision: nothing said for its owner's own; the review the fact names, or the reviews after, and the fact it was reached on if not the one in front (#383 (f))
  const top = gs.find(q => q.level === lv);
  if (lv > 0){ b.appendChild(el("text", {class: "lvl", x: x, y: y + 30, "text-anchor": "middle"}, top.level_name || GZ.levels[lv]));
    if (top.behind && top.behind !== fx.fact) b.appendChild(el("text", {class: "sub on", x: x, y: y + 37, "text-anchor": "middle"}, "on " + gjud(top.behind).name.toLowerCase())); }
  if (!gs.length){ g.appendChild(b); return; }
  const ln = el("text", {class: "sub rsp", x: x, y: y + 47, "text-anchor": "middle"}, gresp(gs));
  ln.addEventListener("click", e => { e.stopPropagation(); clearTimeout(clickT); RSP = {lab: lab}; S.sel = null; G = null; draw(); });
  b.appendChild(ln); g.appendChild(b); }
// the responses, opened from the link: gap by gap, each response planned or open, with the way to the screen that plans it (#343 (m))
function respPart(){ const gs = gapsIn(RSP.lab).filter(g => !g.gone).sort((a, b) => Math.abs(gown(b)) - Math.abs(gown(a)) || b.level - a.level), sc = D.screens && D.screens.balance;
  let h = "<button class='pg-x' type='button' data-rclose title='close'>×</button><h3>Responses</h3><p class='what'>" + (D.look ? D.stands || "" : "") +
    "Planned: a row standing in the plan presenting for the gap's material and plant. Each is planned on the material's own screen.</p>";
  gs.forEach(g => { const to = sc ? sc.url + "&material=" + encodeURIComponent(g.material) + "&plant=" + encodeURIComponent(g.plant) : null;
    h += "<p class='part'>" + esc(gname(g)) + "</p><p class='line'><b>" + gmoney(gown(g)) + "</b> <span>" + esc(gfx(g.fact).name) + " · " + esc((WINS.find(w => w[0] === GW) || WINS[2])[1]) +
      (g.level > 0 ? " · " + esc(g.level_name || GZ.levels[g.level]) + (g.behind && g.behind !== g.fact ? ", on " + esc(gjud(g.behind).name.toLowerCase()) : "") : "") + (GZ.reference ? " · " + esc(gimp([g])) : "") + "</span></p><table><tbody>" +
      g.responses.map(r => "<tr><td>" + esc(r.name) + "</td><td>" + (r.planned ? "<b>planned</b>" : "open") + "</td><td>" +
        (to ? "<a href='" + esc(to) + "'>" + (r.planned ? "see it" : "plan it") + "</a>" : "") +
        (r.response === "buy" && !r.planned && !LOOK && D.actions.length ? " · <a href='#' data-gbuy='" + esc(g.material) + "'>propose</a>" : "") + "</td></tr>").join("") + "</tbody></table>"; });
  return h + "<p class='what'>What an open response would do before it is planned is not worked yet.</p>"; }
// opened, the Material balance lists the gaps in view, each with its figure in front and whose decision it is
function gapsPart(){ const gs = gapsIn(S.layer.balance || null);
  const open = gs.filter(g => !g.gone);
  return "<p class='part'>Gaps · " + esc((WINS.find(w => w[0] === GW) || WINS[2])[1]) + " · local" + (GZ.reference ? " · against " + esc(GZ.reference_name) : "") + "</p>" + (gs.length ? gs.map(g => "<p class='line'><b>" + (g.gone ? "none now" : gmoney(gown(g))) + "</b> <span>" + esc(gname(g)) + " · " + esc(gfx(g.fact).name) +
    (g.level > 0 ? " · " + esc(g.level_name || GZ.levels[g.level]) : "") + (GZ.reference ? " · " + esc(gimp([g])) : "") + "</span>" +
    (GZ.reference && D.why && g.fact ? " <a href='" + esc(D.why.replace("__F__", encodeURIComponent(g.fact)) + "?material=" + encodeURIComponent(g.material) + "&plant=" + encodeURIComponent(g.plant)) + "'>why it moved</a>" : "") + "</p>").join("") + (open.length ? "<p class='line'><span><a href='#' data-gresp>" + esc(gresp(open)) + "</a></span></p>" : "") : "<p class='line'><span>holds</span></p>"); }
// what the graph opens on (ambiguity #343 (k)): the person's own gaps, object by object — here the Material balance alone — each
// object's largest first, no numbers, each with its level and its responses. No list across the plan; none for who prepares nothing
function gapList(){ const box = document.getElementById("pg-gaps"); if (!box) return;
  const mine = GZ.prepares ? GZ.gaps.filter(g => g.mine && !g.gone) : [];
  if (!mine.length || S.big){ box.hidden = true; return; }
  mine.sort((a, b) => Math.abs(gown(b)) - Math.abs(gown(a)) || b.level - a.level);
  box.hidden = false;
  box.innerHTML = "<p class='mh'>Your gaps · " + esc((WINS.find(w => w[0] === GW) || WINS[2])[1]) + "</p><p class='ob'>Material balance <span>local</span></p>" +
    mine.map(g => { const i = GZ.gaps.indexOf(g); return "<a href='#' data-gap='" + i + "' class='" + (GF === i ? "on" : "") + "'>" + esc(g.label + " · " + g.plant_name) + "<small>" + esc(g.says) +
      (g.level > 0 ? " · " + esc(g.level_name || GZ.levels[g.level]) : "") + (GZ.reference ? " · " + esc(gimp([g])) : "") + " · " + esc(gresp([g])) + "</small></a>" +
      (GZ.ask ? "<a class='ask' href='" + esc(GZ.ask + "&tick=" + encodeURIComponent(g.material + "|" + g.plant + "|" + g.kind) + "#gaps") + "' title='open My plan at Your gaps with this gap ticked'>ask</a>" : ""); }).join(""); }
document.addEventListener("click", e => {
  const a = e.target.closest("[data-gk],[data-gw]"); if (a){ e.preventDefault(); if (a.dataset.gk) GFK.balance = a.dataset.gk; else GW = a.dataset.gw; menu.hidden = true; gaddr(); draw(); return; }
  const f = e.target.closest("[data-gap]"); if (f){ e.preventDefault(); const i = +f.dataset.gap, g = GZ.gaps[i]; GF = GF === i ? null : i;
    if (GF !== null){ S.focus = g.material; setLayer("balance", g.plant_name); } draw(); return; }
  if (e.target.closest("[data-gresp]")){ e.preventDefault(); RSP = {lab: S.layer.balance || null}; draw(); return; }
  if (e.target.closest("[data-rclose]")){ e.preventDefault(); RSP = null; draw(); return; }
  const b = e.target.closest("[data-gbuy]"); if (b){ e.preventDefault(); const ac = D.actions.find(x => x.key === "propose_purchases"); if (!ac) return;
    S.focus = b.dataset.gbuy; RSP = null; G = {action: ac}; P = {action: ac, scope: S.focus, fence: ac.fence, uplift: ac.uplift, cpi: !!ac.cpi}; draw(); }
});
// the chain, marked for the gap followed (ambiguity #343 (l)): the objects after it towards demand carry it, naming it; an object
// before it holding newer content or changed here is named as behind it. Which change caused a gap is not worked out
function chainMark(g, n){ if (GF === null || n.key === "balance") return; const gp = GZ.gaps[GF]; if (!gp) return;
  const carriers = new Set(), seen = ["balance"];
  while (seen.length){ const k = seen.pop(); D.links.forEach(l => { if (l.to === k && !carriers.has(l.from) && (at(l.from) || {}).kind !== "assumption"){ carriers.add(l.from); seen.push(l.from); } }); }
  const feeds = new Set(D.links.filter(l => (l.to === "balance") || (l.on === "requirements")).map(l => l.from));
  let say = null;
  if (carriers.has(n.key)) say = "carries the " + gp.label.toLowerCase() + " " + KINDW[gp.kind];
  else if (feeds.has(n.key) && OBJ[n.key]){ const st = cstate(n.key); if (st.up || st.mod) say = "behind the " + gp.label.toLowerCase() + " " + KINDW[gp.kind]; }
  if (say) g.appendChild(el("text", {class: "sub carry", x: n.x, y: n.y + (n.kind === "assumption" ? 27 : -52), "text-anchor": "middle"}, say)); }
function setLayer(key, lab){ const dim = STACK[key].dim; CTX = {};
  for (const k in STACK){ if (STACK[k].dim !== dim || (lab && STACK[k].members.indexOf(lab) < 0)) continue; if ((S.layer[k] || null) !== (lab || null) && k !== key) CTX[k] = 1; if (lab) S.layer[k] = lab; else delete S.layer[k]; }
  setTimeout(() => { CTX = {}; }, 60); }
S.layer = S.layer || {}; for (const k in S.layer) if (!STACK[k] || STACK[k].members.indexOf(S.layer[k]) < 0) delete S.layer[k];
const inP = m => P && (P.scope === null ? (!P.set || !!P.set[m.key]) : P.scope === m.key);
// a node's series for a material under a basis, with the proposal shown laid over it
function ser(m, key, basis){
  const lay = S.layer && S.layer[key];           // a layer of the stack in front: that member's own series
  const src = lay && STACK[key] ? (m.plants || []).find(p => p.label === lay) : m; if (!src) return null;
  const b = src === m ? m.series[key][basis] : (src[key] ? src[key][basis] : null);
  if (!b || !inP(m) || key !== "balance") return b;
  const pr = propose(src, P.fence, P.uplift), fin = basis === "fin";
  return {req: b.req, plan: b.plan.map((x, i) => (x || 0) + (key === "balance" ? (fin ? pr.cumval[i] : pr.cum[i]) : (fin ? pr.val[i] : pr.q[i])))};
}
const mem = () => M.find(m => m.key === S.focus) || null;
// the look-again mark (face/again.py), the one markup every page uses, set on the graph in a foreignObject (ambiguity #394)
const againAt = (g, k, x, y) => { const h = (D.again || {})[k]; if (!h) return; const fo = el("foreignObject", {class: "againat", x: x - 11, y: y - 11, width: 22, height: 22});
  fo.innerHTML = "<div xmlns='http://www.w3.org/1999/xhtml' class='againbox'>" + h + "</div>"; g.appendChild(fo); };
// worked from a bill not yet in the ERP (ambiguity #403 (d)): a dashed square, its note on hover
const erpAt = (g, k, x, y) => { const h = (D.not_in_erp || {})[k]; if (!h) return; const t = el("g", {class: "unerp", transform: "translate(" + x + " " + y + ")"});
  t.appendChild(el("rect", {x: -6, y: -6, width: 12, height: 12, rx: 2})); t.appendChild(el("title", {}, h)); g.appendChild(t); };
const erpPart = k => (D.not_in_erp || {})[k] ? "<p class='line'><span><b>" + esc(D.not_in_erp[k]) + "</b></span></p>" : "";
const el = (tag, attrs, text) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; return e; };
const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const tol = () => 0;                          // no tolerance typed on the graph (ambiguity #343 (j)): below the cover planned is outside
function num(x, unit){
  if (x == null || isNaN(x)) return "–";
  if (Math.abs(x) < 0.005) x = 0;
  const a = Math.abs(x), d = a >= 1000 ? 0 : a >= 10 ? 1 : 2;
  const s = x.toLocaleString("en-AU", {minimumFractionDigits: 0, maximumFractionDigits: d});
  return unit === "$" ? (x < 0 ? "-$" + s.slice(1) : "$" + s) : s;
}
const pct = x => (x == null || !isFinite(x)) ? "–" : (x * 100).toLocaleString("en-AU", {maximumFractionDigits: 1}) + "%";
// a series as rows: a row per period — requirement, plan, variance, whether outside tolerance
function rowsOf(b){
  if (!b) return null;
  const t = tol();
  return D.periods.map((p, i) => { const r = b.req[i], pl = b.plan[i];
    const v = (r == null || pl == null) ? null : pl - r;
    return {p: p, req: r, plan: pl, v: v, out: v != null && Math.abs(v) > t * Math.abs(r || 0) + 1e-9}; });
}
// every material together: money adds, quantities do not
function sumFin(key){
  const bs = M.map(m => ser(m, key, "fin"));
  if (bs.some(b => !b)) return null;
  const add = f => D.periods.map((_, i) => bs.reduce((a, b) => a + (f(b)[i] || 0), 0));
  return {req: add(b => b.req), plan: add(b => b.plan)};
}
const basisOf = (key, m) => m ? ser(m, key, S.basis) : (S.basis === "fin" ? sumFin(key) : null);
// over the horizon: a flow adds, a balance is its last period
function over(key, rs){
  const stock = META[key].stock, pick = f => stock ? f(rs[rs.length - 1]) : rs.reduce((a, r) => a + (f(r) || 0), 0);
  const req = pick(r => r.req), plan = pick(r => r.plan);
  return {req: req, plan: plan, v: plan - req, out: rs.filter(r => r.out).length};
}
// what a node shows under the lenses, for one material at a plant (m) or for all of them (m null)
function figure(key, m){
  if ((D.closed || {})[key]) return {fig: "", sub: "", out: 0, rs: null};      // closed to this reader: no figure in any lens (ambiguity #376)
  if (!m && S.basis === "phys" && S.view !== "var")      // quantities of different materials do not add, and a count of exceptions is a variance
    return {fig: M.filter(x => ser(x, key, "phys")).length + " materials", sub: "quantities do not add · open one, or read in money", out: 0, rs: null};
  if (!m && S.basis === "phys"){
    const n = M.filter(x => { const rs = rowsOf(ser(x, key, "phys")); return rs && rs.some(r => r.out); }).length;
    return {fig: n + " of " + M.filter(x => ser(x, key, "phys")).length, sub: "materials below cover · open one for its quantity", out: n, rs: null};
  }
  const rs = rowsOf(basisOf(key, m));
  if (!rs && m && S.layer[key] && S.basis === "phys") return {fig: "–", sub: "not made at " + S.layer[key], out: 0, rs: null};
  if (!rs) return {fig: "not valued", sub: "no money figure is held here", out: 0, rs: null};
  const o = over(key, rs), unit = S.basis === "fin" ? "$" : m.series[key].unit, u = S.basis === "fin" ? "" : " " + unit;
  const when = META[key].stock ? "at the last period" : "over " + rs.length + " periods";
  if (T() === "periods") return {fig: o.out + " of " + rs.length, sub: "periods below cover", out: o.out, rs: rs};
  if (E() === "pct"){
    if (S.view === "req") return {fig: num(o.req, unit) + u, sub: "requirements, the base · " + when, out: o.out, rs: rs};
    return {fig: pct(o.req ? (S.view === "plan" ? o.plan : o.v) / Math.abs(o.req) : null), sub: (S.view === "plan" ? "plan" : "variance") + " over requirements · " + when, out: o.out, rs: rs};
  }
  const x = S.view === "req" ? o.req : S.view === "plan" ? o.plan : o.v;
  return {fig: (S.view === "var" && x > 0 ? "+" : "") + num(x, unit) + u, sub: ({req: "requirements", plan: "plan", var: "variance"})[S.view] + " · " + when, out: o.out, rs: rs};
}
// the same small series, as markup, for where an object's content is written and not drawn (brought forward)
function sparkHTML(rs){ const f = r => S.view === "req" ? r.req : S.view === "plan" ? r.plan : r.v, ys = rs.map(f).map(v => v == null ? 0 : v), lo = Math.min(0, ...ys), hi = Math.max(0, ...ys), span = (hi - lo) || 1, w = 150, h = 22;
  const px = i => rs.length > 1 ? i * w / (rs.length - 1) : w / 2, py = v => h - (v - lo) / span * h;
  return "<svg class='sp' viewBox='-2 -2 " + (w + 4) + " " + (h + 4) + "'><line class='zero' x1='0' x2='" + w + "' y1='" + py(0).toFixed(1) + "' y2='" + py(0).toFixed(1) + "'/><polyline class='spark' points='" + ys.map((v, i) => px(i).toFixed(1) + "," + py(v).toFixed(1)).join(" ") + "'/></svg>"; }
function spark(g, rs, x, y, w, h){
  const f = r => S.view === "req" ? r.req : S.view === "plan" ? r.plan : r.v;
  const ys = rs.map(f).map(v => v == null ? 0 : v), lo = Math.min(0, ...ys), hi = Math.max(0, ...ys), span = (hi - lo) || 1;
  const px = i => x + (rs.length > 1 ? i * w / (rs.length - 1) : w / 2), py = v => y + h - (v - lo) / span * h;
  g.appendChild(el("line", {class: "zero", x1: x, x2: x + w, y1: py(0), y2: py(0)}));
  g.appendChild(el("polyline", {class: "spark", points: ys.map((v, i) => px(i).toFixed(1) + "," + py(v).toFixed(1)).join(" ")}));
  rs.forEach((r, i) => { if (r.out) g.appendChild(el("circle", {class: "dot", cx: px(i), cy: py(ys[i]), r: 2.1})); });
}
const at = k => D.nodes.find(n => n.key === k);
// a stack: at rest the object's other layers lie exactly behind the one in front — nothing of them shows. Pointing at the
// object fans them out a little to the upper right, each named beside its edge; a click on one brings it to the front.
// The total is a layer like the rest.
const LAY = (e, v) => e.setAttribute("transform", "translate(" + v[0].toFixed(1) + " " + v[1].toFixed(1) + ")");
// which way a stack fans: to the side with more room — the nearer other object, at about its height or above, decides
function fanLeft(n){ const p = spot(n.key); let l = 1e9, r = 1e9;
  D.nodes.forEach(o => { if (o.key === n.key || (S.big && o.ghost)) return; const q = spot(o.key), dy = q.y - p.y; if (dy > 70 * p.s || dy < -230 * p.s) return; const dx = q.x - p.x; if (Math.abs(dx) < 60 * p.s) return;      // straight above or below: in the way of both sides alike, so it decides nothing
    if (dx > 0) r = Math.min(r, dx); else l = Math.min(l, -dx); });
  return l > r; }
function stack(g, n, m){ const L = fanLeft(n), sg = L ? -1 : 1; if (L) g.classList.add("fl"); const cur = S.layer[n.key] || null, back = [null].concat(STACK[n.key].members).filter(x => x !== cur).slice(0, 3), R = 78;
  const shape = () => n.kind === "assumption" ? el("rect", {x: n.x - 88, y: n.y - 31, width: 176, height: 62}) : n.kind === "flow" ? el("circle", {cx: n.x, cy: n.y, r: R}) : el("polygon", {points: hex(n.x, n.y, R + 8)});
  const out = lab => { if (n.pal){ return {fig: D.pallets[(lab && n.pals[lab]) || n.pal].says, sub: ""}; } if (n.live){ const x = lv(n, lab); return {fig: x.fig + (/^[$+−–]|%$/.test(x.fig) ? "" : " cases"), sub: ""}; } if (n.store){ const x = store(n.store, lab); return {fig: x.peak > 0 ? x.fig + " used" : "nothing held", sub: ""}; } if (n.key === "opening"){ const c = curr(lab); return {fig: c.miss && lab ? "not loaded" : "as at " + c.as + " · refreshed " + c.ref, sub: ""}; } const keep = S.layer[n.key]; if (lab) S.layer[n.key] = lab; else delete S.layer[n.key]; let f; try { f = figure(n.key, m); } finally { if (keep) S.layer[n.key] = keep; else delete S.layer[n.key]; } return f; };
  const ex = n.kind === "assumption" ? 90 : 58, ey = n.kind === "assumption" ? -33 : -58;      // the upper right of the shape, where a fanned layer's edge shows
  back.slice().reverse().forEach((lab, ri) => { const slot = back.length - ri, c = shape(), f = out(lab), name = lab || "Total";
    // it comes to the front from where it stood fanned out
    const take = e => { e.stopPropagation(); clearTimeout(clickT); c._cur = [sg * slot * 15, -slot * 15]; setLayer(n.key, lab); draw(); };
    c.setAttribute("class", "shape lay lay" + slot); mv(c, "y" + n.key + (lab || "*"), [0, 0], LAY); c.addEventListener("click", take);
    c.appendChild(el("title", {}, "One of the parts this object is made up of. Click to bring it forward.")); g.appendChild(c);
    // its name is written on the layer itself, curved along its upper right just inside the edge — hidden behind the layer in
    // front while in line, read in the band that shows when fanned. (A shape that is not round: the name beside it, as before.)
    let t; const says = (D.closed || {})[n.key] ? "" : n.key === "balance" && D.gaps ? (gapsIn(lab).some(q => q.fact === GFK.balance && !q.gone) ? gmoney(gapsIn(lab).filter(q => q.fact === GFK.balance && !q.gone).reduce((t, q) => t + gown(q), 0)) : "holds") : f.fig;
    if (n.kind !== "assumption"){ const id = "arc-" + n.key + "-" + slot, r = R - 12.5;
      // round: along the arc from its top to its right. Six-sided: along its upper right side, just inside it.
      g.appendChild(el("path", {id: id, fill: "none", stroke: "none", d: n.kind === "flow" ? (L ? "M" + (n.x - r) + "," + n.y + "A" + r + "," + r + " 0 0 1 " + n.x + "," + (n.y - r) : "M" + n.x + "," + (n.y - r) + "A" + r + "," + r + " 0 0 1 " + (n.x + r) + "," + n.y)
        : L ? "M" + (n.x - 75) + "," + (n.y - 1) + "L" + (n.x - 38.4) + "," + (n.y - 64.5) : "M" + (n.x + 38.4) + "," + (n.y - 64.5) + "L" + (n.x + 75) + "," + (n.y - 1)}));
      t = el("text", {class: "laylab lay" + slot}); const tp = el("textPath", {href: "#" + id, startOffset: "50%", "text-anchor": "middle"}, name + "   "); tp.appendChild(el("tspan", {}, says)); t.appendChild(tp);
    } else {      // square: along its top edge, to the right, in the band that shows when it fans
      t = el("text", {class: "laylab lay" + slot, x: n.x + sg * 82, y: n.y - 20.5, "text-anchor": L ? "start" : "end"}, name + "   "); t.appendChild(el("tspan", {}, f.fig)); }
    t.addEventListener("click", take); g.appendChild(t); }); }
const dia = (x, y, r) => [[0, -r], [r, 0], [0, r], [-r, 0]].map(q => (x + q[0]) + "," + (y + q[1])).join(" ");
// of what feeds a review, how much is ready: completed, of those someone prepares
const meets = k => { const p = MAIN.proc[k]; return p ? new Date(p.due).toLocaleDateString("en-AU", {weekday: "short", day: "numeric", month: "short"}) : "not set"; };
const ready = k => { const ds = OBJ[k].deps.map(pstate).filter(Boolean); return [ds.filter(s => s.p.done).length, ds.length]; };
const hex = (x, y, r) => [0, 1, 2, 3, 4, 5].map(i => (x + r * Math.cos(Math.PI / 3 * i)).toFixed(1) + "," + (y + r * Math.sin(Math.PI / 3 * i)).toFixed(1)).join(" ");
function ask(key){ return e => {
  const acts = D.actions.filter(a => a.on.indexOf(key) >= 0);
  if (!acts.length) return;
  e.preventDefault(); e.stopPropagation();
  menu.innerHTML = acts.map(a => "<button type='button' data-act='" + esc(a.key) + "'>" + esc(a.label) + "</button>").join("");
  menu.style.left = e.pageX + "px"; menu.style.top = e.pageY + "px"; menu.hidden = false; }; }
document.addEventListener("click", e => { const b = e.target.closest("[data-act]");
  if (b){ const a = D.actions.find(x => x.key === b.dataset.act); G = {action: a}; P = {action: a, scope: a.plain ? null : S.focus, fence: a.fence, uplift: a.uplift, cpi: !!a.cpi}; if (a.plain) S.focus = null; S.sel = null; draw(); }
  menu.hidden = true; });
// the action's dialog: one sentence, every choice in it already made; change only what needs changing
function guide(){
  const a = G.action, per = D.periods, ms = M.filter(inP);
  const tv = ms.reduce((t, m) => { return t + propose(m, P.fence, P.uplift).value; }, 0);
  if (a.plain){                              // nothing to choose: what it did, and what it could not
    const filled = ms.reduce((t, m) => t + propose(m, P.fence, P.uplift).q.filter(x => x > 0).length, 0);
    const left = ms.reduce((t, m) => t + propose(m, P.fence, P.uplift).close.filter((c, i) => c < (m.moves.cover[i] || 0) - 1e-6).length, 0);
    return "<button class='pg-x' type='button' data-unpropose title='remove'>×</button><div class='pg-guide'><h3>" + esc(a.label) + "</h3>" +
      "<p>for " + (P.set ? "<b>" + ms.length + "</b> of " + M.length + " materials · <a href='#' data-all>all</a>" : "every key raw material · <a href='#' data-choose>choose</a>") + "</p>" +
      (P.set ? "<div class='pg-chips'>" + M.map(m => "<button type='button' data-toggle='" + esc(m.key) + "' class='" + (P.set[m.key] ? "on" : "") + "'>" + esc(m.label) + "</button>").join("") + "</div>" : "") +
      "<p><b>" + filled + "</b> gaps filled with proposed receipts, <b>" + num(tv, "$") + "</b> <span class='what'>at average cost, moved with CPI</span></p>" +
      (left ? "<p><b>" + left + "</b> left open <span class='what'>inside the time fence</span></p>" : "") + "<p class='what' style='margin:0'>shown, not placed</p></div>";
  }
  return "<button class='pg-x' type='button' data-unpropose title='remove'>×</button><div class='pg-guide'><h3>" + esc(a.label) + "</h3>" +
    "<p>for <select data-g='scope'><option value=''>every key raw material</option>" +
    M.map(m => "<option value='" + esc(m.key) + "'" + (m.key === P.scope ? " selected" : "") + ">" + esc(m.label) + "</option>").join("") + "</select></p>" +
    "<p>after the first <input type='number' min='0' max='" + per.length + "' data-g='fence' value='" + P.fence + "'> periods <span class='what'>the time fence</span></p>" +
    "<p>at <input type='number' min='0' data-g='uplift' value='" + P.uplift + "'> % above average cost <span class='what'>in the first period of planned receipts</span></p>" +
    "<p class='tot'><b>" + num(tv, "$") + "</b> <span class='what'>shown, not placed</span></p></div>";
}
side.addEventListener("change", e => { const t = e.target, g = t.dataset.g; if (!P || !g) return;
  if (g === "scope"){ P.scope = t.value || null; S.focus = P.scope; } else P[g] = Math.max(0, parseFloat(t.value) || 0);
  draw(); });
// the dialog floats over the graph and is moved by its heading
let pos = null;
side.addEventListener("pointerdown", e => {
  if (!e.target.closest("h3")) return;
  const wrap = document.getElementById("pg-wrap").getBoundingClientRect(), box = side.getBoundingClientRect(), dx = e.clientX - box.left, dy = e.clientY - box.top;
  const move = ev => { pos = {x: Math.max(0, Math.min(wrap.width - 60, ev.clientX - wrap.left - dx)), y: Math.max(0, ev.clientY - wrap.top - dy)}; place(); };
  const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
  window.addEventListener("pointermove", move); window.addEventListener("pointerup", up); e.preventDefault();
});
function place(){ if (pos){ side.style.left = pos.x + "px"; side.style.top = pos.y + "px"; side.style.right = "auto"; } }
// one material's movements with a proposal, or with none: what the movement schedule shows, and what it is compared with
function movesOf(m, px){ const mv = m.moves, on = !!px && (px.scope === null ? (!px.set || !!px.set[m.key]) : px.scope === m.key), z = D.periods.map(() => 0);
  const pr = on ? propose(m, px.fence, px.uplift, px.cpi) : {q: z, cum: z, close: mv.closing.map(x => x || 0), price: z};
  return {opening: mv.opening.map((x, i) => (x || 0) + (i ? pr.cum[i - 1] : 0)), consumption: mv.consumption.map(x => -(x || 0)), contracted: mv.contracted, additional: mv.additional,
    proposed: pr.q, price: pr.q.map((x, i) => x ? pr.price[i] : null), closing: pr.close, cover: mv.cover}; }
// the movement schedule with the proposed row: one material's movements, or every material's proposed purchases. One
// material's carries the comparators under each row, by the standard: since the point compared with is the same movements
// with the purchases proposed as they stood there (none, on the main plan); Target, Prior plan and Prior year cannot answer
// for a quantity of material and are not offered
function schedule(){
  const m = mem(), PC = D.cmpat ? unpackP(D.cmpat.prop) : null, cmpOn = !!(D.hist && D.cmpat);
  below.hidden = !P && !(m && PC); if (below.hidden) return;
  const fence = (P || PC).fence, per = D.periods, th = "<th></th>" + per.map((p, i) => "<th class='" + (i < fence ? "fenced" : "") + "'>" + esc(p) + "</th>").join("");
  const cells = xs => xs.map((x, i) => "<td class='" + (i < fence ? "fenced" : "") + "'>" + (x ? num(x) : (x === 0 ? "" : "–")) + "</td>").join("");
  if (m && (!P || inP(m) || PC)){
    const a = movesOf(m, P), av = cmpOn ? [{k: "since", name: "Since " + CMPNAME, mv: movesOf(m, PC)}] : [], cs = CS.on(av), u = esc(m.unit), say = P ? (P.action.plain ? "receipts" : "purchases") : "purchases";
    const ROWS = [["opening", "Opening"], ["consumption", "Consumption"], ["contracted", "Contracted receipts"], ["additional", "Additional receipts"], ["proposed", "Proposed " + say, "new"], ["price", "at, $ a " + u], ["closing", "Closing"], ["cover", "Cover planned for"]];
    const f = k => x => num(x, k === "price" ? "$" : undefined), val = (o, k, i) => k === "price" ? o[k][i] : +(o[k][i] || 0);      // a price only where something is proposed
    below.innerHTML = "<h3>" + esc(m.label) + " — movements, " + u + "</h3>" + (av.length ? CS.bar(av) : "") + "<table><thead><tr>" + th + "</tr></thead><tbody>" +
      ROWS.map(r => "<tr class='" + (r[2] || "") + "'><td>" + r[1] + "</td>" + cells(a[r[0]].map(x => x == null ? 0 : x)) + "</tr>" +
        cs.map(c => "<tr class='sub'><td>since " + esc(CMPNAME) + "</td>" + per.map((_, i) => CS.cell(val(a, r[0], i), val(c.mv, r[0], i), CMEAS[r[0]], f(r[0]), c.name)).join("") + "</tr>").join("")).join("") + "</tbody></table>" +
      (cs.length ? "<p class='note'>Only the purchases proposed can differ from " + esc(CMPNAME) + " here: a change you make to demand does not reach the material balance on this page.</p>" : "");
    return;
  }
  below.innerHTML = "<h3>Proposed " + (P.action.plain ? "receipts" : "purchases") + "</h3><table><thead><tr>" + th + "<th>Value</th></tr></thead><tbody>" +
    M.filter(inP).map(x => { const pr = propose(x, P.fence, P.uplift);
      return "<tr class='new' data-focus='" + esc(x.key) + "'><td>" + esc(x.label) + " · " + esc(x.unit) + "</td>" + cells(pr.q) + "<td>" + num(pr.value, "$") + "</td></tr>"; }).join("") + "</tbody></table>";
}
// Escape steps back out of the last click, one at a time: the menu, an action's dialog, a node opened, a material followed
document.addEventListener("keydown", e => { if (e.key !== "Escape") return;
  if (!menu.hidden){ menu.hidden = true; return; }
  if (G) G = null; else if (S.sel) S.sel = null; else if (S.big) S.big = null; else if (S.focus) S.focus = null; else return;
  draw(); });
// a click opens a node — after a beat, so that a double click, which brings the node forward, never opens it first
// (opened at once, the dialog could land under the pointer and take the second click)
let clickT = null;
function pick(key){ return e => { e.stopPropagation(); clearTimeout(clickT); G = null;
  if (e.detail > 1 && at(key)){ S.big = S.big === key ? null : key; S.sel = null; draw(); return; }
  if (key === S.big) return;
  if (S.sel === key || !at(key)){ S.sel = S.sel === key ? null : key; draw(); return; }
  clickT = setTimeout(() => { S.sel = key; draw(); }, 230); }; }
// what moves when a node is brought forward or put back is drawn through mv — its place as numbers, and how to apply
// them — so a redraw can glide each from where it stood to where it now stands
const LINE = (e, v) => { ["x1", "y1", "x2", "y2"].forEach((a, i) => e.setAttribute(a, v[i].toFixed(1))); if (v.length > 4) e.style.opacity = v[4].toFixed(3); };
const DOT = (e, v) => { e.setAttribute("cx", v[0].toFixed(1)); e.setAttribute("cy", v[1].toFixed(1)); if (v.length > 2) e.style.opacity = v[2].toFixed(3); };
function mv(e, k, v, apply){ e.dataset.k = k; e._to = v; e._cur = v; e._apply = apply; apply(e, v); return e; }
let gliding = 0;
function glide(was){
  const moved = [...svg.querySelectorAll("[data-k]")].filter(e => { const w = was[e.dataset.k]; return w && w.some((x, i) => Math.abs(x - e._to[i]) > .01); });
  const run = ++gliding; if (!moved.length) return;
  moved.forEach(e => { e._from = was[e.dataset.k]; e._cur = e._from; e._apply(e, e._from); });
  const t0 = performance.now(), ms = 380;
  const step = now => { if (run !== gliding) return; const t = Math.min(1, (now - t0) / ms), u = 1 - Math.pow(1 - t, 3);
    moved.forEach(e => { e._cur = e._from.map((x, i) => x + (e._to[i] - x) * u); e._apply(e, e._cur); });
    if (t < 1) requestAnimationFrame(step); };
  requestAnimationFrame(step);
}
// where a node is drawn: at home — or, one brought forward, that one large in the middle and the rest small around the edge
// an opened object stands alone, in its own shape, at about three quarters of the canvas height, its neighbours either side — set right of My plan's context
let VH = 500;                                   // the drawing's height in its own measure: 500, or more on a taller window
const BIGS = {assumption: 3.6, flow: 2.4, balance: 2.52, review: 2}, BCAP = {assumption: 4.2, review: 2.3}, bigS = n => Math.min((BIGS[n.kind] || 2.5) * Math.min(VH / 500, 1.45), BCAP[n.kind] || 9),
  bigOf = n => ({x: 607, y: 255, s: bigS(n), q: 1, o: 1}), bk = n => 1.4 / bigS(n);
const carrier = l => D.links.find(c => (c.key || c.ck) === l.on);
// immediate to the node brought forward: shares a connection with it; an assumption hung on a connection is immediate to the node that connection leaves
// an assumption that meets a connection is directly connected to both objects the connection joins
const lends = l => l.on ? [l.from, carrier(l).from, carrier(l).to] : [l.from, l.to];
const nearL = l => lends(l).indexOf(S.big) >= 0;
const near = k => D.links.some(l => nearL(l) && lends(l).indexOf(k) >= 0 && (!l.on || l.from === k || l.from === S.big));      // the two ends of a carrying connection are neighbours through the connection itself, not through what meets it
// a connection to a balance always ends at an apex of its hexagon: the one nearest the node it comes from
const home = k => { const n = at(k); return {x: n.x, y: n.y, s: 1}; };
function meet(k, p, o){ if (at(k).kind !== "balance") return p; let best = null;
  for (let i = 0; i < 6; i++){ const q = {x: p.x + 86 * p.s * Math.cos(Math.PI / 3 * i), y: p.y + 86 * p.s * Math.sin(Math.PI / 3 * i)}, d = Math.hypot(q.x - o.x, q.y - o.y); if (!best || d < best.d) best = {x: q.x, y: q.y, d: d}; }
  return best; }
const ends = (l, f) => { const a = f(l.from), z = f(l.to); return [meet(l.from, a, z), meet(l.to, z, a)]; };
// ---- the ribbon: the model runs on past the canvas; S.pan is the place along it at the middle. Within FOCAL of it a node
// is drawn as it is; beyond, it is gathered in towards the edge — smaller, fainter, narrowed a little as if turned away
// (q), nearer the middle line — and never jumps: every one of these falls away smoothly with the distance.
// an object that belongs to one measurement basis is not shown under the other, nor any connection to it (`basis` on the node)
const vis = n => (!n.basis || n.basis === S.basis) && (!n.shared || !!S.big);      // shared reference content shows only around an opened object
const lvis = l => vis(at(l.from)) && (l.to ? vis(at(l.to)) : vis(at(carrier(l).from)) && vis(at(carrier(l).to)));
const pmax = () => Math.max(...D.nodes.filter(vis).map(n => n.x));
const FOCAL = 400, EDGE = 300, PMIN = Math.min(...D.nodes.map(n => n.x)), PMAX = Math.max(...D.nodes.map(n => n.x));
let QUICK = false;                             // a redraw while the ribbon is being moved by hand: no glide, it follows the hand
function ribbon(n){ const z = S.zoom || 1, dx = n.x - S.pan, u = Math.abs(dx) * z, far = Math.max(0, u - FOCAL), e = Math.exp(-far / 320);   // z: the zoom, about the middle
  const x = 500 + Math.sign(dx) * (far ? FOCAL + EDGE * (1 - Math.exp(-far / EDGE)) : u), y = 260 + (n.y - 260) * z * (.5 + .5 * e), s = z * (.38 + .62 * e), o = .28 + .72 * e;
  // and a node fades as it comes up to the context column, wherever the focal area is: gone before the veil would cut it
  let f = 1; if (COL){ const half = (n.kind === "assumption" ? 88 : 82) * s, c01 = v => Math.max(0, Math.min(1, v));
    f = Math.max(c01((x - half - COL.r + 90) / 130), c01((y - half * .6 - COL.b + 40) / 90)); f = f * f * (3 - 2 * f); f = 1 - (1 - f) * Math.min(1, far / 80);
    // and as it nears the edge of the window, gone before the edge would cut it — wherever it is
    const hh = n.kind === "assumption" ? 31 * s : half, fe = Math.min(c01((x - half - COL.l) / 150), c01((COL.rg - x - half) / 150), c01((y - hh - COL.t) / 30), c01((COL.bt - y - hh) / 30)); f *= fe * fe * (3 - 2 * fe); }   // never within the focal area: what is in focus is shown
  return {x: x, y: y, s: s, q: .8 + .2 * e, o: o * f, ol: o, far: far > 70}; }
// where the context column stands, in the drawing's own measure: its right side and its foot
let COL = null;
function colbox(){ const sr = svg.getBoundingClientRect(), mr = document.getElementById("pg-mark").getBoundingClientRect(); if (!sr.width) return null;
  svg.style.setProperty("--vr", (mr.right - sr.left + 16).toFixed(0) + "px"); svg.style.setProperty("--vb", (mr.bottom - sr.top + 12).toFixed(0) + "px");
  const m = svg.getScreenCTM(); return m ? {r: (mr.right - m.e) / m.a, b: (mr.bottom - m.f) / m.d, per: 1 / m.a, l: (sr.left - m.e) / m.a, rg: (sr.right - m.e) / m.a, t: (sr.top - m.f) / m.d, bt: (sr.bottom - m.f) / m.d} : null; }
const gl = l => !!(at(l.from).ghost || (l.to && at(l.to).ghost));
// opened, an object keeps what it is directly connected to: small, what feeds it on the left and what it feeds on the right
function sides(){ const b = at(S.big), ks = D.nodes.filter(o => o.key !== S.big && vis(o) && near(o.key)), inn = o => D.links.some(l => l.from === o.key && nearL(l)), out = {};
  // a neighbour stands on the side it stands on the graph, and as high or low; straight above or below, on the side its connection runs
  const left = o => o.x !== b.x ? o.x < b.x : inn(o), K = Math.min(VH / 500, 1.45), top = 250 - VH / 2 + 15, room = VH - 30, want = o => 255 + 185 * K * Math.sin(Math.atan2(o.y - b.y, Math.max(1, Math.abs(o.x - b.x)))), H = {flow: 78, balance: 75, assumption: 31, review: 80};
  [[ks.filter(left), 150], [ks.filter(o => !left(o)), 1065]].forEach(c => { const col = c[0].sort((p, q) => want(p) - want(q) || p.x - q.x); if (!col.length) return;
    const need = col.reduce((t, o) => t + 2 * H[o.kind], 0) + 10 * (col.length - 1), sc = Math.min(1, room / need); let y = top;      // more than fit: the side's neighbours drawn smaller together
    col.forEach(o => { const h = H[o.kind] * sc, cy = Math.max(want(o), y + h); out[o.key] = {x: c[1], y: cy, s: sc, q: 1, o: 1}; y = cy + h + 10; });
    const over = y - 10 - (top + room); if (over > 0) col.forEach(o => { out[o.key].y -= over; }); });
  return out; }
function spot(k){ const n = at(k); if (!S.big) return ribbon(n); if (k === S.big) return bigOf(n); return sides()[k] || {x: 607, y: 255, s: .5, q: 1, o: 0}; }
// Moving the ribbon by hand does not redraw the graph: the objects already drawn are moved to where they now stand, and only
// the connections and the overdue markers are drawn again. It is redrawn in full when an object comes into view or leaves
// it, and once the hand has stopped — so a move costs the same however much the objects hold.
let DRAWN = null, settle = 0;
const inview = () => D.nodes.filter(n => spot(n.key).o >= .01).map(n => n.key).join();
function slide(){
  if (S.pan > pmax()) S.pan = pmax();
  if (S.big || !DRAWN || !DRAWN.links || !DRAWN.beacons || DRAWN.sig !== inview()) return draw();
  D.nodes.forEach(n => { const g = DRAWN.nodes[n.key]; if (!g) return; const p = vis(n) ? spot(n.key) : Object.assign({}, spot(n.key), {o: 0}), v = [p.x, p.y, p.s, p.q, p.o];
    g._to = v; g._cur = v; g._apply(g, v); g.classList.toggle("far", !!p.far); g.style.pointerEvents = p.o < .12 ? "none" : ""; });
  DRAWN.links(); DRAWN.beacons(); gliding++;
  clearTimeout(settle); settle = setTimeout(() => { QUICK = true; try { draw(); } finally { QUICK = false; } }, 220);
}
// one control works again everything out of step with this plan — shown only while something is, naming what
// the demonstration, as the story in force declares it: what arrives in the main plan from others, each by name
const arrivalsOf = k => ((D.demo || {}).arrivals || []).filter(x => x.object === k);
// an order seen in the ERP changes nothing on the graph, so it is said: what arrived, and that it stands in no plan until a run takes it
// in and the owner of the fact pulls it (ambiguity #404). Kept here until a reload; the words are the arrival's own.
const SEEN = {};
const seenSay = x => "<p class='line seen'><b>" + esc(x.label) + "</b> — seen in the ERP. It is in no plan yet: it comes in with the next run, and stands in a plan once " + (ownSay(x.object) ? esc(ownSay(x.object)) + " pulls" : "its owner pulls") + " it.</p>";
const seenIn = k => ((D.demo || {}).arrivals || []).filter(x => SEEN[x.key] && (k === undefined || x.object === k)).map(seenSay).join("");
function demoLine(){ const el0 = document.getElementById("pg-demo"), as = (D.demo || {}).arrivals || []; if (!el0) return;
  el0.innerHTML = as.length ? "Demonstration · " + as.map(x => "<a href='#' data-arrive='" + esc(x.key) + "'>" + esc(x.label) + "</a>").join(" · ") + seenIn() : ""; }
document.addEventListener("click", e => { const t = e.target.closest("[data-goto]"); if (!t) return; e.preventDefault(); e.stopPropagation(); S.pan = Math.max(PMIN, Math.min(pmax(), +t.dataset.goto)); draw(); });
document.addEventListener("click", e => { const t = e.target.closest("[data-arrive]"); if (!t) return; e.preventDefault(); e.stopPropagation();
  const x = ((D.demo || {}).arrivals || []).find(y => y.key === t.dataset.arrive); if (x && x.kind === "order"){ SEEN[x.key] = true; demoLine(); } act({act: "arrive", id: t.dataset.arrive}); });
function recalcCtl(){ const el0 = document.getElementById("pg-recalc"), st = (D.calcs || []).filter(k => sinceOf(k).length > 0);
  el0.hidden = !st.length; if (st.length){ el0.querySelector("b").textContent = "Recalculate " + st.length;
    el0.title = "Work again, from your plan as you hold it: " + st.map(k => OBJ[k].label).join(", ") + ". Nothing is taken from the main plan."; } }
function draw(){ S.view = "plan"; recalcCtl(); demoLine();
  if (!QUICK && D.live && V.cur !== DSTATE && V.cur !== DASK){ DASK = V.cur; act({act: "none"}); }      // another of this person's states brought up: its reading is asked for
  if (!QUICK){ try { localStorage.setItem("pg-lens", JSON.stringify(S)); } catch (e) {}
    vkeep(); vmark(); syncP(); }                 // while the ribbon follows the hand nothing is kept or rewritten: only the drawing moves
  if (S.big && !vis(at(S.big))) S.big = null;
  if (S.pan > pmax()) S.pan = pmax();
  delete S.net;
  const m = mem();
  crumb.hidden = !m && !(P && !G);
  crumb.innerHTML = (m ? "<b>" + esc(m.label) + "</b> · <a href='#' data-focus=''>every material</a>" : "") + (m && P && !G ? " · " : "") +
    (P && !G ? "<a href='#' data-reopen>" + (P.action.plain ? "the plan balanced" : "proposed purchases") + "</a> shown · <a href='#' data-unpropose>remove</a>" : "");
  schedule();
  document.getElementById("pg-canvas").classList.toggle("drill", !!S.big);      // before the column is measured: opened, it is small
  { const r = svg.getBoundingClientRect(); VH = r.width ? Math.max(500, 1340 * r.height / r.width) : 500; svg.setAttribute("viewBox", "-170 " + (250 - VH / 2).toFixed(1) + " 1340 " + VH.toFixed(1)); }      // the drawing as tall as the window allows: the graph keeps its place and size, an opened object grows with the height
  COL = colbox();
  const was = {}; svg.querySelectorAll("[data-k]").forEach(e => { was[e.dataset.k] = e._cur; });
  svg.replaceChildren(); svg.oncontextmenu = ask("*"); DRAWN = {nodes: {}, sig: inview()};
  svg.onclick = e => { if (e.target.closest("foreignObject")) return; clearTimeout(clickT); if (e.detail > 1 && S.big){ S.big = null; draw(); } else if (S.sel){ S.sel = null; draw(); } };
  const R = 78, dim = l => S.big ? (nearL(l) ? " near" : " back") : "";
  // connections and the overdue markers are drawn into layers of their own, so that moving the ribbon can redraw them alone
  const LL = el("g"), links = L => { const carried = {};
  D.links.forEach(l => { if (!l.to || S.big) return; const [a, z] = ends(l, spot), [a0, z0] = ends(l, home), o = (S.big ? (nearL(l) ? 1 : .45) : Math.min(spot(l.from).ol, spot(l.to).ol)) * (lvis(l) ? 1 : 0);
    if (!S.big && Math.min(spot(l.from).ol, spot(l.to).ol) < .01 && !l.ck && !l.key) return;      // out of view: not drawn at all — moving the ribbon costs what is in view, not what the plan holds
    const k = "l" + D.links.indexOf(l);
    if (!l.key){ if (l.ck) carried[l.ck] = {a: a, z: z, a0: a0, z0: z0}; L.appendChild(mv(el("line", {class: "link" + dim(l)}), k, [a.x, a.y, z.x, z.y, o], LINE)); return; }
    carried[l.key] = {a: a, z: z, a0: a0, z0: z0}; const g = el("g", {class: "n" + dim(l) + (S.sel === l.key ? " sel" : "")}); g.addEventListener("click", pick(l.key));
    const chg = l.key === "requirements" && D.reqmark, lbl = l.label + (chg ? " !" : "");      // the chain cut here, said with the changed mark (ambiguity #338 (f))
    if (chg) g.appendChild(el("title", {}, D.reqmark));
    if (!S.big) againAt(g, l.key, (a.x + z.x) / 2 + 60 * Math.min(1, Math.abs(z.x - a.x) / 600) + lbl.length * 2.7 * Math.min(1.4, S.zoom || 1) + 10, a.y - 12);
    g.appendChild(mv(el("line", {class: "link"}), k, [a.x, a.y, z.x, z.y, o], LINE));
    g.appendChild(mv(el("line", {class: "hit"}), k + "h", [a.x, a.y, z.x, z.y, o], LINE));
    if (!S.big) g.appendChild(el("text", {class: "via", x: (a.x + z.x) / 2 + 60 * Math.min(1, Math.abs(z.x - a.x) / 600), y: a.y - 9, "text-anchor": "middle", style: "opacity:" + o.toFixed(3) + ";font-size:" + (9.5 * Math.min(1.4, S.zoom || 1)).toFixed(1) + "px"}, lbl));
    else if (nearL(l)){ const f = l.to === S.big ? .58 : .42; g.appendChild(el("text", {class: "via", x: a.x + (z.x - a.x) * f, y: a.y + (z.y - a.y) * f - 8, "text-anchor": "middle"}, lbl)); }
    L.appendChild(g); });
  D.links.forEach(l => { if (S.big || !l.on || !carried[l.on]) return; const a = spot(l.from), c = carried[l.on], oo = (S.big ? (nearL(l) ? 1 : .45) : Math.min(a.ol, spot(carrier(l).from).ol, spot(carrier(l).to).ol)) * (lvis(l) ? 1 : 0), t = (l.at - c.a0.x) / (c.z0.x - c.a0.x), x = c.a.x + (c.z.x - c.a.x) * t, y = c.a.y + (c.z.y - c.a.y) * t;
    const k = "l" + D.links.indexOf(l);
    L.appendChild(mv(el("line", {class: "link" + dim(l)}), k, [a.x, a.y, x, y, oo], LINE)); L.appendChild(mv(el("circle", {class: "dot" + dim(l), r: 3}), k + "d", [x, y, oo], DOT)); }); };
  links(LL); svg.appendChild(LL); DRAWN.links = () => { LL.replaceChildren(); links(LL); };
  if (S.big){ const b = bigOf(at(S.big)), sd = sides(); Object.keys(sd).forEach(k => { const l = D.links.find(x => nearL(x) && (x.from === k || x.to === k || (x.on && x.from === S.big))), g = el("g", {class: "n near"});      // pointing at a connection says what it is
      if (l) g.appendChild(el("title", {}, at(l.from).label + (l.on ? " — applied where " + at(carrier(l).from).label + " feeds " + at(carrier(l).to).label : " → " + at(l.to).label) + (l.label ? ": " + l.label : "")));
      // an assumption that meets a connection still meets it here, with its dot: on the line between the opened object and the
      // neighbour at the connection's other end, in the clear stretch between the two shapes
      let to = b; const oth = l && l.on && l.from === k ? [carrier(l).from, carrier(l).to].find(x => x !== S.big) : null;
      if (oth && sd[oth]){ const HW = {flow: 78, balance: 86, assumption: 88, review: 80}, BW = {flow: 78, balance: 80, assumption: 85, review: 120}, q = sd[oth], d = Math.hypot(b.x - q.x, b.y - q.y) || 1,
          t = Math.max(.05, Math.min(.95, (HW[at(oth).kind] * q.s + d - BW[at(S.big).kind] * b.s) / 2 / d)); to = {x: q.x + (b.x - q.x) * t, y: q.y + (b.y - q.y) * t};
        g.appendChild(mv(el("circle", {class: "dot", r: 3}), "bd" + k, [to.x, to.y, 1], DOT)); }
      g.appendChild(mv(el("line", {class: "link"}), "bl" + k, [sd[k].x, sd[k].y, to.x, to.y, 1], LINE)); g.appendChild(mv(el("line", {class: "hit"}), "bh" + k, [sd[k].x, sd[k].y, to.x, to.y, 1], LINE)); svg.appendChild(g); }); }
  svg.classList.toggle("open", !!S.big);
  D.nodes.slice().sort((a, b) => (a.key === S.big) - (b.key === S.big)).forEach(n => {
    if (S.big && n.key !== S.big && !(vis(n) && near(n.key))) return;      // opened, an object keeps its direct connections and nothing else
     const p = vis(n) ? spot(n.key) : Object.assign({}, spot(n.key), {o: 0}); if (!S.big && spot(n.key).o < .01) return;      // out of view: not drawn at all (an object hidden by the basis is still drawn, unseen, so it can fade in)
    const g = el("g", {class: "n k-" + n.kind + (S.big ? (n.key === S.big ? " big" : near(n.key) ? " near" : " back") : "") + (S.sel === n.key ? " sel" : "")});
    mv(g, "n" + n.key, [p.x, p.y, p.s, p.q, p.o], (e, v) => { e.setAttribute("transform", "translate(" + v[0].toFixed(1) + " " + v[1].toFixed(1) + ") scale(" + (v[2] * v[3]).toFixed(3) + " " + v[2].toFixed(3) + ") translate(" + -n.x + " " + -n.y + ")"); e.style.opacity = v[4].toFixed(3); }); DRAWN.nodes[n.key] = g;
    if (p.far) g.classList.add("far"); if (!S.big && p.o < .12) g.style.pointerEvents = "none"; if (n.ghost && !n.store && !n.pal && !n.live) g.classList.add("ghost");
    // a click opens the node, a double-click brings it forward; neither moves the ribbon
    g.addEventListener("click", e => { if (S.big && n.key !== S.big){ e.stopPropagation(); clearTimeout(clickT); G = null; S.big = n.key; S.sel = null; draw(); return; }      // a neighbour of the open object: one click opens it instead
      if (n.ghost){ e.stopPropagation(); if (OBJ[n.key] && e.detail > 1){ clearTimeout(clickT); G = null; S.big = S.big === n.key ? null : n.key; S.sel = null; draw(); } return; } pick(n.key)(e); });
    if (!n.ghost && !(D.closed || {})[n.key]) g.addEventListener("contextmenu", ask(n.key));      // a closed object offers nothing to act on (#376) g.appendChild(el("title", {}, ({flow: "A flow — what moves in each period: made, bought, sold or used.", balance: "A balance — what is held at the end of each period, the result of the flows into and out of it.", assumption: "Assumptions — the declared inputs the plan is calculated from.", review: "A review — the point in the cycle where inputs are brought together and agreed."})[n.kind]));
    const big = n.key === S.big;
    if (STACK[n.key] && !big) stack(g, n, m);          // brought forward, a stack does not fan: the arrows step through its layers
    if ((n.store || n.live) && !big){ const x = n.store ? store(n.store, S.layer[n.key] || null) : lv(n, S.layer[n.key] || null), q = el("g", {class: "pie"}); q.appendChild(el("title", {}, n.store ? STIP : x.tip || (D.live[n.live] || {}).tip || ""));
      if (n.live && D.live[n.live] && cmpOf(D.live[n.live]) && S.basis === "fin") q.addEventListener("contextmenu", e => { e.preventDefault(); e.stopPropagation(); const L0 = D.live[n.live], on = distOn(n), c = cmpOf(L0);
        menu.innerHTML = "<p class='mh'>Show here</p>" + [["dist", "Variance " + c.word, "over or under, each quarter"], ["fin", "Inventory value", "the value held, each period"]].map(a => "<button type='button' data-lmeas='" + n.key + ":" + a[0] + "'" + ((a[0] === "dist") === on ? " class='cur'" : "") + ">" + esc(a[1]) + "<small>" + esc(a[2]) + "</small></button>").join("");
        menu.style.left = e.pageX + "px"; menu.style.top = e.pageY + "px"; menu.hidden = false; });
      g.appendChild(n.kind === "flow" ? el("circle", {class: "shape", cx: n.x, cy: n.y, r: R}) : el("polygon", {class: "shape", points: hex(n.x, n.y, R + 8)}));
      g.appendChild(el("text", {class: "name", x: n.x, y: n.y - 34, "text-anchor": "middle"}, n.label));
      q.appendChild(el("rect", {x: n.x - 50, y: n.y - 24, width: 100, height: 70, fill: "transparent"}));
      q.appendChild(el("text", {class: "pct", x: n.x, y: n.y - 9, "text-anchor": "middle"}, x.fig)); q.appendChild(el("text", {class: "pctl", x: n.x, y: n.y - 1, "text-anchor": "middle"}, x.sub));
      if (x.peak > 0){ q.appendChild(el("text", {class: "pctl", x: n.x, y: n.y + 9, "text-anchor": "middle"}, n.store ? short(x.held) + " pallets · " + Math.round(x.full * 100) + "% at the fullest" : x.short || x.line));
        const t = el("g", {class: "band"}); t.innerHTML = (x.qs ? bars({up: x.qs.map(v => Math.max(0, v || 0)), dn: x.qs.map(v => Math.max(0, -(v || 0))), max: Math.max(10, ...x.qs.map(v => Math.abs(v || 0)))}, n.x, n.y + 38, 86, 11) : bars(n.store ? {up: x.use, dn: x.use.map(() => 0), max: Math.max(1, ...x.use)} : {up: x.own, dn: x.own.map(() => 0), max: Math.max(1e-9, x.peak)}, n.x, n.y + 44, 86, 22)).replace(/<rect class='near'[^>]*>|<line class='fence'[^>]*>/g, ""); q.appendChild(t); }
      g.appendChild(q);
    } else if (n.ghost && !big){ const w = 176, h = 62, a = n.kind === "assumption";
      g.appendChild(a ? el("rect", {class: "shape", x: n.x - w / 2, y: n.y - h / 2, width: w, height: h}) : n.kind === "flow" ? el("circle", {class: "shape", cx: n.x, cy: n.y, r: R}) : n.kind === "review" ? el("polygon", {class: "shape", points: dia(n.x, n.y, 80)}) : el("polygon", {class: "shape", points: hex(n.x, n.y, R + 8)}));
      if (n.kind === "review" && OBJ[n.key].meet){ const rd = ready("g_review");
        g.appendChild(el("text", {class: "name", x: n.x, y: n.y - 20, "text-anchor": "middle"}, n.label));
        g.appendChild(el("text", {class: "fig long", x: n.x, y: n.y + 3, "text-anchor": "middle"}, meets(n.key)));
        g.appendChild(el("text", {class: "sub", x: n.x, y: n.y + 17, "text-anchor": "middle"}, "pack " + rd[0] + " of " + rd[1] + " ready"));
      } else if (n.kind === "review"){ const rd = ready(n.key);
        g.appendChild(el("text", {class: "name", x: n.x, y: n.y - 20, "text-anchor": "middle"}, n.label));
        g.appendChild(el("text", {class: "fig long", x: n.x, y: n.y + 3, "text-anchor": "middle"}, rd[0] + " of " + rd[1]));
        g.appendChild(el("text", {class: "sub", x: n.x, y: n.y + 17, "text-anchor": "middle"}, "inputs ready"));
      } else {
      g.appendChild(el("text", {class: "name", x: n.x, y: n.y - 5, "text-anchor": "middle"}, n.label));
      g.appendChild(el("text", {class: "sub", x: n.x, y: n.y + 13, "text-anchor": "middle"}, n.pal ? D.pallets[palOf(n)].says : "illustrative")); }
    } else if (big){ const w = 170, h = 110;
      g.appendChild(n.kind === "assumption" ? el("rect", {class: "shape", x: n.x - w / 2, y: n.y - h / 2, width: w, height: h}) : n.kind === "flow" ? el("circle", {class: "shape", cx: n.x, cy: n.y, r: R}) : n.kind === "review" ? el("polygon", {class: "shape", points: dia(n.x, n.y, 120)}) : el("polygon", {class: "shape", points: hex(n.x, n.y, R + 8)}));
    } else if (n.kind === "assumption"){
      const w = 176, h = 62;
      g.appendChild(el("rect", {class: "shape", x: n.x - w / 2, y: n.y - h / 2, width: w, height: h}));
      if (n.key === "opening"){ const c = curr(S.layer.opening || null);      // it says how current it is: two dates, nothing else
        g.appendChild(el("text", {class: "name", x: n.x, y: n.y - 17, "text-anchor": "middle"}, n.label));
        [[-40, "as at" + (c.miss && !S.layer.opening ? " · " + c.miss + " not loaded" : ""), c.as, CTIP.as], [40, "refreshed", c.ref, CTIP.ref]].forEach(a => { const q = el("g", {class: "curr" + (c.miss && a[0] < 0 ? " miss" : "")}); q.appendChild(el("title", {}, a[3]));
          q.appendChild(el("rect", {x: n.x + a[0] - 36, y: n.y - 12, width: 72, height: 24, fill: "transparent"}));
          q.appendChild(el("text", {class: "cl", x: n.x + a[0], y: n.y - 5, "text-anchor": "middle"}, a[1])); q.appendChild(el("text", {class: "cv", x: n.x + a[0], y: n.y + 8, "text-anchor": "middle"}, a[2])); g.appendChild(q); });
      } else {
      g.appendChild(el("text", {class: "name", x: n.x, y: n.y - 5, "text-anchor": "middle"}, n.label));
      g.appendChild(el("text", {class: "sub", x: n.x, y: n.y + 13, "text-anchor": "middle"}, m ? (m.assumptions[n.key].says || "") : "for " + M.length + " materials")); }
    } else {
      const f = figure(n.key, m); if (f.out) g.classList.add("out");
      g.appendChild(n.kind === "flow" ? el("circle", {class: "shape", cx: n.x, cy: n.y, r: R}) : el("polygon", {class: "shape", points: hex(n.x, n.y, R + 8)}));
      if (n.key === "balance" && D.gaps) badge(g, n, S.layer.balance || null);      // the balance says what is at stake and whose decision it is (#343 (j))
      else { g.appendChild(el("text", {class: "name", x: n.x, y: n.y - 34, "text-anchor": "middle"}, n.label)); if (f.out) g.appendChild(el("circle", {class: "mark", cx: n.x, cy: n.y - 50, r: 3}));
      g.appendChild(el("text", {class: "fig" + (f.fig.length > 9 ? " long" : ""), x: n.x, y: n.y - 2, "text-anchor": "middle"}, f.fig));
      g.appendChild(el("text", {class: "sub", x: n.x, y: n.y + 15, "text-anchor": "middle"}, f.rs ? f.sub : f.sub.split(" · ")[0]));
      if (f.rs) spark(g, f.rs, n.x - 42, n.y + 26, 84, 20); }
    }
    chainMark(g, n);
    if (CTX[n.key]) g.classList.add("ctx");
    if (STACK[n.key]){ const fg = g.querySelector(".shape:not(.lay)"), cur = S.layer[n.key] || null; mv(fg, "y" + n.key + (cur || "*"), [0, 0], LAY);
      const all = [null].concat(STACK[n.key].members), at0 = all.indexOf(cur), name = cur || "Total", cap = big ? 999 : n.kind === "assumption" ? 78 : n.kind === "flow" ? 40 : 42, half = Math.min(cap, Math.max(...all.map(x => (x || "Total").length)) * 2.5 + 10);   // set by the longest name, so the arrows never move — and never past the shape: a name too long for the room is drawn narrower
      const c = el("g", {class: "cyc", transform: "translate(" + n.x + " " + (n.y + (big ? -68 : n.kind === "assumption" ? 22 : 59)) + ")" + (big ? " scale(" + bk(n).toFixed(3) + ")" : "")});
      c.appendChild(el("text", Object.assign({class: "layer", x: 0, y: 2.2, "text-anchor": "middle"}, name.length * 5 > 2 * (half - 8) ? {textLength: 2 * (half - 8), lengthAdjust: "spacingAndGlyphs"} : {}), name));
      [[-1, "M1.6,-3L-1.6,0L1.6,3", "previous"], [1, "M-1.6,-3L1.6,0L-1.6,3", "next"]].forEach(a => { const b = el("g", {transform: "translate(" + a[0] * half + " 0)"}), to = all[(at0 + a[0] + all.length) % all.length];
        b.appendChild(el("rect", {class: "tap", x: -7, y: -7, width: 14, height: 14})); b.appendChild(el("path", {d: a[1]})); b.appendChild(el("title", {}, "Step through the parts this object is made up of."));
        b.addEventListener("click", e => { e.stopPropagation(); clearTimeout(clickT); setLayer(n.key, to); draw(); }); c.appendChild(b); });
      g.appendChild(c); }
    // where its content stands against the main plan: a mark on the object itself, upper right, none when current
    if (OBJ[n.key]){ const st = cstate(n.key), mk = (st.up ? "↓" : "") + (st.mod ? "!" : "");
      // drawn, not typed: small tokens on the object's outline. Pull on the left — open, an arrow down: newer content is in the
      // main plan. On the right, solid: push — an arrow up — where it is changed here and ours to promote; a stroke and a point
      // where it is changed here and not ours. A token is also the way to do it: pull takes it, push starts the promotion.
      const sx = n.kind === "assumption" ? (big ? 80 : 76) : n.kind === "flow" ? 55.2 : n.kind === "review" ? (big ? 60 : 40) : 62.5, sy = n.kind === "assumption" ? (big ? -55 : -31) : n.kind === "flow" ? -55.2 : n.kind === "review" ? (big ? -60 : -40) : -40.7;
      const tok = LOOK ? () => {} : (side, kind, tip, act, low) => { const t = el("g", {class: "sync " + kind, transform: "translate(" + (n.x + side * sx) + " " + (n.y + (low ? -sy : sy)) + ")" + (big ? " scale(" + bk(n).toFixed(3) + ")" : "")});
        t.appendChild(el("circle", {r: 7.2})); t.appendChild(el("path", {d: kind === "pull" ? "M0,-3.5V3.1M-2.7,.5L0,3.2L2.7,.5" : kind.indexOf("push") === 0 ? "M0,3.5V-3.1M-2.7,-.5L0,-3.2L2.7,-.5" : "M0,-3.7V.9"}));
        if (kind === "me") t.appendChild(el("circle", {class: "d", cy: 3.3, r: .95}));
        t.appendChild(el("title", {}, tip)); t.addEventListener("click", e => { e.stopPropagation(); clearTimeout(clickT); act(); msave(); draw(); }); g.appendChild(t); };
      const o = OBJ[n.key], fwd = () => { G = null; S.big = n.key; S.sel = null; };
      // a calculated object carries no arrow: newer content is marked on the fact it belongs to, and this is worked again
      const cd = CALCD(n.key);
      if (st.up && !o.derived) tok(-1, "pull", "Pull — the main plan holds newer content than you are working from. Click to take it.", () => { if (st.mod){ ASK = "pull:" + n.key; fwd(); } else doPull(n.key); });
      // push stands on every object that is ours: solid when there is something changed here to promote, open and faint when there is not
      if (!o.derived && can(n.key)) st.mod ? tok(1, "push", "Push — this is changed in your plan and is yours to push to the main plan.", () => promote(n.key))
        : tok(1, "push idle", "Push — this is yours to push to the main plan; nothing is changed here yet.", fwd);
      else if (st.mod && cd && !OWNS(n.key)) tok(1, "me", "Out of step with your plan — " + sinceSay(n.key, x => x) + " changed here since this was worked. Click to work it again from your plan.", () => act({act: "recalc", item: n.key}));
      else if (st.mod) tok(1, "me", o.derived ? "Calculated here from content you have changed — it follows what it is worked from, and is never pulled or pushed." : "Changed here, and not yours to push — it stays in your plan as a trial until its owner changes the main plan.", fwd);
      // an object holding facts of its own and a calculation: the marks above are the facts'; the calculation's stands lower
      if (cd && OWNS(n.key) && sinceOf(n.key).length) tok(1, "me", "Its calculation is out of step with your plan — " + sinceSay(n.key, x => x) + " changed here since it was worked. Click to work it again from your plan.", () => act({act: "recalc", item: n.key}), true);
      againAt(g, n.key, n.x - sx, n.y - sy);                    // the look-again mark, lower left on its outline (ambiguity #394)
      erpAt(g, n.key, n.x + sx, n.y - sy);                      // worked from a bill not yet in the ERP, lower right (ambiguity #403 (d))
      const ps = pstate(n.key); if (ps){ const b = pill(ps, n.x, n.y + (n.kind === "assumption" ? (big ? -55 : -31) : n.kind === "flow" ? -78 : n.kind === "review" ? (big ? -120 : -80) : -74.5), big ? bk(n) : 0, "middle"); b.appendChild(el("title", {}, ptip(n.key))); g.appendChild(b); } }
    svg.appendChild(g); });
  // the foot of the canvas names the parts of the plan that lie to each side, in the order they stand; a click goes there.
  // The part the middle of the canvas is in is not named. (What is overdue and out of view is not marked here: one mechanism, one meaning.)
  const BB = el("g"), beacons = () => { const z = S.zoom || 1, box = document.getElementById("pg-goto");
    const ps = S.big ? [] : (D.procs || []).map(p => { const ns = p.of.map(at).filter(n => n && vis(n)); return ns.length ? {label: p.label, x: ns.reduce((t, n) => t + n.x, 0) / ns.length} : null; })
      .filter(p => p && Math.abs(p.x - S.pan) * z > 330).sort((p, q) => p.x - q.x);
    const side = f => ps.filter(f).map(p => "<a href='#' data-goto='" + p.x.toFixed(0) + "'>" + (p.x < S.pan ? "‹ " + esc(p.label) : esc(p.label) + " ›") + "</a>").join(""), h = "<span>" + side(p => p.x < S.pan) + "</span><span>" + side(p => p.x > S.pan) + "</span>";
    if (box._h !== h){ box._h = h; box.innerHTML = h; } };
  beacons(BB); svg.appendChild(BB); DRAWN.beacons = () => { BB.replaceChildren(); beacons(BB); };
  if (S.big){ const n = at(S.big), BIG = bigOf(n), k = BIG.s / 2.5, z = Math.min(k, 1.2), w = (n.kind === "assumption" ? 396 : 252) * k / z, h = (n.kind === "assumption" ? 250 : 300) * k / z,      // the larger shape gives more room, and type a little larger — not the same content magnified
      fo = el("foreignObject", {class: "pg-fo", x: BIG.x - w / 2, y: BIG.y - h / 2, width: w, height: h, transform: "translate(" + BIG.x + " " + BIG.y + ") scale(" + z.toFixed(3) + ") translate(" + -BIG.x + " " + -BIG.y + ")"});
    const box = document.createElement("div"); box.className = "pg-in"; const keep = S.focus; S.focus = null; fill(box, S.big); S.focus = keep;
    box.querySelectorAll("tr[data-focus]").forEach(r => { if (r.dataset.focus === S.focus) r.classList.add("on"); });
    const acts = D.actions.filter(a => a.on.indexOf(S.big) >= 0), h3 = box.querySelector("h3"), part = t => "<p class='part'>" + t + "</p>";
    // the way through to the object's own screen: a small boxed arrow after its name, on the opened object only
    if (h3 && D.screens && D.screens[S.big]){ const sc = D.screens[S.big], lay = S.layer && S.layer[S.big], to = sc.url + (S.focus ? "&material=" + encodeURIComponent(S.focus) : "") + (lay && sc.plants[lay] ? "&plant=" + encodeURIComponent(sc.plants[lay]) : "");
      h3.insertAdjacentHTML("beforeend", " <a class='toscreen' href='" + esc(to) + "' title='" + (D.presenting ? "Open this in your own plan, beside what stands in the plan the graph is open on" : "Open what stands in the main plan, read only") + "'><svg viewBox='-8 -8 16 16'><rect x='-6.5' y='-6.5' width='13' height='13' rx='2.5'/><path d='M-2.6,2.6L2.6,-2.6M-1.2,-2.6H2.6V1.2'/></svg></a>"); }
    if (META[S.big] && h3){ const f = figure(S.big, mem()); let c = "<p class='fig'>" + esc(f.fig) + " <span>" + esc(f.rs ? f.sub : f.sub.split(" · ")[0]) + "</span></p>" + (f.rs ? sparkHTML(f.rs) : "");
      if (n.kind === "balance"){ const short = M.map(x => x.moves.closing.filter((v, i) => (v || 0) < (x.moves.cover[i] || 0) - 1e-6).length), gaps = short.reduce((t, x) => t + x, 0);
        c += "<p class='line'><b>" + gaps + "</b> gaps <span>periods closing below cover, on " + short.filter(x => x).length + " of " + M.length + " materials</span></p>"; }
      h3.insertAdjacentHTML("afterend", (acts.length ? part("Context") : "") + c); }
    
    if (acts.length){ const ms = P ? M.filter(inP) : [], prs = ms.map(x => [x, propose(x, P.fence, P.uplift)]);
      const filled = prs.reduce((t, r) => t + r[1].q.filter(x => x > 0).length, 0), tv = prs.reduce((t, r) => t + r[1].value, 0), left = prs.reduce((t, r) => t + r[1].close.filter((c, i) => c < (r[0].moves.cover[i] || 0) - 1e-6).length, 0);
      box.insertAdjacentHTML("beforeend", part("Actions") + "<div class='acts'>" + acts.map(a => "<button type='button' data-act='" + esc(a.key) + "' class='" + (P && P.action.key === a.key ? "on" : "") + "'>" + esc(a.label) + "</button>").join("") + "</div>" + part("Outcomes") +
        (P ? "<p class='line'><b>" + filled + "</b> gaps filled, <b>" + num(tv, "$") + "</b> <span>on " + ms.length + " of " + M.length + " materials</span></p>" + (left ? "<p class='line'><b>" + left + "</b> left open <span>inside the time fence</span></p>" : "") +
          "<p class='line'><span>shown, not placed · " + (D.presenting ? "<a href='#' data-place>place in " + esc(D.presenting) + "</a> · " : "") + "<a href='#' data-unpropose>remove</a></span></p>" : "<p class='line'><span>nothing proposed yet</span></p>")); }
    box.insertAdjacentHTML("beforeend", erpPart(S.big) + (S.big === "balance" && D.gaps ? gapsPart() : "") + movePart(S.big) + (OBJ[S.big] ? procPart(S.big) : "") + content(S.big));
    // no scroll bar in the shape: where there is more below, the foot fades out under a small mark
    box.insertAdjacentHTML("beforeend", "<div class='more'>⌄</div>");
    const foot = () => box.classList.toggle("end", box.scrollTop + box.clientHeight >= box.scrollHeight - box.querySelector(".more").offsetHeight - 2);
    box.addEventListener("scroll", foot); setTimeout(foot, 0);
    fo.appendChild(box); svg.appendChild(fo); }
  if (QUICK) gliding++; else glide(was);
  panel(); gapList();
}
function panel(){
  const k = S.sel;
  side.hidden = !k && !G && !PR && !RSP; place();
  if (PR){ side.innerHTML = promo(); return; }
  if (RSP){ side.innerHTML = respPart(); return; }
  if (G){ side.innerHTML = guide(); return; }
  if (!k) return;
  setTimeout(() => { const h3 = side.querySelector("h3"); if (h3 && !side.querySelector(".pg-x")) h3.insertAdjacentHTML("beforebegin", "<button class='pg-x' type='button' data-close title='close'>×</button>"); }, 0);
  fill(side, k);
}
// what a node holds and, under it, the facts the object includes (ambiguity #368) — each a way to the Fact library. An
// object with none says so; a review is a process and includes none
function fill(box, k){ const shut = (D.closed || {})[k];
  if (shut){ const n = at(k), fs0 = (D.facts || {})[k] || [];      // closed (ambiguity #376 (a)): the fact that closes it and who may see it, nothing else
    box.innerHTML = "<h3>" + esc((META[k] && META[k].label) || (n && n.label) || (M[0] && M[0].assumptions[k] && M[0].assumptions[k].label) || k) + "</h3><p class='what'>Its figures are not shown to you: it includes " + esc(shut.facts.join(" and ")) +
      ", seen only by " + esc(shut.who.join(", ") || "nobody yet") + ".</p><p class='part'>Facts</p><p class='line'>" + fs0.map(f => "<a href='" + esc(f.url) + "'>" + esc(f.name) + "</a>").join(" · ") + "</p>"; return; }
  fill0(box, k); const n = at(k); if (n && n.kind === "review") return; const fs = (D.facts || {})[k] || [];
  const via = (D.closed_via || {})[k]; if (via && via.length) box.insertAdjacentHTML("beforeend", "<p class='what'>Worked from or valued at a controlled fact — " + esc(via.join(", ")) + ": its figures here are shown.</p>");
  box.insertAdjacentHTML("beforeend", "<p class='part'>Facts</p>" + (fs.length ? "<table class='pick'><thead><tr><th>Fact</th><th>Kind</th><th>Who answers for it</th><th>Yours</th></tr></thead><tbody>" + fs.map(f => "<tr><td><a href='" + esc(f.url) + "'>" + esc(f.name) + "</a></td><td>" + esc(f.kind) + "</td><td>" + esc(f.owner || "nobody yet") + "</td><td>" + (f.mine ? "yes" : "") + "</td></tr>").join("") + "</tbody></table>" : "<p class='line'><span>none declared for it yet — nobody answers for it, and nobody pushes it</span></p>")); }
// what a node holds, written into a box: its dialog, or — the node brought forward — the shape itself
function fill0(box, k){
  if (at(k) && at(k).ghost){ const o = OBJ[k]; let h = "<h3>" + esc((o && o.review && o.label) || at(k).label) + "</h3>";
    if (o && o.review){ const rd = ready(k); h += (o.meet ? "<p class='fig'>" + esc(meets(k)) + " <span>when it meets</span></p><p class='line'><span>One process: a pack is prepared, the meeting works from it, and its outcomes are recorded. Demand feeds the rest of the plan as it stands, whether or not the review has met.</span></p><p class='line'><b>Pack</b> <span>" + rd[0] + " of " + rd[1] + " inputs ready</span></p>" : "<p class='fig'>" + rd[0] + " of " + rd[1] + " <span>inputs ready</span></p>") + "<table><tbody>" +
      o.deps.map(d => { const s = pstate(d); return "<tr><td>" + esc(OBJ[d].label) + "</td><td>" + (s ? esc(s.says) + " · " + esc(s.text) : "calculated") + "</td></tr>"; }).join("") + "</tbody></table>" + (o.meet ? "<p class='line'><b>Meeting</b> <span>" + esc(meets(k)) + "</span></p><p class='line'><b>Outcomes</b> <span>none yet — the review has not met</span></p>" : ""); }
    else if (at(k).pal){ const pl = D.pallets[palOf(at(k))]; h += "<p class='line'><span>" + esc(pl.intro || "") + "</span></p><table><tbody>" +
      pl.rows.map(r => "<tr>" + r.map(c => "<td>" + esc(c) + "</td>").join("") + "</tr>").join("") + "</tbody></table>" + (pl.more ? "<p class='line'><span>" + esc(pl.more) + "</span></p>" : ""); }
    else if (at(k).live){ const L = (D.live || {})[at(k).live], x = lv(at(k), S.layer[k] || null); h += "<p class='fig'>" + esc(x.fig) + " <span>" + esc(x.sub) + "</span></p><p class='line'><span>" + esc(x.line) + (x.line ? ". " : "") + esc(x.says || (L ? L.says : "")) + "</span></p>" +
      (x.d && x.d.n ? "<p class='line'><b>" + esc(x.d.lah[0]) + "</b> low · <b>" + esc(x.d.lah[1]) + "</b> average · <b>" + esc(x.d.lah[2]) + "</b> high</p>" +
        "" : "") + (x.d ? cmpTable(L, S.layer[k] || null) : "") +
      (x.rows ? "<p class='part'>By resource</p><table><tbody>" + x.rows.map(r => "<tr>" + r.map(c => "<td>" + esc(c) + "</td>").join("") + "</tr>").join("") + "</tbody></table>" : "") +
      (L && L.members.length > 1 ? "<p class='part'>By " + esc(L.dim) + "</p>" : "") +
      (L && L.members.length > 1 ? "<table><tbody>" + L.members.map(mb => { const e = lv(at(k), mb); return "<tr><td>" + esc(mb) + "</td><td>" + esc(e.fig) + "</td><td>" + esc(e.line) + "</td></tr>"; }).join("") + "</tbody></table>" : ""); }
    else if (at(k).store){ const x = store(at(k).store, S.layer[k] || null); h += "<p class='fig'>" + esc(x.fig) + " <span>" + esc(x.sub) + "</span></p><p class='line'><span>" + (x.peak > 0 ? short(x.held) + " pallets held at the end of a period, on average, in space for " + short(x.space) + ". Within a period the space is at most " + Math.round(x.full * 100) + "% full: raw materials reach " + short(x.raw) + " pallets and finished goods " + short(x.fin) + ", not necessarily in the same period." : "Space is declared here and nothing is planned into it.") + " Read from the plan's storage load, " + (S.layer[k] ? "at " + esc(S.layer[k]) : "summed over every location") + ".</span></p>" +
      (x.cls.length ? "<p class='part'>By storage class</p><table><tbody>" + x.cls.map(c => "<tr><td>" + c.c[0].toUpperCase() + c.c.slice(1) + "</td><td>" + (c.cap > 0 ? Math.round(c.use * 100) + "% used at period end" : "no space declared") + "</td><td>" + (c.peak > 0 ? short(c.end) + " of " + short(c.cap) + " pallets · " + Math.round(c.full * 100) + "% at the fullest" : "nothing held") + "</td></tr>").join("") + "</tbody></table>" : ""); }
    else h += "<p class='line'><span>Illustrative on this graph: it holds no figures yet.</span></p>";
    box.innerHTML = h; return; }
  const m = mem();
  const isA = !META[k];
  const label = isA ? M[0].assumptions[k].label : META[k].label;
  const say = (D.matsay ? "<p class='what'>" + esc(D.matsay) + "</p>" : "") + (k === "requirements" && D.reqmark ? "<p class='what'><b>!</b> " + esc(D.reqmark) + "</p>" : "");      // whose figures, and the cut (ambiguity #338 (e), (f))
  if (!m){                                   // every material: the node's members, each one a way in
    let h = "<h3>" + esc(label) + "</h3>" + say + "<p class='what'>" + (isA ? "Held for each key raw material. Choose one to follow it through the graph." : esc(META[k].what) + " Choose one to follow it through the graph.") + "</p>";
    h += "<table class='pick'><thead><tr><th>{{ dim('material', 'material') }}</th>" + (isA ? "<th></th>" : "<th>" + ({req: "Requirements", plan: "Plan", var: "Variance"})[S.view] + "</th><th>Periods outside</th>") + "</tr></thead><tbody>" +
      M.map(x => { if (isA) return "<tr data-focus='" + esc(x.key) + "'><td>" + esc(x.label) + "</td><td>" + esc(x.assumptions[k].says || "") + "</td></tr>";
        const keep = S.temporal; S.temporal = "total"; const f = figure(k, x); S.temporal = keep;
        return "<tr data-focus='" + esc(x.key) + "' class='" + (f.out ? "out" : "") + "'><td>" + esc(x.label) + "</td><td>" + esc(f.fig) + "</td><td>" + (f.rs ? f.out + " of " + f.rs.length : "–") + "</td></tr>"; }).join("") + "</tbody>";
    if (!isA && S.basis === "fin"){ const f = figure(k, null); h += "<tfoot><tr><td>Every material</td><td>" + esc(f.fig) + "</td><td>" + (f.rs ? f.out + " of " + f.rs.length : "–") + "</td></tr></tfoot>"; }
    box.innerHTML = h + "</table>";
    return;
  }
  if (isA){
    const a = m.assumptions[k];
    box.innerHTML = "<h3>" + esc(a.label) + "</h3>" + say + "<p class='what'>" + esc(m.label) + " — " + esc(a.what) + "</p><table><tbody>" +
      a.rows.map(r => "<tr><td>" + esc(r[0]) + "</td><td>" + esc(r[1]) + "</td></tr>").join("") + "</tbody></table>" +
      (a.more ? "<p class='what' style='margin-top:.5rem'>" + esc(a.more) + "</p>" : "") + "";
    return;
  }
  const s = m.series[k], rs = rowsOf(ser(m, k, S.basis)), unit = S.basis === "fin" ? "$" : s.unit;
  let h = "<h3>" + esc(s.label) + "</h3>" + say + "<p class='what'>" + esc(m.label) + " — " + esc(s.what) + "</p>";
  if (!rs){ box.innerHTML = h + "<p class='what'>No money figure is held here; choose Physical.</p>"; return; }
  const o = over(k, rs), p = E() === "pct";
  h += "<table><thead><tr><th>{{ dim('period', 'period') }}</th><th>Requirements</th><th>Plan</th><th>Variance" + (p ? " %" : "") + "</th></tr></thead><tbody>" +
    rs.map(r => "<tr class='" + (r.out ? "out" : "") + "'><td>" + esc(r.p) + "</td><td>" + num(r.req, unit) + "</td><td>" + num(r.plan, unit) + "</td><td>" +
      (p ? pct(r.req ? r.v / Math.abs(r.req) : null) : num(r.v, unit)) + "</td></tr>").join("") +
    "</tbody><tfoot><tr><td>" + (s.stock ? "Last period" : "Total") + "</td><td>" + num(o.req, unit) + "</td><td>" + num(o.plan, unit) + "</td><td>" +
      (p ? pct(o.req ? o.v / Math.abs(o.req) : null) : num(o.v, unit)) + "</td></tr></tfoot></table>" +
    "<p class='what' style='margin-top:.5rem'>" + (S.basis === "fin" ? "in dollars" : "in " + esc(s.unit)) + " · " + o.out + " of " + rs.length + " periods below cover (●)</p>" +
    "";
  box.innerHTML = h;
}
document.addEventListener("click", e => {
  if (P && e.target.closest("[data-choose]")){ e.preventDefault(); P.set = {}; M.forEach(m => { P.set[m.key] = true; }); draw(); return; }
  if (P && e.target.closest("[data-all]")){ e.preventDefault(); P.set = null; draw(); return; }
  const tg = e.target.closest("[data-toggle]");
  if (P && P.set && tg){ P.set[tg.dataset.toggle] = !P.set[tg.dataset.toggle]; if (S.focus && !P.set[S.focus]) S.focus = null; draw(); return; }
  if (e.target.closest("[data-reopen]")){ e.preventDefault(); G = {action: P.action}; S.sel = null; draw(); return; }
  // place: the proposal written as planned purchases in the person's material plan, where they prepare them; then taken off
  if (e.target.closest("[data-place]")){ e.preventDefault(); if (!P) return; const sent = packP(); clearTimeout(PT); PT = 0;
    fetch("graph/place", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({p: sent, periods: D.periods, presents: D.presents})}).then(r => r.json()).then(j => {
      if (j.busy) return; if (!j.kept){ location.reload(); return; }
      P = null; G = null; LASTP = "null"; (act({act: "move", kind: "proposal", p: null}) || Promise.resolve()).then(() => location.reload(), () => location.reload()); });
    return; }
  if (e.target.closest("[data-unpropose]")){ e.preventDefault(); P = null; G = null; draw(); return; }
});
document.addEventListener("click", e => { if (e.target.closest("[data-close]")){ S.sel = null; draw(); return; }
  const t = e.target.closest("[data-focus]"); if (!t) return; e.preventDefault(); S.focus = t.dataset.focus || null; draw(); });
// ---- moving the ribbon: a sideways scroll, shift and the wheel, a drag on an empty part of the canvas, the arrows
(function(){ const cv = document.getElementById("pg-canvas"); let raf = 0, drag = null, dragged = false;
  const mk = document.getElementById("pg-mark");
  const inMark = e => { const r = mk.getBoundingClientRect(); return e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom; };
  // while the ribbon is being moved nothing fans out: passing over an object is not interest in it
  let mt = 0; const moving = () => { svg.classList.add("moving"); clearTimeout(mt); mt = setTimeout(() => svg.classList.remove("moving"), 250); };
  const to = (x, smooth) => { x = Math.max(PMIN, Math.min(pmax(), x)); if (x === S.pan) return; S.pan = x; moving();
    if (smooth){ draw(); return; } if (!raf) raf = requestAnimationFrame(() => { raf = 0; QUICK = true; try { slide(); } finally { QUICK = false; } }); };
  // the wheel over the canvas zooms, about the middle (a pinch on a trackpad too); sideways, or with shift, it moves the ribbon
  const zoom = (z, smooth) => { z = Math.max(.5, Math.min(2.2, z)); if (z === S.zoom) return; S.zoom = z; moving();
    if (smooth){ draw(); return; } if (!raf) raf = requestAnimationFrame(() => { raf = 0; QUICK = true; try { slide(); } finally { QUICK = false; } }); };
  cv.addEventListener("wheel", e => { if (S.big) return; const d = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : (e.shiftKey ? e.deltaY : 0);
    if (d){ e.preventDefault(); to(S.pan + d * 1.1 / S.zoom); return; } if (!e.deltaY) return;
    e.preventDefault(); zoom(S.zoom * Math.exp(-e.deltaY * (e.ctrlKey ? .01 : .0015))); }, {passive: false});
  svg.addEventListener("pointerdown", e => { if (S.big || e.button !== 0 || e.target !== svg) return; drag = {x: e.clientX, pan: S.pan, per: 1 / (svg.getScreenCTM() || {a: 1}).a}; dragged = false; });
  window.addEventListener("pointermove", e => { if (!drag) return; const dx = e.clientX - drag.x; if (!dragged && Math.abs(dx) < 5) return;
    dragged = true; cv.classList.add("drag"); to(drag.pan - dx * drag.per / S.zoom); });
  window.addEventListener("pointerup", () => { if (!drag) return; drag = null; cv.classList.remove("drag"); if (dragged) setTimeout(() => { dragged = false; }, 0); });
  // the pointer near the left or right edge moves the ribbon that way, faster the nearer the edge — not from over a control
  let edge = 0, loop = 0;
  const tick = () => { loop = 0; if (!edge || S.big || drag) return; to(S.pan + edge / S.zoom); loop = requestAnimationFrame(tick); };
  cv.addEventListener("mousemove", e => { const r = cv.getBoundingClientRect(), Z = Math.min(110, r.width * .085), x = e.clientX - r.left;
    let v = x < Z ? -(1 - x / Z) : x > r.width - Z ? 1 - (r.width - x) / Z : 0;
    if (v && (S.big || drag || document.querySelector("#pg-mark .pg-ctl.open, #pg-mark [contenteditable=true]") ||
        inMark(e) || (e.target.closest && e.target.closest(".pg-crumb,.pg-goto a")))) v = 0;
    edge = Math.sign(v) * v * v * 8; if (edge && !loop) loop = requestAnimationFrame(tick); });
  cv.addEventListener("mouseleave", () => { edge = 0; });
  document.addEventListener("click", e => { if (dragged){ dragged = false; e.stopPropagation(); e.preventDefault(); } }, true);   // the end of a drag is not a click
  document.addEventListener("keydown", e => { if (!(e.ctrlKey || e.metaKey) || e.altKey || e.target.closest("input,textarea,select,[contenteditable=true]")) return;      // Ctrl+Z, Ctrl+Y: a step back, a step forward
    const z = e.key.toLowerCase(), hs = (D.hist && D.hist.steps) || [], i = hs.findIndex(x => x.here), to = z === "z" && !e.shiftKey ? hs[i + 1] : z === "y" || (z === "z" && e.shiftKey) ? hs[i - 1] : null;
    if ((z === "z" || z === "y") && i >= 0){ e.preventDefault(); if (to) act({act: "go", id: to.id}); } });
  document.addEventListener("keydown", e => { const k = e.key === "=" ? "+" : e.key; if (S.big || ["ArrowLeft", "ArrowRight", "+", "-", "0"].indexOf(k) < 0 || e.ctrlKey || e.metaKey || e.altKey) return;
    const t = e.target; if (t && (t.isContentEditable || /^(INPUT|SELECT|TEXTAREA)$/.test(t.tagName))) return;
    e.preventDefault(); if (k === "+" || k === "-") zoom(S.zoom * (k === "+" ? 1.25 : .8), true); else if (k === "0") zoom(1, true); else to(S.pan + (k === "ArrowRight" ? 160 : -160) / S.zoom, true); });
})();
// the workspace is the page beneath the top bar: edge to edge, down to the foot of the window
function fit(){ const cv = document.getElementById("pg-canvas"), wrap = document.getElementById("pg-wrap"), main = wrap.closest("main") || wrap.parentNode;
  cv.style.marginLeft = cv.style.marginTop = "0"; cv.style.width = "";
  const w = wrap.getBoundingClientRect(), mt = main.getBoundingClientRect().top;
  const h = Math.max(420, window.innerHeight - (mt + window.scrollY)); cv.style.marginTop = (mt - w.top) + "px"; cv.style.height = h + "px";
  const over = document.documentElement.scrollHeight - window.innerHeight;        // whatever the page adds beneath: the workspace ends at the foot of the window
  if (over > 0 && below.hidden) cv.style.height = Math.max(420, h - over) + "px";
  cv.style.marginLeft = (-w.left) + "px"; cv.style.width = document.documentElement.clientWidth + "px";
  // the context column and the trail keep the place they had inside the frame: in from the window's edge by the page's own margin
  cv.style.setProperty("--inl", w.left + "px"); cv.style.setProperty("--int", (w.top - mt) + "px"); }
window.addEventListener("resize", () => { fit(); draw(); });
setInterval(() => { if (!document.hidden && !QUICK) draw(); }, 240000);   // the badges move on with the clock: every few minutes, no countdown
P = unpackP(V.p[V.cur]);
if (D.hasprop){ P = unpackP(D.prop); LASTP = pk(P); }      // the server's: what the page kept before the proposal was a fact is not read
fit();
draw();
})();
</script>{% endif %}"""


def _f(x) -> float | None:
    return None if x is None else float(x)


def _g(x, d: int = 2) -> str:
    return "–" if x is None else f"{float(x):,.{d}f}".rstrip("0").rstrip(".") if d else f"{float(x):,.0f}"


def objects() -> dict[str, str]:
    """Every object on the graph and what it is called: its nodes, and what passes along a named connection."""
    return {**{n["key"]: n["label"] for n in NODES}, **{l["key"]: l["label"] for l in LINKS if l.get("key") and l.get("label")}}


def includes_wrong(plan_facts: set[str]) -> list[str]:
    """What the objects' facts name that cannot stand (ambiguity #368), said: an object the graph does not have or one named
    with no fact, a fact that is not a declared fact of the plan, a fact included in two objects."""
    have, bad, at = objects(), [], {}
    for k, fs in INCLUDES.items():
        if k not in have:
            bad.append(f"{k} is given facts and is not an object on the graph")
        if not fs:
            bad.append(f"{have.get(k, k)} is named and includes no fact")
        for f in fs:
            if f not in plan_facts:
                bad.append(f"{have.get(k, k)} includes {f}, which the register of facts does not declare as a fact of the plan")
            if f in at:
                bad.append(f"{f} is included in two objects, {have.get(at[f], at[f])} and {have.get(k, k)}")
            at.setdefault(f, k)
    return bad


def worked_from(start: str) -> list[str]:
    """The objects reached from one along the lines drawn — worked-from, the only line (ambiguity #370) — itself first: a line
    to an object, and a line onto a connection, which reaches where that connection goes."""
    by_key = {l["key"]: l for l in LINKS if l.get("key")}
    out, todo = [start], [start]
    while todo:
        x = todo.pop()
        for l in LINKS:
            if l.get("from") != x:
                continue
            y = l.get("to") or (by_key.get(l.get("on")) or {}).get("to")
            if y and y not in out:
                out.append(y); todo.append(y)
    return out


def not_in_erp_marks(version: str | None, plants: dict[str, str]) -> dict[str, str]:
    """The mark of a figure worked from a bill not yet in the ERP (ambiguity #389 (c), #403 (d)): on Bills of materials and on
    every object worked from it, where the plan presenting makes a product on such a bill. Each object → its note."""
    from .bills import marked_products
    marked = marked_products([version] if version else [])
    if not marked:
        return {}
    names = {r["material_code"]: r["material_name"] for r in q("select material_code, material_name from dims.dim_material")}
    said = "; ".join(f"{names.get(m, m)} at {plants.get(pl, pl)} on {', '.join(bs)}" for (pl, m), bs in sorted(marked.items()))
    n = len({(pl, m, b) for (pl, m), bs in marked.items() for b in bs})
    out = {k: f"Part of this is worked from a bill not yet in the ERP — {said}" for k in worked_from("bom")[1:]}
    out["bom"] = f"{n} bill{'s' if n != 1 else ''} not yet in the ERP {'are' if n != 1 else 'is'} made on in this plan — {said}"
    return out


def object_people(who: str | None, process: str, placed: dict) -> tuple[dict[str, list[dict]], str | None, bool]:
    """Who answers for each object and who may push it, read from the facts it includes (ambiguity #401): each fact, what it is
    called, its kind, the role type that owns it in the plan's process, and whether the person prepares it anywhere — a push
    from the graph carries the person's facts and nobody else's. And for a review, which is a process: who may close it, read
    from the entitlement on the process (#401 (c)), and whether the person may."""
    from flask import url_for
    owner = {r["fact"]: r["type_name"] for r in q("select fact, type_name from dims.fact_owner where process = ?", process)}
    rows = {r["fact"]: r for r in q("select fact, fact_name, kind from dims.ref_fact")}
    facts = {k: [{"name": rows[f]["fact_name"], "url": url_for("plan.fact_library_fact", fact=f), "kind": "Calculated" if rows[f]["kind"] == "calculated" else "Standing",
                  "owner": owner.get(f) or "", "mine": bool(who and reads.prepares(who, f))} for f in fs if f in placed and f in rows] for k, fs in INCLUDES.items()}
    close = next((r["close_fact"] for r in q("select close_fact from dims.ref_process where process = ?", process)), None)
    return facts, owner.get(close) if close else None, bool(who and close and reads.prepares(who, close))


def lines() -> tuple[set[tuple[str, str]], set[tuple[str, str]]]:
    """The lines as drawn, object to object (ambiguity #370 (a)), and the pairs of objects a line joins. What passes along a
    named connection is an object: the connection is a line into it and a line out of it, and an assumption hung on it is
    a line into it. The connection's own two ends are joined by it too, and nothing is asked of that pair."""
    drawn, joined = set(), set()
    for l in LINKS:
        if l.get("key") and l.get("label"):
            drawn |= {(l["from"], l["key"]), (l["key"], l["to"])}
            joined.add((l["from"], l["to"]))
        else:
            drawn.add((l["from"], l.get("on") or l["to"]))
    return drawn, drawn | joined


def lines_wrong(worked: list[tuple[str, str]], names: dict[str, str] | None = None) -> list[str]:
    """Where the lines drawn and the facts disagree (ambiguity #370 (b)), said. `worked`: each (fact, the fact it is worked
    from). A line whose two ends both include facts and along which no fact is worked from one; a fact worked from a fact
    of another object with no line from that object to its own. A line with an end that includes no fact is not asked."""
    have, names = objects(), names or {}
    at = {f: k for k, fs in INCLUDES.items() for f in fs}
    drawn, joined = lines()
    say = lambda f: names.get(f, f)
    behind = {(at[b], at[a]) for a, b in worked if a in at and b in at and at[a] != at[b]}
    bad = [f"the line from {have[a]} to {have[b]} has no fact behind it: no fact of {have[b]} is worked from a fact of {have[a]}"
           for a, b in sorted(drawn) if a in INCLUDES and b in INCLUDES and (a, b) not in behind]
    bad += [f"{say(a)}, of {have[at[a]]}, is worked from {say(b)}, of {have[at[b]]}, and no line runs from {have[at[b]]} to {have[at[a]]}"
            for a, b in worked if a in at and b in at and at[a] != at[b] and (at[b], at[a]) not in joined]
    return bad


def included_in() -> dict[str, tuple[str, str]]:
    """Each fact an object includes → that object's key and what it is called. Refused — nothing that reads it opens —
    while the objects name what cannot stand, or a line drawn and the facts disagree."""
    facts = q("select fact, fact_name from dims.ref_fact where kind <> 'administrative'")
    bad = includes_wrong({r["fact"] for r in facts})
    bad = bad or lines_wrong([(r["fact"], r["other_fact"]) for r in q("select fact, other_fact from dims.ref_fact_relation where way = 'worked_from'")],
                             {r["fact"]: r["fact_name"] for r in facts})
    if bad:
        raise RuntimeError("the planning graph cannot stand on the facts as declared: " + "; ".join(bad))
    have = objects()
    return {f: (k, have[k]) for k, fs in INCLUDES.items() for f in fs}


# the screen an object opens, where it has one: the right of that screen lets a reader see the object (ambiguity #357, #376 (a))
SCREEN_OF = {"balance": "plan.material_purchases"}


def closed_objects(who: str | None) -> tuple[dict[str, dict], dict[str, list[str]]]:
    """A controlled fact closes the object that includes it, not the graph (ambiguity #376). For the reader: each object
    closed to them → the controlled facts that close it and who may see it; and, for an object left open, the controlled
    facts its figures are worked from or valued at (#376 (d)), said in its panel and not withheld. An object is open to whoever
    prepares one of the facts it includes, or holds the right of the screen it opens — the two tests of a screen (#364 (c))."""
    from . import FACT, _entries, controlled, held_of
    shut = controlled()
    if not shut:
        return {}, {}
    held = held_of(who)
    names = {r["fact"]: r["fact_name"] for r in q("select fact, fact_name from dims.ref_fact")}
    owner = {r["fact"]: r["type_name"] for r in q("""select e.fact, t.type_name from dims.planning_entitlement e
                                                     join dims.planning_role_type t using (type_code) where e.level = 'prepare'""")}
    screens = {}
    for where, e in _entries():
        if e.endpoint in SCREEN_OF.values() and not getattr(e, "args", None):
            screens.setdefault(e.endpoint, (where, [v for v in e.verbs if v.startswith("read.screen.")]))
    closed, via = {}, {}
    for k, fs in INCLUDES.items():
        hit = [f for f in fs if f in shut]
        if not hit:
            continue
        where, rights = screens.get(SCREEN_OF.get(k), (None, []))
        if any(FACT + f in held for f in fs) or any(r in held for r in rights):
            continue
        closed[k] = {"facts": [names.get(f, f) for f in hit],
                     "who": sorted({owner[f] for f in fs if f in owner}) + ([f"whoever has been given {where.split(' › ')[-1]}"] if where and rights else [])}
    at = {f: k for k, fs in INCLUDES.items() for f in fs}
    for r in q("select fact, other_fact from dims.ref_fact_relation where way = 'worked_from' or relation = 'valued_at'"):
        k = at.get(r["fact"])
        if k and k not in closed and r["other_fact"] in shut and at.get(r["other_fact"]) != k:
            via.setdefault(k, [])
            if names.get(r["other_fact"]) not in via[k]:
                via[k].append(names.get(r["other_fact"], r["other_fact"]))
    return closed, via


def hold_back(d: dict, closed: dict[str, dict]) -> None:
    """Held back where the page is made (ambiguity #376 (b)): a closed object's figures are never sent — its series and its
    assumptions emptied, its gaps not sent, no way through to its screen. Its name, shape, lines and facts stay."""
    for m in d.get("members") or []:
        for k in closed:
            if k in m.get("series", {}):
                m["series"][k] = {**m["series"][k], "phys": None, "fin": None}
            if k in m.get("assumptions", {}):
                m["assumptions"][k] = {**m["assumptions"][k], "says": "", "rows": [], "more": ""}
            for p in m.get("plants") or []:
                if k in p:
                    p[k] = {"phys": None, "fin": None}
        if "balance" in closed:
            m["moves"] = {c: [None] * len(xs) for c, xs in (m.get("moves") or {}).items()}
            for p in m.get("plants") or []:
                p["moves"] = {c: [None] * len(xs) for c, xs in (p.get("moves") or {}).items()}
    if d.get("gaps"):
        d["gaps"]["gaps"] = [g for g in d["gaps"]["gaps"] if g["object"] not in closed]
    for k in closed:
        (d.get("screens") or {}).pop(k, None)


def _data(version: str, material: str, plant: str, rows: list[dict] | None = None) -> dict | None:
    # `rows`: the balance of the person's own material plan for this material at this plant, where one is presenting
    # (ambiguity #319) — it carries every column the warehouse's does; without it, what stands in the IBP plan
    stock = sorted(rows, key=lambda r: r["period"]) if rows is not None else q("select * from plan.material_stock where version_id = ? and input_code = ? and plant_code = ? order by period", version, material, plant)
    if not stock:
        return None
    periods = [r["period"] for r in stock]
    key = (q("select * from dims.ref_key_material where input_code = ? and plant_code = ?", material, plant) or [{}])[0]
    im = (q("select material_name, base_uom from dims.dim_input_material where material_code = ?", material) or [{}])[0]
    uom = im.get("base_uom") or ""
    made = {r["period"]: r for r in q(
        """select period, sum(proposed) proposed, sum(quantity) quantity, sum(case when typed then 1 else 0 end) typed
           from plan.production_requirement
           where version_id = ? and plant_code = ? and material_code in (select parent_material from dims.ref_bom where component_material = ? and plant_code = ?)
           group by period""", version, plant, material, plant)}
    # the primary bill's lines alone, where the warehouse holds the bills (ambiguity #293): an alternate's lines are not counted twice
    std = (" and (b.plant_code, b.parent_material, b.bill_code) in (select plant_code, parent_material, bill_code from dims.ref_bill where is_primary)"
           if q("select 1 from information_schema.tables where table_name = 'ref_bill' limit 1") else "")
    usage = {r["period"]: r["value"] for r in q("select period, value from plan.assumption_in_force where version_id = ? and assumption_code = ?", version, f"USAGE_{plant}")}
    bom = q("""select b.parent_material, coalesce(m.material_name, b.parent_material) AS label, b.quantity_per_case, b.uom
               from dims.ref_bom b left join dims.dim_material m on m.material_code = b.parent_material
               where b.component_material = ? and b.plant_code = ?""" + std + """ order by b.quantity_per_case desc, 2""", material, plant)
    col = lambda c: [_f(r[c]) for r in stock]
    add = lambda a, b: [(x or 0.0) + (y or 0.0) for x, y in zip(a, b)]
    series = {
        "production": {"label": "Production quantities", "unit": "cases", "stock": False,
                       "what": f"Cases to make at the plant of everything whose bill uses this material. Requirements: what the stock plan proposes. Plan: what stands — a typed quantity where there is one.",
                       "phys": {"req": [_f((made.get(p) or {}).get("proposed")) for p in periods], "plan": [_f((made.get(p) or {}).get("quantity")) for p in periods]},
                       "fin": None},
        "requirements": {"label": "Material requirements", "unit": uom, "stock": False,
                         "what": "Requirements: what production draws, through the bill and the usage assumed. Plan: the receipts planned — contracted and additional.",
                         "phys": {"req": col("requirement"), "plan": add(col("contracted_quantity"), col("additional_quantity"))},
                         "fin": {"req": col("consumption_value"), "plan": add(col("contracted_value"), col("additional_value"))}},
        "balance": {"label": "Material balance", "unit": uom, "stock": True,
                    "what": "Requirements: the cover planned for. Plan: the closing balance — opening, less consumption, plus receipts.",
                    "phys": {"req": col("cover_target"), "plan": col("closing_quantity")},
                    "fin": {"req": [None if r["cover_target"] is None or r["closing_cost"] is None else float(r["cover_target"]) * float(r["closing_cost"]) for r in stock],
                            "plan": col("closing_value")}},
    }
    uvals = sorted({float(usage.get(p, 100) or 100) for p in periods})
    usage_says = f"usage {uvals[0]:g}% of the bill" if len(uvals) == 1 else f"usage {uvals[0]:g}–{uvals[-1]:g}% of the bill"
    first = stock[0]
    assumptions = {
        "prod_assumptions": {"label": "Production assumptions", "says": usage_says, "what": "What the plant is assumed to use against the bill — 100 until someone moves it.",
                             "rows": [[p, f"{float(usage.get(p, 100) or 100):g}%"] for p in periods] if len(uvals) > 1 else [["Usage, every period", f"{uvals[0]:g}%"]]},
        "bom": {"label": "Bills of materials", "says": f"{len(bom)} materials use it", "what": f"What a case of each material takes of this one at the plant ({uom} a case).",
                "rows": [[b["label"], f"{float(b['quantity_per_case']):g} {b['uom'] or ''}"] for b in bom[:14]],
                "more": f"and {len(bom) - 14} more" if len(bom) > 14 else ""},
        "opening": {"label": "Opening balance", "says": f"{_g(first['opening_quantity'], 0)} {uom} at {first['period']}", "what": "What the plan opens on, at the first plan period.",
                    "rows": [["Opening quantity", f"{_g(first['opening_quantity'], 0)} {uom}"], ["Opening cost", f"${_g(first['opening_cost'])} a {uom}"],
                             ["Opening value", f"${_g(first['opening_value'], 0)}"], ["Periods of requirement held", _g(key.get("opening_periods"))]]
                            + [[f"In transit, arriving {r['period']}", f"{_g(r['transit_quantity'], 0)} {uom}"] for r in stock if r.get("transit_quantity")]},
        "material_assumptions": {"label": "Material assumptions", "says": " · ".join(x for x in [SOURCE_SAYS.get(key.get("source"), ""), f"cover {_g(key.get('cover_periods'))}" if key.get("cover_periods") else ""] if x),
                                 "what": key.get("note") or "How the material is bought and the cover planned for.",
                                 "rows": [[a, b] for a, b in [
                                     ["How it is bought", SOURCE_SAYS.get(key.get("source"), key.get("source") or "–")],
                                     ["Cover planned for", f"{_g(key.get('cover_periods'))} periods" if key.get("cover_periods") else "none declared"],
                                     ["Contract quantity", f"{_g(key.get('contract_quantity'), 0)} {uom} a period" if key.get("contract_quantity") else ""],
                                     ["Contract price", f"${_g(key.get('contract_price'))}" if key.get("contract_price") else ""],
                                     ["Price index", key.get("contract_index") or ""],
                                     ["Contract through", key.get("contract_through") or ""]] if b]},
    }
    moves = {"opening": col("opening_quantity"), "consumption": col("consumption_quantity"), "contracted": col("contracted_quantity"),
             "additional": col("additional_quantity"), "closing": col("closing_quantity"), "cover": col("cover_target"), "cost": col("average_cost"),
             "cons_value": col("consumption_value")}
    return {"periods": periods, "series": series, "assumptions": assumptions, "moves": moves, "unit": uom, "parents": [b["parent_material"] for b in bom]}


def _pooled(parts: list[tuple[str, dict]]) -> dict:
    """One material across its plants as one stock position: the network holds it together, so every quantity and value is
    the plants' summed — a shortfall at one plant is met by another's surplus — and its cost the consumption's value over
    its volume. Each plant's assumptions are kept, named by plant where there is more than one."""
    if len(parts) == 1:
        return parts[0][1]
    first = parts[0][1]
    def tot(lists):
        return [None if all(x is None for x in xs) else sum(x or 0.0 for x in xs) for xs in zip(*lists)]
    series = {}
    for k, s0 in first["series"].items():
        series[k] = {**s0, **{b: (None if any(d["series"][k][b] is None for _, d in parts) else
                                  {side: tot([d["series"][k][b][side] for _, d in parts]) for side in ("req", "plan")}) for b in ("phys", "fin")}}
    moves = {c: tot([d["moves"][c] for _, d in parts]) for c in first["moves"]}
    moves["cost"] = [(v / qn) if qn else next((d["moves"]["cost"][i] for _, d in parts if d["moves"]["cost"][i]), None)
                     for i, (v, qn) in enumerate(zip(moves["cons_value"], moves["consumption"]))]
    assumptions = {}
    for k, a0 in first["assumptions"].items():
        rows = [[f"{plant} · {r[0]}", r[1]] for plant, d in parts for r in d["assumptions"][k]["rows"]]
        assumptions[k] = {**a0, "says": f"at {len(parts)} plants", "rows": rows, "more": " · ".join(x for x in (d["assumptions"][k].get("more") for _, d in parts) if x)}
    op = moves["opening"][0]
    assumptions["opening"]["says"] = f"{_g(op, 0)} {first['unit']} at {first['periods'][0]}"
    return {**first, "series": series, "assumptions": assumptions, "moves": moves}


def _flow_agg(version: str) -> list[dict]:
    """The committed plan's inventory flow at node × period: closing, receipts and demand in cases, and both movements in pallets."""
    return q("""select f.node_code, f.period, max(f.weeks) w, sum(f.closing) c, sum(f.receipt) r, sum(f.demand) d,
                       sum(f.receipt / a.units_per_pallet) i, sum(f.demand / a.units_per_pallet) o, sum(f.closing * coalesce(sc.sc, 0)) v
                from plan.inventory_flow f left join dims.ref_storage_attribute a on a.item_code = f.material_code
                left join (select material_code, avg(std_cost) sc from plan.standard_cost group by 1) sc on sc.material_code = f.material_code
                where f.version_id = ? group by 1, 2""", version)


def _std_cost() -> dict:
    """Each product's standard cost, as the plan values its inventory: the average over the costing it holds."""
    hit = _FACTS.get("std_cost")
    if hit is None:
        hit = _FACTS["std_cost"] = {r["material_code"]: float(r["sc"] or 0) for r in q("select material_code, avg(std_cost) sc from plan.standard_cost group by 1")}
    return hit


def _flow_live(agg: list[dict], pers: list[str], plants: dict, kind: dict, cap: dict | None = None) -> dict:
    """What the graph shows of the distribution side — DRP, inventory, local logistics — from an inventory flow at node ×
    period. The committed plan's flow is read from the plan; a planner's own state is the plan's calculation run again on
    the committed inputs with that planner's movements (`_derive`), and is shown through this same function."""
    live = {}
    def sh(x):
        return f"{x / 1e6:.1f}M" if abs(x) >= 1e6 else f"{x / 1e3:.1f}k" if abs(x) >= 1e4 else _g(x, 0)
    dcn = lambda nm: nm.split(" DC")[0]
    acc = {}                                  # (kind is plant, label) → {closing, receipt, demand: by period; weeks}
    for r in agg:
        if r["period"] not in pers:
            continue
        isp = kind.get(r["node_code"]) == "plant"
        nm = plants.get(r["node_code"], r["node_code"])
        for grp, lab in ((isp, ""), (isp, nm if isp else dcn(nm)), ("all", ""), ("all", "Central" if isp else dcn(nm))):
            e = acc.setdefault((grp, lab), {k: [0.0] * len(pers) for k in ("c", "r", "d", "w", "v")})
            i = pers.index(r["period"])
            e["c"][i] += float(r["c"] or 0); e["r"][i] += float(r["r"] or 0); e["d"][i] += 0.0 if (grp == "all" and lab == "" and isp) else float(r["d"] or 0); e["w"][i] = max(e["w"][i], float(r["w"] or 0)); e["v"][i] += float(r.get("v") or 0)
    def held(e):
        a, wk = sum(e["c"]) / len(pers), (sum(e["d"]) / sum(e["w"])) if sum(e["w"]) else 0
        return {"s": [round(x) for x in e["c"]], "fig": sh(a), "line": f"{a / wk * 7:.1f} days of demand" if wk else "", "v": [round(x) for x in e["v"]]}      # v: the same stock at standard cost
    def moved(e):
        return {"s": [round(x) for x in e["r"]], "fig": sh(sum(e["r"]) / len(pers)), "line": f"{sh(sum(e['r']))} over the plan"}
    def asked(e):
        return {"s": [round(x) for x in e["d"]], "fig": sh(sum(e["d"]) / len(pers)), "line": f"{sh(sum(e['d']))} over the plan"}
    for key, isp, fn, dim, sub, tip, says in (
        ("network", "all", held, "location", "cases held at period end",
         "Inventory — the finished goods held across the whole network, at the end of each period, and how many days of demand that covers. Step through the stack to see what is held centrally, at the plants, and what is at each distribution centre.",
         "Each location holds the demand over the time it must be covered for, plus the safety stock its stock policies come to. Read from the plan's inventory plan, in cases."),
        ("dc_demand", False, asked, "distribution centre", "cases a period, on average",
         "Demand at centres — the demand plan, placed on the distribution centre that delivers to each customer delivery point. It is what each centre has to ship.",
         "Each delivery point's demand is put on the centre that serves it. Read from the plan's inventory plan, in cases."),
        ("dc_stock", False, held, "distribution centre", "cases held at period end",
         "Distribution stock — the finished goods held at the distribution centres at the end of each period, and how many days of demand that covers. It is what stands between a customer's order and a wait for the plant.",
         "Each centre holds the demand over its next review and transit time, plus a safety stock sized for the service level of each product's class. Read from the plan's inventory plan, in cases."),
        ("replen", False, moved, "location", "cases a period, on average",
         "DRP — distribution requirements planning: what has to be moved to keep the network stocked. It shows the cases the plants send the distribution centres in each period to bring each centre back to the stock it should hold — the demand the plants see.",
         "Each week a centre pulls what restores its stock policy, from the plant its sourcing rule names, sent the transit time earlier. Read from the plan's inventory plan, in cases."),
        ("plant_goods", True, held, "plant", "cases held at period end",
         "Finished goods — the stock held at the plants at the end of each period, and how many days of demand that covers. What it takes to restore it is what production is asked to make.",
         "A plant's demand is what the centres draw from it; it holds its own safety stock on the same service levels. Read from the plan's inventory plan, in cases.")):
        by = {lab: fn(e) for (p_, lab), e in acc.items() if p_ == isp}
        if by:
            live[key] = {"dim": dim, "members": sorted((k for k in by if k), key=lambda k: (k != "Central", k.endswith(" plant"), k)), "sub": sub, "tip": tip, "says": says, "by": by}
    # the distribution plan: each resource's requirement at each location, period by period, against what the location can do
    cap = cap or DIST_CAP                     # what each location can do: the state's own, or — a state that holds none — as declared here
    use = {}                                  # node → resource index → [use of capacity, by period]
    for r in agg:
        if r["period"] in pers and r["node_code"] in cap and r["w"]:
            w = float(r["w"])
            for j, (_, _, fn) in enumerate(DIST_RES):
                use.setdefault(r["node_code"], {}).setdefault(j, [0.0] * len(pers))[pers.index(r["period"])] = fn(float(r["i"] or 0) / w, float(r["o"] or 0) / w, float(r["d"] or 0) / w) / cap[r["node_code"]][j]
    if use:
        site = lambda nc: plants.get(nc, nc) if kind.get(nc) == "plant" else dcn(plants.get(nc, nc))
        pc = lambda x: f"{x * 100:.0f}%"
        by, cells = {}, [(nc, j, u) for nc, d in use.items() for j, u in d.items()]
        for nc, d in use.items():
            top = max(d, key=lambda j: max(d[j])); ok = sum(1 for u in d.values() if max(u) <= 1)
            by[site(nc)] = {"s": [round(max(u[i] for u in d.values()) * 100) for i in range(len(pers))], "fig": pc(max(d[top])),
                            "line": f"{ok} of {len(d)} within capacity", "top": f"Tightest: {DIST_RES[top][0].lower()}",
                            "rows": [[DIST_RES[j][0], f"{pc(sum(u) / len(u))} average · {pc(max(u))} fullest", f"of {cap[nc][j]:,.0f} {DIST_RES[j][1].split()[-1]}"] for j, u in sorted(d.items())]}
        tn, tj, tu = max(cells, key=lambda c: max(c[2])); ok = sum(1 for c in cells if max(c[2]) <= 1)
        rows = []
        for j, (lab, _, _) in enumerate(DIST_RES):
            cs = [(nc, u) for nc, jj, u in cells if jj == j]; wn, wu = max(cs, key=lambda c: max(c[1]))
            rows.append([lab, f"{pc(max(wu))} fullest, {site(wn)}", f"{sum(1 for _, u in cs if max(u) <= 1)} of {len(cs)} within"])
        by[""] = {"s": [round(max(c[2][i] for c in cells) * 100) for i in range(len(pers))], "fig": pc(max(tu)),
                  "line": f"{ok} of {len(cells)} within capacity", "top": f"Tightest: {DIST_RES[tj][0].lower()} at {site(tn)}", "rows": rows}
        live["distplan"] = {"dim": "location", "members": sorted((k for k in by if k), key=lambda k: (k.endswith(" plant"), k)), "sub": "of capacity used, the tightest resource",
                            "tip": "Local Logistics — whether each location has the resources to move what DRP requires: receiving, picking and packing, dispatch, material handling, labour and delivery. It shows the tightest resource at its fullest period; unlike resources are never averaged together.",
                            "says": "Each resource's requirement is worked from the plan's movements at a location — pallets in, pallets and cases out — by a rate, and set against what the location can do in a week. The rates and capacities are illustrative.", "by": by}
    return live


def _mine_path(plan_code: str, who: str):
    """Where one person's own state of one plan is kept: a file of its own beside the plan's data, which a rebuild of the plan
    does not touch (the purchasing plans are kept the same way)."""
    import re
    from chassis import CONFIG
    safe = lambda x: re.sub(r"[^A-Za-z0-9@._-]+", "_", str(x or "none"))[:120]
    return CONFIG.db.parent / "workspaces" / "graph" / safe(plan_code) / (safe(who) + ".json")


def _mine_read(plan_code: str, who: str):
    import json
    try:
        v = json.loads(_mine_path(plan_code, who).read_text(encoding="utf-8"))
        return v if isinstance(v, dict) and isinstance(v.get("list"), list) and v.get("cur") else None
    except (OSError, ValueError):
        return None


def _mine_write(plan_code: str, who: str, v: dict) -> bool:
    """Keep a person's state: their versions, what they pulled and changed, their movements. Whole, replaced at once."""
    import json, os
    if not (isinstance(v, dict) and isinstance(v.get("list"), list) and v.get("cur")):
        return False
    text = json.dumps(v, separators=(",", ":"))
    if len(text) > 400_000:
        return False
    path = _mine_path(plan_code, who)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    return True


def _scen_take(version: str) -> dict:
    """The plan's inputs as committed, whole: what the distribution calculation is worked from, and what its readings are named by."""
    from calc import inventory as I
    return {"inp": I.read_inputs(lambda sql: q(sql), lambda t: t, version),
            "cat": {r["material_code"]: r["category_name"] for r in q("select material_code, category_name from dims.dim_material")},
            "cls": {r["material_code"]: r["service_class"] for r in q("select material_code, service_class from plan.service_class where version_id = ?", version)},
            "upp": {r["item_code"]: float(r["units_per_pallet"]) for r in q("select item_code, units_per_pallet from dims.ref_storage_attribute where units_per_pallet > 0")},
            "plants": {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")},
            "cap": {n: list(c) for n, c in DIST_CAP.items()},
            # the demand side kept apart: the baseline, the total and what promotions add, on the location that serves each
            # delivery point (the plant, for customers supplied direct), by planning unit
            "dem": [(r["node"], r["direct"], r["m"], r["w"], r["u"], r["period"], float(r["b"] or 0), float(r["c"] or 0), float(r["p"] or 0)) for r in q(
                """with promo as (select material_code, ship_to_code, week_id, sum(cases) p from plan.demand_stack where version_id = ? and layer_no = 6 group by all)
                   select case when n.direct then r.plant_code else n.node_code end node, n.direct, d.material_code m, d.week_id w, coalesce(a.planning_unit_name, 'Other') u, d.period,
                          sum(d.baseline_cases) b, sum(d.cases) c, sum(coalesce(p.p, 0)) p
                   from plan.unconstrained_demand d join dims.ref_serving_node n on n.ship_to_code = d.ship_to_code
                   left join dims.ref_route r on n.direct and r.material_code = d.material_code and r.is_primary
                   left join dims.dim_account a on a.account_code = d.account_code left join promo p on p.material_code = d.material_code and p.ship_to_code = d.ship_to_code and p.week_id = d.week_id
                   where d.version_id = ? and (not n.direct or r.plant_code is not null) group by all""", version, version)]}


def _sh(x: float) -> str:
    return f"{x / 1e6:.1f}M" if abs(x) >= 1e6 else f"{x / 1e3:.1f}k" if abs(x) >= 1e4 else _g(x, 0)


def _dside(sc: dict, pers: list[str]) -> dict:
    """The demand side of a state as the graph shows it — the baseline, what promotions add, demand — by planning unit and in
    total, from the composition `facts.inputs.assemble` made. A planning unit's part follows the shares held with the baseline."""
    comp, mix = sc.get("dside") or ({}, {})
    if "mixidx" not in sc:
        idx = {}
        for g, rows in mix.items():
            for layer, period, unit, share in rows:
                idx.setdefault((g, layer, period), []).append((unit, share))
        sc["mixidx"] = idx
    idx, n = sc["mixidx"], len(pers)
    at = {p: i for i, p in enumerate(pers)}
    ser = {"baseline": {}, "promos": {}, "demand": {}}
    for (g, per), vals in comp.items():
        if per not in at:
            continue
        i = at[per]
        for layer, v, keys in (("b", vals[0], ("baseline", "demand")), ("p", vals[1], ("promos", "demand")), ("o", vals[2], ("demand",))):
            if not v:
                continue
            parts = idx.get((g, layer, per)) or idx.get((g, "b", per)) or ()
            for key in keys:
                ser[key].setdefault("", [0.0] * n)[i] += v
                for unit, share in parts:
                    ser[key].setdefault(unit, [0.0] * n)[i] += v * share
    units = sorted({u for d in ser.values() for u in d if u})
    return {key: {"by": {u: {"s": [round(x) for x in e], "fig": _sh(sum(e) / n), "line": f"{_sh(sum(e))} over the plan"} for u in [""] + units for e in [d.get(u, [0.0] * n)]}}
            for key, d in ser.items()} if n else {}


_CUT = 3                                          # how the inputs are cut into facts: a change of cut is read into the store like a rebuild
_FACTS: dict = {}                                 # the store, and when the committed plan was last read into it: name → the warehouse's file time


def _store():
    """The plan's inputs as versioned facts (`facts`): beside the plan's data, where a rebuild of the plan does not touch it —
    the one store a History is kept in (`face/history.py`)."""
    from . import history as H
    return H.store()


def _safe(x) -> str:
    import re
    return re.sub(r"[^A-Za-z0-9@._-]+", "_", str(x or "none"))[:120] or "none"


class NotRead(Busy):
    """The plan has been rebuilt since its inputs were last read into the store, and a page reads only: the read is the run's.
    A Busy, so every page and every act that already says a run holds the warehouse says this in its place."""


def _read_mark(st, name: str):
    return st.root / "read" / (name.replace("/", "__") + ".json")


def _is_read(st, name: str, stamp: float) -> bool:
    try:
        return json.loads(_read_mark(st, name).read_text(encoding="utf-8")) == {"stamp": stamp, "cut": _CUT} and bool(st.ref(name))
    except (OSError, ValueError):
        return False


def _committed(plan_code: str, version: str) -> str:
    """The committed state of the plan's inputs, as the run last read it into the store. Read only: where the plan has been
    rebuilt since — a run outside the face, a `sqlmesh plan` at the command line — the page is refused, saying how the read
    is made, and nothing is written (backlog 2026-12-30, opening a page writes to the facts store)."""
    from chassis import CONFIG
    st, name = _store(), f"committed/{_safe(plan_code)}/{_safe(version)}"
    stamp = CONFIG.db.stat().st_mtime
    if _FACTS.get(name) == stamp and st.ref(name):
        return st.ref(name)
    if not _is_read(st, name, stamp):
        raise NotRead(f"The plan has been rebuilt since {version} was last read into the plan's facts, and opening a page reads "
                      "nothing in. Run the plan from Run and health — the run reads it — or, where the plan was rebuilt at the "
                      "command line, read it there: uv run python -m face.graph")
    _FACTS[name] = stamp
    return st.ref(name)


def read_committed(plan_code: str, version: str) -> list[str]:
    """Read the plan as built into the store, as the committed state of its inputs: a fact whose content is unchanged keeps
    its version, so a rebuild versions only what it changed — and every earlier version stays. The run's step, never a
    page's. Returns the keys that changed."""
    from chassis import CONFIG
    from facts import inputs as FI
    st, name = _store(), f"committed/{_safe(plan_code)}/{_safe(version)}"
    stamp = CONFIG.db.stat().st_mtime
    if _is_read(st, name, stamp):
        return []
    _, changed = st.commit(name, FI.split(_scen_take(version)), "the plan", note="read from the plan as built")
    mark = _read_mark(st, name)
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text(json.dumps({"stamp": stamp, "cut": _CUT}), encoding="utf-8")
    _FACTS[name] = stamp
    return changed


def read_into_store() -> str:
    """The run's last step: every version a page may open the graph on read into the store — each open version, the plan
    each is measured from (its Reference), and every version the store already holds. A line a version, for the run's log;
    a version that cannot be read is said and the others are read."""
    st = _store()
    _rule(keep=True)                              # the calculation in force, kept, so what a page names by it is in the store
    held = {p.stem for p in (st.root / "refs" / "committed").glob("*/*.ref")}
    want = []
    for v in reads.versions():
        if v.get("status") == "open" or v["version_id"] in held:
            want.append(v["version_id"])
            if v.get("reference_plan"):
                want.append(v["reference_plan"])
    out = []
    for version in dict.fromkeys(want):
        v = reads.version(version)
        if not v:
            continue
        try:
            changed = read_committed(v.get("plan_code") or version, version)
            out.append(f"✓ {version} read into the plan's facts" + (f": {len(changed)} changed" if changed else ": nothing changed"))
        except Exception as e:                  # noqa: BLE001 — one version that cannot be read does not stop the others
            out.append(f"✗ {version} not read into the plan's facts: {e}")
    return "\n".join(out)


def _acted(st, name: str) -> bool:
    """Whether its holder has ever acted in a plan of their own: a step or a go on any course of it, or a reference point. A
    state only written by a page opening it, before #466, is no act."""
    fam = (st.root / "refs" / name).parent
    tags = st.root / "refs" / "tag" / fam.relative_to(st.root / "refs" / "mine")
    return (any(e.get("note") != "opened" for e in st.history(name)) or any(tags.glob("*.ref"))
            or any(x.stem != "base" for x in fam.glob("*.ref")))


def _own(plan_code: str, version: str, who: str, state: str, start: str | None = None) -> tuple[str, str | None, str, str]:
    """A person's own state of the plan, by the name of the state they are in, read and nothing written (ambiguity #466): (its
    name in the store, the state it points at — None where no act has made it — the state it reads, and the committed state).
    Where it is not made yet it reads what it would start from: the state it is made from, else the committed.
    `who` names whose state it is — a person's plan of their own (`_space`)."""
    name = _mine_name(plan_code, version, who, state)
    st, committed = _store(), _committed(plan_code, version)
    at = st.ref(name)
    if at and "@@" not in who and not _acted(st, name) and not _mat(version, who):
        at = None                                 # My plan where the person keeps no materials plan: there is none until they act
    src = st.ref(_mine_name(plan_code, version, who, start)) if start and not at else None      # a version made from another starts as that one stands
    return name, at, at or src or committed, committed


def _mat(version: str, who: str) -> list[dict]:
    """The person's materials plans reading an IBP plan, newest first."""
    from . import purchasing_plan as W
    return [p for p in W.plans(who) if any(c and c.get("source") == version for c in W.reads_of(p)["consumption"].values())] if version else []


def begin_plan(pid: str, versions, at: str | None = None, like: str | None = None, to: str | None = None) -> list[str]:
    """A materials plan's state of the inputs of each IBP plan it reads, written by the act that makes the plan or first takes
    a copy from that IBP plan (ambiguity #466 (b)): the committed state as it stands at the act, or — forked — the state of the
    plan `like`, at its step `at`. One already written is left: from then only its holder's act moves it. Returns what was written."""
    from . import purchasing_plan as W
    st, out = _store(), []
    for version in dict.fromkeys(x for x in versions if x):
        v = reads.version(version)
        code = (v or {}).get("plan_code") or version
        if W.graph_at(pid, code, version):
            continue
        p = W.plan(pid) or {}
        who = p.get("owner") or ""
        before = [x for x in _mat(version, who) if x["id"] != pid]
        heir = _heir(code, version, who, before or [p], record=True) if who and not p.get("branch_of") else None      # the making of a plan: which one reads the state held before (#338 (d))
        mine = _mine_name(code, version, who, "base")
        held = st.ref(mine) if heir == pid and _acted(st, mine) else None
        begins = to or (W.graph_at(like, code, version, at) if like else None) or held or st.ref(f"committed/{_safe(code)}/{_safe(version)}")
        if begins:
            st.move(W.graph_first(pid, code, version), begins, None, who, "fork" if like else "made")
            out.append(version)
    return out


def write_unwritten() -> str:
    """Once, as #466 is applied (d): every materials plan made before it whose state was never written, set at the committed
    state as it stands now. One opened on the graph before keeps the state it has there, under the plan's own name from now."""
    from . import purchasing_plan as W
    st, out = _store(), []
    for p in W.all_plans():
        for version in {c["source"] for c in W.reads_of(p)["consumption"].values() if c and c.get("source")}:
            v = reads.version(version) or {}
            code = v.get("plan_code") or version
            sp = _space(code, version, p.get("owner") or "", {"kind": "plan", "plan": p, "own": _mat(version, p.get("owner") or "") or [p]})
            old = st.ref(_mine_name(code, version, sp, "base"))
            if begin_plan(p["id"], [version], to=old) and not old:
                out.append(f"✓ {p['name']}: its state over {version} written, at the main plan as it stands")
    return "\n".join(out)


def _heir(plan_code: str, version: str, who: str, own: list[dict], record: bool = False) -> str | None:
    """The material plan that reads the state a person held before each of their plans had its own (ambiguity #338 (d)): their
    newest reading this IBP plan, until an act could change the answer — their first act in a plan of theirs on the graph, or
    the making of a material plan — and recorded by that act (`record`), never by a read (ambiguity #460 (e))."""
    import json
    path = _mine_path(plan_code, who).with_suffix(".heir.json")
    try:
        held = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        held = {}
    if not isinstance(held, dict):
        held = {}
    if str(version) in held or not own:
        return held.get(str(version))
    if record:
        held[str(version)] = own[0]["id"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(held), encoding="utf-8")
    return own[0]["id"]


def _space(plan_code: str, version: str, who: str, pres: dict) -> str | None:
    """Whose state the graph reads (ambiguity #333, #338): None while the IBP plan presents — looked at only, nothing of the
    person's opened; the person's own name for My plan and for the material plan that took the state they already held;
    the person and the material plan together for every other plan of theirs."""
    if pres["kind"] in ("ibp", "reference"):
        return None
    if pres["kind"] == "mine":
        return who
    pid = pres["plan"]["id"]
    return who if _heir(plan_code, version, who, pres["own"]) == pid else f"{who}@@{pid}"


def _moved_production(st, sid: str, committed: str) -> bool:
    """Whether a plan's own production has moved from the committed plan's (ambiguity #338 (f)): the plan holds a change
    of its own, in content, to a fact production is worked from — anything upstream of Inventory. The committed plan
    moving on under it is not a move of the plan's."""
    from facts import inputs as FI
    kinds = {k for i in FI.upstream("g_goods")[1] for k in FI.ITEMS[i]}
    return any(FI.parts_of(k)[0] in kinds for k in st.changed(sid))


def _mine_name(plan_code: str, version: str, who: str, state: str, kind: str = "mine") -> str:
    return f"{kind}/{_safe(plan_code)}/{_safe(version)}/{_safe(who)}/{_safe(state or 'base')}"


def _prop(st, sid: str):
    """The purchases proposed on the material balance as a state holds them: the proposal whole, or None."""
    from facts.store import key_of
    k = key_of("proposal")
    rows = st.rows(sid, k) if k in st.facts(sid) else []
    return json.loads(rows[0][0]) if rows else None


def _chain(st, plan_code: str, version: str, who: str, name: str | None = None):
    """A person's chain in this plan (`face/history.py`): their courses under one prefix, their reference points under another,
    read back to the main plan's states."""
    from . import history as H
    fam = _mine_name(plan_code, version, who, "x").rsplit("/", 1)[0]
    return H.Chain(st, name or f"{fam}/base", fam, _mine_name(plan_code, version, who, "x", "tag").rsplit("/", 1)[0],
                   stop={e["to"] for e in st.history(f"committed/{_safe(plan_code)}/{_safe(version)}")})


def _steps(st, plan_code: str, version: str, who: str, name: str, at: str) -> list[dict]:
    from . import history as H
    return H.steps(_chain(st, plan_code, version, who, name), at)


def _labels(st, plan_code: str, version: str, who: str) -> dict:
    from . import history as H
    return H.labels(_chain(st, plan_code, version, who))


def _tags(st, plan_code: str, version: str, who: str) -> list[dict]:
    from . import history as H
    return H.tags(_chain(st, plan_code, version, who))


def _reference(st, plan_code: str, version: str, who: str, state: str, at: str, committed: str) -> dict:
    from . import history as H
    return H.reference(_chain(st, plan_code, version, who), at, {"kind": "main", "id": committed, "at": ""})


def _hist(st, plan_code: str, version: str, who: str, state: str, name: str, at: str, committed: str, kept=None) -> dict:
    """What the page is told of a person's course: the one History (`face/history.py`)."""
    from . import history as H
    return H.hist(_chain(st, plan_code, version, who, name), at, {"kind": "main", "id": committed, "at": ""}, kept)


def _lines(st, plan_code: str, version: str, who: str, name: str, steps: list[dict], tags: list[dict]) -> list[dict]:
    from . import history as H
    return H.lines(_chain(st, plan_code, version, who, name), steps, tags)


def _figures(sid: str, pers: list[str]) -> dict:
    """A state's calculated readings: as it holds them, and — any it does not hold yet — as the calculation has them now."""
    from facts import inputs as FI
    held, _ = FI.worked(_store(), sid, _rule(), list(pers))
    need = any(r not in held for c in FI.CALC.values() for r in c["holds"])
    return dict(_worked_now(sid, pers) if need else {}, **held)


def _since(sid: str, was: str, pers: list[str]) -> dict:
    """The net difference between where a person stands and another state: each fact whose content differs, in its own
    measure, and each calculated object whose figure differs, by its total over the plan."""
    from facts import inputs as FI
    st, lab = _store(), {n["key"]: n["label"] for n in NODES}
    facts = []
    for d in FI.between(st, was, sid):
        what = (DIST_RES[int(d["scope"])][0] + " capacity") if d["kind"] == "capacity" and str(d["scope"]).isdigit() else f"class {d['scope']} service level" if d["kind"] == "service" else d["scope"]
        facts.append(dict(d, label=lab.get(d["item"], d["item"]), what=what))
    calc = []
    if pers:
        a, b = _figures(was, pers), _figures(sid, pers)
        tot = lambda x: sum(float(v or 0) for v in x["by"][""]["s"]) if isinstance(x, dict) and isinstance((x.get("by") or {}).get(""), dict) and isinstance(x["by"][""].get("s"), list) else None
        for o, c in FI.CALC.items():
            r = c["holds"][0]
            if a.get(r) == b.get(r):
                continue
            x, y = tot(a.get(r)), tot(b.get(r))
            if x is None or y is None or abs(x - y) > 1e-6 * max(1.0, abs(x)):
                calc.append({"item": o, "label": lab.get(o, o), "was": x, "now": y})
    stale = [lab.get(o, o) for o, c in FI.worked(st, was, _rule(), list(pers))[1].items() if c["since"]]
    return {"facts": facts, "calc": calc, "stale": stale}


def _demo() -> dict:
    """What the demonstration sets up, as the story in force declares it (`ingest/showing.py`): the content that arrives in
    the main plan from others. Read each time; the code holds none of it."""
    from chassis import CONFIG
    from ingest import showing
    d = showing.story(CONFIG.root)
    return {"name": str(d.get("name") or ""), "arrivals": [a for a in (d.get("arrivals") or []) if isinstance(a, dict) and a.get("key") and isinstance(a.get("change"), dict)]}


DEMO_AMEND = "AA-DEMO-"                  # the id a demonstration's own amendment carries


def arrive(st, cname: str, version: str | None, a: dict, committed: str) -> str:
    """Content arriving in the main plan from someone else, as the story declares it — from the graph's strip, from the
    Demonstration page, or waiting at a showing's start. Nobody's own state is touched.
    Crop news (`estimate`) is a dated estimate of expected supply on every field of a region, placed in the landing as
    any estimate is and taken in by the next run (ambiguity #299 (h), #304 (h)): nothing of the plan's own store moves."""
    from facts import inputs as FI
    ch, by = a["change"], str(a.get("from") or "another planner")
    if ch.get("kind") == "estimate":
        _crop_update(version, a, by)
        return committed
    if ch.get("kind") == "order":                 # an order seen in the ERP: in no plan until its owner pulls it (#388 (d))
        _order_seen(a, by)
        return committed
    contents = {k: st.rows(committed, k) for k in st.facts(committed)}
    for k in list(contents):
        kp = FI.parts_of(k)
        if ch.get("kind") == "baseline" and kp[0] == "baseline" and kp[1] == str(ch.get("category")):
            contents[k] = [[m, w, x * (1 + float(ch.get("pct") or 0) / 100)] for m, w, x in contents[k]]
        elif ch.get("kind") == "adjustment" and kp[0] == "layers" and kp[1] == str(ch.get("category")):
            star = next((r for m, w, r, a_ in contents[k] if m == "*"), 0.0)
            contents[k] = [x for x in contents[k] if x[0] != "*"] + [["*", "*", star + float(ch.get("points") or 0) / 100, 0.0]]
        elif ch.get("kind") == "service" and kp[0] == "service" and kp[1] == str(ch.get("class")):
            contents[k] = [[m, max(0.5, min(0.995, round(f + float(ch.get("points") or 0) / 100, 3)))] for m, f in contents[k]]
    return st.commit(cname, contents, by, note=f"arrived: {a.get('label') or a['key']}", how={"source": by})[0]



def _applied(a: dict) -> None:
    """An arrival applied, said in the showing's record — once one has been started; before that nothing is written."""
    import datetime as dt
    import json
    import os
    from chassis import CONFIG
    from ingest import showing
    rec = showing.record(CONFIG.root)
    if not rec:
        return
    rec.setdefault("applied", {})[str(a["key"])] = dt.datetime.now().isoformat(timespec="seconds")
    f = showing.data(CONFIG.root) / showing.RECORD
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(rec, indent=1), encoding="utf-8")
    os.replace(tmp, f)


def apply_arrival(key: str) -> str | None:
    """An arrival of the story in force applied to the main plan, as from the graph's strip; the arrival's label, or None
    where the story has no such arrival."""
    a = next((x for x in _demo()["arrivals"] if str(x["key"]) == str(key)), None)
    if not a:
        return None
    version = reads.default_version()
    v = reads.version(version) if version else None
    code = (v or {}).get("plan_code") or version or "no plan"
    arrive(_store(), f"committed/{_safe(code)}/{_safe(version)}", version, a, _committed(code, version))
    _applied(a)
    return str(a.get("label") or a["key"])


def _crop_update(version: str | None, a: dict, by: str) -> None:
    """Crop news arriving (ambiguity #299 (h), #304 (h)): a dated estimate on every element of the material grown in the
    region it names, at the share of what each was contracted to yield it says — in the plan after the next run."""
    import datetime as dt
    from . import purchasing_plan
    ch = a["change"]
    if ch.get("pct") is None:
        return
    els = q("select element_code, contracted_quantity from dims.contract_element where region = ? and (? = '' or input_code = ?)",
            str(ch.get("region") or ""), str(ch.get("material") or ""), str(ch.get("material") or ""))
    at = dt.datetime.now()
    purchasing_plan.ESTIMATES.place([{"act_id": f"{DEMO_AMEND}{a['key']}-{at.strftime('%Y%m%d-%H%M%S-%f')}-{i:03d}", "element_code": e["element_code"],
                                      "recorded_on": reads.the_day().isoformat(), "quantity": float(e["contracted_quantity"] or 0.0) * float(ch["pct"]) / 100.0,
                                      "shift_periods": int(ch.get("shift") or 0), "reason": str(a.get("label") or a["key"]), "entered_by": by,
                                      "entered_at": at.isoformat(timespec="seconds")} for i, e in enumerate(els, start=1)], by)


def _order_seen(a: dict, by: str) -> None:
    """An order seen in the ERP during the cycle (ambiguity #388 (d)): a sighting placed in the landing as the ERP's extract would
    give it, seen today — a new order, a date moved, a delivery, or a cancellation (a quantity of nothing). What the change does
    not say is the line's as last seen. In no plan until whoever plans with the orders at the plant pulls them and pushes."""
    import datetime as dt
    from . import purchasing_plan
    ch = a["change"]
    order, line = str(ch.get("order") or ""), str(ch.get("line") or "10")
    if not order:
        return
    last = next(iter(q("select * from dims.ref_open_order where order_no = ? and line_no = ? order by seen_on desc limit 1", order, line)), {})
    ch = dict(ch)
    if ch.get("request") == "open":                  # the order the ERP raises on the oldest request with no order yet at the material and plant (#391 (h))
        from . import supply_requests as SR
        has = SR.answered(purchasing_plan.pushed_links())
        open_ = sorted((r for r in SR.requests_all().values() if r["input_code"] == ch.get("material") and r["plant_code"] == ch.get("plant")
                        and not r["not_coming"] and not has.get(r["request_ref"])), key=lambda r: str(r["entered_at"]))
        if not open_:
            return
        r = open_[0]
        ch["request"] = r["request_ref"]
        if ch.get("quantity") is None:
            ch["quantity"] = round(r["quantity"] * float(ch.get("share") or 1.0), 3)
        ch.setdefault("source", r.get("source_code") or None)
        if not ch.get("due"):
            st = q("select period_start from dims.dim_period where period = ?", r["period"])
            ch["due"] = (dt.date.fromisoformat(str(st[0]["period_start"])[:10]) + dt.timedelta(days=7)).isoformat() if st else None
    at = dt.datetime.now()
    row = {c: ("" if last.get(c) is None else str(last.get(c))[:10] if c.endswith(("_on", "_date")) else last.get(c)) for c in purchasing_plan.P.ORDER_COLUMNS}
    given = {"supplier": ch.get("supplier"), "source_code": ch.get("source"), "input_code": ch.get("material"), "plant_code": ch.get("plant"),
             "quantity": ch.get("quantity"), "ordered_on": ch.get("ordered_on"), "due_date": ch.get("due"), "delivered_on": ch.get("delivered_on"),
             "delivered_quantity": ch.get("delivered_quantity"), "request_ref": ch.get("request")}
    row.update({k: v for k, v in given.items() if v is not None})
    row.update({"order_no": order, "line_no": line, "seen_on": reads.the_day().isoformat(), "ordered_on": row.get("ordered_on") or reads.the_day().isoformat()})
    purchasing_plan.SEEN.place([{"act_id": f"{DEMO_AMEND}{a['key']}-{at.strftime('%Y%m%d-%H%M%S-%f')}", **row}], by)


def _rule(keep: bool = False) -> str:
    """The version of the distribution calculation in force: named by its own text. A reading only names it; it is kept in
    the store by what places a figure worked by it (`keep`) and by the run's read, so opening a page writes nothing."""
    if "rule_text" not in _FACTS:
        import inspect
        import sys
        from calc import inventory as I
        src = inspect.getsource(sys.modules[__name__])
        rates = src[src.index("DIST_RES = ["):src.index("# what each location can do in a week")]
        _FACTS["rule_text"] = {"calc.inventory": inspect.getsource(I), "face.graph._derive": inspect.getsource(_derive),
                               "face.graph._flow_live": inspect.getsource(_flow_live), "face.graph.rates": rates,
                               "face.graph._dside": inspect.getsource(_dside), "facts.inputs.assemble": inspect.getsource(__import__("facts.inputs", fromlist=["assemble"]).assemble)}
    if keep:
        return _store().rule("distribution", _FACTS["rule_text"])
    return _store().name_of({"t": "rule", "name": "distribution", "text": dict(_FACTS["rule_text"])})


def _worked_now(sid: str, pers: list[str]) -> dict:
    """The calculation run on a state's own inputs, over these periods. Nothing is placed in the state: that is `FI.work`."""
    from facts import inputs as FI
    st = _store()
    key = (st.name_of({"t": "inputs", "facts": st.inputs(sid)}), tuple(pers), _rule())
    hit = _FACTS.setdefault("worked", {})
    if key not in hit:
        if len(hit) > 6:
            hit.clear()
        hit[key] = _derive(dict(FI.assemble(st, sid), version=""), {}, pers)
    return hit[key]


def _reading(sid: str, committed: str, pers: list[str]) -> dict:
    """What the page is told of a state: the distribution side worked from it, what the person has moved in it, and how each
    object's facts stand against the committed plan."""
    from facts import inputs as FI
    st = _store()
    hit = _FACTS.get("read")
    if not hit or hit[0] != (sid, committed, tuple(pers), _rule()):
        # a calculated object reads as it was last worked in this state; one not yet held there, as the calculation has it now
        held, calc = FI.worked(st, sid, _rule(), list(pers))
        need = any(r not in held for c in FI.CALC.values() for r in c["holds"])
        # the baseline is a fact: its reading is the state's own content put by planning unit and period, never something worked
        hit = _FACTS["read"] = ((sid, committed, tuple(pers), _rule()), dict(_worked_now(sid, pers) if need else {}, **held, baseline=_dside(FI.assemble(st, sid), pers).get("baseline"),
                                                                                 mv=FI.moves(st, sid), own=FI.standing(st, sid, committed), calc=calc))
        _valued(hit[1], sid, pers)
    return hit[1]


def _valued(r: dict, sid: str, pers: list[str]) -> dict:
    """An inventory reading held before it carried its value at standard cost takes the value as the calculation has it."""
    n = r.get("network")
    if isinstance(n, dict) and n.get("by") and "v" not in (n["by"].get("") or {}):
        w = (_worked_now(sid, pers).get("network") or {}).get("by") or {}
        r["network"] = dict(n, by={lab: dict(e, v=(w.get(lab) or {}).get("v") or [0] * len(pers)) for lab, e in n["by"].items()})
    return r


def _cmp_at(st, ref: dict | None, pers: list[str]) -> dict | None:
    """What a table compares with: the point chosen on the History chain (the named point in force until another is
    chosen; the main plan where there is none) — the purchases proposed there, and the inventory at standard cost as it
    stood there. None where the person has no plan of their own."""
    if not pers or not (ref or {}).get("id"):
        return None
    n = _valued({"network": _figures(ref["id"], pers).get("network")}, ref["id"], pers).get("network")
    inv = {lab: e.get("v") for lab, e in n["by"].items()} if isinstance(n, dict) and n.get("by") else None
    return {"prop": _prop(st, ref["id"]), "inv": inv}


def _derive(sc: dict, mv: dict, pers: list[str]) -> dict:
    """The distribution side for one planner's state: their own copy of the inputs with their movements applied — demand moved
    by a percentage for a product category, a service class's level set — through the plan's own calculation. Nothing is saved."""
    from calc import inventory as I
    hit, version = sc, sc.get("version") or ""
    inp, cat, cls, upp = hit["inp"], hit["cat"], hit["cls"], hit["upp"]
    if not inp:
        return {}
    dm = {str(k): max(-90.0, min(300.0, float(v))) for k, v in (mv.get("demand") or {}).items()}
    sv = {str(k): max(0.5, min(0.999, float(v))) for k, v in (mv.get("service") or {}).items()}
    up = lambda k, v: v * (1 + dm.get(cat.get(k[1]), 0.0) / 100)
    inp2 = dict(inp, demand={k: up(k, v) for k, v in inp["demand"].items()}, direct={k: up(k, v) for k, v in (inp.get("direct") or {}).items()},
                fill={m: sv.get(cls.get(m), f) for m, f in inp["fill"].items()})
    _, rows = I.compute(inp2, version)
    agg: dict = {}
    sc = _std_cost()
    for r in rows:
        e = agg.setdefault((r["node_code"], r["period"]), {"node_code": r["node_code"], "period": r["period"], "w": 0, "c": 0.0, "r": 0.0, "d": 0.0, "i": 0.0, "o": 0.0, "v": 0.0})
        u = upp.get(r["material_code"])
        e["w"] = max(e["w"], r["weeks"] or 0); e["c"] += r["closing"] or 0; e["v"] += (r["closing"] or 0) * sc.get(r["material_code"], 0.0); e["r"] += r["receipt"] or 0; e["d"] += r["demand"] or 0
        if u:
            e["i"] += (r["receipt"] or 0) / u; e["o"] += (r["demand"] or 0) / u
    return dict(_flow_live(list(agg.values()), pers, hit["plants"], inp["kinds"], hit.get("cap")), **{k: v for k, v in _dside(hit, pers).items() if k != "baseline"})


WORDS_OF = {"move": "A change on the graph", "pull": "Pulled from the main plan", "revert": "Reset to the main plan's", "recalc": "Recalculated"}


def _plan_hist(mp: dict, code: str, version: str, committed: str) -> dict:
    """A materials plan presenting shows that plan's chain (#444 (g)): its steps, reference points and lines, the same as on My
    plans. Read only: a plan whose chain is not made yet shows its old History, and nothing is written."""
    from . import purchasing_plan as W
    h = W.hist_view(mp, {"kind": "main", "id": committed, "at": "", "say": "Main plan"})
    h["graph_note"] = "History here is this plan's, the same as on My plan: the graph's own steps before it took this plan's begin at its first step here."
    return h


def _as_graph(pt: dict | None, mp: dict | None, code: str, version: str, committed: str) -> dict | None:
    """A point of a materials plan's chain read as the graph's state it names (#444 (g)), for the graph's comparisons."""
    if not pt or not mp or pt.get("kind") == "main":
        return pt
    from . import purchasing_plan as W
    try:
        return dict(pt, id=W.graph_at(mp["id"], code, version, pt["id"]) or committed)
    except (KeyError, ValueError):
        return dict(pt, id=committed)


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    from . import history as _H
    _H.register(bp)                               # the one script History is drawn by, here and on My plans

    def _own_plans(version: str | None, who: str) -> list[dict]:
        """The person's material plans the graph can present: those holding consumption copied from the IBP plan it is open
        on, newest first."""
        return _mat(version, who)

    def _pres(version: str | None, who: str, pick: str | None = None) -> dict:
        """What presents on the graph (ambiguity #328, #333, #338 (a)): {kind: "ibp" | "plan" | "mine", plan, own}. A person
        with material plans reading this IBP plan starts on the newest and may choose another or the IBP plan; a person
        with none starts on the IBP plan and may choose My plan, the one plan of their own they have without making it."""
        own = _own_plans(version, who)
        if pick == "reference":                   # the plan's Reference (ambiguity #381 (e)): looked at only, whatever the person keeps
            return {"kind": "reference", "plan": None, "own": own}
        if own:
            if pick == "ibp":
                return {"kind": "ibp", "plan": None, "own": own}
            return {"kind": "plan", "plan": next((p for p in own if p["id"] == pick), own[0]), "own": own}
        return {"kind": "mine" if pick == "mine" else "ibp", "plan": None, "own": own}

    def _presenting(version: str | None, who: str, pick: str | None = None) -> dict | None:
        """The person's material plan presenting, if one does."""
        return _pres(version, who, pick)["plan"]

    def _code(v: dict | None, version: str | None) -> str:
        return (v or {}).get("plan_code") or version or "no plan"

    @bp.post("/graph/place")
    def graph_place():
        """A proposal written as planned purchases (ambiguity #320): into the person's material plan presenting, plant by
        plant where they prepare purchasing quantities, on the open market source, from the proposal's first period on up to
        cover. The same fact through the same save as the Material balance screen's; the receipt says what was kept."""
        from chassis import receipts
        from flask import jsonify, request
        from . import purchasing_plan as W
        body = request.get_json(silent=True) or {}
        pr, pers = body.get("p") or {}, [str(x) for x in (body.get("periods") or [])]
        who = who_fn()
        try:
            version = ctx_fn().get("version") or reads.default_version()
            p = _presenting(version, who, str(body.get("presents") or "") or None)
            fence = int(pr.get("fence") or 0)
            scope, only = pr.get("scope"), pr.get("set")
            cells, left, barred = {}, 0, {}
            rows = {}
            for r in (W.balance(p) if p else []):
                if scope and r["input_code"] != scope or (not scope and only and not only.get(r["input_code"])):
                    continue
                rows.setdefault((r["input_code"], r["plant_code"]), {})[r["period"]] = r
            have = {(t["input_code"], t["plant_code"], t.get("source_code") or "", t["period"]): (_f(t.get("quantity")) or 0.0) for t in (W.typed(p["id"]) if p else [])}
            from . import plan_acts
            shut = plan_acts.lead_shut()                      # the act's own lead-time test, so the act would take what is placed
            for (mat, plant), by in rows.items():
                may = plan_acts.entering(who, p, "purchases_open_market", (plant,))      # on the open market (#320), as the act would take it (#450 (b))
                order, carry = sorted(by), 0.0
                for i, per in enumerate(pers):
                    r = by.get(per)
                    if r is None or i < fence:
                        continue
                    add = max(0.0, (_f(r.get("cover_target")) or 0.0) - ((_f(r.get("closing_quantity")) or 0.0) + carry))
                    if add <= 1e-9:
                        continue
                    if not may["ok"]:
                        barred[plant] = may["says"]; left += 1; continue
                    src = next((x for x in r.get("sources") or [] if x.get("state") == "market" and not x.get("closed") and not shut(per, int(_f(x.get("lead_periods")) or 0), order.index(per))), None)
                    if src is None:
                        left += 1; continue
                    carry += add
                    k = (mat, plant, src["contract_code"], per)
                    cells[k] = have.get(k, 0.0) + add
            checks = [{"check": "a material plan of yours presenting", "ok": bool(p), "says": p["name"] if p else "you keep no material plan that reads this plan"},
                      {"check": "who prepares it", "ok": not barred or bool(cells), "says": "; ".join(sorted(set(barred.values()))) if barred else "purchasing quantities at every plant proposed for"},
                      {"check": "a purchase to place", "ok": bool(cells), "says": f"{len(cells)} purchase{'s' if len(cells) != 1 else ''} on the open market" + (f", {left} period{'s' if left != 1 else ''} left open" if left else "") if cells else "nothing the proposal adds can be bought on the open market in the periods it covers"}]
            kept = receipts.judge(checks)
            if kept:
                W.set_purchases(p["id"], cells, {k: "proposed on the graph" for k in cells}, who)
            session.last = receipts.write("graph.place", who, f"{len(cells)} cells", checks, kept)
            say = (f"{len(cells)} purchase{'s' if len(cells) != 1 else ''} placed in {p['name']} on the open market" + (f"; {left} period{'s' if left != 1 else ''} left open" if left else "")) if kept else "refused: " + "; ".join(x["says"] for x in checks if not x["ok"])
            session.say(say, kept)
            return jsonify({"kept": bool(kept), "say": say})
        except Busy:
            return jsonify({"busy": True})

    @bp.post("/graph/mine")
    def graph_mine():
        """Keep the person's own state of the plan they are in."""
        from flask import jsonify, request
        body = request.get_json(silent=True) or {}
        try:
            version = ctx_fn().get("version") or reads.default_version()
            v = reads.version(version) if version else None
            code = _code(v, version)
            sp = _space(code, version, who_fn(), _pres(version, who_fn(), str(body.get("presents") or "") or None))
        except Busy:
            return jsonify({"busy": True}), 503
        return jsonify({"kept": bool(sp) and _mine_write(code, sp, body.get("v"))})      # the IBP plan presenting keeps nothing of the person's

    @bp.post("/graph/act")
    def graph_act():
        """One act on the person's own state of the plan — move demand, set a service level, pull an object's facts from the
        committed plan, put them back on what they were made from, or nothing — and the state's reading after it."""
        from flask import jsonify, request
        from facts import Conflict, inputs as FI
        body = request.get_json(silent=True) or {}
        try:
            version = ctx_fn().get("version") or reads.default_version()
            v = reads.version(version) if version else None
            who = who_fn()
            st = _store()
            code = _code(v, version)
            act, item = body.get("act"), body.get("item")
            # whose state: the plan presenting (ambiguity #338). The IBP plan presenting is looked at only — every act on it is
            # refused but the demonstration's, which change the main plan and nobody's own — and nothing of the person's is opened
            pres = _pres(version, who, str(body.get("presents") or "") or None)
            if pres["kind"] == "reference":       # the Reference is fact: nothing is done on it, the demonstration's included (#381 (e))
                return jsonify({"conflict": "the Reference is looked at only: it is the plan of the cycle before, as it closed"}), 409
            sp = _space(code, version, who, pres)
            if sp is None and act not in ("none", "arrive"):
                return jsonify({"conflict": "the main plan is looked at only: choose a plan of your own to change it"}), 409
            if sp is None:
                name, at, committed = None, None, _committed(code, version)
                start = committed
            else:
                name, at, start, committed = _own(code, version, sp, body.get("state"), body.get("from"))

            def begin():
                """The act's first write: a plan of one's own no act has made yet stands first at what it started from, then takes
                the act (ambiguity #466 (c)). Nothing where it stands already."""
                nonlocal at
                if pres["own"]:
                    _heir(code, version, who, pres["own"], record=True)
                if at is None:
                    st.move(name, start, st.ref(name), who, "fork" if start != committed else "made")
                    at = start
            from . import history as H
            from . import purchasing_plan as W
            mp = pres["plan"] if pres["kind"] == "plan" else None      # a materials plan presenting: its one History is the graph's here (#444 (g))
            if mp and act not in ("none", "arrive"):
                gs = W.graph_at(mp["id"], code, version)
                if gs and gs != start and st.ref(name) != gs:      # the plan stood back on its own page: the graph stands with it
                    st.move(name, gs, st.ref(name), who, "go")
                    at = start = gs
            cur = sid = at or start
            ch = _chain(st, code, version, sp, name) if sp is not None else None
            moved_already = False
            lab = {n["key"]: n["label"] for n in NODES}
            say, kept = "", None
            pers, rule = [str(x) for x in (body.get("periods") or [])][:80], _rule(keep=act != "none")

            def hold(s):                          # before anything it is worked from changes, what is calculated is placed in the state as it stands
                missing = [o for o in FI.CALC if o not in FI.worked(st, s, rule, pers)[1]]
                return FI.work(st, s, missing, _worked_now(s, pers), who, rule, pers, alone=True) if missing else s

            if act in ("move", "pull", "revert", "recalc"):
                sid = hold(sid)
            cname = f"committed/{_safe(code)}/{_safe(version)}"
            arrival = next((a for a in _demo()["arrivals"] if str(a["key"]) == str(body.get("id"))), None) if act == "arrive" else None

            if arrival:
                committed = arrive(st, cname, version, arrival, committed)
                _applied(arrival)
            elif act == "recalc" and (item in FI.CALC or item == "all"):      # "all": everything out of step, and only that
                todo = [o for o, c in FI.worked(st, sid, rule, pers)[1].items() if c["since"]] if item == "all" else [item]
                if todo:
                    sid = FI.work(st, sid, todo, _worked_now(sid, pers), who, rule, pers, alone=item == "all")
                    say = "Recalculated " + ", ".join(lab.get(o, o) for o in todo)
            elif act == "move" and body.get("kind") == "demand":
                pct = max(-50.0, min(100.0, float(FI.moves(st, sid)["demand"].get(str(body.get("id")), 0)) + float(body.get("by") or 0)))
                sid = FI.move_demand(st, sid, str(body.get("id")), pct, who)
                say = f"{lab.get('g_demand', 'Demand')} — {body.get('id')} {float(body.get('by') or 0):+g}%, now {pct:+g}%"
            elif act == "move" and body.get("kind") == "capacity":
                j = max(0, min(len(DIST_RES) - 1, int(body.get("id") or 0)))
                pct = max(-50.0, min(100.0, float(FI.moves(st, sid)["capacity"].get(str(j), 0)) + float(body.get("by") or 0)))
                sid = FI.move_capacity(st, sid, j, pct, who)
                say = f"{lab.get('g_dist', 'Local Logistics')} — {DIST_RES[j][0]} capacity {float(body.get('by') or 0):+g}%, now {pct:+g}%"
            elif act == "move" and body.get("kind") == "service":
                ks = FI.keys_of(st, sid, ("service",), str(body.get("id")))
                if ks:
                    level = max(0.8, min(0.995, round(min(f for _, f in st.rows(sid, ks[0])) + float(body.get("by") or 0) / 100, 3)))
                    sid = FI.set_service(st, sid, str(body.get("id")), level, who)
                    say = f"{lab.get('g_policy', 'Stock policies')} — class {body.get('id')} service level set to {level:.1%}"
            elif act == "move" and body.get("kind") == "proposal":      # the purchases proposed on the material balance, whole: a fact of the person's own
                p = body.get("p") if isinstance(body.get("p"), dict) else None
                if p != _prop(st, sid):
                    sid = st.change(sid, FI.key_of("proposal"), [[json.dumps(p, sort_keys=True)]] if p else [], who, {"move": "proposal"})
                    a = next((x for x in ACTIONS if x["key"] == (p or {}).get("action")), None)
                    f = int((p or {}).get("fence") or 0)
                    say = f"{lab.get('balance', 'Material balance')} — " + ("proposal taken off" if not p else f"{(a or {}).get('label') or 'purchases proposed'}: " + (f"{lab.get(p['scope'], p['scope'])}, " if p.get("scope") else "") +
                                                                           (f"purchases from {pers[f]}" if 0 <= f < len(pers) else "purchases") + f", priced {float(p.get('uplift') or 0):+g}%" + (", moved with CPI" if p.get("cpi") else ""))
            elif act == "pull" and (item in FI.ITEMS or item == "all"):      # facts only: a calculated object is never pulled, it is worked again
                sid = FI.pull(st, sid, committed, item, who)
                say = f"Pulled {lab.get(item, 'everything')} from the main plan"
            elif act == "revert" and (item in FI.ITEMS or item == "all"):
                sid = st.revert(sid, FI.keys_of(st, sid, tuple(k for i, ks in FI.ITEMS.items() if item in (i, "all") for k in ks)), who)
                say = f"Reset {lab.get(item, 'everything')} to the main plan's"
            elif act == "go" and mp:                  # a step of the plan's chain: its files, and the graph's state it names
                ok, why = W.go(mp["id"], str(body.get("id") or ""), who)
                if not ok:
                    return jsonify({"conflict": why}), 409
                gs = W.graph_at(mp["id"], code, version) or committed
                if gs != cur:
                    begin()
                    st.move(name, gs, cur, who, "go")
                sid = gs
                moved_already = True
            elif act == "mark" and mp:
                W.set_point(mp["id"], str(body.get("at") or "") or None, str(body.get("name") or ""), str(body.get("id") or ""), who)
            elif act == "go" and sp is not None and H.where(ch, str(body.get("id") or ""), cur):      # back to a step, forward again, or to the end of a line
                begin()
                sid = H.go(ch, str(body.get("id")), cur, who) or cur
                moved_already = True
            elif act == "mark" and sp is not None:    # a reference point set on the step stood at, or a step of the course: nothing undone, nothing recalculated
                begin()
                H.set_point(ch, sid, str(body.get("at") or sid), str(body.get("name") or ""), str(body.get("id") or ""), who)
            elif act == "fork" and body.get("to"):    # a version started on purpose from a step: the one the person is in is not moved
                at_ = str(body.get("id") or sid)
                if at_ == sid or any(x["id"] == at_ for x in _steps(st, code, version, sp, name, cur)) or any(t["id"] == at_ for t in _tags(st, code, version, sp)):
                    nname = _mine_name(code, version, sp, str(body.get("to")))
                    if not st.ref(nname):
                        begin()
                        st.move(nname, at_, None, who, "fork")
            if sp is None:
                sid = committed                       # looked at only: the committed plan as it now stands
            elif at is None and act in ("none", "arrive"):
                sid = committed if start != committed and not body.get("from") else start      # no plan of their own yet: the main plan as it now stands
            elif sid != cur and not moved_already:     # something new from an earlier step: the course left behind is kept as a line off it
                begin()
                kept = H.advance(ch, sid, at, who, f"{act}|{say}" if say else str(act)) if act in ("move", "pull", "revert", "recalc") else None
                if act not in ("move", "pull", "revert", "recalc"):
                    st.move(name, sid, at, who, f"{act}|{say}" if say else str(act))
                if mp and act in ("move", "pull", "revert", "recalc"):      # the move a step on the plan's chain, naming the graph's state (#444 (g))
                    W.graph_step(mp["id"], code, version, name, sid, cur, who, say or WORDS_OF.get(act, act))
                    kept = None
            if sp is None:
                return jsonify(dict(_reading(sid, committed, pers), hist=None, prop=None, cmpat=None))
            hist = _plan_hist(mp, code, version, committed) if mp else _hist(st, code, version, sp, body.get("state"), name, sid, committed, kept)
            out = dict(_reading(sid, committed, pers), hist=hist)
            out["prop"] = _prop(st, sid)

            def against(ag):
                """The state a choice on the History chain names: the main plan, the named point in force, a named point, a line, a version."""
                tg = next((t for t in out["hist"]["refs"] if "tag:" + t["tag"] == ag), None)
                ln = next((x for x in out["hist"]["lines"] if "line:" + x["id"] == ag), None)
                got = {"kind": "main", "id": committed, "at": ""} if ag == "main" else out["hist"]["ref"] if ag == "ref" else dict(tg, kind="ref") if tg else {"kind": "line", "id": ln["id"], "at": ""} if ln else {"kind": "version", "id": st.ref(_mine_name(code, version, sp, ag)) or committed, "at": "", "version": ag}
                return _as_graph(got, mp, code, version, committed)
            out["cmpat"] = _cmp_at(st, against(str(body.get("cmp") or "ref")), pers)
            if body.get("since"):
                ag = str(body.get("since"))
                ref = against(ag)
                out["since"] = dict(_since(sid, ref["id"], pers), against=ref, asked=ag)
            return jsonify(out)
        except Conflict as e:
            return jsonify({"conflict": str(e)}), 409
        except Busy:
            return jsonify({"busy": True}), 503

    @bp.get("/graph")
    def graph():
        try:
            version = ctx_fn().get("version") or reads.default_version()
            v = reads.version(version) if version else None
            main = v                                  # the plan the graph is open on; its Reference may present instead (#381 (e))
            vmain = version
            plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
            # the person's own plan presents (ambiguity #319): their newest material plan holding consumption copied from the IBP
            # plan the graph is open on gives the material figures; with none, what stands in the IBP plan does, and is named (ambiguity #326)
            from . import purchasing_plan as W
            from flask import request
            pres = _pres(version, who_fn(), request.args.get("presents"))
            ref = (v or {}).get("reference_plan")
            if pres["kind"] == "reference":           # every object reads the Reference's figures, as written when it closed
                if ref:
                    version, v = ref, reads.version(ref)
                else:
                    pres = _pres(version, who_fn(), "ibp")
            pcode = _code(v, version)
            sp = _space(pcode, version, who_fn(), pres)      # whose state every object reads; None: the IBP plan, looked at only (ambiguity #338)
            mplan = pres["plan"]
            bal = {}
            for r in (W.balance(mplan) if mplan else []):
                bal.setdefault((r["input_code"], r["plant_code"]), []).append(r)
            if bal:
                nm = {r["material_code"]: r.get("material_name") or r["material_code"] for r in W.structures(mplan, "dims.dim_input_material")}
                pairs = sorted(({"input_code": i, "plant_code": pl, "label": nm.get(i, i)} for i, pl in bal), key=lambda p: (p["label"], p["plant_code"]))
            else:                                         # no balance of the plan's own: what stands in the IBP plan, said so (#338 (e))
                pairs = q("""select distinct s.input_code, s.plant_code, coalesce(m.material_name, s.input_code) AS label
                         from plan.material_stock s left join dims.dim_input_material m on m.material_code = s.input_code
                         where s.version_id = ? order by 3, 2""", version) if version else []
            # every key raw material at its plant is sent; which one is followed is chosen in the graph, not above it
            members, by_material = [], {}
            for p in pairs:                               # one stock position a material across the network (plants not told apart)
                m = _data(version, p["input_code"], p["plant_code"], bal.get((p["input_code"], p["plant_code"])) if bal else None)
                if m:
                    by_material.setdefault((p["input_code"], p["label"]), []).append((plants.get(p["plant_code"], p["plant_code"]), m))
            for (code, label), parts in by_material.items():
                # the layers of the stack: production by plant, as held — the pooled member is their total
                members.append({"key": code, "label": label, **_pooled(parts), "plants": [{"label": pl, "production": {"phys": d["series"]["production"]["phys"], "fin": None},
                                            "balance": {"phys": d["series"]["balance"]["phys"], "fin": d["series"]["balance"]["fin"]}, "moves": d["moves"], "parents": d["parents"]} for pl, d in parts]})
            cpi = {r["period"]: float(r["value"] or 0) for r in q("select period, value from plan.assumption_in_force where version_id = ? and assumption_code = 'CPI'", version)}
            # what each plant is planned to make, product by product, in cases and at the plan's net revenue a case: what a material
            # running out puts at risk. Net revenue a case is the finance plan's, by period; the product's average where a period has none.
            products = {}
            if members:
                pers = members[0]["periods"]
                nsp, avg = {}, {}
                for r in q("select material_code, period, sum(net_sales) s, sum(cases) c from plan.finance_plan where version_id = ? group by 1, 2", version):
                    if r["c"]:
                        nsp[(r["material_code"], r["period"])] = float(r["s"] or 0) / float(r["c"])
                        a = avg.setdefault(r["material_code"], [0.0, 0.0]); a[0] += float(r["s"] or 0); a[1] += float(r["c"])
                for r in q("select plant_code, material_code, period, sum(quantity) c from plan.production_requirement where version_id = ? group by 1, 2, 3", version):
                    if r["period"] not in pers or not r["c"]:
                        continue
                    e = products.setdefault(plants.get(r["plant_code"], r["plant_code"]), {}).setdefault(r["material_code"], {"c": [0.0] * len(pers), "s": [0.0] * len(pers)})
                    i, a = pers.index(r["period"]), avg.get(r["material_code"])
                    price = nsp.get((r["material_code"], r["period"]), (a[0] / a[1]) if a and a[1] else 0.0)
                    e["c"][i] = round(float(r["c"]), 1); e["s"][i] = round(float(r["c"]) * price)
            # storage: pallets of materials and of finished goods, and the working space — by location first ("" the total), by class within it
            storage = {"classes": ["ambient", "chilled", "frozen"], "sites": [], "by": {}}
            if members:
                pers = members[0]["periods"]
                blank = lambda: {kk: {c: [0.0] * len(pers) for c in storage["classes"]} for kk in ("raw", "fin", "cap", "end")}
                skind = {r["node_code"]: r["node_kind"] for r in q("select node_code, node_kind from dims.dim_node")}
                slab = lambda c: plants.get(c, c) if skind.get(c) == "plant" else plants.get(c, c).split(" DC")[0]
                storage["by"][""] = blank()
                for r in q("select node_code, storage_class, period, sum(greatest(coalesce(input_pallets, 0), 0)) i, sum(greatest(coalesce(finished_pallets, 0), 0)) f, sum(coalesce(working_pallets, 0)) w, sum(greatest(coalesce(end_pallets, 0), 0)) e from plan.storage_load where version_id = ? group by 1, 2, 3", version):
                    if r["period"] in pers and r["storage_class"] in storage["classes"]:
                        i = pers.index(r["period"])
                        for lab in ("", slab(r["node_code"])):
                            b = storage["by"].setdefault(lab, blank())
                            b["raw"][r["storage_class"]][i] = round(b["raw"][r["storage_class"]][i] + float(r["i"] or 0), 1); b["fin"][r["storage_class"]][i] = round(b["fin"][r["storage_class"]][i] + float(r["f"] or 0), 1); b["cap"][r["storage_class"]][i] = round(b["cap"][r["storage_class"]][i] + float(r["w"] or 0), 1); b["end"][r["storage_class"]][i] = round(b["end"][r["storage_class"]][i] + float(r["e"] or 0), 1)
                storage["sites"] = sorted((k for k in storage["by"] if k), key=lambda k: (not k.endswith(" plant"), k))
            # what a pallet holds, item by item, from the master's storage attributes
            rs = q("""select a.item_kind, coalesce(m.material_name, im.material_name, a.item_code) AS label, a.storage_class, a.units_per_pallet, a.unit,
                             m.units_per_case, m.case_net_kg, im.base_uom
                      from dims.ref_storage_attribute a left join dims.dim_material m on m.material_code = a.item_code
                      left join dims.dim_input_material im on im.material_code = a.item_code order by case when a.item_kind = 'input' then 0 else 1 end, 2""")
            nin = sum(1 for r in rs if r["item_kind"] == "input")
            pallets = {"all": {"says": f"{len(rs) - nin} products · {nin} materials" if rs else "none declared",
                               "intro": "What is kept about each product and material: its pack, what a pallet of it holds, and the storage class it is kept in. Storage draws on the last two — they turn cases and tonnes into pallets, by class. Local Logistics draws on what a pallet holds, to count movements in pallets.",
                               "rows": [[r["label"], (f"{_g(r['units_per_case'], 0)} a case · {float(r['case_net_kg']):g} kg" if r["units_per_case"] else f"kept in {r['base_uom']}" if r["base_uom"] else ""),
                                         f"{_g(r['units_per_pallet'], 0)} {(r['unit'] or '').split(' — ')[0]} a pallet", r["storage_class"] or ""] for r in rs[:16]],
                               "more": f"and {len(rs) - 16} more" if len(rs) > 16 else ""}}
            # distribution: the inventory plan at the centres and the plants, by period, and what it is solved from
            live, target = {}, None
            pers = members[0]["periods"] if members else []
            if pers:
                def sh(x):
                    return f"{x / 1e6:.1f}M" if abs(x) >= 1e6 else f"{x / 1e3:.1f}k" if abs(x) >= 1e4 else _g(x, 0)
                dcn = lambda nm: nm.split(" DC")[0]
                kind = {r["node_code"]: r["node_kind"] for r in q("select node_code, node_kind from dims.dim_node")}
                live = _flow_live(_flow_agg(version), pers, plants, kind)
                # what inventory is compared with, at standard cost, under the financial basis: the business plan's (the target)
                # at the same scope. Its own value is the reading's (`v`), so it is the plan as the person holds it
                bud = q("select version_id from dims.ctl_version where version_kind = 'business_plan' order by plan_through desc limit 1")
                if "network" in live and bud:
                    val = {}                              # label → value by period, None where the budget holds none
                    for r in q("""select f.node_code, f.period, sum(f.closing * c.sc) v from plan.inventory_flow f
                                  join (select material_code, avg(std_cost) sc from plan.standard_cost group by 1) c using (material_code)
                                  where f.version_id = ? group by 1, 2""", bud[0]["version_id"]):
                        if r["period"] in pers:
                            for lab in ("", "Central" if kind.get(r["node_code"]) == "plant" else dcn(plants.get(r["node_code"], r["node_code"]))):
                                e = val.setdefault(lab, [None] * len(pers))
                                e[pers.index(r["period"])] = (e[pers.index(r["period"])] or 0.0) + float(r["v"] or 0)
                    target = {"by": val}
            if pers:
                lay = {}
                # by planning unit — the level at which demand is planned, a demand planner each — and in total ("")
                for r in q("""select d.layer_no, coalesce(a.planning_unit_name, 'Other') u, d.period, sum(d.cases) c from plan.demand_stack d
                              left join dims.dim_account a using (account_code) where d.version_id = ? group by 1, 2, 3""", version):
                    if r["period"] in pers:
                        for k in (r["layer_no"], 0):
                            for u in ("", r["u"]):
                                lay.setdefault(k, {}).setdefault(u, [0.0] * len(pers))[pers.index(r["period"])] += float(r["c"] or 0)
                for key, no, tip, says in (
                    ("baseline", 1, "Statistical baseline — the demand the history alone would predict, before anyone has added what they know. Everything else in demand is an addition to it or a correction of it.",
                     "Fitted from what has shipped, product by delivery point, with promotion weeks and the week after each taken out — so it holds no promotional uplift, and promotions are measured against it. Read from the plan's demand layers, in cases."),
                    ("promos", 6, "Trade promotions — the cases the planned promotions add to the baseline, in the periods they run. It is the part of demand the promotions answer for.",
                     "What each planned promotion adds, net, over the statistical baseline in its window; its return is worked on the same baseline cases. The two are planned side by side — neither waits for the other. Read from the plan's demand layers, in cases."),
                    ("demand", 0, "Demand — what customers are expected to take in each period: the baseline with everything the business has added to it. It is what the rest of the plan is worked out from.",
                     "The total of the plan's demand layers, in cases, before any limit of supply.")):
                    if no in lay:
                        units = sorted(u for u in lay[0] if u)          # every unit on every object, so one choice holds across the three
                        live[key] = {"dim": "planning unit", "members": units, "sub": "cases a period, on average", "tip": tip, "says": says,
                                     "by": {u: {"s": [round(x) for x in e], "fig": sh(sum(e) / len(pers)), "line": f"{sh(sum(e))} over the plan"}
                                            for u in [""] + units for e in [lay[no].get(u, [0.0] * len(pers))]}}
                # the same objects under the financial basis: net revenue, from the plan's own valuation of every demand line
                fin = {}
                for r in q("""select f.layer_no, coalesce(a.planning_unit_name, 'Other') u, f.period, sum(f.net_sales) c from plan.demand_financialised f
                              left join dims.dim_account a using (account_code) where f.version_id = ? group by 1, 2, 3""", version):
                    if r["period"] in pers:
                        for k in (r["layer_no"], 0):
                            for u in ("", r["u"]):
                                fin.setdefault(k, {}).setdefault(u, [0.0] * len(pers))[pers.index(r["period"])] += float(r["c"] or 0)
                for key, no in (("baseline", 1), ("promos", 6), ("demand", 0)):
                    if key in live and no in fin:
                        live[key]["fin"] = {"sub": "net revenue a period, on average",
                                            "by": {u: {"s": [round(x) for x in e], "fig": "$" + sh(sum(e) / len(pers)), "line": f"${sh(sum(e))} over the plan"}
                                                   for u in [""] + live[key]["members"] for e in [fin[no].get(u, [0.0] * len(pers))]}}
            def lst(says, intro, rows):
                return {"says": says, "intro": intro, "rows": rows[:16], "more": f"and {len(rows) - 16} more" if len(rows) > 16 else ""}
            dcl = lambda c: plants.get(c, c).split(" DC")[0]
            cls = {r["service_class"]: r["n"] for r in q("select service_class, count(*) n from plan.service_class where version_id = ? group by 1", version)}
            sl = q("select service_class, fill_rate, says from dims.ref_service_level order by 1")
            pallets["service"] = lst(" · ".join(f"{r['service_class']} {float(r['fill_rate']):.0%}" for r in sl) or "none declared",
                "The share of demand each class of product is stocked to be met from the shelf — the one declared figure the stock policy is worked out from, at the centres and at the plants. A product's class comes from its share of the plan's cases; how variable it is does not enter.",
                [[f"Class {r['service_class']}", f"{float(r['fill_rate']):.0%}", (r["says"] or "").replace("materials", "products"), f"{cls.get(r['service_class'], 0)} products"] for r in sl])
            # pricing and rebates: what the plan's demand comes to, gross to net; the price lists; the terms
            money = lambda x: f"${x / 1e6:,.1f}M" if abs(x) >= 1e6 else f"${x / 1e3:,.0f}k" if abs(x) >= 1e3 else f"${x:,.0f}"
            g2n = [r for r in q("select band, measure, period, sum(amount) a from plan.gross_to_net where version_id = ? group by 1, 2, 3", version) if r["period"] in pers]
            gross = sum(float(r["a"] or 0) for r in g2n if r["measure"] == "gross_at_list"); net = sum(float(r["a"] or 0) for r in g2n if r["measure"] == "net_sales")
            bands = {}
            for r in g2n:
                if r["band"] not in ("gross", "net"):
                    bands[r["band"]] = bands.get(r["band"], 0.0) + float(r["a"] or 0)
            bname = {"on_invoice": "Discounts on the invoice", "volume_terms": "Rebates", "service": "Warehouse allowance", "promotion": "Promotional funding", "payment": "Settlement discount", "compliance": "Returns and claims"}
            pallets["pricing"] = lst(f"{money(gross)} at list · {money(net)} net" if gross else "not in this plan",
                "What the plan's demand is worth: every case at the list price in force for its customer, less what the terms and the promotions give away. Calculated from the demand plan, the price lists and the terms — nothing here is typed.",
                [["Gross revenue at list", money(gross), ""]] + [[bname.get(b, b), "−" + money(a), f"{a / gross:.1%} of gross"] for b, a in sorted(bands.items(), key=lambda x: -x[1]) if gross]
                + [["Net revenue", money(net), f"{net / gross:.1%} of gross" if gross else ""]])
            pl = q("select price_list, count(distinct material_code) n, avg(price_per_case) p from history.price_list where valid_to is null group by 1 order by 1")
            pallets["prices"] = lst(f"{len(pl)} price lists" if pl else "none loaded",
                "The list price of a case of each product, by price list — each customer buys on one. It is what turns cases into gross revenue.",
                [[r["price_list"].replace("PL_", "").capitalize(), f"{r['n']} products", f"${float(r['p']):.2f} a case, on average"] for r in pl])
            tm = q("select term_name, driver_basis, count(*) n, count(distinct account_code) a, min(rate) lo, max(rate) hi from plan.terms group by 1, 2 order by 1")
            rate = lambda r, x: f"{float(x):.1%}" if r["driver_basis"].startswith("pct") else money(float(x)) + (" a case" if r["driver_basis"] == "per_case" else "")
            pallets["terms"] = lst(f"{sum(r['n'] for r in tm)} terms · {len({r['account_code'] for r in q('select distinct account_code from plan.terms')})} customers" if tm else "none loaded",
                "What each customer is given off the list price by agreement: discounts on the invoice, rebates paid afterwards, allowances and the yearly promotional fund. It is what turns gross revenue into net revenue.",
                [[r["term_name"], f"{r['a']} customer{'' if r['a'] == 1 else 's'}", rate(r, r["lo"]) if r["lo"] == r["hi"] else f"{rate(r, r['lo'])} to {rate(r, r['hi'])}"] for r in tm])
            sv = q("""select case when direct then '~' else node_code end node_code, count(*) n, min(transit_days) a, max(transit_days) b,
                             max(case when direct then mode end) "mode" from dims.ref_serving_node group by 1 order by 1""")
            nd = sum(r["n"] for r in sv if r["node_code"] == "~")
            pallets["serving"] = lst(f"{sum(r['n'] for r in sv)} delivery points · {len(sv) - (1 if nd else 0)} centres" + (f" · {nd} direct" if nd else "") if sv else "none declared",
                "Which distribution centre delivers to each customer delivery point. It is what turns the demand plan into demand on each centre. A direct delivery point passes no centre: it is supplied from the plant that makes each product, and its demand falls straight on that plant.",
                [["Direct from the plants" if r["node_code"] == "~" else dcl(r["node_code"]), f"{r['n']} delivery points",
                  (f"{r['a']} days away" if r["a"] == r["b"] else f"{r['a']} to {r['b']} days away") + (f" · {r['mode']}" if r["node_code"] == "~" and r["mode"] else "")] for r in sv])
            # the routing itself, a layer a centre (and one for the direct points): which delivery points are on it
            rpals = {}
            for r in q("""select s.ship_to_name, s.state, n.node_code, n.direct, n.transit_days, n.mode from dims.ref_serving_node n
                          join dims.dim_ship_to s using (ship_to_code) order by n.direct, n.node_code, s.ship_to_name"""):
                lab = "Direct" if r["direct"] else dcl(r["node_code"])
                rpals.setdefault(lab, []).append([r["ship_to_name"], r["state"], f"{r['transit_days']} day{'' if r['transit_days'] == 1 else 's'} · {r['mode']}" if r["transit_days"] is not None else ""])
            for lab, rows in rpals.items():
                pallets["serving:" + lab] = lst(f"{len(rows)} delivery point{'' if len(rows) == 1 else 's'}",
                    "The delivery points supplied direct from the plants, through no centre — each product from the plant that makes it." if lab == "Direct"
                    else f"The customer delivery points {lab} delivers to. A centre delivers everything a delivery point takes: the routing is by delivery point, not by product.", rows)
            rpals = {lab: "serving:" + lab for lab in rpals}
            ssr = q("""select node_code, sum(safety_stock) / count(distinct period) ss, sum(demand) d, sum(w) w from
                       (select node_code, period, sum(safety_stock) safety_stock, sum(demand) demand, max(weeks) w from plan.inventory_flow where version_id = ? group by 1, 2) group by 1 order by 1""", version)
            sst = sum(float(r["ss"] or 0) for r in ssr)
            pallets["policy"] = lst(f"{sst / 1e3:,.0f}k cases of safety stock" if ssr else "not in this plan",
                "The safety stock each product is to hold at each centre and plant — what the service level comes to in cases. Calculated, not typed: from the service level of the product's class and how variable its demand is, over the time the point must be covered for (its replenishment cycle and the transit time to it). The inventory at each location is held against it.",
                [[dcl(r["node_code"]), f"{float(r['ss'] or 0) / 1e3:,.1f}k cases", f"{float(r['ss'] or 0) / (float(r['d']) / float(r['w'])) * 7:.1f} days of demand" if r["d"] and r["w"] else ""] for r in ssr])
            dv = q("select node_code, count(sigma) n from plan.demand_variability group by 1 order by 1")
            pallets["variability"] = lst("last 52 weeks shipped" if dv else "none measured",
                "How much what each point shipped varied from week to week over the last 52 closed weeks — calculated from history, not typed. With the service level it sets the stock policy, and it overstates: it counts movement the plan would have explained.",
                [[dcl(r["node_code"]), f"{r['n']} products measured"] for r in dv])
            cy = q("select node_kind, review_weeks, note from dims.ref_replenishment order by 1")
            pallets["cycle"] = lst(("reviewed weekly" if all(r["review_weeks"] == 1 for r in cy) else " · ".join(f"{r['review_weeks']} weeks" for r in cy)) if cy else "none declared",
                "How often each kind of stocking point is reviewed and topped up. A longer cycle means more stock held between reviews, so it enters the stock policy.",
                [["Plant" if r["node_kind"] == "plant" else "Distribution centre", "every week" if r["review_weeks"] == 1 else f"every {r['review_weeks']} weeks", r["note"] or ""] for r in cy])
            ln = q("select from_node, to_code, mode, transit_days, cost_per_pallet from dims.ref_lane where to_kind = 'node' order by 2, 1")
            pallets["transit"] = lst((f"{min(r['transit_days'] for r in ln)} to {max(r['transit_days'] for r in ln)} days, plant to centre") if ln else "none declared",
                "How long a load takes from each plant to each centre, and what a pallet costs to send. The transit time is how far ahead a centre must be covered, so it adds to the stock held.",
                [[f"{plants.get(r['from_node'], r['from_node'])} → {dcl(r['to_code'])}", f"{r['transit_days']} day{'' if r['transit_days'] == 1 else 's'} · {r['mode']}", f"${float(r['cost_per_pallet']):.2f} a pallet"] for r in ln])
            so = q("select node_code, plant_code, count(*) n from plan.sourcing_rule group by 1, 2 order by 1, 2")
            pallets["sourcing"] = lst(f"{len({r['plant_code'] for r in so})} plants · {len({r['node_code'] for r in so})} centres" if so else "none declared",
                "Which plant supplies each centre with each product, and in what share. By default it is the plant that makes the product; a declared rule replaces it.",
                [[f"{dcl(r['node_code'])} from {plants.get(r['plant_code'], r['plant_code'])}", f"{r['n']} products"] for r in so])
            # what a planner may move in their own state: demand by product category, the service level of a class
            moves = {"capacity": [lab for lab, _, _ in DIST_RES], "demand": [r["c"] for r in q("select distinct category_name c from dims.dim_material where category_name is not null order by 1")],
                     "service": {r["service_class"]: float(r["f"]) for r in q("select service_class, min(fill_rate) f from plan.service_class where version_id = ? group by 1 order by 1", version)}}
            mine = _mine_read(pcode, sp) if sp else None
            # every object is worked from the plan presenting (ambiguity #333, #338): the committed state of the plan's inputs
            # while the IBP plan presents; the person's own state of the plan presenting otherwise — the committed state until
            # they change something
            own, hist, at, committed, moved, noplan = {}, None, None, None, False, False
            if pers:
                hstate = (mine or {}).get("cur") or "base"
                if sp is None:
                    committed = _committed(pcode, version)
                else:
                    _, made, at, committed = _own(pcode, version, sp, hstate)
                    noplan = pres["kind"] == "mine" and not made      # none of their own until they act (ambiguity #466 (c))
                own = _reading(at or committed, committed, pers)
                if sp is not None and pres["kind"] == "plan":      # a materials plan presenting: its chain, and the graph's state its head names (#444 (g))
                    gs = W.graph_at(mplan["id"], pcode, version)
                    if gs and gs != at:
                        at = gs
                        own = _reading(at, committed, pers)
                    hist = _plan_hist(mplan, pcode, version, committed)
                elif sp is not None:
                    hist = _hist(_store(), pcode, version, sp, hstate, _mine_name(pcode, version, sp, hstate), at or committed, committed)
                if sp is not None:
                    moved = bool(at) and _moved_production(_store(), at, committed)
                for k, x in own.items():          # the demand side keeps what it is named and valued by; its figures are the state's
                    if k in live and x:
                        if k in ("baseline", "promos", "demand"):
                            live[k] = dict(live[k], by=x["by"])
                        else:
                            live[k] = x
            if target and "network" in live:          # what the inventory is compared with travels with it; the reference's is the person's
                live["network"] = dict(live["network"], cmp={"target": target})
            d = {"mv": own.get("mv") or {"demand": {}, "service": {}}, "own": own.get("own") or {}, "calc": own.get("calc") or {}, "hist": hist, "prop": _prop(_store(), at or committed) if pers and sp else None, "hasprop": bool(pers), "cmpat": _cmp_at(_store(), _as_graph(hist.get("ref"), mplan if pres["kind"] == "plan" else None, pcode, version, committed), pers) if hist else None, "calcs": list(__import__("facts.inputs", fromlist=["CALC"]).CALC),
                 "demo": {"name": _demo()["name"], "arrivals": [{"key": str(a["key"]), "label": str(a.get("label") or a["key"]), "object": str(a.get("object") or ""), "kind": str((a.get("change") or {}).get("kind") or "")} for a in _demo()["arrivals"] if not a.get("waiting")]}, "sstate": (mine or {}).get("cur") or "base", "mine": mine, "moves": moves, "live": live, "pallets": pallets, "storage": storage, "products": products, "cpi": [cpi.get(x, 0.0) for x in members[0]["periods"]] if members else [], "periods": members[0]["periods"], "nodes": [dict(n, pals=rpals, palsdim="location") if n["key"] == "g_routing" and rpals else n for n in NODES], "links": LINKS, "procs": PROCESSES, "actions": ACTIONS, "members": members} if members else None
            # the objects that have a screen of their own, and where it is — on the same plan the graph is open on: the person's
            # newest material plan holding consumption copied from this IBP plan, compared with what stands in it (ambiguity #317)
            from flask import url_for
            if not d:
                return page(PAGE, title="Planning graph", active="graph", width="none", d=None, me=who_fn(), plan_code=(v or {}).get("plan_code") or version or "no plan")
            d["ibp"] = (main or {}).get("plan_code") or version
            isref = pres["kind"] == "reference"
            # what presents and the switch in the corner heading (ambiguity #328, #338 (a)); the choice is in the address
            d["presents"] = "reference" if isref else "ibp" if sp is None else "mine" if pres["kind"] == "mine" else pres["plan"]["id"]
            d["look"] = sp is None                    # the IBP plan presenting: looked at only (ambiguity #338 (b))
            d["presenting"] = mplan["name"] if mplan and bal else None      # a material plan that proposals can be placed in
            d["heading"] = ("Reference", v.get("plan_code") or version) if isref else ("Main plan", d["ibp"]) if sp is None or noplan else ("My plan", mplan["name"] if mplan else f"over {d['ibp']}")
            d["noplan"] = "You have no plan of your own on it yet: your first change here makes one, as the main plan then stands." if noplan else None
            d["looksay"] = (f"The Reference is looked at only: {d['heading'][1]}, the plan of the cycle before, as it closed." if isref
                            else "The main plan is looked at only. Choose a plan of your own in the corner to change this in it.")
            d["stands"] = "As they stood in the Reference, as it closed. " if isref else "As they stand in the main plan. "
            if isref:
                d["demo"] = dict(d["demo"], arrivals=[])         # what arrives in the main plan from others is no part of the Reference
            d["vkey"] = "ibp" if sp is None else "" if sp == who_fn() else pres["plan"]["id"]      # where the browser keeps this plan's own marks
            d["why"] = url_for("plan.why_moved", fact="__F__")      # a gap's way to what it is worked from, and how each moved (ambiguity #378 (f))
            d["choices"] = [{"key": "ibp", "kind": "Main plan", "name": d["ibp"]}] + ([{"key": "reference", "kind": "Reference", "name": reads.version(ref).get("plan_code") or ref}] if ref else []) + ([{"key": p["id"], "kind": "My plan", "name": p["name"]} for p in pres["own"]] or [{"key": "mine", "kind": "My plan", "name": f"over {d['ibp']}" if _acted(_store(), _mine_name(pcode, version, who_fn(), "base")) else "none yet"}])
            # material objects read what stands in the IBP plan where the plan presenting holds no balance of its own: said so (#338 (e))
            d["matsay"] = None if sp is None or bal else ("As it stands in the main plan: " + (f"{mplan['name']} holds no balance yet." if mplan else "you keep no material plan reading it."))
            # the chain inside a plan of one's own is cut at the material requirement (#333 (e), #338 (f))
            if mplan and bal and moved:
                taken = [c.get("taken_at") or "" for c in W.reads_of(mplan)["consumption"].values() if c and c.get("source") == version]
                import datetime as _dt
                when = reads.shown_at(_dt.datetime.fromisoformat(max(taken))).strftime("%-d %b") if any(taken) else "an earlier date"
                d["reqmark"] = f"requirements as copied on {when}; your production has moved since"
            # everyone has the way through (ambiguity #318): to the plan presenting — a material plan of the person's, beside what
            # stands in the IBP plan; otherwise what stands in the IBP plan, read only (#339)
            # the gaps of the plan presenting (ambiguity #343, #344): one calculation; each the person's own where a response
            # registered for its kind enters a fact they prepare, at the gap's plant (#454 (a)). Measure and window in the address (#343 (i))
            from . import gaps as GA
            # impact against the Reference of the plan presenting — a plan of one's own takes its IBP plan's (ambiguity #382 (c))
            gz = GA.of_plan(version, [r for rs in bal.values() for r in rs] if bal else None, mplan if bal else None, reference=(v or {}).get("reference_plan"))
            gz.pop("detail", None)                              # the figures by product and customer stay off the page
            gz["reference_name"] = (reads.version(gz["reference"]) or {}).get("plan_code") if gz.get("reference") else None
            gz["prepares"] = GA.yours(who_fn(), gz["gaps"])    # whose each is, by the one rule (#454 (a)); who prepares nothing gets no list
            # a gap of the person's My plan presenting leads to the ask, on My plans (#455 (f)); nothing is asked from the graph itself
            from . import agent as AG
            gz["ask"] = (url_for("plan.purchasing_plans", purchasing=mplan["id"]) if mplan and bal and W.kind_of(mplan) == W.MY_PLAN
                         and W.may_open(who_fn(), mplan) and AG.offered(who_fn()) else None)
            gz["fact"] = request.args.get("fact") or ""          # each object's fact in front, its own from the list (#382 (a))
            gz["window"] = request.args.get("window") if request.args.get("window") in gz["windows"] else "year"
            d["gaps"] = gz
            # the facts each object includes (ambiguity #368), by what each is called, each a way to the Fact library
            placed, fname = included_in(), {r["fact"]: r["fact_name"] for r in q("select fact, fact_name from dims.ref_fact")}
            d["facts"], d["review_by"], d["closes"] = object_people(who_fn(), (v or {}).get("process") or "ibp", placed)
            # the look-again mark on an object (ambiguity #394 (d)): any fact it includes marked at any place in the main plan the
            # graph is open on, each fact and place in its note; an object including no fact shows none
            from . import again
            am = again.marks(vmain)
            d["again"] = {}
            for k, fs in INCLUDES.items():
                hit = sorted((fname.get(f, f), pl, x["says"]) for (f, pl), x in am.items() if f in fs)
                if len(hit) == 1:                       # one figure: what moved and when, as every page says it
                    n, pl, w = hit[0]
                    d["again"][k] = str(again.mark(f"{n}{' at ' + plants.get(pl, pl) if pl else ''}: {w}"))
                elif hit:                               # several: how many, and of which facts — each is on the page that keeps it
                    d["again"][k] = str(again.mark(again.says_many([n for n, _, _ in hit])))
            d["screens"] = {"balance": {"url": url_for("plan.material_purchases", purchasing=mplan["id"], against="stands"), "plants": {name: c for c, name in plants.items() if c in mplan["plants"]}}
                            if mplan and bal else {"url": url_for("plan.material_purchases", ibp=version), "plants": dict((name, c) for c, name in plants.items())}}
            d["not_in_erp"] = not_in_erp_marks(version, plants)
            # a controlled fact closes the object that includes it, whichever plan presents (ambiguity #376): held back here
            d["closed"], d["closed_via"] = closed_objects(who_fn())
            hold_back(d, d["closed"])
            return page(PAGE, title="Planning graph", active="graph", width="none", d=d, me=who_fn(),
                        plan_code=(v or {}).get("plan_code") or version or "no plan")
        except Busy as e:
            return busy("Planning graph", e)


if __name__ == "__main__":                        # the read after a rebuild made outside the face: uv run python -m face.graph
    print(read_into_store() or "no version to read")
    print(write_unwritten() or "every materials plan has its state")
