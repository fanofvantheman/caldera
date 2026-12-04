"""The planning graph: the same plan read as a graph — flows, balances and the assumptions they are made from, joined by
what passes between them. A second way into the work the pages already do; nothing is calculated here.

The first build is one slice, for the key raw materials, each one stock position across the network — all of them, or one chosen in the graph: production quantities → material requirements →
the material balance, with the production assumptions and the bill on the way in and the opening balance and the
material's assumptions on the balance. The graph is declared below (NODES, LINKS); every figure is read from the model
that already holds it. The lenses choose what each node shows; they act in the page, on figures sent once.

Registered on the plan's blueprint by `register(...)`, called once from `face/__main__.py`."""
from __future__ import annotations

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
    {"key": "g_orders", "kind": "flow", "label": "Customer orders", "x": -1010, "y": 80, "ghost": True},
    {"key": "g_market", "kind": "assumption", "label": "Market assumptions", "x": -800, "y": 80, "ghost": True},
    # innovation: the pipeline of launches and what it is planned on, feeding the demand plan from below the main line
    {"key": "g_launch", "kind": "assumption", "label": "Launch assumptions", "x": -1290, "y": 445, "ghost": True},
    {"key": "g_pipeline", "kind": "flow", "label": "Innovation pipeline", "x": -1040, "y": 420, "ghost": True},
    # what demand is built from, read from the plan's own demand layers: the fitted baseline, and what promotions add to it
    {"key": "g_base", "kind": "flow", "label": "Statistical baseline", "x": -1010, "y": 260, "ghost": True, "live": "baseline"},
    {"key": "g_promo", "kind": "flow", "label": "Trade promotions", "x": -800, "y": 420, "ghost": True, "live": "promos"},
    {"key": "g_demand", "kind": "flow", "label": "Demand", "x": -630, "y": 260, "ghost": True, "live": "demand"},
    # a review: the point in the flow at which what feeds it is taken as agreed — a fourth kind, drawn as a diamond
    # the review hangs off demand and stands between nothing: one object, a process — its pack, its meeting, its outcomes inside it
    {"key": "g_review", "kind": "review", "label": "Demand Review", "x": -440, "y": 80, "ghost": True},
    # distribution, as three concepts: demand (the review), the policies, and the inventory held across the network. The
    # inventory is one balance stacked by location (`live`: which reading); the policies one square stacked by policy
    # (`pal`: what they come to; `pals`: the list behind each layer). Logistics is not drawn yet.
    {"key": "g_policy", "kind": "assumption", "label": "Stock policies", "x": -430, "y": 430, "ghost": True, "pal": "policy",
     "pals": {"Service levels": "service", "Demand variability": "variability", "Replenishment cycle": "cycle"}},
    {"key": "g_goods", "kind": "balance", "label": "Inventory", "x": -250, "y": 260, "ghost": True, "live": "network"},
    # storage: what is held, in pallets, against the space there is — by storage class. Read from the plan's storage load (`store`:
    # which pallets); it does not open like the first slice's objects
    {"key": "storage", "kind": "balance", "label": "Storage", "x": 1110, "y": 90, "ghost": True, "store": "all"},
    # what a pallet holds, from the material master: what turns cases and tonnes into pallets (`pal`: which items)
    {"key": "pallet", "kind": "assumption", "label": "Units per pallet", "x": 1340, "y": 70, "ghost": True, "pal": "all"},
    {"key": "g_receipts", "kind": "flow", "label": "Purchase receipts", "x": 1150, "y": 260, "ghost": True},
    {"key": "g_supplier", "kind": "assumption", "label": "Supplier terms", "x": 1000, "y": 440, "ghost": True},
    {"key": "g_payables", "kind": "balance", "label": "Trade payables", "x": 1560, "y": 260, "ghost": True},
    {"key": "g_payment", "kind": "assumption", "label": "Payment terms", "x": 1570, "y": 90, "ghost": True},
    {"key": "g_cash", "kind": "flow", "label": "Cash paid", "x": 1970, "y": 260, "ghost": True},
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
    {"from": "g_orders", "to": "g_demand"}, {"from": "g_base", "to": "g_demand"}, {"from": "g_promo", "to": "g_demand"}, {"from": "g_market", "to": "g_demand"}, {"from": "g_launch", "to": "g_pipeline"}, {"from": "g_pipeline", "to": "g_demand"},
    {"from": "g_demand", "to": "g_review"}, {"from": "g_demand", "to": "g_goods"},
    {"from": "g_policy", "to": "g_goods"}, {"from": "g_goods", "to": "production"},
    {"from": "balance", "to": "storage"}, {"from": "pallet", "to": "storage"},      # finished goods feed it too: not drawn, it would cross the whole slice
    {"from": "balance", "to": "g_receipts"}, {"from": "g_supplier", "to": "g_receipts"}, {"from": "g_receipts", "to": "g_payables"},
    {"from": "g_payment", "to": "g_payables"}, {"from": "g_payables", "to": "g_cash"},
]
# what may be done from a node: asked for by a right-click on it, then guided step by step. `fence` and `uplift` are
# the values the guide opens on — the time fence is an assumption not yet declared anywhere, so a stand-in.
# `plain` — an action with nothing to choose: it acts on what is declared and says what it did. "*" is the graph itself.
ACTIONS = [{"key": "balance_plan", "label": "Balance the plan", "on": ["*", "balance"], "fence": 2, "uplift": 0, "cpi": True, "plain": True},
           {"key": "propose_purchases", "label": "Propose purchases", "on": ["balance"], "fence": 2, "uplift": 5}]
SOURCE_SAYS = {"contract": "bought on contract", "spot": "bought spot", "campaign": "taken in over the campaign"}

