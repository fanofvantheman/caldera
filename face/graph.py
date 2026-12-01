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
    {"key": "bom", "kind": "assumption", "label": "Bill of materials", "x": 380, "y": 430},
    {"key": "opening", "kind": "assumption", "label": "Opening balance", "x": 640, "y": 70},
    {"key": "material_assumptions", "kind": "assumption", "label": "Material assumptions", "x": 880, "y": 80},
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
.pg-guide .step{font-size:.7rem;letter-spacing:.07em;text-transform:uppercase;color:var(--muted)}
.pg-guide p{font-size:.88rem;margin:.5rem 0}.pg-guide label{display:block;font-size:.88rem;margin:.35rem 0}
.pg-guide input[type=number]{width:3.6rem;text-align:right;font:inherit;padding:.2rem .35rem;border:1px solid var(--rule);border-radius:6px}
.pg-guide select{font:inherit;font-size:.85rem;padding:.2rem .35rem;border:1px solid var(--rule);border-radius:6px;max-width:100%}
.pg-guide .go{margin-top:.9rem;display:flex;gap:.5rem}
.pg-guide .go button{font:inherit;font-size:.85rem;padding:.35rem .8rem;border-radius:var(--radius-s);border:1px solid var(--ink);background:var(--panel);color:var(--ink);cursor:pointer}
.pg-guide .go button.main{background:var(--ink);color:var(--paper)}
.pg-wrap.alone{grid-template-columns:1fr}
.pg-x{float:right;border:0;background:none;font-size:1.1rem;line-height:1;color:var(--muted);cursor:pointer}
.pg-bar{display:flex;flex-wrap:wrap;gap:.6rem 1.4rem;align-items:flex-end;margin:.6rem 0 1rem}
.pg-bar label{display:block;font-size:.7rem;letter-spacing:.07em;text-transform:uppercase;color:var(--muted);margin-bottom:.25rem}
.pg-seg{display:inline-flex;border:1px solid var(--rule);border-radius:var(--radius-s);overflow:hidden;background:var(--panel)}
.pg-seg button{border:0;background:none;padding:.32rem .7rem;font:inherit;font-size:.82rem;color:var(--muted);cursor:pointer;border-left:1px solid var(--rule)}
.pg-seg button:first-child{border-left:0}.pg-seg button.on{background:var(--ink);color:var(--paper)}
.pg-seg button[disabled]{cursor:default;opacity:.55}
.pg-bar select,.pg-bar input{font:inherit;font-size:.85rem;padding:.3rem .45rem;border:1px solid var(--rule);border-radius:var(--radius-s);background:var(--panel);color:var(--ink)}
.pg-bar input{width:3.6rem;text-align:right}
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
.pg .back.link,.pg .back .link,.pg .back.dot{opacity:.45}.pg .n.back{opacity:.5}.pg .n.back:hover{opacity:.85}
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
.pg-crumb{padding:.6rem .9rem;border-bottom:1px solid var(--rule);font-size:.85rem;color:var(--muted)}.pg-crumb b{color:var(--ink)}
.pg-side table.pick td:first-child{white-space:normal}.pg-side table.pick tbody tr{cursor:pointer}.pg-side table.pick tbody tr:hover td{background:var(--hover)}
.pg-key{display:flex;gap:1.2rem;font-size:.75rem;color:var(--muted);padding:.5rem .9rem;border-top:1px solid var(--rule)}
.pg-key svg{width:14px;height:14px;display:inline-block;vertical-align:-2px;margin-right:.3rem}
</style>
{% if not d %}<p class="lede">No key raw material stands on this plan yet.</p>{% else %}
<div class="pg-bar">
  <div><div class="pg-seg" title="Perspective" data-lens="view"><button data-v="req" type="button">Requirements</button><button data-v="plan" type="button">Plan</button><button data-v="var" type="button">Variance</button></div></div>
  <div><div class="pg-seg" title="Measurement basis" data-lens="basis"><button data-v="phys" type="button">Physical</button><button data-v="fin" type="button">Financial</button></div></div>
  <div><div class="pg-seg" title="Expression" data-lens="expr"><button data-v="value" type="button">Value</button><button data-v="pct" type="button">%</button></div></div>
  <div><div class="pg-seg" title="Temporal" data-lens="temporal"><button data-v="total" type="button">Total</button><button data-v="periods" type="button">Periods outside</button></div></div>
  <div class="pg-tol" id="pg-tolbox" hidden><input id="pg-tol" type="number" min="0" step="1" value="5" title="Tolerance"> %</div>
