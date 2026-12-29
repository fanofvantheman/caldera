"""One History for a plan of a holder's own (ambiguity #444 (a)): states in the store of versioned facts (`facts.Store`), read
by this module and drawn by one script (`SCRIPT`, served at /history.js) that the graph and My plans both load. Neither keeps a
copy.

A chain is named by four things in the store:

  head      the pointer of the course the holder is on: each step a state whose parent is the step before
  family    the prefix every course of theirs lies under — the head, and each course left behind (a *line*), kept as a
            pointer of its own when the holder goes back and does something new, or goes to a line
  tags      the prefix of their reference points: one pointer each, its log's first note holding its name
  closed    the pointer their pushes move (a plan of the materials only): the steps at and before its state are record —
            listed, compared with, and neither gone to nor taken out (#444 (f))

`stop` — the states a course is read back to and no further: for the graph, every state of the main plan; for a materials
plan, none (its chain runs to its first state). A step's words are the note its course's pointer was moved with
(`act|words`); the moves that are not steps — going, keeping a line, opening, a fork — carry notes of their own and are not
listed. Everything here reads; the four acts at the foot (`go`, `advance`, `set_point`, `refusal`) each move one pointer."""
from __future__ import annotations

import time

NOT_STEPS = ("go", "line", "opened", "fork", "kept", "reset", "made", "moved", "set")
WORDS = {"move": "A change", "pull": "Pulled from the main plan", "revert": "Reset to the main plan's", "recalc": "Recalculated"}
_STORE: dict = {}


def store():
    """The store of versioned facts, beside the plan's data, where a rebuild of the plan does not touch it."""
    from chassis import CONFIG
    from facts import Store
    root = CONFIG.db.parent / "facts"
    if _STORE.get("root") != root:
        _STORE.update(root=root, store=Store(root))
    return _STORE["store"]


class Chain:
    def __init__(self, st, head: str, family: str, tags: str, stop=(), closed: str | None = None, root_say: str = "Opened from the main plan",
                 begins: str | None = None):
        self.st, self.head, self.family, self.tags, self.stop, self.closed, self.root_say = st, head, family, tags, frozenset(stop), closed, root_say
        self.begins = begins                     # a branch's: the question's point, where its own course begins (#444 (h))


def _refs(c: Chain, prefix: str) -> list[str]:
    d = c.st.root / "refs" / prefix
    return [f"{prefix}/{f.relative_to(d).with_suffix('').as_posix()}" for f in sorted(d.glob("*.log"))] if d.is_dir() else []


def tip(c: Chain, ref: str | None = None):
    """Where a course ends: the last state its pointer was moved to by anything but going back along it."""
    ref = ref or c.head
    return next((e["to"] for e in reversed(c.st.history(ref)) if not str(e.get("note") or "").startswith("go")), c.st.ref(ref))


def _stops(c: Chain) -> frozenset:
    return c.stop | ({c.begins} if c.begins else frozenset())


def labels(c: Chain) -> dict:
    """Every state an act of the holder's came to rest on, on any course of theirs: the act's words, its time and who made it."""
    out = {}
    for ref in _refs(c, c.family):
        for e in c.st.history(ref):
            a, _, say = str(e.get("note") or "").partition("|")
            if a not in NOT_STEPS:
                s = c.st.get(e["to"])
                out[e["to"]] = {"say": say or WORDS.get(a, a), "at": s.get("at") or e["at"], "who": s.get("who") or e.get("who") or ""}
    return out


def record(c: Chain) -> set:
    """The states at and before the holder's last push: record (#444 (f)). Empty where nothing was pushed."""
    if not c.closed:
        return set()
    last = c.st.ref(c.closed)
    return set(c.st.course(last)) if last else set()


def steps(c: Chain, at: str, label: dict | None = None) -> list[dict]:
    """The holder's steps on the course they are on, latest first: one for each act — where their pointer came to rest — with
    the act's own words. The steps ahead of where they stand, after going back, are kept and marked; the steps that are record
    are marked too."""
    label = labels(c) if label is None else label
    stop, rec = _stops(c), record(c)
    t = tip(c)
    chain = c.st.course(t, stop) if t else []
    if at not in chain:
        chain = c.st.course(at, stop)
    if c.begins and chain and chain[-1] == c.begins:
        chain = chain[:-1] if len(chain) > 1 else chain
    out, ahead = [], True
    for sid in chain:
        if sid == at:
            ahead = False
        if sid in label or sid in (at, chain[-1]):
            first = sid in c.stop or (sid == chain[-1] and sid not in label)
            lab = label.get(sid, {})
            out.append({"id": sid, "say": c.root_say if first else lab.get("say") or "As it stood", "at": lab.get("at") or c.st.get(sid)["at"],
                        "who": lab.get("who") or c.st.get(sid).get("who") or "", "here": sid == at, "ahead": ahead, "record": sid in rec, "first": first})
    return out