PAGE = """<style>
.shell{display:block}.shell>aside.side{display:none}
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
.pg-mark{position:absolute;left:calc(var(--inl,0px) + 1.5rem);top:calc(var(--int,0px) + 1.15rem);z-index:2;pointer-events:none;user-select:none;line-height:1.05;}
.pg-crumb:not([hidden])~.pg-mark{top:calc(var(--int,0px) + 3.6rem)}
/* the drawing gives way to the context column: it is masked out behind the column — to the column's right side (--vr) and
   down to its foot (--vb), set from where the column stands — so what shows there is the canvas itself, tint and all. And everything drawn —
   connections as well as nodes — runs out to nothing towards the edges of the window (the first two layers) */
.pg-wrap>.pg-canvas>svg{-webkit-mask-image:linear-gradient(to right,transparent 0,#000 9rem,#000 calc(100% - 9rem),transparent 100%),linear-gradient(to bottom,transparent 0,#000 2.5rem,#000 calc(100% - 2.5rem),transparent 100%),linear-gradient(to right,transparent var(--vr,0px),#000 calc(var(--vr,0px) + 70px)),linear-gradient(to bottom,transparent var(--vb,0px),#000 calc(var(--vb,0px) + 50px));-webkit-mask-composite:source-in,source-in,source-over;
  mask-image:linear-gradient(to right,transparent 0,#000 9rem,#000 calc(100% - 9rem),transparent 100%),linear-gradient(to bottom,transparent 0,#000 2.5rem,#000 calc(100% - 2.5rem),transparent 100%),linear-gradient(to right,transparent var(--vr,0px),#000 calc(var(--vr,0px) + 70px)),linear-gradient(to bottom,transparent var(--vb,0px),#000 calc(var(--vb,0px) + 50px));mask-composite:intersect,intersect,add}
.pg-mark>small{position:relative;z-index:0;opacity:.55;display:block;margin-bottom:1.3rem;font-size:1.5rem;font-weight:700;letter-spacing:.24em;text-transform:uppercase;color:var(--ink)}
.pg-ctl{position:relative;z-index:0;pointer-events:auto;margin-bottom:1.2rem;cursor:pointer;width:fit-content}.pg-ctl>*{transition:opacity .2s}.pg-ctl>b{opacity:.2}.pg-ctl>span{opacity:.42}.pg-ctl.near>b{opacity:.55}.pg-ctl.near>span{opacity:.75}.pg-ctl.open,.pg-ctl.edit{z-index:6}.pg-ctl.open>*,.pg-ctl.edit>*{opacity:.92}.pg-ctl[hidden]{display:none}
.pg-ctl>span{display:block;margin-bottom:.1rem;font-size:1.1rem;letter-spacing:.14em;text-transform:uppercase;color:var(--muted)}
.pg-ctl>b{display:inline-block;font-family:var(--serif);font-size:4.8rem;letter-spacing:-.02em;white-space:nowrap;font-weight:500;color:var(--ink);outline:0;min-width:1ch}
.pg-ctl>b[contenteditable=true]{cursor:text;text-decoration:none;border-bottom:1px solid var(--ink)}
.pg-ctl .alts{animation:pg-alts .24s ease-out both;display:flex;flex-direction:column;align-items:flex-start;gap:.55rem;margin:.7rem 0 2.2rem;line-height:1.1}
.pg-ctl .alts a{font-family:var(--serif);font-size:2.6rem;white-space:nowrap;letter-spacing:-.01em;color:var(--muted);text-decoration:none;cursor:pointer}.pg-ctl .alts a:hover{color:var(--ink)}
.pg-ctl .alts a.do{font-family:var(--sans);font-size:1.2rem;margin-top:.3rem}.pg-ctl .alts .note{font-style:normal;font-size:1rem;color:var(--muted)}
.pg-ctl input{width:7rem;font:inherit;color:inherit;background:none;border:0;border-bottom:1px dotted var(--muted);padding:0;outline:0;text-align:left;-moz-appearance:textfield}
.pg-ctl input::-webkit-inner-spin-button{display:none}

.pg .n.far .sub,.pg .n.far .spark,.pg .n.far .zero,.pg .n.far .mark{display:none}.pg .n.ghost{cursor:pointer}.pg-canvas.drag,.pg-canvas.drag *{cursor:grabbing!important}
.pg .sync{cursor:help}.pg .sync circle{fill:var(--panel);stroke:rgba(var(--ink-rgb),.7);stroke-width:.9;filter:none}.pg .sync path{fill:none;stroke:var(--ink);stroke-width:1.25;stroke-linecap:round;stroke-linejoin:round}
.pg .sync.me circle,.pg .sync.push circle{fill:var(--ink);stroke:var(--ink)}.pg .sync.me path,.pg .sync.push path{stroke:var(--panel)}.pg .sync.me .d{fill:var(--panel);stroke:none}.pg .sync.pull,.pg .sync.push{cursor:pointer}.pg .sync.push.idle circle{fill:var(--panel);stroke:rgba(var(--ink-rgb),.3)}.pg .sync.push.idle path{stroke:rgba(var(--ink-rgb),.38)}.pg .sync:hover circle{stroke-width:2}
.pg-in .ops{margin:4px 0 2px}.pg-in a[data-c]{color:var(--ink);cursor:pointer;text-decoration:underline;text-underline-offset:2px}.pg-in .off{color:var(--faint)}.pg-in .sim{margin-top:5px;color:var(--muted);font-size:8px}.pg-in .sim a{color:var(--muted)}
.pg-in .line.ask{font-weight:600}.pg-side .pr td,.pg-side .pr th{text-align:left;white-space:normal}.pg-side .rec{font-size:.75rem;color:var(--muted);margin-top:.6rem}
.pg .due{cursor:help}.pg .due rect{fill:#8d8c86}.pg .due.going rect{fill:#4f78a8}.pg .due.soon rect{fill:#c0862a}.pg .due.late rect{fill:#b5483f}.pg .due.done rect{fill:#4d8a66}
.pg .due text{font-size:6.6px;font-weight:600;letter-spacing:.03em;fill:#fff}.pg .due path{fill:none;stroke:#fff;stroke-width:1;stroke-linecap:round;stroke-linejoin:round}.pg .due.beacon{cursor:pointer}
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
</style>
{% if not d %}<p class="lede">No key raw material stands on this plan yet.</p>{% else %}
<div class="pg-wrap pg" id="pg-wrap">
  <div class="pg-canvas" id="pg-canvas"><div class="pg-crumb" id="pg-crumb" hidden></div><div class="pg-mark" id="pg-mark"><small>My plan</small><div id="pg-ctls"></div><div class="pg-ctl pg-tol" id="pg-tolbox" hidden><span>Tolerance</span><b><input id="pg-tol" type="number" min="0" step="1" value="5"> %</b></div></div><svg id="pg-svg" viewBox="-170 0 1340 500" role="img" aria-label="the planning graph"></svg></div>
  <div class="pg-side" id="pg-side" hidden></div>
</div>
<div class="pg-below pg-canvas" id="pg-below" hidden></div>
<div class="pg-menu" id="pg-menu" hidden></div>
<script>
(function(){
const D = {{ d|tojson }};
const M = D.members, META = M[0].series;
const NS = "http://www.w3.org/2000/svg";
const svg = document.getElementById("pg-svg"), side = document.getElementById("pg-side"), crumb = document.getElementById("pg-crumb"), tolIn = document.getElementById("pg-tol");
let S = {view: "var", basis: "phys", expr: "value", temporal: "total", sel: null, focus: null, pan: 500, zoom: 1};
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
const VKEY = "pg-versions:" + {{ plan_code|tojson }};
let V = {cur: "base", list: [{id: "base", name: "Base"}], p: {}, n: 0};
try { const v = JSON.parse(localStorage.getItem(VKEY) || "null"); if (v && v.list && v.list.some(x => x.id === v.cur)) V = v; } catch (e) {}
// each alternative has a tint of its own, given when it is made: the first of these not in use, then round again
const TINTS = ["#b98a2e", "#4f8f7a", "#5f7fb5", "#b0607a", "#8670b0", "#3f95a3", "#b8704a", "#8a9440"];
const tint = () => TINTS.find(t => !V.list.some(x => x.tint === t)) || TINTS[V.list.length % TINTS.length];
V.list.forEach(x => { if (x.id !== "base" && !x.tint) x.tint = tint(); });
const packP = () => P ? {action: P.action.key, scope: P.scope, fence: P.fence, uplift: P.uplift, cpi: P.cpi, set: P.set || null} : null;
function unpackP(x){ const a = x && D.actions.find(y => y.key === x.action); if (!a) return null;
  if (x.scope && !M.some(m => m.key === x.scope)) return null;
  return {action: a, scope: x.scope, fence: x.fence, uplift: x.uplift, cpi: x.cpi, set: x.set || undefined}; }
const vcur = () => V.list.find(x => x.id === V.cur);
function vkeep(){ V.p[V.cur] = packP(); try { localStorage.setItem(VKEY, JSON.stringify(V)); } catch (e) {} }
// to another version: what is shown on it comes with it; the lenses, the material followed and the node open stay
function vswitch(id){ if (!V.list.some(x => x.id === id)) return; vkeep(); V.cur = id; P = unpackP(V.p[id]); G = null;
  if (P && P.set && S.focus && !P.set[S.focus]) S.focus = null; draw(); }
function vnew(){ vkeep(); const id = "v" + Date.now().toString(36); V.n = (V.n || 0) + 1;
  V.list.push({id: id, name: "Version " + V.n, tint: tint()}); V.p[id] = V.p[V.cur]; V.c = V.c || {}; V.c[id] = JSON.parse(JSON.stringify(vc())); V.cur = id; G = null; draw(); vrename(); }
function vdrop(){ if (V.cur === "base") return; const id = V.cur; V.list = V.list.filter(x => x.id !== id); delete V.p[id]; if (V.c) delete V.c[id];
  V.cur = "base"; P = unpackP(V.p.base); G = null; draw(); }
function vrename(){ if (V.cur === "base") return; OPEN = null; controls(); const b = document.getElementById("pg-vname");
  menu.hidden = true; b.parentNode.classList.add("edit"); b.contentEditable = "true"; b.focus();
  const r = document.createRange(); r.selectNodeContents(b); const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r);
  const done = keep => { b.removeEventListener("blur", onblur); b.removeEventListener("keydown", onkey); b.contentEditable = "false";
    const t = b.textContent.replace(/ +/g, " ").trim().slice(0, 40); if (keep && t) vcur().name = t; draw(); };
  const onblur = () => done(true), onkey = e => { if (e.key === "Enter"){ e.preventDefault(); done(true); } else if (e.key === "Escape"){ e.preventDefault(); done(false); } };
  b.addEventListener("blur", onblur); b.addEventListener("keydown", onkey); }
// ---- the controls, one column under My plan: the version, then the lenses. Each shows what is chosen; a click writes its
// other values beneath it, in place. The lenses are independent of one another; one that does not apply is not shown.
const onVar = () => S.view === "var";
const LENS = {view: {label: "Planning perspective", opts: [["req", "Requirements"], ["plan", "Plan"], ["var", "Variance"]]},
  basis: {label: "Measurement basis", opts: [["phys", "Physical"], ["fin", "Financial"]]},
  temporal: {label: "Temporal impact", opts: [["total", "Total variance"], ["periods", "Periods outside tolerance"]], when: onVar},
  expr: {label: "Expression", opts: [["value", "Value"], ["pct", "Percentage"]], when: onVar}};
let SET = null;                                // the control whose value was just taken: it settles back, once
let OPEN = null;                               // the control open: a lens, "version", or "version!" — what may be done with the version
function controls(){ const b0 = document.getElementById("pg-vname"); if (b0 && b0.contentEditable === "true") return;
  const c = vcur();
  const ctl = (key, label, value, alts, id) => "<div class='pg-ctl" + (alts ? " open" : "") + (SET === key ? " set" : "") + "' data-ctl='" + key + "'><span>" + label + "</span><b" + (id ? " id='" + id + "'" : "") + ">" + esc(value) + "</b>" + (alts ? "<div class='alts'>" + alts + "</div>" : "") + "</div>";
  let va = null;
  if (OPEN === "version") va = V.list.filter(x => x.id !== V.cur).map(x => "<a data-ver='" + esc(x.id) + "'>" + esc(x.name) + "</a>").join("") + "<a class='do' data-vnew>New version</a><i class='note'>Versions are kept in this browser for now.</i>";
  if (OPEN === "version!") va = "<a class='do' data-vnew>New version from " + esc(c.name) + "</a>" + (c.id === "base" ? "" : "<a class='do' data-vren>Rename</a><a class='do' data-vdrop>Discard " + esc(c.name) + "</a>");
  let h = ctl("version", "Version", c.name, va, "pg-vname");
  for (const k in LENS){ const L = LENS[k]; if (L.when && !L.when()) continue;
    const cur = L.opts.find(o => o[0] === S[k]) || L.opts[0];
    h += ctl(k, L.label, cur[1], OPEN === k ? L.opts.filter(o => o !== cur).map(o => "<a data-pick='" + o[0] + "'>" + esc(o[1]) + "</a>").join("") : null); }
  document.getElementById("pg-ctls").innerHTML = h; SET = null;
  const mk = document.getElementById("pg-mark"); document.getElementById("pg-canvas").style.minHeight = (mk.offsetTop + mk.offsetHeight + 20) + "px"; colbox(); }   // the canvas is never shorter than its column
function vmark(){ document.getElementById("pg-canvas").classList.toggle("alt", V.cur !== "base"); document.body.classList.toggle("pg-alt", V.cur !== "base");
  if (V.cur !== "base") document.body.style.setProperty("--pg-tint", vcur().tint || TINTS[0]); controls(); }
(function(){ const mk = document.getElementById("pg-mark"), cv = document.getElementById("pg-canvas"), editing = () => { const b = document.getElementById("pg-vname"); return b && b.contentEditable === "true"; };
  // the column lies behind the drawing: what is pointed at through an empty part of the drawing is the control beneath
  const under = e => e.target === svg ? document.elementsFromPoint(e.clientX, e.clientY).find(x => x !== mk && mk.contains(x)) || null : (mk.contains(e.target) && e.target !== mk ? e.target : null);
  const click = t => { menu.hidden = true; if (editing()) return; if (t.closest("#pg-tolbox")){ tolIn.focus(); return; }
    const a = t.closest("[data-pick],[data-ver],[data-vnew],[data-vren],[data-vdrop]"), c = t.closest("[data-ctl]");
    if (a){ OPEN = null; const d = a.dataset;
      if (d.pick !== undefined){ S[c.dataset.ctl] = d.pick; SET = c.dataset.ctl; draw(); } else if (d.ver !== undefined){ SET = "version"; vswitch(d.ver); } else if (d.vnew !== undefined) vnew(); else if (d.vren !== undefined) vrename(); else vdrop();
      return; }
    if (c){ OPEN = OPEN && OPEN.replace("!", "") === c.dataset.ctl ? null : c.dataset.ctl; controls(); } };
  cv.addEventListener("click", e => { const t = under(e); if (!t) return; e.stopPropagation(); click(t); }, true);
  cv.addEventListener("contextmenu", e => { const t = under(e); if (!t) return; e.preventDefault(); e.stopPropagation(); if (editing()) return;
    if (t.closest("[data-ctl='version']")){ OPEN = "version!"; controls(); } }, true);
  cv.addEventListener("dblclick", e => { const t = under(e); if (!t) return; e.stopPropagation(); if (editing() || V.cur === "base") return;
    if (t.closest("[data-ctl='version']")) vrename(); }, true);
  cv.addEventListener("mousemove", e => { const t = under(e), c = t && t.closest(".pg-ctl");      // each control comes forward by itself
    mk.querySelectorAll(".pg-ctl.near").forEach(x => { if (x !== c) x.classList.remove("near"); }); if (c) c.classList.add("near");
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
  g_demand: {label: "Demand", owner: "demand planning", may: /demand|^planner\./, deps: ["g_base", "g_promo", "g_orders", "g_market", "g_pipeline"]},
  g_base: {label: "Statistical baseline", owner: "demand planning", may: /demand|^planner\\./, deps: []}, g_promo: {label: "Trade promotions", owner: "trade marketing", may: /trade/, deps: []},
  g_pipeline: {label: "Innovation pipeline", owner: "portfolio marketing", may: /portfolio/, deps: ["g_launch"]},
  g_launch: {label: "Launch assumptions", owner: "portfolio marketing", may: /portfolio/, deps: []},
  // a review holds no content of its own: it shows what feeds it, and how much of that is ready
  g_review: {label: "Demand Review", owner: "the head of demand", review: true, meet: true, derived: true, deps: ["g_demand", "g_base", "g_promo", "g_orders", "g_market", "g_pipeline", "g_launch"]},
  production: {label: "Production quantities", owner: "supply planning", may: /supply|plant/, deps: ["g_demand"]},
  prod_assumptions: {label: "Production assumptions", owner: "supply planning", may: /supply|plant/, deps: []},
  bom: {label: "Bills of materials", owner: "the plant", may: /plant/, deps: []},
  opening: {label: "Opening balance", owner: "the IBP supply planning leader", may: /supply/, deps: [], note: "Yours to validate and promote: which position the plan opens on. The transactions behind it are not yours."},
  material_assumptions: {label: "Material assumptions", owner: "supply planning", may: /supply/, deps: []},
  g_receipts: {label: "Purchase receipts", derived: true, deps: ["balance"]},
  // the rest of the illustrative objects, so the marks can be seen along the whole ribbon
  g_orders: {label: "Customer orders", owner: "sales", may: /sales|kam/, deps: []},
  g_market: {label: "Market assumptions", owner: "marketing", may: /marketing/, deps: []},
  g_policy: {label: "Stock policies", owner: "supply planning", may: /supply/, deps: []},
  g_goods: {label: "Inventory", derived: true, deps: ["g_demand", "g_policy"]},
  storage: {label: "Storage", derived: true, deps: ["g_goods", "balance", "pallet"]}, pallet: {label: "Units per pallet", owner: "master data", may: /master/, deps: []},
  g_supplier: {label: "Supplier terms", owner: "supply planning", may: /supply/, deps: []},
  g_payment: {label: "Payment terms", owner: "finance", may: /finance/, deps: []},
  g_payables: {label: "Trade payables", derived: true, deps: ["g_receipts", "g_payment"]},
  g_cash: {label: "Cash paid", derived: true, deps: ["g_payables"]},
  // ours in the example, whoever is acting: what is promoted from it is the purchases in it — the balance itself is recalculated
  balance: {label: "Material balance", owner: "material purchasing", may: /./, deps: ["production", "bom", "prod_assumptions", "opening", "material_assumptions"],
    what: "purchases", note: "The purchases in it are yours to promote; the balance itself is never sent — the main plan recalculates it."}};
const MKEY = "pg-main:" + {{ plan_code|tojson }};
let MAIN = {rev: {}, by: {}, receipts: null, log: []};
try { const x = JSON.parse(localStorage.getItem(MKEY) || "null"); if (x && x.rev) MAIN = x; } catch (e) {}
const msave = () => { try { localStorage.setItem(MKEY, JSON.stringify(MAIN)); } catch (e) {} };
// so the four states are there to be seen on arrival, the acted main plan starts a step ahead on three objects and Base
// starts changed on several: demand plan and bill of materials ↓, material assumptions !, production quantities ↓ ! — and
// a scatter on the illustrative objects either side
if ((MAIN.seed || 0) < 3){ MAIN.seed = 3;
  // the material balance, ours in this example: newer purchases in the main plan, and — the plan balanced, shown on Base — changed here
  if ((MAIN.rev.balance || 1) < 2 && !MAIN.receipts){ MAIN.rev.balance = 2; MAIN.by.balance = "another planner, material purchasing"; MAIN.receipts = {action: "propose_purchases", scope: null, fence: 2, uplift: 5, cpi: false, set: null}; }
  if (!V.p.base) V.p.base = {action: "balance_plan", scope: null, fence: 2, uplift: 0, cpi: true, set: null}; ["g_demand", "bom", "production", "g_orders", "g_market", "g_payment"].forEach(k => { MAIN.rev[k] = Math.max(MAIN.rev[k] || 1, 2); MAIN.by[k] = MAIN.by[k] || "another planner, " + OBJ[k].owner; });
  V.c = V.c || {}; const b = V.c.base = V.c.base || {pulled: {}, mod: {}, base: null}; b.mod.material_assumptions = true; b.mod.production = true; b.mod.g_policy = true; b.mod.g_supplier = true; b.mod.g_payment = true;
  try { localStorage.setItem(MKEY, JSON.stringify(MAIN)); localStorage.setItem(VKEY, JSON.stringify(V)); } catch (e) {} }
// (what was first kept against purchase receipts is the material balance's)
if (MAIN.rev.g_receipts){ MAIN.rev.balance = Math.max(MAIN.rev.balance || 1, MAIN.rev.g_receipts); MAIN.by.balance = MAIN.by.g_receipts; delete MAIN.rev.g_receipts; delete MAIN.by.g_receipts;
  Object.values(V.c || {}).forEach(c => { if (c.pulled.g_receipts){ c.pulled.balance = c.pulled.g_receipts; delete c.pulled.g_receipts; } }); }
const rev = k => MAIN.rev[k] || 1, same = (a, b) => JSON.stringify(a || null) === JSON.stringify(b || null);
function vc(){ V.c = V.c || {}; return V.c[V.cur] = V.c[V.cur] || {pulled: {}, mod: {}, base: null}; }
const can = k => !!(OBJ[k].may && OBJ[k].may.test(ME));
const upstream = k => { const out = []; (function go(x){ OBJ[x].deps.forEach(d => { if (out.indexOf(d) < 0){ out.push(d); go(d); } }); })(k); return out; };
// an object's state: newer content in the main plan (up), changed here (mod). A calculated object shows what its inputs show
function cstate(k){ const o = OBJ[k]; if (o.derived){ const ds = o.deps.map(cstate); return {up: ds.some(d => d.up), mod: ds.some(d => d.mod)}; }
  return {up: (vc().pulled[k] || 1) < rev(k), mod: k === "balance" ? !same(packP(), vc().base) : !!vc().mod[k]}; }
const says = st => st.up && st.mod ? "newer content available, and changed here" : st.up ? "newer content available" : st.mod ? "changed here" : "current";
function csum(k){ const o = OBJ[k], st = cstate(k);
  if (o.derived) return o.label + " — calculated here from content that differs from the main plan: " + o.deps.filter(d => { const x = cstate(d); return x.up || x.mod; }).map(d => OBJ[d].label + " (" + says(cstate(d)) + ")").join("; ") + ".";
  return o.label + " — " + (st.up ? "↓ newer content is in the main plan (revision " + rev(k) + (MAIN.by[k] ? ", " + MAIN.by[k] : "") + "); you hold revision " + (vc().pulled[k] || 1) + ". " : "") + (st.mod ? "! changed here, not in the main plan." : ""); }
let ASK = null, PR = null;                     // a pull or reset waiting to be confirmed; the promotion dialogue open
function doPull(k){ vc().pulled[k] = rev(k); delete vc().mod[k]; if (k === "opening") delete vc().open; if (k === "balance"){ vc().base = MAIN.receipts; P = unpackP(MAIN.receipts); G = null; } }
function doReset(k){ delete vc().mod[k]; if (k === "opening") delete vc().open; if (k === "balance"){ P = unpackP(vc().base); G = null; } }
function publish(k){ MAIN.rev[k] = rev(k) + 1; MAIN.by[k] = k === "opening" ? OBJ[k].owner : "another planner, " + (OBJ[k].owner || "elsewhere"); if (k === "opening") MAIN.open = latest(MAIN.open.ok);
  if (k === "balance") MAIN.receipts = MAIN.receipts ? null : {action: "balance_plan", scope: null, fence: 2, uplift: 0, cpi: true, set: null}; }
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
  let did = "The main plan now holds revision " + rev(k) + " of " + OBJ[k].label.toLowerCase() + ".";
  if (k === "balance"){ MAIN.receipts = packP(); vc().base = packP();
    const ms = P ? M.filter(inP) : [], prs = ms.map(x => propose(x, P.fence, P.uplift));
    did = "The purchases in it were promoted (revision " + rev(k) + ")."; did += !P ? " The main plan recalculated the balance without the purchases that had been there." : " The main plan recalculated the balance: " + prs.reduce((t, r) => t + r.q.filter(x => x > 0).length, 0) + " receipts worth " + num(prs.reduce((t, r) => t + r.value, 0), "$") + " added, on " + ms.length + " of " + M.length + " materials."; }
  else did += " What is calculated from it was recalculated there.";
  const rec = {who: ME, what: k, rev: rev(k), when: new Date().toISOString(), deps: deps, warned: !!warned}; MAIN.log.push(rec);
  PR = {k: k, kind: "done", did: did, rec: rec}; }
function promo(){ const k = PR.k, o = OBJ[k], go = b => "<div class='go'>" + b.map(x => "<button type='button' data-c='" + x[0] + "' data-k='" + k + "' class='" + (x[2] ? "main" : "") + "'>" + x[1] + "</button>").join("") + "</div>";
  let h = "<div class='pg-guide pr'><h3>" + (PR.kind === "done" ? "Promoted: " : "Promote ") + esc(o.label) + "</h3>";
  if (PR.kind === "locked") return h + "<p>" + esc(o.label) + " is locked in the main plan for this cycle: nothing more is promoted until it is unlocked.</p><p>What you have changed stays in My plan, and you can go on working on it.</p>" + go([["pr-close", "Close", 1]]) + "</div>";
  if (PR.kind === "conflict") return h + "<p>The main plan holds newer " + esc(o.what || o.label.toLowerCase()) + " than you pulled — revision " + rev(k) + ", " + esc(MAIN.by[k] || "") + "; you hold revision " + (vc().pulled[k] || 1) + ". Promoting yours would replace it.</p><p>Settle that first.</p>" +
    go([["pr-cancel", "Cancel"], ["pr-pull", "Take theirs, discard mine"], ["pr-over", "Replace theirs with mine", 1]]) + "</div>";
  if (PR.kind === "warn") return h + "<p>Some of what this was worked from differs from the main plan.</p><table><thead><tr><th>Dependency</th><th>State</th></tr></thead><tbody>" +
    PR.div.map(d => "<tr><td>" + esc(OBJ[d].label) + "</td><td>" + esc(says(cstate(d))) + "</td></tr>").join("") + "</tbody></table>" +
    "<p>Your " + esc(o.what || o.label.toLowerCase()) + " rest on content that differs from the main plan. Promoting may give different outcomes there.</p><p>Do you still wish to promote?</p>" +
    go([["pr-cancel", "Cancel"], ["pr-review", "Review dependencies"], ["pr-go", "Promote anyway", 1]]) + "</div>";
  const r = PR.rec; return h + "<p>" + esc(PR.did) + "</p><p class='rec'>Recorded: " + esc(r.who) + ", " + esc(new Date(r.when).toLocaleString("en-AU", {dateStyle: "medium", timeStyle: "short"})) + " · worked from " +
    (r.deps.length ? r.deps.map(d => esc(OBJ[d.k].label) + " rev " + d.held + (d.state === "current" ? "" : " (" + esc(d.state) + ")")).join(", ") : "nothing upstream") +
    " · " + (r.warned ? "a difference was shown and accepted" : "nothing differed") + ".</p>" + go([["pr-close", "Close", 1]]) + "</div>"; }
// ---- readiness: when an object's content is due in this process and cycle, and where it stands. Acted, like the content
// above — set up for the demonstration, not read from the sign-offs. started / done / locked / ratified are kept apart.
if (MAIN.proc && MAIN.proc.g_receipts){ MAIN.proc.balance = MAIN.proc.balance || MAIN.proc.g_receipts; delete MAIN.proc.g_receipts; }
if (!MAIN.proc){ const inH = h => new Date(Date.now() + h * 36e5).toISOString();
  MAIN.proc = {g_orders: {due: inH(-50), started: 1, done: inH(-60), locked: 1}, g_market: {due: inH(-26), started: 1}, g_demand: {due: inH(22), started: 1},
    g_policy: {due: inH(-40), started: 1, done: inH(-44)}, production: {due: inH(74), started: 1}, prod_assumptions: {due: inH(-30), started: 1, done: inH(-48), locked: 1, ratified: 1},
    bom: {due: inH(-30), started: 1, done: inH(-52), locked: 1}, material_assumptions: {due: inH(2.4), started: 1}, balance: {due: inH(120), started: 1}, g_supplier: {due: inH(98)},
    g_payment: {due: inH(-3.2), started: 1}}; msave(); }
{ const inH = h => new Date(Date.now() + h * 36e5).toISOString(), more = {g_base: {due: inH(-90), started: 1, done: inH(-96), locked: 1}, g_promo: {due: inH(30), started: 1}, g_review: {due: inH(70), started: 1}, g_pipeline: {due: inH(-8), started: 1, done: inH(-20)}, g_launch: {due: inH(20)}};
  let n = 0; for (const k in more) if (!MAIN.proc[k]){ MAIN.proc[k] = more[k]; n++; }
  if (n){ MAIN.rev.g_pipeline = Math.max(rev("g_pipeline"), 2); MAIN.by.g_pipeline = "another planner, portfolio marketing"; V.c = V.c || {}; (V.c.base = V.c.base || {pulled: {}, mod: {}, base: null}).mod.g_launch = true; msave(); } }
const lead = () => /^gm@|head\.|manager|director/.test(ME);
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
const ptip = k => { const s = pstate(k); return "Readiness — where this step of the planning cycle stands. " + PTIP[s.tone] + (s.p.ratified ? " Ratified: it has been signed off and is the agreed position." : s.p.locked ? " Locked: it is held as it stands; nothing more is promoted into it until it is unlocked." : ""); };
// the badge: a small pill on the outline at the top centre — the date, or how near or how late; a padlock when locked, a tick when ratified
function pill(s, x, y, scale, anchor, lead0, tail){ const text = (lead0 || "") + s.text + (tail || ""), tw = text.length * 3.45, w = tw + 10 + (s.p.locked ? 8 : 0) + (s.p.ratified ? 8 : 0);
  const x0 = anchor === "start" ? 0 : anchor === "end" ? -w : -w / 2, t = el("g", {class: "due " + s.tone, transform: "translate(" + x.toFixed(1) + " " + y.toFixed(1) + ")" + (scale ? " scale(" + scale + ")" : "")});
  t.appendChild(el("rect", {x: x0, y: -6, width: w, height: 12, rx: 6})); t.appendChild(el("text", {x: x0 + 5, y: 2.4}, text)); let gx = x0 + 5 + tw + 5;
  if (s.p.locked){ t.appendChild(el("path", {d: "M-2.5,-.4h5v3.8h-5zM-1.6,-.4v-1.3a1.6,1.6 0 0 1 3.2,0v1.3", transform: "translate(" + gx + " 0)"})); gx += 8; }
  if (s.p.ratified) t.appendChild(el("path", {d: "M-2.4,.4l1.7,1.8l3.2,-3.8", transform: "translate(" + gx + " 0)"}));
  return t; }
function procPart(k){ const s = pstate(k); if (!s) return ""; const o = OBJ[k], p = s.p, line = t => "<p class='line'><span>" + t + "</span></p>", a = (c, t) => "<a href='#' data-c='" + c + "' data-k='" + k + "'>" + t + "</a>";
  let h = "<p class='part'>Process</p>" + line("Integrated business planning, this cycle · <b>" + esc(s.says) + "</b>") + line("Due " + fmtDT(p.due) + " · accountable: " + esc(o.owner)) +
    (p.done ? line("Completed " + fmtDT(p.done) + (p.ratified ? " · ratified" : "")) : "") + (p.locked ? line("<b>Locked</b>: nothing more is promoted to the main plan until it is unlocked. Work in My plan goes on.") : "");
  const ops = [];
  if (can(k)) ops.push(p.done ? (p.locked ? "<span class='off'>Reopen</span>" : a("p-reopen", "Reopen")) : a("p-done", "Mark complete"));
  if (lead()){ ops.push(p.locked ? a("p-unlock", "Unlock") : a("p-lock", "Lock")); if (p.done && p.locked && !p.ratified) ops.push(a("p-ratify", "Ratify")); }
  return h + "<p class='line ops'>" + (ops.length ? ops.join(" · ") : "<span class='off'>You hold no process rights here.</span>") + "</p>"; }
// the Content part of an object brought forward: the same place and the same three operations on every object
function content(k){ const o = OBJ[k]; if (!o) return ""; const st = cstate(k), line = t => "<p class='line'><span>" + t + "</span></p>", a = (c, t) => "<a href='#' data-c='" + c + "' data-k='" + k + "'>" + t + "</a>";
  let h = "<p class='part'>Content</p>";
  if (o.derived){ const ds = o.deps.filter(d => { const x = cstate(d); return x.up || x.mod; });
    return h + line(o.review ? "A review holds no content of its own: it takes what feeds it." : "Calculated — never promoted; the main plan recalculates it from what is promoted.") + (ds.length ? line("Differs from the main plan through " + ds.map(d => "<b>" + esc(OBJ[d].label) + "</b> (" + says(cstate(d)) + ")").join(", ") + ".") : line("As the main plan has it.")); }
  h += line("From the main plan, revision " + (vc().pulled[k] || 1) + (st.up ? " · <b>↓ revision " + rev(k) + " is there now</b>, " + esc(MAIN.by[k] || "") : " · the latest"));
  if (k === "opening"){ const mine = (vc().open && vc().open.src) || {};
    h += "<table class='pick src'><thead><tr><th>Source</th><th>As at</th><th>Refreshed</th><th></th></tr></thead><tbody>" + SOURCES.map(x => { const e = osrc(x); return "<tr><td>" + esc(x) + "</td><td>" + (e ? esc(dm(e.asat)) : "<b>not loaded</b>") + "</td><td>" + (e ? esc(fmtDT(e.ref)) : "–") + "</td><td>" + (x in mine ? "my plan" : "main plan") + "</td></tr>"; }).join("") + "</tbody></table>";
    h += line((MAIN.open.ok ? "The main plan's position is reconciled and validated by " : "The main plan's position is not yet reconciled and validated by ") + esc(o.owner) + "." + (can(k) ? " " + a("valid", MAIN.open.ok ? "Withdraw" : "Mark validated") : "")); }
  if (st.mod) h += line("<b>! Changed here</b>" + (k === "balance" ? (P ? ": " + (P.action.plain ? "the plan balanced" : "purchases proposed") : ": what was pulled is removed") : "") + ", not in the main plan.");
  h += line(o.fixed ? esc(o.fixed) : can(k) ? (o.note || "You may promote this.") : "Promoted by " + esc(o.owner) + "; you may pull and reset.");
  if (ASK === "pull:" + k || ASK === "reset:" + k) return h + "<p class='line ask'>" + (ASK[0] === "p" ? "Pulling" : "Resetting") + " discards what is changed here. " + a(ASK[0] === "p" ? "pull!" : "reset!", ASK[0] === "p" ? "Pull" : "Reset") + " · " + a("no", "Keep mine") + "</p>";
  h += "<p class='line ops'>" + (k === "opening" ? a("refresh", "Refresh" + (S.layer.opening ? " " + esc(S.layer.opening) : " every source")) + " · " : "") + (st.up ? a("pull", "Pull") : "<span class='off'>Pull</span>") + " · " + (st.mod ? a("reset", "Reset") : "<span class='off'>Reset</span>") + " · " + (can(k) && st.mod ? a("promote", "Promote") : "<span class='off'>Promote</span>") + "</p>";
  return h + (o.fixed ? "" : "<p class='line sim'>Simulate: " + a("pub", "another planner publishes newer content") + (k === "balance" ? " · to change it, ask an action of it (right-click)" : " · " + a("mod", "change it here")) + (k === "opening" ? " · " + a("miss", MAIN.open.src["Legacy ERP"] ? "Legacy ERP fails to load" : "Legacy ERP loads") : "") + "</p>"); }
document.addEventListener("click", e => { const t = e.target.closest("[data-c]"); if (!t) return; e.preventDefault(); const k = t.dataset.k, c = t.dataset.c;
  if (c === "pull" || c === "reset"){ if (cstate(k).mod && c === "pull" || c === "reset") { ASK = c + ":" + k; } else doPull(k); }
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
  D.storage ? {storage: {dim: "storage class", members: D.storage.classes.map(c => c[0].toUpperCase() + c.slice(1))}} : {});
const palOf = n => (n.pals && S.layer[n.key] && n.pals[S.layer[n.key]]) || n.pal;
for (const n of D.nodes) if (n.pals) STACK[n.key] = {dim: "policy", members: Object.keys(n.pals)};
for (const n of D.nodes) if (n.live && D.live && D.live[n.live] && D.live[n.live].members.length > 1) STACK[n.key] = {dim: D.live[n.live].dim, members: D.live[n.live].members};
// ---- a reading of the plan's distribution: one member's figures, or the total's
function lv(n, lab){ const L = D.live && D.live[n.live], e = L && (L.by[lab || ""] || L.by[""]); if (!e) return {own: [], peak: 0, fig: "–", sub: "not in this plan", line: ""};
  return {own: e.s, peak: Math.max(0, ...e.s), fig: e.fig, sub: L.sub, line: e.line}; }
// ---- storage: the pallets of one kind held each period, for one class or all; and how full the space is, which both kinds share
function store(kind, lab){ const cs = D.storage.classes.filter(c => !lab || c === lab.toLowerCase()), n = D.periods.length, sum = k => D.periods.map((_, i) => cs.reduce((t, c) => t + (D.storage[k][c][i] || 0), 0));
  const all = sum("raw").map((x, i) => x + sum("fin")[i]), own = kind === "all" ? all : sum(kind), cap = sum("cap"), peak = Math.max(0, ...own), full = Math.max(0, ...all.map((x, i) => cap[i] ? x / cap[i] : 0));
  return {own: own, peak: peak, full: full, raw: Math.max(0, ...sum("raw")), fin: Math.max(0, ...sum("fin")), fig: peak > 0 ? short(peak) : "–", sub: peak > 0 ? "pallets at the fullest" : "nothing held"}; }
const STIP = "Storage — the pallets held, raw materials and finished goods together, at the fullest period of the plan, and how full the space is then. The two share one space, so they are counted as one; the finished goods come from the finished goods balance, though no line is drawn from it.";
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
// ---- business health: of the material balances, how many are within tolerance. Assessed where each is held — a material at
// a plant — over the plan's periods: outside if in any period its closing balance falls below its planned cover by more than
// the tolerance, counted once. (Cover is the only inventory policy declared, and it is a floor: nothing says how much is too much,
// so a balance over its cover is not counted against it.) `lay` — one plant, or every one. By number, or by the value held at the last period.
function health(lay, o){ o = o || {}; const t = tol(), items = [], last = D.periods.length - 1, per = {n: 0, nout: 0, val: 0, valout: 0};
  M.forEach(m => (m.plants || []).forEach(p => { if (lay && p.label !== lay) return; const b = p.balance && p.balance.phys; if (!b) return;
    const pr = inP(m) ? propose(p, P.fence, P.uplift) : null, fin = p.balance.fin; let out = 0;
    // a period at a time as well: how many periods are assessed and how many fall short, and the value held in each
    D.periods.forEach((_, i) => { const r = b.req[i], pl = b.plan[i] == null ? null : b.plan[i] + (pr ? pr.cum[i] : 0); if (r == null || pl == null || (o.near && i >= nearN())) return;
      const v = Math.abs(((fin && fin.plan[i]) || 0) + (pr ? pr.cumval[i] : 0)); per.n++; per.val += v; if (pl < (o.zero ? -1e-9 : r - t * Math.abs(r) - 1e-9)){ out++; per.nout++; per.valout += v; } });
    items.push({m: m, plant: p.label, out: out, val: Math.abs(((fin && fin.plan[last]) || 0) + (pr ? pr.cumval[last] : 0))}); }));
  const bad = items.filter(x => x.out), sum = xs => xs.reduce((a, x) => a + x.val, 0);
  return {n: items.length, nout: bad.length, val: sum(items), valout: sum(bad), bad: bad.sort((a, b) => b.val - a.val), per: per}; }
// ---- lost sales: where a material at a plant closes below zero, the part of the period's consumption it could not supply is a
// share of the draw; every product at the plant whose bill uses it is short of that share of its production in the period. A
// product short of two materials is lost once, at the larger share. In cases, and at the plan's net sales a case.
const nearN = () => Math.min(D.periods.length, P && P.fence != null ? P.fence : 2);
function lost(lay){ const f = {}; let cases = 0, sales = 0;
  M.forEach(m => (m.plants || []).forEach(p => { if (lay && p.label !== lay) return; const b = p.balance && p.balance.phys; if (!b || !p.parents) return;
    const pr = inP(m) ? propose(p, P.fence, P.uplift) : null;
    D.periods.forEach((_, i) => { if (b.plan[i] == null) return; const pl = b.plan[i] + (pr ? pr.cum[i] : 0), cons = p.moves.consumption[i] || 0; if (pl >= -1e-9 || cons <= 0) return;
      const fr = Math.min(cons, -pl) / cons; p.parents.forEach(k => { const id = p.label + "|" + k + "|" + i; if (!(f[id] > fr)) f[id] = fr; }); }); }));
  for (const id in f){ const a = id.split("|"), e = (D.products[a[0]] || {})[a[1]]; if (!e) continue; cases += f[id] * e.c[+a[2]]; sales += f[id] * e.s[+a[2]]; }
  return {cases: cases, sales: sales}; }
// ---- against policy over time: each period, what is held above planned cover and what is short of it — never netted. By value
// (the distance at that period's cost) on Financial; on Physical, where quantities of different materials do not add, by number of balances.
function band(lay, kind, fin){ const up = D.periods.map(() => 0), dn = D.periods.map(() => 0); kind = kind || "exc"; if (fin === undefined) fin = S.basis === "fin";
  M.forEach(m => (m.plants || []).forEach(p => { if (lay && p.label !== lay) return; const b = p.balance && p.balance.phys; if (!b) return;
    const pr = inP(m) ? propose(p, P.fence, P.uplift) : null;
    D.periods.forEach((_, i) => { const r = b.req[i]; if (b.plan[i] == null) return; const pl = b.plan[i] + (pr ? pr.cum[i] : 0), c = p.moves.cost[i] || 0;
      if (kind === "value"){ up[i] += Math.max(0, pl) * c; return; }
      if (kind === "short"){ if (pl < -1e-9) dn[i] += fin ? -pl * c : 1; return; }
      if (r == null) return; const d = pl - r; if (Math.abs(d) < 1e-9) return; const v = fin ? Math.abs(d) * c : 1; if (d > 0) up[i] += v; else dn[i] += v; }); }));
  return {up: up, dn: dn, max: Math.max(1e-9, ...up, ...dn)}; }
// the bars of it, inside a box w wide and h either side of the zero line at (x, y)
const bars = (b, x, y, w, h) => { const n = b.up.length, s = w / n, bw = s * .62; let o = "";
  b.up.forEach((u, i) => { const d = b.dn[i], bx = (x - w / 2 + i * s + (s - bw) / 2).toFixed(2);
    if (u) o += "<rect class='up' x='" + bx + "' y='" + (y - u / b.max * h).toFixed(2) + "' width='" + bw.toFixed(2) + "' height='" + (u / b.max * h).toFixed(2) + "'/>";
    if (d) o += "<rect class='dn' x='" + bx + "' y='" + y + "' width='" + bw.toFixed(2) + "' height='" + (d / b.max * h).toFixed(2) + "'/>"; });
  const fn = Math.min(n, P && P.fence != null ? P.fence : 2), fx = x - w / 2 + fn * s;
  if (fn > 0) o = "<rect class='near' x='" + (x - w / 2) + "' y='" + (y - h - 1) + "' width='" + (fn * s).toFixed(2) + "' height='" + (2 * h + 2) + "'/>" + o + "<line class='fence' x1='" + fx.toFixed(2) + "' x2='" + fx.toFixed(2) + "' y1='" + (y - h - 2) + "' y2='" + (y + h + 2) + "'/>";
  return o + "<line class='zero' x1='" + (x - w / 2 - 2) + "' x2='" + (x + w / 2 + 2) + "' y1='" + y + "' y2='" + y + "'/>"; };
const short = (x, u) => { const a = Math.abs(x), t = a >= 1e9 ? [1e9, "B"] : a >= 1e6 ? [1e6, "M"] : a >= 1e3 ? [1e3, "k"] : [1, ""], v = a / t[0]; return (u || "") + (v >= 100 || !t[1] ? Math.round(v) : v.toFixed(1)) + t[1]; };
const share = x => S.basis === "fin" ? (x.val ? 1 - x.valout / x.val : 1) : (x.n ? 1 - x.nout / x.n : 1), hshare = h => share(h);
const hby = () => S.basis === "fin" ? " Counted by the value held, so a large balance weighs more than a small one." : " Counted by number, each one weighing the same.";
const fby = () => " The dashed line is the time fence: before it nothing more can be bought, so a shortage there is a constraint; after it, it can still be acted on.";
const vby = () => S.basis === "fin" ? " Shown by value." : " Shown as a number of balances.";
// ---- measures: what an object can say, each defined once here and calculated one way. A measure has a kind — a share, a figure,
// a series — and a position on the object takes only its kind. The person chooses which is shown where; nobody defines one.
const MEAS = {
  mat_tol: {kind: "share", name: "Materials in tolerance", lines: ["materials", "in tolerance"], says: "how widespread a shortfall against policy is", get: l => share(health(l)),
    tip: () => "Materials in tolerance — the share of material balances, a material at a plant, whose projected stock stays within tolerance of its planned cover in every period of the horizon. One short period puts a balance outside." + hby()},
  per_tol: {kind: "share", name: "Periods in tolerance", lines: ["periods", "in tolerance"], says: "how much of the horizon it touches", get: l => share(health(l).per),
    tip: () => "Periods in tolerance — of every period of every material at every plant, the share in which projected stock stays within tolerance of its planned cover. It shows how much of the horizon a problem touches." + hby()},
  near_tol: {kind: "share", name: "Near-term periods in tolerance", lines: ["near term", "in tolerance"], says: "the periods inside the time fence only", get: l => share(health(l, {near: 1}).per),
    tip: () => "Near-term periods in tolerance — the same share taken only over the periods inside the time fence, where nothing more can be bought and a shortfall has to be lived with." + hby()},
  mat_stock: {kind: "share", name: "Materials without a stock-out", lines: ["materials", "no stock-out"], says: "never below zero, whatever the policy", get: l => share(health(l, {zero: 1})),
    tip: () => "Materials without a stock-out — the share of material balances that never fall below zero over the horizon. Below policy is a warning; below zero is when something cannot be made." + hby()},
  per_stock: {kind: "share", name: "Periods without a stock-out", lines: ["periods", "no stock-out"], says: "how much of the horizon has stock to make with", get: l => share(health(l, {zero: 1}).per),
    tip: () => "Periods without a stock-out — of every period of every material at every plant, the share in which there is stock to make with." + hby()},
  lost_cases: {kind: "figure", name: "Cases lost", word: "cases lost", says: "what cannot be made where a material runs out", get: l => short(lost(l).cases),
    tip: () => "Cases lost — what cannot be made, and so cannot be sold, because a material runs out. Where a balance falls below zero, the products that use the material are short in proportion; a product short of several is counted once."},
  revenue: {kind: "figure", name: "Revenue at risk", word: "revenue at risk", says: "the same loss at the plan's net sales", get: l => short(lost(l).sales, "$"),
    tip: () => "Revenue at risk — the net sales of what cannot be made because a material runs out, at the plan's own prices."},
  excess: {kind: "figure", name: "Excess working capital", word: "excess capital", says: "value held above planned cover", get: l => { const b = band(l, "exc", true); return short(b.up.reduce((a, x) => a + x, 0) / Math.max(1, b.up.length), "$"); },
    tip: () => "Excess working capital — the value of material held above its planned cover, on average over the plan's periods: money in stock that policy does not ask for."},
  value: {kind: "figure", name: "Inventory value", word: "inventory value", says: "the value of material held at the end of the plan", get: l => short(band(l, "value").up[D.periods.length - 1], "$"),
    tip: () => "Inventory value — the value of the material held at the end of the plan."},
  s_exc: {kind: "series", name: "Above and below policy", says: "over cover up, short of it down, each period", get: l => band(l, "exc"),
    tip: () => "Against policy over time — each period, what is held above planned cover (up) and what is short of it (down). The two are never netted: a surplus in one material does not cover a shortage in another." + fby() + vby()},
  s_short: {kind: "series", name: "Projected stock-outs", says: "what is below zero, each period", get: l => band(l, "short"),
    tip: () => "Projected stock-outs — each period, the material that is below zero: what there is not enough of to make the plan." + fby() + vby()},
  s_value: {kind: "series", name: "Inventory value", says: "the value held, each period", get: l => band(l, "value"),
    tip: () => "Inventory value over time — the value of the material held at the end of each period." + fby()}};
const SLOTS = {left: {kind: "share", def: "mat_tol"}, right: {kind: "share", def: "per_tol"}, head: {kind: "figure", def: "lost_cases"}, series: {kind: "series", def: "s_exc"}};
// a person's own choice of what each position shows: theirs alone, kept in the browser, the same across plans, versions and layers
let PICK = {}; try { PICK = JSON.parse(localStorage.getItem("pg-measures") || "{}") || {}; } catch (e){ PICK = {}; }
const shown = slot => { const k = PICK[slot]; return MEAS[k] && MEAS[k].kind === SLOTS[slot].kind ? k : SLOTS[slot].def; };
function pickMenu(slot){ return e => { e.preventDefault(); e.stopPropagation(); const cur = shown(slot), changed = Object.keys(SLOTS).some(k => shown(k) !== SLOTS[k].def);
  menu.innerHTML = "<p class='mh'>Show here</p>" + Object.keys(MEAS).filter(k => MEAS[k].kind === SLOTS[slot].kind).map(k => "<button type='button' data-meas='" + slot + ":" + k + "'" + (k === cur ? " class='cur'" : "") + ">" +
    esc(MEAS[k].name) + "<small>" + esc(MEAS[k].says) + "</small></button>").join("") + (changed ? "<button type='button' class='rs' data-meas='reset'>Restore defaults</button>" : "");
  menu.style.left = e.pageX + "px"; menu.style.top = e.pageY + "px"; menu.hidden = false; }; }
document.addEventListener("click", e => { const b = e.target.closest("[data-meas]"); if (!b) return;
  if (b.dataset.meas === "reset") PICK = {}; else { const a = b.dataset.meas.split(":"); if (a[1] === SLOTS[a[0]].def) delete PICK[a[0]]; else PICK[a[0]] = a[1]; }
  try { localStorage.setItem("pg-measures", JSON.stringify(PICK)); } catch (x){} draw(); });
// two charts side by side under the object's name: the balances sound throughout, and the periods in balance
function pie(g, n){ const lay = S.layer.balance || null; one(g, n, "left", n.x - 44, lay); one(g, n, "right", n.x + 44, lay);
  // between them, the headline: a figure
  const hm = MEAS[shown("head")], c = el("g", {class: "pie lost"}); c.appendChild(el("title", {}, hm.tip())); c.addEventListener("contextmenu", pickMenu("head"));
  c.appendChild(el("rect", {x: n.x - 28, y: n.y - 22, width: 56, height: 28, fill: "transparent"}));
  c.appendChild(el("text", {class: "pct", x: n.x, y: n.y - 9, "text-anchor": "middle"}, hm.get(lay)));
  c.appendChild(el("text", {class: "pctl", x: n.x, y: n.y - 1, "text-anchor": "middle"}, hm.word)); g.appendChild(c);
  // under them, the series, zero through the middle
  const sm = MEAS[shown("series")], t = el("g", {class: "band"}); t.innerHTML = "<title>" + esc(sm.tip()) + "</title><rect x='" + (n.x - 46) + "' y='" + (n.y + 31) + "' width='92' height='18' fill='transparent'/>" + bars(sm.get(lay), n.x, n.y + 40, 86, 8);
  t.addEventListener("contextmenu", pickMenu("series")); g.appendChild(t); }
function one(g, n, slot, cx, lay){ const ms = MEAS[shown(slot)], w = ms.get(lay), cy = n.y - 12, r = 13, c = el("g", {class: "pie"}); c.appendChild(el("title", {}, ms.tip())); c.addEventListener("contextmenu", pickMenu(slot));
  c.appendChild(el("circle", {class: "in", cx: cx, cy: cy, r: r}));
  if (w < .9995){ const a = 2 * Math.PI * (1 - w), o = w <= .0005 ? el("circle", {class: "out", cx: cx, cy: cy, r: r})
      : el("path", {class: "out", d: "M" + cx + "," + cy + "L" + cx + "," + (cy - r) + "A" + r + "," + r + " 0 " + (a > Math.PI ? 1 : 0) + " 1 " + (cx + r * Math.sin(a)).toFixed(2) + "," + (cy - r * Math.cos(a)).toFixed(2) + "Z"});
    o.appendChild(el("title", {}, "The part outside. Click to bring the balance forward and see what is outside."));
    o.addEventListener("click", e => { e.stopPropagation(); clearTimeout(clickT); G = null; S.big = n.key; S.sel = null; draw(); }); c.appendChild(o); }
  c.appendChild(el("text", {class: "pct", x: cx, y: cy + r + 12, "text-anchor": "middle"}, Math.round(w * 100) + "%")); c.appendChild(el("text", {class: "pctl", x: cx, y: cy + r + 18.5, "text-anchor": "middle"}, ms.lines[0])); c.appendChild(el("text", {class: "pctl", x: cx, y: cy + r + 24.5, "text-anchor": "middle"}, ms.lines[1]));
  g.appendChild(c); }
// brought forward: what is outside, largest value first — each a way in to that material
function healthPart(){ const h = health(S.layer.balance || null); const w = hshare(h), a = 2 * Math.PI * (1 - w), r = 10;
  const chart = "<svg class='hp' viewBox='-11 -11 22 22'><circle r='" + r + "' fill='#4d8a66'/>" + (w >= .9995 ? "" : w <= .0005 ? "<circle r='" + r + "' fill='#b5483f'/>" :
    "<path fill='#b5483f' d='M0,0L0," + -r + "A" + r + "," + r + " 0 " + (a > Math.PI ? 1 : 0) + " 1 " + (r * Math.sin(a)).toFixed(2) + "," + (-r * Math.cos(a)).toFixed(2) + "Z'/>") + "</svg>";
  const w2 = share(h.per), a2 = 2 * Math.PI * (1 - w2), chart2 = "<svg class='hp' viewBox='-11 -11 22 22'><circle r='" + r + "' fill='#4d8a66'/>" + (w2 >= .9995 ? "" : w2 <= .0005 ? "<circle r='" + r + "' fill='#b5483f'/>" :
    "<path fill='#b5483f' d='M0,0L0," + -r + "A" + r + "," + r + " 0 " + (a2 > Math.PI ? 1 : 0) + " 1 " + (r * Math.sin(a2)).toFixed(2) + "," + (-r * Math.cos(a2)).toFixed(2) + "Z'/>") + "</svg>";
  let s2 = "<p class='part'>Health</p><p class='line hl'>" + chart + "<b>" + Math.round(w * 100) + "%</b> <span>" + (S.basis === "fin" ? "of the value held is in balances sound throughout" : "of material balances sound throughout") + "</span></p><p class='line hl'>" + chart2 + "<b>" + Math.round(w2 * 100) + "%</b> <span>of periods in balance" + (S.basis === "fin" ? ", by the value held in each" : " · " + (h.per.n - h.per.nout) + " of " + h.per.n) + "</span></p><p class='line'><b>" + (h.n - h.nout) + " of " + h.n + "</b> <span>material balances within tolerance · " + Math.round((h.val ? 1 - h.valout / h.val : 1) * 100) + "% of the value held</span></p>";
  const l = lost(S.layer.balance || null);
  s2 += "<p class='line'><b>" + num(l.sales, "$") + "</b> <span>lost sales · " + num(l.cases) + " cases that cannot be made where a material runs out</span></p>";
  s2 += "<p class='line'><span>Against policy, period by period: above planned cover (up) and short of it (down), " + (S.basis === "fin" ? "by value" : "by number of balances") + "</span></p><svg class='bandbig' viewBox='0 0 300 70'><g class='band'>" + bars(band(S.layer.balance || null), 150, 32, 290, 28) + "</g><text x='" + (5 + Math.min(D.periods.length, P && P.fence != null ? P.fence : 2) * 290 / D.periods.length + 3) + "' y='7'>time fence</text><text x='5' y='68'>" + esc(D.periods[0]) + "</text><text x='295' y='68' text-anchor='end'>" + esc(D.periods[D.periods.length - 1]) + "</text></svg>";
  if (h.bad.length) s2 += "<table class='pick'><tbody>" + h.bad.slice(0, 12).map(x => "<tr data-focus='" + esc(x.m.key) + "'><td>" + esc(x.m.label) + " · " + esc(x.plant.replace(/ plant$/, "")) + "</td><td>" + x.out + " periods</td><td>" + num(x.val, "$") + "</td></tr>").join("") + "</tbody></table>" +
    (h.bad.length > 12 ? "<p class='line'><span>and " + (h.bad.length - 12) + " more</span></p>" : "");
  return s2; }
// choosing a member of a stack is choosing it for the business: every object whose stack is by the same dimension and has that
// member brings it forward too (Total, on all of them). The scope is the dimension the stacks declare, not a rule between two objects.
let CTX = {};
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
const el = (tag, attrs, text) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; return e; };
const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const tol = () => Math.max(0, parseFloat(tolIn.value) || 0) / 100;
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
  if (!m && S.basis === "phys" && S.view !== "var")      // quantities of different materials do not add, and a count of exceptions is a variance
    return {fig: M.filter(x => ser(x, key, "phys")).length + " materials", sub: "quantities do not add · open one, or read in money", out: 0, rs: null};
  if (!m && S.basis === "phys"){
    const n = M.filter(x => { const rs = rowsOf(ser(x, key, "phys")); return rs && rs.some(r => r.out); }).length;
    return {fig: n + " of " + M.filter(x => ser(x, key, "phys")).length, sub: "materials outside " + tolIn.value + "% · open one for its quantity", out: n, rs: null};
  }
  const rs = rowsOf(basisOf(key, m));
  if (!rs && m && S.layer[key] && S.basis === "phys") return {fig: "–", sub: "not made at " + S.layer[key], out: 0, rs: null};
  if (!rs) return {fig: "not valued", sub: "no money figure is held here", out: 0, rs: null};
  const o = over(key, rs), unit = S.basis === "fin" ? "$" : m.series[key].unit, u = S.basis === "fin" ? "" : " " + unit;
  const when = META[key].stock ? "at the last period" : "over " + rs.length + " periods";
  if (T() === "periods") return {fig: o.out + " of " + rs.length, sub: "periods outside " + tolIn.value + "%", out: o.out, rs: rs};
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
  D.nodes.forEach(o => { if (o.key === n.key || (S.big && o.ghost)) return; const q = spot(o.key), dy = q.y - p.y; if (dy > 70 * p.s || dy < -230 * p.s) return; const dx = q.x - p.x; if (dx > 0) r = Math.min(r, dx); else l = Math.min(l, -dx); });
  return l > r; }
function stack(g, n, m){ const L = fanLeft(n), sg = L ? -1 : 1; if (L) g.classList.add("fl"); const cur = S.layer[n.key] || null, back = [null].concat(STACK[n.key].members).filter(x => x !== cur).slice(0, 3), R = 78;
  const shape = () => n.kind === "assumption" ? el("rect", {x: n.x - 88, y: n.y - 31, width: 176, height: 62}) : n.kind === "flow" ? el("circle", {cx: n.x, cy: n.y, r: R}) : el("polygon", {points: hex(n.x, n.y, R + 8)});
  const out = lab => { if (n.pal){ return {fig: D.pallets[(lab && n.pals[lab]) || n.pal].says, sub: ""}; } if (n.live){ const x = lv(n, lab); return {fig: x.fig + " cases", sub: ""}; } if (n.store){ const x = store(n.store, lab); return {fig: x.peak > 0 ? x.fig + " pallets" : "nothing held", sub: ""}; } if (n.key === "opening"){ const c = curr(lab); return {fig: c.miss && lab ? "not loaded" : "as at " + c.as + " · refreshed " + c.ref, sub: ""}; } const keep = S.layer[n.key]; if (lab) S.layer[n.key] = lab; else delete S.layer[n.key]; let f; try { f = figure(n.key, m); } finally { if (keep) S.layer[n.key] = keep; else delete S.layer[n.key]; } return f; };
  const ex = n.kind === "assumption" ? 90 : 58, ey = n.kind === "assumption" ? -33 : -58;      // the upper right of the shape, where a fanned layer's edge shows
  back.slice().reverse().forEach((lab, ri) => { const slot = back.length - ri, c = shape(), f = out(lab), name = lab || "Total";
    // it comes to the front from where it stood fanned out
    const take = e => { e.stopPropagation(); clearTimeout(clickT); c._cur = [sg * slot * 15, -slot * 15]; setLayer(n.key, lab); draw(); };
    c.setAttribute("class", "shape lay lay" + slot); mv(c, "y" + n.key + (lab || "*"), [0, 0], LAY); c.addEventListener("click", take);
    c.appendChild(el("title", {}, "One of the parts this object is made up of. Click to bring it forward.")); g.appendChild(c);
    // its name is written on the layer itself, curved along its upper right just inside the edge — hidden behind the layer in
    // front while in line, read in the band that shows when fanned. (A shape that is not round: the name beside it, as before.)
    let t; const says = n.key === "balance" ? Math.round(hshare(health(lab)) * 100) + "%" : f.fig;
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
// the movement schedule with the proposed row: one material's movements, or every material's proposed purchases
function schedule(){
  below.hidden = !P; if (!P) return;
  const per = D.periods, m = mem(), th = "<th></th>" + per.map((p, i) => "<th class='" + (i < P.fence ? "fenced" : "") + "'>" + esc(p) + "</th>").join("");
  const cells = xs => xs.map((x, i) => "<td class='" + (i < P.fence ? "fenced" : "") + "'>" + (x ? num(x) : (x === 0 ? "" : "–")) + "</td>").join("");
  if (m && inP(m)){
    const pr = propose(m, P.fence, P.uplift), mv = m.moves, row = (l, xs, c) => "<tr class='" + (c || "") + "'><td>" + l + "</td>" + cells(xs) + "</tr>";
    below.innerHTML = "<h3>" + esc(m.label) + " — movements, " + esc(m.unit) + "</h3><table><thead><tr>" + th + "</tr></thead><tbody>" +
      row("Opening", mv.opening.map((x, i) => (x || 0) + (i ? pr.cum[i - 1] : 0))) + row("Consumption", mv.consumption.map(x => -(x || 0))) + row("Contracted receipts", mv.contracted) +
      row("Additional receipts", mv.additional) + row("Proposed " + (P.action.plain ? "receipts" : "purchases"), pr.q, "new") + row("at, $ a " + esc(m.unit), pr.q.map((x, i) => x ? pr.price[i] : null).map(x => x == null ? 0 : x)) + row("Closing", pr.close) + row("Cover planned for", mv.cover) + "</tbody></table>";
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
const BIG = {x: 500, y: 275, s: 2.5, q: 1, o: 1};
const carrier = l => D.links.find(c => c.key === l.on);
// immediate to the node brought forward: shares a connection with it; an assumption hung on a connection is immediate to the node that connection leaves
const nearL = l => { const ends = l.on ? [l.from, carrier(l).from] : [l.from, l.to]; return ends.indexOf(S.big) >= 0; };
const near = k => D.links.some(l => nearL(l) && (l.on ? [l.from, carrier(l).from] : [l.from, l.to]).indexOf(k) >= 0);
// a connection to a balance always ends at an apex of its hexagon: the one nearest the node it comes from
const home = k => { const n = at(k); return {x: n.x, y: n.y, s: 1}; };
function meet(k, p, o){ if (at(k).kind !== "balance") return p; let best = null;
  for (let i = 0; i < 6; i++){ const q = {x: p.x + 86 * p.s * Math.cos(Math.PI / 3 * i), y: p.y + 86 * p.s * Math.sin(Math.PI / 3 * i)}, d = Math.hypot(q.x - o.x, q.y - o.y); if (!best || d < best.d) best = {x: q.x, y: q.y, d: d}; }
  return best; }
const ends = (l, f) => { const a = f(l.from), z = f(l.to); return [meet(l.from, a, z), meet(l.to, z, a)]; };
// ---- the ribbon: the model runs on past the canvas; S.pan is the place along it at the middle. Within FOCAL of it a node
// is drawn as it is; beyond, it is gathered in towards the edge — smaller, fainter, narrowed a little as if turned away
// (q), nearer the middle line — and never jumps: every one of these falls away smoothly with the distance.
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
function spot(k){ const n = at(k); if (!S.big) return ribbon(n); if (k === S.big) return BIG;
  const b = at(S.big), dx = n.x - b.x, dy = n.y - b.y, t = 1 / Math.hypot(dx / 440, dy / 228); return {x: 500 + dx * t, y: 250 + dy * t, s: near(k) ? .75 : .5, q: 1, o: near(k) ? 1 : .5}; }
function draw(){
  if (!QUICK){ try { localStorage.setItem("pg-lens", JSON.stringify(S)); } catch (e) {}
    vkeep(); vmark(); }                          // while the ribbon follows the hand nothing is kept or rewritten: only the drawing moves
  const m = mem();
  crumb.hidden = !m && !(P && !G);
  crumb.innerHTML = (m ? "<b>" + esc(m.label) + "</b> · <a href='#' data-focus=''>every material</a>" : "") + (m && P && !G ? " · " : "") +
    (P && !G ? "<a href='#' data-reopen>" + (P.action.plain ? "the plan balanced" : "proposed purchases") + "</a> shown · <a href='#' data-unpropose>remove</a>" : "");
  schedule();
  document.getElementById("pg-tolbox").hidden = T() !== "periods";
  COL = colbox();
  const was = {}; svg.querySelectorAll("[data-k]").forEach(e => { was[e.dataset.k] = e._cur; });
  svg.replaceChildren(); svg.oncontextmenu = ask("*");
  svg.onclick = e => { if (e.target.closest("foreignObject")) return; clearTimeout(clickT); if (e.detail > 1 && S.big){ S.big = null; draw(); } else if (S.sel){ S.sel = null; draw(); } };
  const R = 78, carried = {}, dim = l => S.big ? (nearL(l) ? " near" : " back") : "";
  D.links.forEach(l => { if (!l.to || (S.big && gl(l))) return; const [a, z] = ends(l, spot), [a0, z0] = ends(l, home), o = S.big ? (nearL(l) ? 1 : .45) : Math.min(spot(l.from).ol, spot(l.to).ol);
    const k = "l" + D.links.indexOf(l);
    if (!l.key){ svg.appendChild(mv(el("line", {class: "link" + dim(l)}), k, [a.x, a.y, z.x, z.y, o], LINE)); return; }
    carried[l.key] = {a: a, z: z, a0: a0, z0: z0}; const g = el("g", {class: "n" + dim(l) + (S.sel === l.key ? " sel" : "")}); g.addEventListener("click", pick(l.key));
    g.appendChild(mv(el("line", {class: "link"}), k, [a.x, a.y, z.x, z.y, o], LINE));
    g.appendChild(mv(el("line", {class: "hit"}), k + "h", [a.x, a.y, z.x, z.y, o], LINE));
    if (!S.big) g.appendChild(el("text", {class: "via", x: (a.x + z.x) / 2 + 60 * Math.min(1, Math.abs(z.x - a.x) / 600), y: a.y - 9, "text-anchor": "middle", style: "opacity:" + o.toFixed(3) + ";font-size:" + (9.5 * Math.min(1.4, S.zoom || 1)).toFixed(1) + "px"}, l.label));
    else if (nearL(l)){ const f = l.to === S.big ? .58 : .42; g.appendChild(el("text", {class: "via", x: a.x + (z.x - a.x) * f, y: a.y + (z.y - a.y) * f - 8, "text-anchor": "middle"}, l.label)); }
    svg.appendChild(g); });
  D.links.forEach(l => { if (!l.on) return; const a = spot(l.from), c = carried[l.on], oo = S.big ? (nearL(l) ? 1 : .45) : Math.min(a.ol, spot(carrier(l).from).ol, spot(carrier(l).to).ol), t = (l.at - c.a0.x) / (c.z0.x - c.a0.x), x = c.a.x + (c.z.x - c.a.x) * t, y = c.a.y + (c.z.y - c.a.y) * t;
    const k = "l" + D.links.indexOf(l);
    svg.appendChild(mv(el("line", {class: "link" + dim(l)}), k, [a.x, a.y, x, y, oo], LINE)); svg.appendChild(mv(el("circle", {class: "dot" + dim(l), r: 3}), k + "d", [x, y, oo], DOT)); });
  D.nodes.slice().sort((a, b) => (a.key === S.big) - (b.key === S.big)).forEach(n => {
    if (S.big && n.ghost && n.key !== S.big) return; const p = spot(n.key), g = el("g", {class: "n k-" + n.kind + (S.big ? (n.key === S.big ? " big" : near(n.key) ? " near" : " back") : "") + (S.sel === n.key ? " sel" : "")});
    mv(g, "n" + n.key, [p.x, p.y, p.s, p.q, p.o], (e, v) => { e.setAttribute("transform", "translate(" + v[0].toFixed(1) + " " + v[1].toFixed(1) + ") scale(" + (v[2] * v[3]).toFixed(3) + " " + v[2].toFixed(3) + ") translate(" + -n.x + " " + -n.y + ")"); e.style.opacity = v[4].toFixed(3); });
    if (p.far) g.classList.add("far"); if (!S.big && p.o < .12) g.style.pointerEvents = "none"; if (n.ghost && !n.store && !n.pal && !n.live) g.classList.add("ghost");
    // a click opens the node, a double-click brings it forward; neither moves the ribbon
    g.addEventListener("click", e => { if (n.ghost){ e.stopPropagation(); if (OBJ[n.key] && e.detail > 1){ clearTimeout(clickT); G = null; S.big = S.big === n.key ? null : n.key; S.sel = null; draw(); } return; } pick(n.key)(e); });
    if (!n.ghost) g.addEventListener("contextmenu", ask(n.key)); g.appendChild(el("title", {}, ({flow: "A flow — what moves in each period: made, bought, sold or used.", balance: "A balance — what is held at the end of each period, the result of the flows into and out of it.", assumption: "Assumptions — the declared inputs the plan is calculated from.", review: "A review — the point in the cycle where inputs are brought together and agreed."})[n.kind]));
    const big = n.key === S.big;
    if (STACK[n.key] && !big) stack(g, n, m);          // brought forward, a stack does not fan: the arrows step through its layers
    if ((n.store || n.live) && !big){ const x = n.store ? store(n.store, S.layer[n.key] || null) : lv(n, S.layer[n.key] || null), q = el("g", {class: "pie"}); q.appendChild(el("title", {}, n.store ? STIP : (D.live[n.live] || {}).tip || ""));
      g.appendChild(n.kind === "flow" ? el("circle", {class: "shape", cx: n.x, cy: n.y, r: R}) : el("polygon", {class: "shape", points: hex(n.x, n.y, R + 8)}));
      g.appendChild(el("text", {class: "name", x: n.x, y: n.y - 34, "text-anchor": "middle"}, n.label));
      q.appendChild(el("rect", {x: n.x - 50, y: n.y - 24, width: 100, height: 70, fill: "transparent"}));
      q.appendChild(el("text", {class: "pct", x: n.x, y: n.y - 9, "text-anchor": "middle"}, x.fig)); q.appendChild(el("text", {class: "pctl", x: n.x, y: n.y - 1, "text-anchor": "middle"}, x.sub));
      if (x.peak > 0){ q.appendChild(el("text", {class: "pctl", x: n.x, y: n.y + 9, "text-anchor": "middle"}, n.store ? "space " + Math.round(x.full * 100) + "% full at most" : x.line));
        const t = el("g", {class: "band"}); t.innerHTML = bars({up: x.own, dn: x.own.map(() => 0), max: Math.max(1e-9, x.peak)}, n.x, n.y + 44, 86, 22).replace(/<rect class='near'[^>]*>|<line class='fence'[^>]*>/g, ""); q.appendChild(t); }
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
    } else if (big){ const w = 176, h = 110;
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
      const hl = n.key === "balance" && M.some(x => x.plants) ? health(S.layer.balance || null) : null;
      g.appendChild(el("text", {class: "name", x: n.x, y: n.y - 34, "text-anchor": "middle"}, n.label));
      if (hl) pie(g, n, hl);                        // the balance says its health and nothing else: the chart under its name
      else { if (f.out) g.appendChild(el("circle", {class: "mark", cx: n.x, cy: n.y - 50, r: 3}));
      g.appendChild(el("text", {class: "fig" + (f.fig.length > 9 ? " long" : ""), x: n.x, y: n.y - 2, "text-anchor": "middle"}, f.fig));
      g.appendChild(el("text", {class: "sub", x: n.x, y: n.y + 15, "text-anchor": "middle"}, f.rs ? f.sub : f.sub.split(" · ")[0]));
      if (f.rs) spark(g, f.rs, n.x - 42, n.y + 26, 84, 20); }
    }
    if (CTX[n.key]) g.classList.add("ctx");
    if (STACK[n.key]){ const fg = g.querySelector(".shape:not(.lay)"), cur = S.layer[n.key] || null; mv(fg, "y" + n.key + (cur || "*"), [0, 0], LAY);
      const all = [null].concat(STACK[n.key].members), at0 = all.indexOf(cur), name = cur || "Total", half = Math.max(...all.map(x => (x || "Total").length)) * 2.5 + 10;   // set by the longest name, so the arrows never move
      const c = el("g", {class: "cyc", transform: "translate(" + n.x + " " + (n.y + (big ? -68 : n.kind === "assumption" ? 22 : 59)) + ")" + (big ? " scale(.56)" : "")});
      c.appendChild(el("text", {class: "layer", x: 0, y: 2.2, "text-anchor": "middle"}, name));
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
      const tok = (side, kind, tip, act) => { const t = el("g", {class: "sync " + kind, transform: "translate(" + (n.x + side * sx) + " " + (n.y + sy) + ")" + (big ? " scale(.56)" : "")});
        t.appendChild(el("circle", {r: 7.2})); t.appendChild(el("path", {d: kind === "pull" ? "M0,-3.5V3.1M-2.7,.5L0,3.2L2.7,.5" : kind.indexOf("push") === 0 ? "M0,3.5V-3.1M-2.7,-.5L0,-3.2L2.7,-.5" : "M0,-3.7V.9"}));
        if (kind === "me") t.appendChild(el("circle", {class: "d", cy: 3.3, r: .95}));
        t.appendChild(el("title", {}, tip)); t.addEventListener("click", e => { e.stopPropagation(); clearTimeout(clickT); act(); msave(); draw(); }); g.appendChild(t); };
      const o = OBJ[n.key], fwd = () => { G = null; S.big = n.key; S.sel = null; };
      if (st.up) tok(-1, "pull", "Pull — the main plan holds newer content than you are working from. Click to take it.", () => { if (o.derived) fwd(); else if (st.mod){ ASK = "pull:" + n.key; fwd(); } else doPull(n.key); });
      // push stands on every object that is ours: solid when there is something changed here to promote, open and faint when there is not
      if (!o.derived && can(n.key)) st.mod ? tok(1, "push", "Push — this is changed in your plan and is yours to promote to the main plan.", () => promote(n.key))
        : tok(1, "push idle", "Push — this is yours to promote to the main plan; nothing is changed here yet.", fwd);
      else if (st.mod) tok(1, "me", "Changed here, and not yours to promote — it stays in your plan as a trial until its owner changes the main plan.", fwd);
      const ps = pstate(n.key); if (ps){ const b = pill(ps, n.x, n.y + (n.kind === "assumption" ? (big ? -55 : -31) : n.kind === "flow" ? -78 : n.kind === "review" ? (big ? -120 : -80) : -74.5), big ? .56 : 0, "middle"); b.appendChild(el("title", {}, ptip(n.key))); g.appendChild(b); } }
    svg.appendChild(g); });
  // what is overdue and has been carried out of view stays perceptible: a marker at that side, at its height; a click brings it back
  if (!S.big && COL){ let li = 0; D.nodes.forEach(n => { const ps = OBJ[n.key] && pstate(n.key); if (!ps || ps.tone !== "late") return; const p = spot(n.key); if (p.o > .4) return;
    const left = n.x < S.pan, y = left ? Math.max(p.y, COL.b + (34 + 22 * li++) * COL.per) : p.y;
    const b = pill(ps, left ? COL.l + 150 * COL.per : COL.rg - 150 * COL.per, y, 0, left ? "start" : "end", (left ? "‹ " : "") + n.label + " · ", left ? "" : " ›");
    b.classList.add("beacon"); b.appendChild(el("title", {}, ptip(n.key) + " It has been carried out of view; click to bring it back.")); b.addEventListener("click", e => { e.stopPropagation(); S.pan = n.x; draw(); }); svg.appendChild(b); }); }
  if (S.big){ const n = at(S.big), w = n.kind === "assumption" ? 410 : 252, h = n.kind === "assumption" ? 250 : 300, fo = el("foreignObject", {class: "pg-fo", x: BIG.x - w / 2, y: BIG.y - h / 2, width: w, height: h});
    const box = document.createElement("div"); box.className = "pg-in"; const keep = S.focus; S.focus = null; fill(box, S.big); S.focus = keep;
    box.querySelectorAll("tr[data-focus]").forEach(r => { if (r.dataset.focus === S.focus) r.classList.add("on"); });
    const acts = D.actions.filter(a => a.on.indexOf(S.big) >= 0), h3 = box.querySelector("h3"), part = t => "<p class='part'>" + t + "</p>";
    if (META[S.big] && h3){ const f = figure(S.big, mem()); let c = "<p class='fig'>" + esc(f.fig) + " <span>" + esc(f.rs ? f.sub : f.sub.split(" · ")[0]) + "</span></p>" + (f.rs ? sparkHTML(f.rs) : "");
      if (n.kind === "balance"){ const short = M.map(x => x.moves.closing.filter((v, i) => (v || 0) < (x.moves.cover[i] || 0) - 1e-6).length), gaps = short.reduce((t, x) => t + x, 0);
        c += "<p class='line'><b>" + gaps + "</b> gaps <span>periods closing below cover, on " + short.filter(x => x).length + " of " + M.length + " materials</span></p>"; }
      h3.insertAdjacentHTML("afterend", (acts.length ? part("Context") : "") + c); }
    if (acts.length){ const ms = P ? M.filter(inP) : [], prs = ms.map(x => [x, propose(x, P.fence, P.uplift)]);
      const filled = prs.reduce((t, r) => t + r[1].q.filter(x => x > 0).length, 0), tv = prs.reduce((t, r) => t + r[1].value, 0), left = prs.reduce((t, r) => t + r[1].close.filter((c, i) => c < (r[0].moves.cover[i] || 0) - 1e-6).length, 0);
      box.insertAdjacentHTML("beforeend", part("Actions") + "<div class='acts'>" + acts.map(a => "<button type='button' data-act='" + esc(a.key) + "' class='" + (P && P.action.key === a.key ? "on" : "") + "'>" + esc(a.label) + "</button>").join("") + "</div>" + part("Outcomes") +
        (P ? "<p class='line'><b>" + filled + "</b> gaps filled, <b>" + num(tv, "$") + "</b> <span>on " + ms.length + " of " + M.length + " materials</span></p>" + (left ? "<p class='line'><b>" + left + "</b> left open <span>inside the time fence</span></p>" : "") +
          "<p class='line'><span>shown, not placed · <a href='#' data-unpropose>remove</a></span></p>" : "<p class='line'><span>nothing proposed yet</span></p>")); }
    box.insertAdjacentHTML("beforeend", (S.big === "balance" && M.some(x => x.plants) ? healthPart() : "") + (OBJ[S.big] ? procPart(S.big) : "") + content(S.big));
    // no scroll bar in the shape: where there is more below, the foot fades out under a small mark
    box.insertAdjacentHTML("beforeend", "<div class='more'>⌄</div>");
    const foot = () => box.classList.toggle("end", box.scrollTop + box.clientHeight >= box.scrollHeight - box.querySelector(".more").offsetHeight - 2);
    box.addEventListener("scroll", foot); setTimeout(foot, 0);
    fo.appendChild(box); svg.appendChild(fo); }
  if (QUICK) gliding++; else glide(was);
  panel();
}
function panel(){
  const k = S.sel;
  side.hidden = !k && !G && !PR; place();
  if (PR){ side.innerHTML = promo(); return; }
  if (G){ side.innerHTML = guide(); return; }
  if (!k) return;
  setTimeout(() => { const h3 = side.querySelector("h3"); if (h3 && !side.querySelector(".pg-x")) h3.insertAdjacentHTML("beforebegin", "<button class='pg-x' type='button' data-close title='close'>×</button>"); }, 0);
  fill(side, k);
}
// what a node holds, written into a box: its dialog, or — the node brought forward — the shape itself
function fill(box, k){
  if (at(k) && at(k).ghost){ const o = OBJ[k]; let h = "<h3>" + esc((o && o.review && o.label) || at(k).label) + "</h3>";
    if (o && o.review){ const rd = ready(k); h += (o.meet ? "<p class='fig'>" + esc(meets(k)) + " <span>when it meets</span></p><p class='line'><span>One process: a pack is prepared, the meeting works from it, and its outcomes are recorded. Demand feeds the rest of the plan as it stands, whether or not the review has met.</span></p><p class='line'><b>Pack</b> <span>" + rd[0] + " of " + rd[1] + " inputs ready</span></p>" : "<p class='fig'>" + rd[0] + " of " + rd[1] + " <span>inputs ready</span></p>") + "<table><tbody>" +
      o.deps.map(d => { const s = pstate(d); return "<tr><td>" + esc(OBJ[d].label) + "</td><td>" + (s ? esc(s.says) + " · " + esc(s.text) : "calculated") + "</td></tr>"; }).join("") + "</tbody></table>" + (o.meet ? "<p class='line'><b>Meeting</b> <span>" + esc(meets(k)) + "</span></p><p class='line'><b>Outcomes</b> <span>none yet — the review has not met</span></p>" : ""); }
    else if (at(k).pal){ const pl = D.pallets[palOf(at(k))]; h += "<p class='line'><span>" + esc(pl.intro || "What a pallet of each item holds, and the storage class it is kept in — from the material master. It is what turns cases and tonnes into pallets.") + "</span></p><table><tbody>" +
      pl.rows.map(r => "<tr>" + r.map(c => "<td>" + esc(c) + "</td>").join("") + "</tr>").join("") + "</tbody></table>" + (pl.more ? "<p class='line'><span>" + esc(pl.more) + "</span></p>" : ""); }
    else if (at(k).live){ const L = (D.live || {})[at(k).live], x = lv(at(k), S.layer[k] || null); h += "<p class='fig'>" + esc(x.fig) + " <span>" + esc(x.sub) + "</span></p><p class='line'><span>" + esc(x.line) + (x.line ? ". " : "") + esc(L ? L.says : "") + "</span></p>" +
      (L && L.members.length > 1 ? "<table><tbody>" + L.members.map(mb => "<tr><td>" + esc(mb) + "</td><td>" + esc(L.by[mb].fig) + "</td><td>" + esc(L.by[mb].line) + "</td></tr>").join("") + "</tbody></table>" : ""); }
    else if (at(k).store){ const x = store(at(k).store, S.layer[k] || null); h += "<p class='fig'>" + esc(x.fig) + " <span>" + esc(x.sub) + "</span></p><p class='line'><span>" + (x.peak > 0 ? "The space is " + Math.round(x.full * 100) + "% full at its fullest. Raw materials reach " + short(x.raw) + " pallets and finished goods " + short(x.fin) + ", not necessarily in the same period." : "Space is declared for this class and nothing is planned into it.") + " Read from the plan's storage load, summed over the sites.</span></p>"; }
    else h += "<p class='line'><span>Illustrative on this graph: it holds no figures yet.</span></p>";
    box.innerHTML = h; return; }
  const m = mem();
  const isA = !META[k];
  const label = isA ? M[0].assumptions[k].label : META[k].label;
  if (!m){                                   // every material: the node's members, each one a way in
    let h = "<h3>" + esc(label) + "</h3><p class='what'>" + (isA ? "Held for each key raw material. Choose one to follow it through the graph." : esc(META[k].what) + " Choose one to follow it through the graph.") + "</p>";
    h += "<table class='pick'><thead><tr><th>Material</th>" + (isA ? "<th></th>" : "<th>" + ({req: "Requirements", plan: "Plan", var: "Variance"})[S.view] + "</th><th>Periods outside</th>") + "</tr></thead><tbody>" +
      M.map(x => { if (isA) return "<tr data-focus='" + esc(x.key) + "'><td>" + esc(x.label) + "</td><td>" + esc(x.assumptions[k].says || "") + "</td></tr>";
        const keep = S.temporal; S.temporal = "total"; const f = figure(k, x); S.temporal = keep;
        return "<tr data-focus='" + esc(x.key) + "' class='" + (f.out ? "out" : "") + "'><td>" + esc(x.label) + "</td><td>" + esc(f.fig) + "</td><td>" + (f.rs ? f.out + " of " + f.rs.length : "–") + "</td></tr>"; }).join("") + "</tbody>";
    if (!isA && S.basis === "fin"){ const f = figure(k, null); h += "<tfoot><tr><td>Every material</td><td>" + esc(f.fig) + "</td><td>" + (f.rs ? f.out + " of " + f.rs.length : "–") + "</td></tr></tfoot>"; }
    box.innerHTML = h + "</table>";
    return;
  }
  if (isA){
    const a = m.assumptions[k];
    box.innerHTML = "<h3>" + esc(a.label) + "</h3><p class='what'>" + esc(m.label) + " — " + esc(a.what) + "</p><table><tbody>" +
      a.rows.map(r => "<tr><td>" + esc(r[0]) + "</td><td>" + esc(r[1]) + "</td></tr>").join("") + "</tbody></table>" +
      (a.more ? "<p class='what' style='margin-top:.5rem'>" + esc(a.more) + "</p>" : "") + "";
    return;
  }
  const s = m.series[k], rs = rowsOf(ser(m, k, S.basis)), unit = S.basis === "fin" ? "$" : s.unit;
  let h = "<h3>" + esc(s.label) + "</h3><p class='what'>" + esc(m.label) + " — " + esc(s.what) + "</p>";
  if (!rs){ box.innerHTML = h + "<p class='what'>No money figure is held here; choose Physical.</p>"; return; }
  const o = over(k, rs), p = E() === "pct";
  h += "<table><thead><tr><th>Period</th><th>Requirements</th><th>Plan</th><th>Variance" + (p ? " %" : "") + "</th></tr></thead><tbody>" +
    rs.map(r => "<tr class='" + (r.out ? "out" : "") + "'><td>" + esc(r.p) + "</td><td>" + num(r.req, unit) + "</td><td>" + num(r.plan, unit) + "</td><td>" +
      (p ? pct(r.req ? r.v / Math.abs(r.req) : null) : num(r.v, unit)) + "</td></tr>").join("") +
    "</tbody><tfoot><tr><td>" + (s.stock ? "Last period" : "Total") + "</td><td>" + num(o.req, unit) + "</td><td>" + num(o.plan, unit) + "</td><td>" +
      (p ? pct(o.req ? o.v / Math.abs(o.req) : null) : num(o.v, unit)) + "</td></tr></tfoot></table>" +
    "<p class='what' style='margin-top:.5rem'>" + (S.basis === "fin" ? "in dollars" : "in " + esc(s.unit)) + " · " + o.out + " of " + rs.length + " periods outside " + esc(tolIn.value) + "% (●)</p>" +
    "";
  box.innerHTML = h;
}
document.addEventListener("click", e => {
  if (P && e.target.closest("[data-choose]")){ e.preventDefault(); P.set = {}; M.forEach(m => { P.set[m.key] = true; }); draw(); return; }
  if (P && e.target.closest("[data-all]")){ e.preventDefault(); P.set = null; draw(); return; }
  const tg = e.target.closest("[data-toggle]");
  if (P && P.set && tg){ P.set[tg.dataset.toggle] = !P.set[tg.dataset.toggle]; if (S.focus && !P.set[S.focus]) S.focus = null; draw(); return; }
  if (e.target.closest("[data-reopen]")){ e.preventDefault(); G = {action: P.action}; S.sel = null; draw(); return; }
  if (e.target.closest("[data-unpropose]")){ e.preventDefault(); P = null; G = null; draw(); return; }
});
document.addEventListener("click", e => { if (e.target.closest("[data-close]")){ S.sel = null; draw(); return; }
  const t = e.target.closest("[data-focus]"); if (!t) return; e.preventDefault(); S.focus = t.dataset.focus || null; draw(); });
tolIn.addEventListener("input", draw);
// ---- moving the ribbon: a sideways scroll, shift and the wheel, a drag on an empty part of the canvas, the arrows
(function(){ const cv = document.getElementById("pg-canvas"); let raf = 0, drag = null, dragged = false;
  const mk = document.getElementById("pg-mark");
  const inMark = e => { const r = mk.getBoundingClientRect(); return e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom; };
  // while the ribbon is being moved nothing fans out: passing over an object is not interest in it
  let mt = 0; const moving = () => { svg.classList.add("moving"); clearTimeout(mt); mt = setTimeout(() => svg.classList.remove("moving"), 250); };
  const to = (x, smooth) => { x = Math.max(PMIN, Math.min(PMAX, x)); if (x === S.pan) return; S.pan = x; moving();
    if (smooth){ draw(); return; } if (!raf) raf = requestAnimationFrame(() => { raf = 0; QUICK = true; try { draw(); } finally { QUICK = false; } }); };
  // the wheel over the canvas zooms, about the middle (a pinch on a trackpad too); sideways, or with shift, it moves the ribbon
  const zoom = (z, smooth) => { z = Math.max(.5, Math.min(2.2, z)); if (z === S.zoom) return; S.zoom = z; moving();
    if (smooth){ draw(); return; } if (!raf) raf = requestAnimationFrame(() => { raf = 0; QUICK = true; try { draw(); } finally { QUICK = false; } }); };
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
        inMark(e) || (e.target.closest && e.target.closest(".pg-crumb")))) v = 0;
    edge = Math.sign(v) * v * v * 8; if (edge && !loop) loop = requestAnimationFrame(tick); });
  cv.addEventListener("mouseleave", () => { edge = 0; });
  document.addEventListener("click", e => { if (dragged){ dragged = false; e.stopPropagation(); e.preventDefault(); } }, true);   // the end of a drag is not a click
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
fit();
draw();
})();
</script>{% endif %}"""