</div>
<div class="pg-wrap pg" id="pg-wrap">
  <div class="pg-canvas"><div class="pg-crumb" id="pg-crumb" hidden></div><svg id="pg-svg" viewBox="0 0 1000 500" role="img" aria-label="the planning graph"></svg></div>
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
let S = {view: "var", basis: "phys", expr: "value", temporal: "total", sel: null, focus: null};
try { Object.assign(S, JSON.parse(localStorage.getItem("pg-lens") || "null") || {}); } catch (e) {}
if (S.sel && !META[S.sel] && !M[0].assumptions[S.sel]) S.sel = null;
S.sel = null; S.big = null;                    // the graph opens with nothing open and nothing brought forward
const below = document.getElementById("pg-below"), menu = document.getElementById("pg-menu");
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
const inP = m => P && (P.scope === null ? (!P.set || !!P.set[m.key]) : P.scope === m.key);
// a node's series for a material under a basis, with the proposal shown laid over it
function ser(m, key, basis){
  const b = m.series[key][basis];
  if (!b || !inP(m) || key !== "balance") return b;
  const pr = propose(m, P.fence, P.uplift), fin = basis === "fin";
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
  if (!m && S.basis === "phys"){
    const n = M.filter(x => { const rs = rowsOf(ser(x, key, "phys")); return rs && rs.some(r => r.out); }).length;
    return {fig: n + " of " + M.length, sub: "materials outside " + tolIn.value + "% · open one for its quantity", out: n, rs: null};
  }
  const rs = rowsOf(basisOf(key, m));
  if (!rs) return {fig: "not valued", sub: "no money figure is held here", out: 0, rs: null};
  const o = over(key, rs), unit = S.basis === "fin" ? "$" : m.series[key].unit, u = S.basis === "fin" ? "" : " " + unit;
  const when = META[key].stock ? "at the last period" : "over " + rs.length + " periods";
  if (S.temporal === "periods") return {fig: o.out + " of " + rs.length, sub: "periods outside " + tolIn.value + "%", out: o.out, rs: rs};
  if (S.expr === "pct"){
    if (S.view === "req") return {fig: num(o.req, unit) + u, sub: "requirements, the base · " + when, out: o.out, rs: rs};
    return {fig: pct(o.req ? (S.view === "plan" ? o.plan : o.v) / Math.abs(o.req) : null), sub: (S.view === "plan" ? "plan" : "variance") + " over requirements · " + when, out: o.out, rs: rs};
  }
  const x = S.view === "req" ? o.req : S.view === "plan" ? o.plan : o.v;
  return {fig: (S.view === "var" && x > 0 ? "+" : "") + num(x, unit) + u, sub: ({req: "requirements", plan: "plan", var: "variance"})[S.view] + " · " + when, out: o.out, rs: rs};
}
function spark(g, rs, x, y, w, h){
  const f = r => S.view === "req" ? r.req : S.view === "plan" ? r.plan : r.v;
  const ys = rs.map(f).map(v => v == null ? 0 : v), lo = Math.min(0, ...ys), hi = Math.max(0, ...ys), span = (hi - lo) || 1;
  const px = i => x + (rs.length > 1 ? i * w / (rs.length - 1) : w / 2), py = v => y + h - (v - lo) / span * h;
  g.appendChild(el("line", {class: "zero", x1: x, x2: x + w, y1: py(0), y2: py(0)}));
  g.appendChild(el("polyline", {class: "spark", points: ys.map((v, i) => px(i).toFixed(1) + "," + py(v).toFixed(1)).join(" ")}));
  rs.forEach((r, i) => { if (r.out) g.appendChild(el("circle", {class: "dot", cx: px(i), cy: py(ys[i]), r: 2.1})); });
}
const at = k => D.nodes.find(n => n.key === k);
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
const LINE = (e, v) => ["x1", "y1", "x2", "y2"].forEach((a, i) => e.setAttribute(a, v[i].toFixed(1)));
const DOT = (e, v) => { e.setAttribute("cx", v[0].toFixed(1)); e.setAttribute("cy", v[1].toFixed(1)); };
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
const BIG = {x: 500, y: 275, s: 2.5};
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
function spot(k){ const n = at(k); if (!S.big) return {x: n.x, y: n.y, s: 1}; if (k === S.big) return BIG;
  const b = at(S.big), dx = n.x - b.x, dy = n.y - b.y, t = 1 / Math.hypot(dx / 440, dy / 228); return {x: 500 + dx * t, y: 250 + dy * t, s: near(k) ? .75 : .5}; }