def tags(c: Chain, live: set | None = None) -> list[dict]:
    """The holder's reference points: each a name on a step. They are the holder's and the plan's, so one stands wherever its
    step lies on any course of theirs; one whose step is on none of them any more is not listed."""
    stop = _stops(c)
    if live is None:
        live = set()
        for ref in _refs(c, c.family):
            t = tip(c, ref)
            live.update(c.st.course(t, stop) if t else ())
        if c.begins:
            live.add(c.begins)
    out = []
    for ref in _refs(c, c.tags):
        h = c.st.history(ref)
        if h and h[-1]["to"] in live:
            out.append({"tag": ref.rsplit("/", 1)[1], "name": str(h[0].get("note") or "").partition("|")[2] or "Reference", "id": h[-1]["to"], "at": h[-1]["at"]})
    return out


def reference(c: Chain, at: str, base: dict, tg: list[dict] | None = None) -> dict:
    """The reference point in force where the holder stands: the latest set, or moved, at or before it. Going back past one
    leaves the one before in force; with none of their own, `base` (the graph: the main plan; a materials plan: where it began)."""
    back = set(c.st.course(at, _stops(c)))
    on = [t for t in (tags(c) if tg is None else tg) if t["id"] in back]
    if on:
        return dict(max(on, key=lambda t: t["at"]), kind="ref")
    return dict(base)


def lines(c: Chain, stp: list[dict], tg: list[dict], label: dict | None = None) -> list[dict]:
    """The courses the holder has left behind, each once: where it ends, the step of the course they are on where they turned,
    and what it is known by — the latest reference point on it and the steps after that, or, with none, when it was left and its
    last step. A course whose end lies on the one they are on is not a line."""
    if not stp:
        return []
    stop = _stops(c)
    t0 = tip(c)
    chain = c.st.course(t0, stop) if t0 else []
    here, listed = set(chain) | {x["id"] for x in stp}, [x["id"] for x in stp]
    label = labels(c) if label is None else label
    out, seen, named = [], set(), {}
    for t in tg:
        named.setdefault(t["id"], []).append(t)
    for ref in _refs(c, c.family):
        t = tip(c, ref)
        if ref == c.head or not t or t in here or t in seen:
            continue
        seen.add(t)
        theirs = c.st.course(t, stop)
        at, own = listed[-1], []
        for sid in theirs:                       # latest first: the line's own states, until it meets the course the holder is on
            if sid in here:
                own.append(sid)
                at = next((x for x in chain[chain.index(sid):] if x in listed), listed[-1]) if sid in chain else sid if sid in listed else listed[-1]
                break
            own.append(sid)
        n, say = 0, None
        for sid in own:
            if sid in named:
                pt = max(named[sid], key=lambda x: x["at"])
                say = pt["name"] + (f" + {n} step{'' if n == 1 else 's'}" if n else "")
                break
            n += 1 if sid in label else 0
        if not say:
            lab = label.get(t) or {}
            say = "left at " + str(lab.get("at") or c.st.get(t)["at"]) + ": " + (lab.get("say") or "as it stood")
        out.append({"id": t, "at": at, "say": say, "when": label.get(t, {}).get("at") or c.st.get(t)["at"], "named": bool(say and not say.startswith("left at "))})
    return out


def hist(c: Chain, at: str, base: dict, kept=None) -> dict:
    """What a page is told of the holder's chain: their steps, each with the reference points on it; every reference point; the
    one in force; the lines left behind; and where record ends (the last push)."""
    label = labels(c)
    tg, stp = tags(c), steps(c, at, label)
    for x in stp:
        x["tags"] = [t["name"] for t in tg if t["id"] == x["id"]]
    last = c.st.ref(c.closed) if c.closed else None
    return {"steps": stp, "refs": tg, "ref": reference(c, at, base, tg), "kept": kept, "lines": lines(c, stp, tg, label),
            "closed": last, "base": base}


