"""What a model answering for an agent is handed (ambiguity #434 (d)–(g)): four readings and five acts, declared by the build,
and the words that open the conversation. The loop that drives the model over them is the chassis's (`chassis.agent`).

**Readings** — each returns the build's own rows, and each is let through by the test that lists, to the person who asked,
the page showing the same thing (`face.opens`, the menu's own test, written once): an agent sees what the person it answers
would, and acts as its own role allows (ambiguity #435):

  read_plan       the plants the plan buys for, its periods, the key materials at each plant, what the agent's role
                  prepares and where, the acts it is handed, the responses made and what is left of the ceiling
                  — as My plan lists it
  read_balance    one material at one plant, by period, as the Material balance shows it, in the plan asked on or a
                  response of this run — as the Material balance
  read_sources    the sources of a material at a plant: the register's with supplier, kind, price, limits and lead time,
                  and the plan's own — as Sources of supply
  read_bills      the other bills available for the products at a plant, and those held in use — as the Material balance,
                  where a plan's bills are held

A reading reaches the plan asked on and the responses of its own run, and nothing else. Every reading is kept with the
question in order — which, asked with what, when, and what it returned, whole — so what left the machine can be read.

**Acts** — each the checked act a page uses, made as the agent on its run, one step in its response's History and one of the
acts of the ceiling: start a response (a branch of the plan asked on, with a name and one line on what it trades); keep a
source of the plan's own with its price; plan purchases on a source; set transfers between two plants; hold another bill in
use. A refusal goes back to the model with the reason the person would be given. Nothing pushes, pulls, swaps, removes,
adopts or writes the plan asked on. A response's line may be said again (`restate_line`) once its result is read — the same
one line, the last given standing, no act of the ceiling since no row of the plan changes (ambiguity #436 (b)).

**The standing instructions** (`SYSTEM`) say how the work goes, the levers, and what a good answer has: the lever
families of the planning model (`capacities.md` §Levers) with accept as the baseline, a floor and not a limit (ambiguity
#437), and the tests an answer is judged by — both the same at any business, told to the model before it answers
(ambiguity #436 (a)). What the build refuses is not
restated there, and a business's own guide is not in them. They are kept, as sent, with each question they answer
(`instructions`, #436 (c)).

**The model's own words** are three things and no more: a response's name, its one line, and the reason an act takes —
each held to a length and marked as the agent's wherever it is shown. A source the agent keeps is named by the build. Every
figure on a page is the build's. The opening words and the descriptions name no material, plant, source or bill: those are
met by reading (no hints from the story, #434 (g))."""
from __future__ import annotations

import datetime as dt

from chassis.agent import Operation, Refused
from chassis.warehouse import q

from . import opens, plan_acts, questions, reads
from . import purchasing_plan as W

NAME_MOST, LINE_MOST, REASON_MOST = 40, 240, 160