function draw(){
  try { localStorage.setItem("pg-lens", JSON.stringify(S)); } catch (e) {}
  document.querySelectorAll(".pg-seg[data-lens]").forEach(seg => seg.querySelectorAll("button").forEach(b => b.classList.toggle("on", S[seg.dataset.lens] === b.dataset.v)));
  const m = mem();
  crumb.hidden = !m && !(P && !G);
  crumb.innerHTML = (m ? "<b>" + esc(m.label) + "</b> · <a href='#' data-focus=''>every material</a>" : "") + (m && P && !G ? " · " : "") +
    (P && !G ? "<a href='#' data-reopen>" + (P.action.plain ? "the plan balanced" : "proposed purchases") + "</a> shown · <a href='#' data-unpropose>remove</a>" : "");
  schedule();
  document.getElementById("pg-tolbox").hidden = S.temporal !== "periods";
  const was = {}; svg.querySelectorAll("[data-k]").forEach(e => { was[e.dataset.k] = e._cur; });
  svg.replaceChildren(); svg.oncontextmenu = ask("*");
  svg.onclick = e => { if (e.target.closest("foreignObject")) return; clearTimeout(clickT); if (e.detail > 1 && S.big){ S.big = null; draw(); } else if (S.sel){ S.sel = null; draw(); } };
  const R = 78, carried = {}, dim = l => S.big ? (nearL(l) ? " near" : " back") : "";
  D.links.forEach(l => { if (!l.to) return; const [a, z] = ends(l, spot), [a0, z0] = ends(l, home);
    const k = "l" + D.links.indexOf(l);
    if (!l.key){ svg.appendChild(mv(el("line", {class: "link" + dim(l)}), k, [a.x, a.y, z.x, z.y], LINE)); return; }
    carried[l.key] = {a: a, z: z, a0: a0, z0: z0}; const g = el("g", {class: "n" + dim(l) + (S.sel === l.key ? " sel" : "")}); g.addEventListener("click", pick(l.key));
    g.appendChild(mv(el("line", {class: "link"}), k, [a.x, a.y, z.x, z.y], LINE));
    g.appendChild(mv(el("line", {class: "hit"}), k + "h", [a.x, a.y, z.x, z.y], LINE));
    if (!S.big) g.appendChild(el("text", {class: "via", x: (a.x + z.x) / 2 + 60, y: a.y - 9, "text-anchor": "middle"}, l.label));
    else if (nearL(l)){ const f = l.to === S.big ? .58 : .42; g.appendChild(el("text", {class: "via", x: a.x + (z.x - a.x) * f, y: a.y + (z.y - a.y) * f - 8, "text-anchor": "middle"}, l.label)); }
    svg.appendChild(g); });
  D.links.forEach(l => { if (!l.on) return; const a = spot(l.from), c = carried[l.on], t = (l.at - c.a0.x) / (c.z0.x - c.a0.x), x = c.a.x + (c.z.x - c.a.x) * t, y = c.a.y + (c.z.y - c.a.y) * t;
    const k = "l" + D.links.indexOf(l);
    svg.appendChild(mv(el("line", {class: "link" + dim(l)}), k, [a.x, a.y, x, y], LINE)); svg.appendChild(mv(el("circle", {class: "dot" + dim(l), r: 3}), k + "d", [x, y], DOT)); });
  D.nodes.slice().sort((a, b) => (a.key === S.big) - (b.key === S.big)).forEach(n => {
    const p = spot(n.key), g = el("g", {class: "n k-" + n.kind + (S.big ? (n.key === S.big ? " big" : near(n.key) ? " near" : " back") : "") + (S.sel === n.key ? " sel" : "")});
    mv(g, "n" + n.key, [p.x, p.y, p.s], (e, v) => e.setAttribute("transform", "translate(" + v[0].toFixed(1) + " " + v[1].toFixed(1) + ") scale(" + v[2].toFixed(3) + ") translate(" + -n.x + " " + -n.y + ")"));
    g.addEventListener("click", pick(n.key)); g.addEventListener("contextmenu", ask(n.key)); g.appendChild(el("title", {}, ({flow: "a flow", balance: "a balance", assumption: "assumptions"})[n.kind]));
    const big = n.key === S.big;
    if (big){ const w = 176, h = 110;
      g.appendChild(n.kind === "assumption" ? el("rect", {class: "shape", x: n.x - w / 2, y: n.y - h / 2, width: w, height: h}) : n.kind === "flow" ? el("circle", {class: "shape", cx: n.x, cy: n.y, r: R}) : el("polygon", {class: "shape", points: hex(n.x, n.y, R + 8)}));
    } else if (n.kind === "assumption"){
      const w = 176, h = 62;
      g.appendChild(el("rect", {class: "shape", x: n.x - w / 2, y: n.y - h / 2, width: w, height: h}));
      g.appendChild(el("text", {class: "name", x: n.x, y: n.y - 5, "text-anchor": "middle"}, n.label));
      g.appendChild(el("text", {class: "sub", x: n.x, y: n.y + 13, "text-anchor": "middle"}, m ? (m.assumptions[n.key].says || "") : "for " + M.length + " materials"));
    } else {
      const f = figure(n.key, m); if (f.out) g.classList.add("out");
      g.appendChild(n.kind === "flow" ? el("circle", {class: "shape", cx: n.x, cy: n.y, r: R}) : el("polygon", {class: "shape", points: hex(n.x, n.y, R + 8)}));
      g.appendChild(el("text", {class: "name", x: n.x, y: n.y - 34, "text-anchor": "middle"}, n.label));
      if (f.out) g.appendChild(el("circle", {class: "mark", cx: n.x, cy: n.y - 50, r: 3}));
      g.appendChild(el("text", {class: "fig" + (f.fig.length > 9 ? " long" : ""), x: n.x, y: n.y - 2, "text-anchor": "middle"}, f.fig));
      g.appendChild(el("text", {class: "sub", x: n.x, y: n.y + 15, "text-anchor": "middle"}, f.rs ? f.sub : f.sub.split(" · ")[0]));
      if (f.rs) spark(g, f.rs, n.x - 42, n.y + 26, 84, 20);
    }
    svg.appendChild(g); });
  if (S.big){ const n = at(S.big), w = n.kind === "assumption" ? 410 : 252, h = n.kind === "assumption" ? 250 : 300, fo = el("foreignObject", {class: "pg-fo", x: BIG.x - w / 2, y: BIG.y - h / 2, width: w, height: h});
    const box = document.createElement("div"); box.className = "pg-in"; const keep = S.focus; S.focus = null; fill(box, S.big); S.focus = keep;
    box.querySelectorAll("tr[data-focus]").forEach(r => { if (r.dataset.focus === S.focus) r.classList.add("on"); });
    const acts = D.actions.filter(a => a.on.indexOf(S.big) >= 0), h3 = box.querySelector("h3"), part = t => "<p class='part'>" + t + "</p>";
    if (META[S.big] && h3){ const f = figure(S.big, mem()); let c = "<p class='fig'>" + esc(f.fig) + " <span>" + esc(f.rs ? f.sub : f.sub.split(" · ")[0]) + "</span></p>";
      if (n.kind === "balance"){ const short = M.map(x => x.moves.closing.filter((v, i) => (v || 0) < (x.moves.cover[i] || 0) - 1e-6).length), gaps = short.reduce((t, x) => t + x, 0);
        c += "<p class='line'><b>" + gaps + "</b> gaps <span>periods closing below cover, on " + short.filter(x => x).length + " of " + M.length + " materials</span></p>"; }
      h3.insertAdjacentHTML("afterend", (acts.length ? part("Context") : "") + c); }
    if (acts.length){ const ms = P ? M.filter(inP) : [], prs = ms.map(x => [x, propose(x, P.fence, P.uplift)]);
      const filled = prs.reduce((t, r) => t + r[1].q.filter(x => x > 0).length, 0), tv = prs.reduce((t, r) => t + r[1].value, 0), left = prs.reduce((t, r) => t + r[1].close.filter((c, i) => c < (r[0].moves.cover[i] || 0) - 1e-6).length, 0);
      box.insertAdjacentHTML("beforeend", part("Actions") + "<div class='acts'>" + acts.map(a => "<button type='button' data-act='" + esc(a.key) + "' class='" + (P && P.action.key === a.key ? "on" : "") + "'>" + esc(a.label) + "</button>").join("") + "</div>" + part("Outcomes") +
        (P ? "<p class='line'><b>" + filled + "</b> gaps filled, <b>" + num(tv, "$") + "</b> <span>on " + ms.length + " of " + M.length + " materials</span></p>" + (left ? "<p class='line'><b>" + left + "</b> left open <span>inside the time fence</span></p>" : "") +
          "<p class='line'><span>shown, not placed · <a href='#' data-unpropose>remove</a></span></p>" : "<p class='line'><span>nothing proposed yet</span></p>")); }
    // no scroll bar in the shape: where there is more below, the foot fades out under a small mark
    box.insertAdjacentHTML("beforeend", "<div class='more'>⌄</div>");
    const foot = () => box.classList.toggle("end", box.scrollTop + box.clientHeight >= box.scrollHeight - box.querySelector(".more").offsetHeight - 2);
    box.addEventListener("scroll", foot); setTimeout(foot, 0);
    fo.appendChild(box); svg.appendChild(fo); }
  glide(was);
  panel();
}
function panel(){
  const k = S.sel;
  side.hidden = !k && !G; place();
  if (G){ side.innerHTML = guide(); return; }
  if (!k) return;
  setTimeout(() => { const h3 = side.querySelector("h3"); if (h3 && !side.querySelector(".pg-x")) h3.insertAdjacentHTML("beforebegin", "<button class='pg-x' type='button' data-close title='close'>×</button>"); }, 0);
  fill(side, k);
}
// what a node holds, written into a box: its dialog, or — the node brought forward — the shape itself
function fill(box, k){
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
  const o = over(k, rs), p = S.expr === "pct";
  h += "<table><thead><tr><th>Period</th><th>Requirements</th><th>Plan</th><th>Variance" + (p ? " %" : "") + "</th></tr></thead><tbody>" +
    rs.map(r => "<tr class='" + (r.out ? "out" : "") + "'><td>" + esc(r.p) + "</td><td>" + num(r.req, unit) + "</td><td>" + num(r.plan, unit) + "</td><td>" +
      (p ? pct(r.req ? r.v / Math.abs(r.req) : null) : num(r.v, unit)) + "</td></tr>").join("") +
    "</tbody><tfoot><tr><td>" + (s.stock ? "Last period" : "Total") + "</td><td>" + num(o.req, unit) + "</td><td>" + num(o.plan, unit) + "</td><td>" +
      (p ? pct(o.req ? o.v / Math.abs(o.req) : null) : num(o.v, unit)) + "</td></tr></tfoot></table>" +
    "<p class='what' style='margin-top:.5rem'>" + (S.basis === "fin" ? "in dollars" : "in " + esc(s.unit)) + " · " + o.out + " of " + rs.length + " periods outside " + esc(tolIn.value) + "% (●)</p>" +
    "";
  box.innerHTML = h;
}
document.querySelectorAll(".pg-seg[data-lens] button").forEach(b => b.addEventListener("click", () => { S[b.parentNode.dataset.lens] = b.dataset.v; draw(); }));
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
        "bom": {"label": "Bill of materials", "says": f"{len(bom)} materials use it", "what": f"What a case of each material takes of this one at the plant ({uom} a case).",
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
    return {"periods": periods, "series": series, "assumptions": assumptions, "moves": moves, "unit": uom}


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
                members.append({"key": code, "label": label, **_pooled(parts)})
            cpi = {r["period"]: float(r["value"] or 0) for r in q("select period, value from plan.assumption_in_force where version_id = ? and assumption_code = 'CPI'", version)}
            d = {"cpi": [cpi.get(x, 0.0) for x in members[0]["periods"]] if members else [], "periods": members[0]["periods"], "nodes": NODES, "links": LINKS, "actions": ACTIONS, "members": members} if members else None
            return page(PAGE, title="Planning graph", active="graph", width="none", d=d,
                        plan_code=(v or {}).get("plan_code") or version or "no plan")
        except Busy as e:
            return busy("Planning graph", e)