def _f(x) -> float | None:
    return None if x is None else float(x)


def _g(x, d: int = 2) -> str:
    return "–" if x is None else f"{float(x):,.{d}f}".rstrip("0").rstrip(".") if d else f"{float(x):,.0f}"


def _data(version: str, material: str, plant: str) -> dict | None:
    stock = q("select * from plan.material_stock where version_id = ? and input_code = ? and plant_code = ? order by period", version, material, plant)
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
    usage = {r["period"]: r["value"] for r in q("select period, value from plan.assumption_in_force where version_id = ? and assumption_code = ?", version, f"USAGE_{plant}")}
    bom = q("""select b.parent_material, coalesce(m.material_name, b.parent_material) AS label, b.quantity_per_case, b.uom
               from dims.ref_bom b left join dims.dim_material m on m.material_code = b.parent_material
               where b.component_material = ? and b.plant_code = ? order by b.quantity_per_case desc, 2""", material, plant)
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
                             ["Opening value", f"${_g(first['opening_value'], 0)}"], ["Periods of requirement held", _g(key.get("opening_periods"))]]},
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


def register(bp, page, who_fn, ctx_fn, busy, session, roles) -> None:
    @bp.get("/graph")
    def graph():
        try:
            version = ctx_fn().get("version") or reads.default_version()
            v = reads.version(version) if version else None
            plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
            pairs = q("""select distinct s.input_code, s.plant_code, coalesce(m.material_name, s.input_code) AS label
                         from plan.material_stock s left join dims.dim_input_material m on m.material_code = s.input_code
                         where s.version_id = ? order by 3, 2""", version) if version else []
            # every key raw material at its plant is sent; which one is followed is chosen in the graph, not above it
            members, by_material = [], {}
            for p in pairs:                               # one stock position a material across the network (plants not told apart)
                m = _data(version, p["input_code"], p["plant_code"])
                if m:
                    by_material.setdefault((p["input_code"], p["label"]), []).append((plants.get(p["plant_code"], p["plant_code"]), m))
            for (code, label), parts in by_material.items():
                # the layers of the stack: production by plant, as held — the pooled member is their total
                members.append({"key": code, "label": label, **_pooled(parts), "plants": [{"label": pl, "production": {"phys": d["series"]["production"]["phys"], "fin": None},
                                            "balance": {"phys": d["series"]["balance"]["phys"], "fin": d["series"]["balance"]["fin"]}, "moves": d["moves"], "parents": d["parents"]} for pl, d in parts]})
            cpi = {r["period"]: float(r["value"] or 0) for r in q("select period, value from plan.assumption_in_force where version_id = ? and assumption_code = 'CPI'", version)}
            # what each plant is planned to make, product by product, in cases and at the plan's net sales a case: what a material
            # running out puts at risk. Net sales a case is the finance plan's, by period; the product's average where a period has none.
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
            # storage: pallets of materials and of finished goods by class and period, and the working space, summed over the sites
            storage = {"classes": ["ambient", "chilled", "frozen"], "raw": {}, "fin": {}, "cap": {}}
            if members:
                pers = members[0]["periods"]
                for c in storage["classes"]:
                    for kk in ("raw", "fin", "cap"):
                        storage[kk][c] = [0.0] * len(pers)
                for r in q("select storage_class, period, sum(greatest(coalesce(input_pallets, 0), 0)) i, sum(greatest(coalesce(finished_pallets, 0), 0)) f, sum(coalesce(working_pallets, 0)) w from plan.storage_load where version_id = ? group by 1, 2", version):
                    if r["period"] in pers and r["storage_class"] in storage["raw"]:
                        i = pers.index(r["period"])
                        storage["raw"][r["storage_class"]][i] = round(float(r["i"] or 0), 1); storage["fin"][r["storage_class"]][i] = round(float(r["f"] or 0), 1); storage["cap"][r["storage_class"]][i] = round(float(r["w"] or 0), 1)
            # what a pallet holds, item by item, from the master's storage attributes
            rs = q("""select a.item_kind, coalesce(m.material_name, im.material_name, a.item_code) AS label, a.storage_class, a.units_per_pallet, a.unit
                      from dims.ref_storage_attribute a left join dims.dim_material m on m.material_code = a.item_code
                      left join dims.dim_input_material im on im.material_code = a.item_code order by case when a.item_kind = 'input' then 0 else 1 end, 2""")
            nin = sum(1 for r in rs if r["item_kind"] == "input")
            pallets = {"all": {"says": f"{len(rs) - nin} products · {nin} materials" if rs else "none declared",
                               "rows": [[r["label"], f"{_g(r['units_per_pallet'], 0)} {(r['unit'] or '').split(' — ')[0]}", r["storage_class"] or ""] for r in rs[:16]],
                               "more": f"and {len(rs) - 16} more" if len(rs) > 16 else ""}}
            # distribution: the inventory plan at the centres and the plants, by period, and what it is solved from
            live = {}
            pers = members[0]["periods"] if members else []
            if pers:
                def sh(x):
                    return f"{x / 1e6:.1f}M" if abs(x) >= 1e6 else f"{x / 1e3:.1f}k" if abs(x) >= 1e4 else _g(x, 0)
                dcn = lambda nm: nm.split(" DC")[0]
                kind = {r["node_code"]: r["node_kind"] for r in q("select node_code, node_kind from dims.dim_node")}
                acc = {}                                  # (kind is plant, label) → {closing, receipt, demand: by period; weeks}
                for r in q("select node_code, period, sum(closing) c, sum(receipt) r, sum(demand) d, max(weeks) w from plan.inventory_flow where version_id = ? group by 1, 2", version):
                    if r["period"] not in pers:
                        continue
                    isp = kind.get(r["node_code"]) == "plant"
                    nm = plants.get(r["node_code"], r["node_code"])
                    for grp, lab in ((isp, ""), (isp, nm if isp else dcn(nm)), ("all", ""), ("all", "Central" if isp else dcn(nm))):
                        e = acc.setdefault((grp, lab), {k: [0.0] * len(pers) for k in ("c", "r", "d", "w")})
                        i = pers.index(r["period"])
                        e["c"][i] += float(r["c"] or 0); e["r"][i] += float(r["r"] or 0); e["d"][i] += 0.0 if (grp == "all" and lab == "" and isp) else float(r["d"] or 0); e["w"][i] = max(e["w"][i], float(r["w"] or 0))
                def held(e):
                    a, wk = sum(e["c"]) / len(pers), (sum(e["d"]) / sum(e["w"])) if sum(e["w"]) else 0
                    return {"s": [round(x) for x in e["c"]], "fig": sh(a), "line": f"{a / wk * 7:.1f} days of demand" if wk else ""}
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
                    ("replen", False, moved, "distribution centre", "cases a period, on average",
                     "Replenishment — what the plants send the distribution centres in each period to bring each centre back to the stock it should hold. It is the demand the plants see.",
                     "Each week a centre pulls what restores its stock policy, from the plant its sourcing rule names, sent the transit time earlier. Read from the plan's inventory plan, in cases."),
                    ("plant_goods", True, held, "plant", "cases held at period end",
                     "Finished goods — the stock held at the plants at the end of each period, and how many days of demand that covers. What it takes to restore it is what production is asked to make.",
                     "A plant's demand is what the centres draw from it; it holds its own safety stock on the same service levels. Read from the plan's inventory plan, in cases.")):
                    by = {lab: fn(e) for (p_, lab), e in acc.items() if p_ == isp}
                    if by:
                        live[key] = {"dim": dim, "members": sorted((k for k in by if k), key=lambda k: (k != "Central", k.endswith(" plant"), k)), "sub": sub, "tip": tip, "says": says, "by": by}
            if pers:
                lay = {}
                for r in q("select layer_no, period, sum(cases) c from plan.demand_stack where version_id = ? group by 1, 2", version):
                    if r["period"] in pers:
                        for k in (r["layer_no"], 0):
                            lay.setdefault(k, [0.0] * len(pers))[pers.index(r["period"])] += float(r["c"] or 0)
                for key, no, tip, says in (
                    ("baseline", 1, "Statistical baseline — the demand the history alone would predict, before anyone has added what they know. Everything else in demand is an addition to it or a correction of it.",
                     "Fitted from what has shipped, product by delivery point. Read from the plan's demand layers, in cases."),
                    ("promos", 6, "Trade promotions — the cases the planned promotions add to the baseline, in the periods they run. It is what trade marketing is answerable for in the demand.",
                     "The uplift of each planned promotion, over the baseline it runs on. Read from the plan's demand layers, in cases."),
                    ("demand", 0, "Demand — what customers are expected to take in each period: the baseline with everything the business has added to it. It is what the rest of the plan is worked out from.",
                     "The total of the plan's demand layers, in cases, before any limit of supply.")):
                    if no in lay:
                        e = lay[no]
                        live[key] = {"dim": "", "members": [], "sub": "cases a period, on average", "tip": tip, "says": says,
                                     "by": {"": {"s": [round(x) for x in e], "fig": sh(sum(e) / len(pers)), "line": f"{sh(sum(e))} over the plan"}}}
            def lst(says, intro, rows):
                return {"says": says, "intro": intro, "rows": rows[:16], "more": f"and {len(rows) - 16} more" if len(rows) > 16 else ""}
            dcl = lambda c: plants.get(c, c).split(" DC")[0]
            cls = {r["service_class"]: r["n"] for r in q("select service_class, count(*) n from plan.service_class where version_id = ? group by 1", version)}
            sl = q("select service_class, fill_rate, says from dims.ref_service_level order by 1")
            pallets["service"] = lst(" · ".join(f"{r['service_class']} {float(r['fill_rate']):.0%}" for r in sl) or "none declared",
                "The share of demand each class of product is stocked to be met from the shelf — the one declared figure the stock policy is worked out from, at the centres and at the plants. A product's class comes from its share of the plan's cases; how variable it is does not enter.",
                [[f"Class {r['service_class']}", f"{float(r['fill_rate']):.0%}", (r["says"] or "").replace("materials", "products"), f"{cls.get(r['service_class'], 0)} products"] for r in sl])
            sv = q("select node_code, count(*) n, min(transit_days) a, max(transit_days) b from dims.ref_serving_node group by 1 order by 1")
            pallets["serving"] = lst(f"{sum(r['n'] for r in sv)} delivery points · {len(sv)} centres" if sv else "none declared",
                "Which distribution centre delivers to each customer delivery point. It is what turns the demand plan into demand on each centre; no customer is served direct from a plant.",
                [[dcl(r["node_code"]), f"{r['n']} delivery points", f"{r['a']} days away" if r["a"] == r["b"] else f"{r['a']} to {r['b']} days away"] for r in sv])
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
            d = {"live": live, "pallets": pallets, "storage": storage, "products": products, "cpi": [cpi.get(x, 0.0) for x in members[0]["periods"]] if members else [], "periods": members[0]["periods"], "nodes": NODES, "links": LINKS, "actions": ACTIONS, "members": members} if members else None
            return page(PAGE, title="Planning graph", active="graph", width="none", d=d, me=who_fn(),
                        plan_code=(v or {}).get("plan_code") or version or "no plan")
        except Busy as e:
            return busy("Planning graph", e)