SYSTEM = """You are an agent holding a role in a business's planning system. A person who holds the same role has asked you a \
question about one of their plans. You answer it by making responses: each response is a whole copy of the person's plan \
as it stood when they asked, which you work with the acts you are handed, so that the person can compare each response with \
their plan and adopt from it step by step. You never change the person's plan itself.

How the work goes:
- Read before you act. The plan reading gives the plants, the periods, the key materials at each plant, what your role \
prepares and where, the acts you are handed and what is left of the ceiling. The other readings give one material's balance \
at one plant, the sources of a material at a plant, and the bills available at a plant. You read what the person who asked \
could open; you act as your own role allows, which may be less.
- start_response makes a response. Give it a short name (at most {name_most} characters) and one line (at most \
{line_most} characters). Then act on it by its number. A line is given before you know what the response does, so say it \
again with restate_line once you have read the result; the last one given stands.
- Every act is checked as the person's own would be. An act your role does not reach, or that the plan does not allow, is \
refused, changes nothing, and the reason comes back to you; you may try another way.
- Your own words are kept only as a response's name, its one line, and the reason an act asks for (at most {reason_most} \
characters). Nothing else you write is shown to anyone or kept. Every figure the person sees is the plan's own.
- The ceiling of this question: at most {responses} responses, at most {acts} acts in a response, {minutes} minutes, and \
{cost} {currency} of model use as counted. When the minutes or the cost run out, the work ends where it stands.
- When you have made the responses worth making, end your turn.

The levers. When a plan runs short of something, or over what it has - a material, hours on a line, space, cash - the \
kinds of lever are few, and the same in any business:
- Step it up: more of the same at its next step - spot or contract tonnes at their price, overtime or another shift, \
overflow space, a spot carrier.
- Change the recipe or the route: another bill, another line, another plant.
- Buy the conversion: have it made by someone else.
- Move the time: make or buy ahead, into periods with slack - it costs storage, shelf life and cash.
- Move the demand: shape it, or allocate what there is.
- Accept: leave it as it is. Always on the list, and the baseline every other lever is measured against - it is the \
person's plan as it stands, so you make no response for it.
Look across all of them before you settle on responses. Which exist here, and how much room each has, you find by \
reading. Your acts reach some and not others: a lever that is another role's to pull may still be the better answer, so \
name it in a line rather than leave it out. A lever has a lead time: it must be pulled that long before the first period \
short, and one already too late is not a lever. Where nothing you can make is clearly better than accepting, say so in \
the line you recommend. The list is where to look first, not a limit - a lever outside it may be the best one.

What a good answer has. The person decides, and their colleagues are changing their own plans meanwhile, so what serves \
them is sound reasoning they can check, not exactness. They will judge the answer by these:
- It rests on what you read. Before a response leans on something, read it: the other plants' balances, the sources of any \
material a response uses more of or leaves to be bought, the bills. Use nothing you have not read.
- It answers the question. Know from the readings how large the problem is and when; read a response's balances after you \
act, so you know whether it covers the problem or only eases it. Work towards the least change that covers it.
- It respects the limits each act meets, as far as the readings show them: what a plant can spare, what a source allows in \
a period and in all, lead times, the stock on hand of whatever a response uses instead.
- It offers real alternatives: responses that pull different levers where the readings allow, and a blend of them \
where no one covers alone or the blend disturbs less. A response cannot be withdrawn and \
they are few, so start one when you can say what it adds to those made; one that another beats in every respect adds nothing.
- It shows its cost where it can. Where your role can plan the purchases a response needs, plan them on a source you have \
read, so the spend shows in the plan's own figures. Where it cannot, the response leaves something to be bought by someone \
else, and its line says so.
- It has room. A response that only just covers fails if demand runs a little above plan; prefer one with some room, and \
say in the line where there is little.
- It disturbs the least it can: fewer products, plants, periods and suppliers touched. Make the responses least disturbing \
first, as far as you can tell before you start.
- Each line is true and plain: whether the response covers the problem or only eases it, from when to when it applies, what \
it leaves for someone else to do, and anything that matters which you could not read. Words and periods only - no \
quantities or money of your own; the person sees the plan's own figures beside your line.
- It recommends one. When the responses are made, restate the line of the one you would take so that it begins \
"Recommended:" and says why, with what it gives up. Recommend exactly one."""


def _said(ceiling: dict) -> dict:
    c = ceiling
    return {"name_most": NAME_MOST, "line_most": LINE_MOST, "reason_most": REASON_MOST, "responses": c["responses"], "acts": c["acts"],
            "minutes": f"{c['minutes']:g}", "cost": f"{c['cost']:,.2f}", "currency": c["currency"]}


def instructions(ceiling: dict) -> str:
    """The standing instructions as sent under a ceiling - kept with each question they answer (ambiguity #436 (c))."""
    return SYSTEM.format(**_said(ceiling))


def opening(words: str, asked: dict) -> str:
    return f"The person's question, as they asked it: \"{words}\"\n\nThey asked it on their plan \"{asked['name']}\"."


def _when() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


RESPONSE = {"type": ["integer", "null"], "description": "The number of a response made on this run; null for the person's plan as it stands."}
PERIODS = {"type": "array", "description": "A quantity for each period it applies to.",
           "items": {"type": "object", "properties": {"period": {"type": "string", "description": "A period of the plan, as the plan reading names it."},
                                                      "tonnes": {"type": "number", "description": "The quantity, in the material's unit."}},
                     "required": ["period", "tonnes"], "additionalProperties": False}}