def _stamp(kind: str) -> str:
    return kind + format(int(time.time() * 1000), "x")


# ── the acts on a chain ───────────────────────────────────────────────────────────────────────────────────────────────────

def refusal(c: Chain, sid: str) -> str | None:
    """Why the holder may not go to a state: it is record — at or before their last push (#444 (f))."""
    if sid in record(c):
        return "it is before your last push: what came before a push is record — read and compared with, not gone back to"
    return None


def where(c: Chain, sid: str, at: str) -> str | None:
    """What a state is to the holder: a step of the course they are on, the end of a line, a reference point — or nothing of theirs."""
    stp = steps(c, at)
    if any(x["id"] == sid for x in stp):
        return "step"
    tg = tags(c)
    if any(x["id"] == sid for x in lines(c, stp, tg)) or any(t["id"] == sid for t in tg):
        return "line"
    return None


def go(c: Chain, sid: str, at: str, who: str) -> str | None:
    """Go to a step of the course, forward to one gone back over, or to the end of a line (the course the holder was on kept as
    a line in its turn). Returns the state now stood at, or None where `sid` is nothing of the holder's."""
    w = where(c, sid, at)
    if w is None:
        return None
    if w == "line":
        c.st.move(f"{c.family}/{_stamp('k')}", tip(c), None, who, "kept")
    if sid != at:
        c.st.move(c.head, sid, at, who, "go" if w == "step" else "line")
    return sid


def advance(c: Chain, new: str, at: str | None, who: str, note: str) -> str | None:
    """A new step from where the holder stands. Done from an earlier step, the steps ahead are kept as a line off it, as the
    graph has it. Returns the name the line was kept by, if one was."""
    kept = None
    if at:
        ahead = [x for x in steps(c, at) if x["ahead"]]
        if ahead:
            kept = _stamp("k")
            c.st.move(f"{c.family}/{kept}", ahead[0]["id"], None, who, "kept")
    c.st.move(c.head, new, at, who, note)
    return kept


def set_point(c: Chain, at: str, on: str | None, name: str, tid: str, who: str) -> str:
    """Set a reference point, with a name or *Point n*, on the step stood at or any step of the course; a name already given,
    typed again whatever its capitals — or chosen — moves to the step. Nothing is undone and nothing recalculated."""
    tg = tags(c)
    on = on or at
    if on != at and not any(x["id"] == on for x in steps(c, at)):
        on = at
    said = " ".join(str(name or "").split())[:40]
    if not tid and said:
        tid = next((t["tag"] for t in tg if str(t.get("name") or "").lower() == said.lower()), "")
    if tid and any(t["tag"] == tid for t in tg):
        ref = f"{c.tags}/{tid}"
        if c.st.ref(ref) != on:
            c.st.move(ref, on, c.st.ref(ref), who, "moved")
        return tid
    tid = _stamp("t")
    c.st.move(f"{c.tags}/{tid}", on, None, who, "set|" + (said or f"Point {len(tg) + 1}"))
    return tid


# ── the drawing: one script, loaded by the graph and by My plans ──────────────────────────────────────────────────────────

SCRIPT = r"""// One History, drawn the same way wherever it is shown (served from face/history.py). HistoryChain.draw(H, o) returns the
// bar that says where the holder stands (with Undo and Redo) and the chain itself: the steps on one line, latest at the top;
// a reference point a notch above its step; a course left behind a stub off the step where the holder turned; what came
// before the reference point in force folded; the steps of the record (before the last push) marked and not gone to. Every
// act is a data- attribute the page's own handler reads: data-go, data-against, data-mark (+ data-at), data-name, data-fold.
(function(){
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"})[c]);
  const tm = x => { const d = new Date(x); return isNaN(d) ? String(x || "") : d.toLocaleString("en-AU", {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"}); };
  function draw(H, o){
    o = o || {};
    const hs = (H && H.steps) || [], lines = (H && H.lines) || [], refs = (H && H.refs) || [], i = hs.findIndex(x => x.here);
    const lsay = x => x.say.replace(/^left at (\S+): /, (m, t) => "left at " + tm(t) + ": ");
    const out = {look: "", rail: "", name: "", cmpname: "", against: o.against || "ref", n: Math.max(0, hs.length - 1), i: i, can: false};
    const base = (H && H.base && H.base.say) || o.base || "Main plan";
    if (hs.length){ const un = i >= 0 && hs[i + 1] && !hs[i + 1].record ? hs[i + 1] : null, re = i > 0 && hs[i - 1], bt = (x, t, c, tip) => "<a class='lb" + (c || "") + (x ? "'" + " data-go='" + esc(x.id) + "' title='" + tip + "'" : " off'") + ">" + t + "</a>";
      out.look = "<div class='pg-look'><span class='lead'>" + bt(un, "Undo", " main", "Take back the last step. Nothing is lost: Redo brings it back.") + bt(re, "Redo", "", "Go forward one step again") + (i > 0 ? bt(hs[0], "Back to the latest", "", "The plan as you last left it") : "") + "</span>" +
        (i > 0 ? "You are seeing the plan as it stood after <b>" + esc(hs[i].say) + "</b><i>" + tm(hs[i].at) + "</i>" : un ? "Undo takes back: <b>" + esc(hs[0].say) + "</b>" : i >= 0 && hs[i + 1] && hs[i + 1].record ? "Nothing to undo since your last push: what came before it is record." : "Nothing to undo: this is the plan as it began.") + "</div>"; }
    if (!(hs.length || lines.length)) return out;
    const own = !!(H && H.ref && H.ref.kind === "ref"), fi = own ? hs.findIndex(x => x.id === H.ref.id) : -1, canFold = fi >= 0 && fi < hs.length - 1 && fi >= i;
    const fold = o.fold !== false, shown = canFold && fold ? hs.slice(0, fi + 1) : hs.slice(0, 30), at = {};
    const can = hs.length > 1 || lines.length || refs.length, tagOf = a => refs.find(r => "tag:" + r.tag === a), lineOf = a => lines.find(x => "line:" + x.id === a);
    let AG = out.against; if (AG !== "ref" && AG !== "main" && !tagOf(AG) && !lineOf(AG)) AG = "ref"; out.against = AG; out.can = !!can;
    const cmp = AG === "ref" ? (own ? H.ref : null) : tagOf(AG) || null, cl = cmp ? null : lineOf(AG) || null;
    out.name = cmp ? cmp.name : cl ? lsay(cl) : base; out.cmpname = cmp ? cmp.name : cl ? lsay(cl) : (o.baseLower || "the main plan");
    lines.forEach(x => { const k = shown.some(s => s.id === x.at) ? x.at : ""; (at[k] = at[k] || []).push(x); });
    const TG = t => "<em>" + t + "</em>", acts = l => l.length ? "<span class='acts'>" + l.join("") + "</span>" : "";
    const lrow = x => "<div class='rr'><a class='sb' data-go='" + esc(x.id) + "' title='Go to where this line ends. The course you are on is kept as a line in its turn.'>" + esc(lsay(x)) + (cl === x ? TG("compared with") : "") + "</a>" +
      acts(cl === x ? [] : ["<a data-against='line:" + esc(x.id) + "' title='Measure differences from this line as it stands now'>Compare with it</a>"]) + "</div>";
    const notch = x => refs.filter(r => r.id === x.id).map(r => { const on = !!(cmp && cmp.tag === r.tag);
      return "<div class='rr'><a class='nt" + (x.ahead ? " ahead" : "") + "'>" + esc(r.name) + (on ? TG("compared with") : own && r.tag === H.ref.tag ? TG("in force") : "") + "</a>" +
        acts((on ? [] : ["<a data-against='tag:" + esc(r.tag) + "' title='Measure differences from this point'>Compare with this</a>"]).concat(x.here || x.record ? [] : ["<a data-go='" + esc(x.id) + "' title='The plan as it stood at this point'>Go to here</a>"])) + "</div>"; }).join("");
    const nameBox = x => { const old = refs.filter(r => r.id !== x.id).map(r => "<a class='mvn' data-mark='" + esc(r.tag) + "' data-at='" + esc(x.id) + "' title='The name moves to this point. The step it was on stays in History.'>" + esc(r.name) + "</a>").join("");
      return "<span class='refset'><input data-refname maxlength='40' placeholder='a name, or leave it for Point " + (refs.length + 1) + "'><i>Enter to set · Esc to leave</i></span>" + (old ? "<span class='mv'>or move a reference point here: " + old + "</span>" : ""); };
    const row = x => "<div class='rr" + (x.here ? " hereat" : "") + "'><a class='rw" + (x.here ? " here" : "") + (x.ahead ? " ahead" : "") + (x.record ? " rec" : "") + "'" + (x.here || x.record ? (x.record && !x.here ? " title='Pushed: what came before your last push is record — compared with, not gone back to'" : "") : " data-go='" + esc(x.id) + "' title='" + (x.ahead ? "Go forward to this step again" : "The plan as it stood after this step") + "'") + ">" + esc(x.say) + (x.here ? "<em>you are here</em>" : "") + "<i>" + tm(x.at) + (x.who && o.who ? " · " + esc(x.who) : "") + (x.ahead ? " · undone" : x.record ? " · record" : "") + "</i></a>" +
      (o.naming === x.id ? nameBox(x) : acts(can && !x.ahead && o.mayName !== false ? ["<a data-name='" + esc(x.id) + "' title='Nothing is undone and nothing recalculated: your changes are compared with this point from now, and the steps before it fold.'>Set a reference point</a>"] : [])) + "</div>";
    out.rail = "<div class='rail'>" + shown.map((x, k) => (k === i && i > 0 ? "<i class='hint'>Undone. Do something new and " + (i > 1 ? "these stay" : "this stays") + " on the line, where you turned off.</i>" : "") + (at[x.id] || []).map(lrow).join("") + notch(x) + row(x)).join("") + (at[""] || []).map(lrow).join("") +
      (shown.length < hs.length ? "<a class='fd' data-fold='0'>" + (hs.length - shown.length) + " earlier step" + (hs.length - shown.length > 1 ? "s" : "") + "</a>" : canFold ? "<a class='fd' data-fold='1'>Fold what came before " + esc(H.ref.name) + "</a>" : "") +
      (can ? "<div class='rr'><a class='nt base'>" + esc(base) + (!cmp && !cl ? TG("compared with") : "") + "</a>" + acts(!cmp && !cl ? [] : ["<a data-against='main' title='Measure differences from " + esc(o.baseLower || "the main plan") + "'>Compare with this</a>"]) + "</div>" : "") + "</div>" +
      (o.note ? "<i class='note'>" + o.note + "</i>" : "") + (o.kept ? "<i class='note'>The course you left is kept, as a line off the step where you turned.</i>" : "");
    return out;
  }
  window.HistoryChain = {draw: draw, esc: esc, tm: tm};
})();
"""