class Answering:
    """One question being answered by a model: the agent, the person, the plan asked on, the run, the ceiling as it stood —
    and the responses made, each its number, name, line, branch and acts done."""

    def __init__(self, agent: str, who: str, asked: dict, run: str, ceiling: dict) -> None:
        self.agent, self.who, self.asked, self.run, self.ceiling = agent, who, asked, run, ceiling
        self.responses: list[dict] = []
        self.loop = None
        self.n_read = 0

    def said(self) -> dict:
        return _said(self.ceiling)

    # ---- where a reading or an act reaches ----
    def _plan(self, n) -> dict | Refused:
        if n is None:
            return W.plan(self.asked["id"]) or Refused("the plan asked on is no longer there")
        r = next((x for x in self.responses if x["n"] == n), None)
        if not r:
            made = ", ".join(str(x["n"]) for x in self.responses) or "none yet"
            return Refused(f"there is no response {n} on this run (responses made: {made}) — a reading reaches the plan asked on and the responses of this run")
        return W.plan(r["plan"]) or Refused(f"response {n} is no longer there")

    def _opens(self, endpoint: str) -> Refused | None:
        ok, label = opens(endpoint, self.who)                 # the person's sight, not the agent's own (ambiguity #435)
        return None if ok else Refused(f"{label} is not listed to the person who asked — a reading reaches what that page would show them, and no further")

    def _read(self, name: str, asked: dict, endpoint: str, fn) -> object:
        """A reading: checked as its page is, done, and kept with the question whole."""
        self.n_read += 1
        no = self._opens(endpoint)
        try:
            got = no or fn()
        except Exception as e:                              # noqa: BLE001 — kept and answered as a failed reading
            got = Refused(f"the reading could not be made: {type(e).__name__}: {e}")
        questions.note(self.run, reading={"n": self.n_read, "at": _when(), "reading": name, "asked": asked, "ok": not isinstance(got, Refused),
                                          "returned": got.reason if isinstance(got, Refused) else got})
        return got

    # ---- the four readings ----
    def read_plan(self, asked: dict) -> object:
        def go():
            p = W.plan(self.asked["id"])
            names = {r["material_code"]: r.get("material_name") or r["material_code"] for r in W.structures(p, "dims.dim_input_material")}
            plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
            keys = sorted({(k["input_code"], k["plant_code"]) for k in W.structures(p, "dims.ref_key_material") if k["plant_code"] in p["plants"]})
            prepares = {}
            for f in plan_acts.PLAN_FACTS:
                sc = reads.prepares(self.agent, f)
                prepares[f.replace("_", " ")] = "nowhere" if not sc else ("every plant" if "ALL" in sc else sorted(sc))
            left = self.loop.left() if self.loop else {"minutes": self.ceiling["minutes"], "cost": self.ceiling["cost"]}
            return {"plan": p["name"], "actuals_to": p.get("actuals_to"), "plants": [{"plant": pl, "name": plants.get(pl, pl)} for pl in p["plants"]],
                    "periods": W.periods(p)["plan"],
                    "key_materials": [{"material": m, "name": names.get(m, m), "plant": pl} for m, pl in keys],
                    "your_role_prepares": prepares,
                    "acts_handed": ["start_response", "keep_source (purchases at the plant)", "plan_purchases (purchases at the plant)",
                                    "set_transfers (material transfers at both plants)", "hold_bill (bills in use at the plant)"],
                    "responses_made": [{"response": r["n"], "name": r["name"], "acts_done": r["acts"]} for r in self.responses],
                    "ceiling_left": {"responses": self.ceiling["responses"] - len(self.responses), "acts_in_a_response": self.ceiling["acts"],
                                     "minutes": round(left["minutes"], 1), "cost": round(left["cost"], 2), "currency": self.ceiling["currency"]}}
        return self._read("the plan", asked, "plan.purchasing_plans", go)

    def read_balance(self, asked: dict) -> object:
        def go():
            from .material_balance import table_of
            p = self._plan(asked.get("response"))
            if isinstance(p, Refused):
                return p
            mat, plant = str(asked.get("material") or ""), str(asked.get("plant") or "")
            rows = sorted([r for r in W.balance(p) if r["input_code"] == mat and r["plant_code"] == plant], key=lambda r: r["period"])
            if not rows:
                return Refused(f"{p['name']} holds no balance of {mat or 'that material'} at {plant or 'that plant'} — the key materials at each plant are in the plan reading")
            life = rows[0].get("life")
            life = int(float(life)) if life not in (None, "") else None
            bills = W.structures(p, "dims.ref_making_bill")
            made_here = any(b["output_code"] == mat and b["plant_code"] == plant for b in bills)
            takes_here = any(b["input_code"] == mat and b["plant_code"] == plant for b in bills)
            unit = next((r.get("base_uom") for r in W.structures(p, "dims.dim_input_material") if r["material_code"] == mat), "") or ""
            periods = [r["period"] for r in rows]
            out = []
            for t in table_of(rows, life == 0, life, made_here, takes_here):
                x = {"row": t["name"], "from": t["src"], "values": {per: round(v) for per, v in zip(periods, t["v"])}}
                if t.get("mark"):
                    x["marked_short_or_below_cover"] = [per for per, m in zip(periods, t["mark"]) if m]
                out.append(x)
            return {"plan": p["name"], "material": mat, "plant": plant, "unit": unit, "fresh": life == 0, "periods": periods, "rows": out}
        return self._read("the balance", asked, "plan.material_purchases", go)

    def read_sources(self, asked: dict) -> object:
        def go():
            from .contracts import NUMBERS, on_file
            p = self._plan(asked.get("response"))
            if isinstance(p, Refused):
                return p
            mat, plant = str(asked.get("material") or ""), str(asked.get("plant") or "")
            contracts, _, _ = on_file()
            reg = [{"source": c["contract_code"], "name": c.get("contract_name") or c["contract_code"], "supplier": c.get("supplier") or "", "kind": c.get("kind"),
                    "state": c.get("state"), "price": c.get("price"), "lead_periods": c.get("lead_periods"),
                    "limits": {k: c.get(k) for k in NUMBERS if k not in ("price", "lead_periods") and c.get(k) is not None}}
                   for c in contracts if c.get("input_code") == mat and plant in str(c.get("plants") or "").split(",")]
            own = [{"source": o["contract_code"], "name": o.get("contract_name") or o["contract_code"], "supplier": o.get("supplier") or "", "kind": o.get("kind"),
                    "price": o.get("price"), "lead_periods": o.get("lead_periods")}
                   for o in W.own_sources(p["id"]) if o.get("input_code") == mat and plant in str(o.get("plants") or "").replace(";", ",").split(",")]
            return {"plan": p["name"], "material": mat, "plant": plant, "register": reg, "this_plan_own": own}
        return self._read("the sources", asked, "plan.purchasing_contracts", go)

    def read_bills(self, asked: dict) -> object:
        def go():
            p = self._plan(asked.get("response"))
            if isinstance(p, Refused):
                return p
            plant = str(asked.get("plant") or "")
            alts = [{"product": a["parent_material"], "bill": a["bill_code"], "bill_name": a.get("bill_name") or a["bill_code"], "approved": a.get("approved")}
                    for a in W.alternates(p) if a["plant_code"] == plant]
            held = [{"product": b["material_code"], "bill": b["bill_code"], "from": b["from_period"], "to": b["to_period"]}
                    for b in W.bills(p["id"]) if b["plant_code"] == plant]
            return {"plan": p["name"], "plant": plant, "other_bills_available": alts, "held_in_use": held}
        return self._read("the bills", asked, "plan.material_purchases", go)

    # ---- the five acts ----
    def _line(self, r: dict | None, step: str, ok: bool, says: str) -> None:
        questions.note(self.run, line={"response": r["name"] if r else "", "step": step, "ok": ok, "says": says, "plan": r["plan"] if r else None,
                                       "line": r.get("line") if r else None})

    def _act(self, n, step: str, fn) -> object:
        """An act on a response of this run: within the ceiling, through the checked act, kept as a line of the question."""
        from .agent import LOCK
        r = next((x for x in self.responses if x["n"] == n), None)
        if not r:
            made = ", ".join(str(x["n"]) for x in self.responses) or "none yet"
            return Refused(f"there is no response {n} on this run (responses made: {made}) — an act is made in a response of this run")
        if r["acts"] >= self.ceiling["acts"]:
            why = f"the ceiling is {self.ceiling['acts']} acts in a response — this would be act {r['acts'] + 1} in response {n}"
            self._line(r, step, False, "refused: " + why)
            return Refused(why)
        with LOCK:
            p = W.plan(r["plan"])
            checks, done = fn(p)
        why = "; ".join(c["says"] for c in checks if not c["ok"])
        if done:
            r["acts"] += 1
            st = W.history(r["plan"])["steps"]
            said = W.said(st[-1]) if st else step
            self._line(r, step, True, "done")
            return {"done": said, "response": n, "acts_done_in_response": r["acts"], "acts_left_in_response": self.ceiling["acts"] - r["acts"]}
        self._line(r, step, False, "refused: " + why)
        return Refused(why)

    def start_response(self, asked: dict) -> object:
        from .agent import LOCK
        name, line = " ".join(str(asked.get("name") or "").split()), " ".join(str(asked.get("line") or "").split())
        if len(self.responses) >= self.ceiling["responses"]:
            why = f"the ceiling is {self.ceiling['responses']} responses to a question — this would be response {len(self.responses) + 1}; you may go on in the responses made"
            self._line({"name": name or "a response", "plan": None}, "", False, "not started: " + why)
            return Refused(why)
        bad = [x for x in [("a name", name, NAME_MOST), ("a line", line, LINE_MOST)] if not x[1] or len(x[1]) > x[2]]
        if bad:
            return Refused("; ".join(f"{w} is needed, at most {m} characters" for w, _, m in bad))
        if any(r["name"].lower() == name.lower() for r in self.responses):
            return Refused(f"a response named {name!r} is made already on this run")
        with LOCK:
            checks, made, p = plan_acts.branch(self.agent, self.who, W.plan(self.asked["id"]), f"{self.asked['name']} — {name}", self.run)
            if made:
                with W.quiet():                                # the line is part of the making, the agent's words marked as its
                    p["line"], p["line_by"] = line, self.agent
                    W._save_plan(p)
        if not made:
            why = "; ".join(c["says"] for c in checks if not c["ok"])
            self._line({"name": name, "plan": None}, "", False, "not started: " + why)
            return Refused(why)
        r = {"n": len(self.responses) + 1, "name": name, "line": line, "plan": p["id"], "acts": 0}
        self.responses.append(r)
        self._line(r, "", True, f"a branch of {self.asked['name']}")
        return {"response": r["n"], "name": name, "a_copy_of": self.asked["name"], "acts_left_in_response": self.ceiling["acts"],
                "responses_left": self.ceiling["responses"] - len(self.responses)}

    def restate_line(self, asked: dict) -> object:
        """A response's one line said again once its result is read (ambiguity #436 (b)): the same one line, held to the same
        length and marked as the agent's; the last given stands. No act of the ceiling - no row of the plan changes."""
        from .agent import LOCK
        n, line = asked.get("response"), " ".join(str(asked.get("line") or "").split())
        r = next((x for x in self.responses if x["n"] == n), None)
        if not r:
            made = ", ".join(str(x["n"]) for x in self.responses) or "none yet"
            return Refused(f"there is no response {n} on this run (responses made: {made})")
        if not line or len(line) > LINE_MOST:
            return Refused(f"a line is needed, at most {LINE_MOST} characters")
        with LOCK:
            p = W.plan(r["plan"])
            if not p:
                return Refused(f"response {n} is no longer there")
            with W.quiet():
                p["line"], p["line_by"] = line, self.agent
                W._save_plan(p)
        r["line"] = line
        self._line(r, "its line said again", True, "done")
        return {"response": n, "line": line}

    def keep_source(self, asked: dict) -> object:
        from .material_balance import MFACT, own_source
        mat, plant, price = str(asked.get("material") or ""), str(asked.get("plant") or ""), asked.get("price")
        row = own_source(f"Spot {mat}", "", mat, plant, float(price or 0))
        got = self._act(asked.get("response"), "a source of its own",
                        lambda p: plan_acts.keep_source(self.agent, p, plant, MFACT, row, self.run))
        if isinstance(got, dict):
            got["source"] = row["contract_code"]
        return got

    def plan_purchases(self, asked: dict) -> object:
        from .material_balance import MFACT, fact_of
        mat, plant, src = str(asked.get("material") or ""), str(asked.get("plant") or ""), str(asked.get("source") or "")

        def go(p):
            ps = set(W.periods(p)["plan"]) if p else set()
            cells, bad = {}, []
            for x in asked.get("periods") or []:
                per, t = str(x.get("period") or ""), x.get("tonnes")
                if per not in ps:
                    bad.append(f"{per or 'a period'} is not a period of the plan")
                else:
                    cells[(mat, plant, src, per)] = float(t) if t is not None else None
            fact = MFACT if src.startswith("OWN-") else fact_of(W.register_sources().get(src))      # a spot source of its own is bought on the open market, as the script's
            return plan_acts.keep_purchases(self.agent, p, plant, (fact,), cells, bad, run=self.run)
        return self._act(asked.get("response"), "planned purchases", go)

    def set_transfers(self, asked: dict) -> object:
        mat, to, frm = str(asked.get("material") or ""), str(asked.get("to_plant") or ""), str(asked.get("from_plant") or "")

        def go(p):
            ps = set(W.periods(p)["plan"]) if p else set()
            moved, bad = {}, []
            for x in asked.get("periods") or []:
                per = str(x.get("period") or "")
                if per not in ps:
                    bad.append(f"{per or 'a period'} is not a period of the plan")
                else:
                    moved[(mat, to, frm, per)] = float(x.get("tonnes") or 0)
            return plan_acts.set_transfers(self.agent, p, mat, to, frm, moved, bad, run=self.run)
        return self._act(asked.get("response"), "a transfer", go)

    def hold_bill(self, asked: dict) -> object:
        plant, bill, reason = str(asked.get("plant") or ""), str(asked.get("bill") or ""), " ".join(str(asked.get("reason") or "").split())
        if len(reason) > REASON_MOST:
            return Refused(f"a reason is at most {REASON_MOST} characters")
        picked = [(str(m), plant, bill) for m in asked.get("products") or []]
        return self._act(asked.get("response"), "another bill in use",
                         lambda p: plan_acts.hold_bills(self.agent, p, picked, str(asked.get("from_period") or ""), str(asked.get("to_period") or ""), reason, self.run))

    def operations(self) -> list[Operation]:
        s = {"type": "string"}
        mat = {**s, "description": "A material's code, as the plan reading names it."}
        plant = {**s, "description": "A plant's code, as the plan reading names it."}
        return [
            Operation("read_plan", "Read the plan asked on: its plants, periods, key materials at each plant, what your role prepares and where, the acts you are handed, the responses made so far and what is left of the ceiling. Read it first.",
                      {}, self.read_plan),
            Operation("read_balance", "Read the balance of one material at one plant, period by period, as the planner's material balance shows it: opening stock, receipts, planned purchases, transfers, usage, and the closing or shortfall — in the person's plan or in a response of this run.",
                      {"response": RESPONSE, "material": mat, "plant": plant}, self.read_balance),
            Operation("read_sources", "Read the sources a material can be bought from at a plant: the business's register (supplier, kind, price, limits, lead time) and the plan's own sources.",
                      {"response": RESPONSE, "material": mat, "plant": plant}, self.read_sources),
            Operation("read_bills", "Read the bills of materials available at a plant other than those in use for its products, and the other bills already held in use, with their periods.",
                      {"response": RESPONSE, "plant": plant}, self.read_bills),
            Operation("start_response", "Start a response: a whole copy of the person's plan as they asked on it, which you then work with the acts. Give a short name and one line on what it trades.",
                      {"name": {**s, "description": f"A short name for the response, at most {NAME_MOST} characters."},
                       "line": {**s, "description": f"One line on what the response trades, at most {LINE_MOST} characters."}}, self.start_response),
            Operation("restate_line", "Say a response's one line again, once you have read what the response does; the last line given stands. Not counted among the acts of a response.",
                      {"response": {"type": "integer", "description": "The number of a response made on this run."},
                       "line": {**s, "description": f"The response's one line, at most {LINE_MOST} characters."}}, self.restate_line),
            Operation("keep_source", "Keep a source of the response's own for a material at a plant, bought on the open market at the price given; the build names it and returns its code for plan_purchases.",
                      {"response": {"type": "integer", "description": "The number of a response made on this run."}, "material": mat, "plant": plant,
                       "price": {"type": "number", "description": "The price a unit of the material."}}, self.keep_source),
            Operation("plan_purchases", "Plan purchases of a material at a plant on a source, a quantity for each period it arrives in, in a response.",
                      {"response": {"type": "integer", "description": "The number of a response made on this run."}, "material": mat, "plant": plant,
                       "source": {**s, "description": "A source's code, from read_sources or keep_source."}, "periods": PERIODS}, self.plan_purchases),
            Operation("set_transfers", "Set the transfers of a material between two plants in a response: the net quantity into the receiving plant from the other, for each period.",
                      {"response": {"type": "integer", "description": "The number of a response made on this run."}, "material": mat,
                       "to_plant": {**s, "description": "The plant receiving."}, "from_plant": {**s, "description": "The plant sending."}, "periods": PERIODS}, self.set_transfers),
            Operation("hold_bill", "Hold another bill in use for products at a plant, from one period to another, in a response, with the reason.",
                      {"response": {"type": "integer", "description": "The number of a response made on this run."}, "plant": plant,
                       "bill": {**s, "description": "A bill's code, from read_bills."},
                       "products": {"type": "array", "items": s, "description": "The products' codes, from read_bills."},
                       "from_period": {**s, "description": "The first period, a period of the plan."}, "to_period": {**s, "description": "The last period, a period of the plan."},
                       "reason": {**s, "description": f"Why, as a planner would type it, at most {REASON_MOST} characters."}}, self.hold_bill),
        ]