STYLE = """<style>
.hc .pg-look{font-size:.85rem;margin:.2rem 0 .6rem}.hc .pg-look .lead{margin-right:.8rem}.hc .lb{margin-right:.5rem;cursor:pointer;text-decoration:underline}.hc .lb.off{opacity:.4;cursor:default;text-decoration:none}
.hc .pg-look i{font-style:normal;color:var(--muted);margin-left:.4rem}.hc .rail{border-left:2px solid var(--rule);padding-left:.8rem;font-size:.85rem}
.hc .rr{margin:.25rem 0}.hc .rw,.hc .nt,.hc .sb{cursor:pointer;color:var(--ink);text-decoration:none}.hc .rw.here{font-weight:600;cursor:default}.hc .rw.ahead{opacity:.55}.hc .rw.rec{color:var(--muted);cursor:default}
.hc .rw i,.hc .nt i{font-style:normal;color:var(--muted);margin-left:.4rem;font-size:.75rem}.hc em{font-style:normal;font-size:.72rem;margin-left:.4rem;padding:0 .3rem;border:1px solid var(--rule);border-radius:4px}
.hc .nt{font-weight:600}.hc .nt.base{font-weight:400;color:var(--muted)}.hc .sb{color:var(--muted)}.hc .acts a{margin-left:.6rem;font-size:.75rem;cursor:pointer;text-decoration:underline;color:var(--muted)}
.hc .fd{display:block;cursor:pointer;font-size:.75rem;color:var(--muted);text-decoration:underline;margin:.3rem 0}.hc .hint,.hc .note{display:block;font-size:.75rem;color:var(--muted)}
.hc .refset input{font-size:.8rem;margin-left:.5rem}.hc .refset i{font-size:.72rem;color:var(--muted);margin-left:.4rem}.hc .mv{display:block;font-size:.75rem;color:var(--muted)}.hc .mvn{margin-left:.4rem;cursor:pointer;text-decoration:underline}
</style>"""


def register(bp) -> None:
    @bp.get("/history.js")
    def history_js():
        from flask import Response
        return Response(SCRIPT, mimetype="application/javascript", headers={"Cache-Control": "no-cache"})
