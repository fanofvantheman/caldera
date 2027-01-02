"""What a model answering for an agent is handed (ambiguity #434 (d)–(g)): four readings and five acts, declared by the build,
and the words that open the conversation. The loop that drives the model over them is the chassis's (`chassis.agent`).

**Readings** — each returns the build's own rows, and each is let through by the test that lists, to the person who asked,
the page showing the same thing (`face.opens`, the menu's own test, written once): an agent sees what the person it answers
would, and acts as its own role allows (ambiguity #435):

  read_plan       the plants the plan buys for, its periods, the key materials at each plant, the role it is of, the acts
                  the agent is handed with whose each is to push at each plant (#449 (d)), the responses made and what is
                  left of the ceiling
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

from . import levers, opens, plan_acts, questions, reads, reviews, wordings
from . import purchasing_plan as W

NAME_MOST, LINE_MOST, REASON_MOST = 40, 240, 160
LEVER_MOST, WHOSE_MOST, UNSEEN_MOST = 40, 60, 6
SAY_LEVER = ("ruled out", "another role's", "could not be read")
GUIDE_SAID = ("follows the guide", "departs from it")
STRATEGY_SAID = ("follows the strategy", "departs from it")        # the recommendation's field on the business's strategy (ambiguity #456 (f))
# which reading shows the room of each act the build has (ambiguity #439 (b))
ROOM = {"alternate_bill": "read_bills", "call_off": "read_sources", "buy": "read_sources", "transfer_in": "read_lanes, and read_balance at the other plant",
        "transfer_out": "read_lanes, and read_balance at the other plant", "shares": "read_balance", "make": "read_storage", "pack": "read_storage", "sell": "read_balance"}

# the model's part of what an agent is told, as the wording in force names it (face/wordings.py; ambiguity #440 (a))
SYSTEM = wordings.in_force()["text"]


def _levers_said() -> str:
    """The kinds of lever as the model is told them: the planning model's register, in its order (#439 (a), #437)."""
    try:
        rows = q("select family_name, says from dims.ref_lever_family order by ord")
    except Exception:                                  # noqa: BLE001 — a warehouse before the register
        rows = []
    return "\n".join(f"- {r['family_name']}: {r['says']}." for r in rows)


def _said(ceiling: dict) -> dict:
    c = ceiling
    return {"name_most": NAME_MOST, "line_most": LINE_MOST, "reason_most": REASON_MOST, "responses": c["responses"], "acts": c["acts"],
            "minutes": f"{c['minutes']:g}", "cost": f"{c['cost']:,.2f}", "currency": c["currency"]}


def instructions(ceiling: dict) -> str:
    """The standing instructions as sent under a ceiling - kept with each question they answer (ambiguity #436 (c)), in the
    wording in force (#440 (a))."""
    return wordings.in_force()["text"].format(**_said(ceiling), levers=_levers_said())


def wording() -> str:
    """The name of the wording in force, named on each question (#440 (d))."""
    return wordings.in_force()["name"]


def opening(words: str, asked: dict, gaps: list[dict] | None = None) -> str:
    """The first message (#455 (g)): the gaps the person asks to be closed, as the build read them at the ask, then their words."""
    import json
    if not gaps:                                         # a question asked before a question named a gap
        return f"The person's question, as they asked it: \"{words}\"\n\nThey asked it on their plan \"{asked['name']}\"."
    said = f"The person's own words, added to the gaps: \"{words}\"" if words else "The person added no words."
    return (f"The person asks you to close these gaps of their plan \"{asked['name']}\", as the build read them when they asked:\n"
            + json.dumps(gaps, indent=1, ensure_ascii=False) + f"\n\n{said}")


def _when() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


# the acts an agent is handed that enter a fact: the act, the facts it enters, what it does (#449 (d))
ACTS_HANDED = (("keep_source", ("purchases_open_market",), "keeps a source of the option's own, bought on the open market, at a plant"),
               ("plan_purchases", ("purchases_under_contract", "purchases_open_market"), "plans purchases on a source at a plant"),
               ("set_transfers", ("material_transfers",), "sets transfers of a material between two plants"),
               ("hold_bill", ("bills_in_use",), "holds another bill in use for products at a plant"))

RESPONSE = {"type": ["integer", "null"], "description": "The number of an option made on this run; null for the person's plan as it stands."}
PERIODS = {"type": "array", "description": "A quantity for each period it applies to.",
           "items": {"type": "object", "properties": {"period": {"type": "string", "description": "A period of the plan, as the plan reading names it."},
                                                      "tonnes": {"type": "number", "description": "The quantity, in the material's unit."}},
                     "required": ["period", "tonnes"], "additionalProperties": False}}


class Answering:
    """One question being answered by a model: the agent, the person, the plan asked on, the run, the ceiling as it stood —
    and the options made, each its number, name, line, branch and acts done."""

    def __init__(self, agent: str, who: str, asked: dict, run: str, ceiling: dict) -> None:
        self.agent, self.who, self.asked, self.run, self.ceiling = agent, who, asked, run, ceiling
        self.responses: list[dict] = []
        self.loop = None
        self.n_read = len((questions.one(run) or {}).get("readings") or [])      # the gaps asked from are the first reading (#455 (g))

    def said(self) -> dict:
        return _said(self.ceiling)

    # ---- where a reading or an act reaches ----
    def _plan(self, n) -> dict | Refused:
        if n is None:                                       # the plan as it stood when asked, whatever is done in it meanwhile (#444 (h))
            p = W.plan(self.asked["id"])
            return W.as_at(p, (questions.one(self.run) or {}).get("point")) if p else Refused("the plan asked on is no longer there")
        r = next((x for x in self.responses if x["n"] == n), None)
        if not r:
            made = ", ".join(str(x["n"]) for x in self.responses) or "none yet"
            return Refused(f"there is no option {n} on this run (options made: {made}) — a reading reaches the plan asked on and the options of this run")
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
            p = self._plan(None)
            names = {r["material_code"]: r.get("material_name") or r["material_code"] for r in W.structures(p, "dims.dim_input_material")}
            plants = {r["node_code"]: r["node_name"] for r in q("select node_code, node_name from dims.dim_node")}
            keys = sorted({(k["input_code"], k["plant_code"]) for k in W.structures(p, "dims.ref_key_material") if k["plant_code"] in p["plants"]})
            acts = []                                   # each act handed, the fact it enters and whose it is to push at each plant (#449 (d))
            for act, facts, said in ACTS_HANDED:
                acts.append({"act": act, "does": said, "fact": " or ".join(f.replace("_", " ") for f in facts), "in_an_option": "may be entered, whoever prepares it",
                             "whose_to_push": {pl: "; ".join(dict.fromkeys(plan_acts.whose(p, f, pl)["said"] for f in facts)) for pl in p["plants"]}})
            left = self.loop.left() if self.loop else {"minutes": self.ceiling["minutes"], "cost": self.ceiling["cost"]}
            return {"plan": p["name"], "actuals_to": p.get("actuals_to"), "plants": [{"plant": pl, "name": plants.get(pl, pl)} for pl in p["plants"]],
                    "periods": W.periods(p)["plan"],
                    "key_materials": [{"material": m, "name": names.get(m, m), "plant": pl} for m, pl in keys],
                    "this_plan_is_of": W.role_name(W.role_of(p)[0]),
                    "acts_handed": [{"act": "start_response", "does": "makes an option: a whole copy of the plan as it stood when asked"}] + acts,
                    "note": "in an option any fact may be entered, whoever prepares it; only the push is held to the fact's owner, so a step on another role's fact "
                            "is that role's to push, and the option's line says whose",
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
            demand = str(asked.get("demand") or "as planned")
            at = levers.share(self.agent)
            factor = 1.0 + at if demand == "above plan" else 1.0 - at if demand == "below plan" else 1.0
            rows = sorted([r for r in W.balance(p, factor) if r["input_code"] == mat and r["plant_code"] == plant], key=lambda r: r["period"])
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
            return {"plan": p["name"], "material": mat, "plant": plant, "unit": unit, "fresh": life == 0, "periods": periods, "rows": out,
                    "demand": demand if factor == 1.0 else f"{demand}: the requirement {at:.0%} {'above' if factor > 1 else 'below'} plan in every period, nothing else moved"}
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
        """An act on an option of this run: within the ceiling, through the checked act, kept as a line of the question."""
        from .agent import LOCK
        r = next((x for x in self.responses if x["n"] == n), None)
        if not r:
            made = ", ".join(str(x["n"]) for x in self.responses) or "none yet"
            return Refused(f"there is no option {n} on this run (options made: {made}) — an act is made in an option of this run")
        if r["acts"] >= self.ceiling["acts"]:
            why = f"the ceiling is {self.ceiling['acts']} acts in an option — this would be act {r['acts'] + 1} in option {n}"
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
            why = f"the ceiling is {self.ceiling['responses']} options to a question — this would be option {len(self.responses) + 1}; you may go on in the options made"
            self._line({"name": name or "a response", "plan": None}, "", False, "not started: " + why)
            return Refused(why)
        bad = [x for x in [("a name", name, NAME_MOST), ("a line", line, LINE_MOST)] if not x[1] or len(x[1]) > x[2]]
        if bad:
            return Refused("; ".join(f"{w} is needed, at most {m} characters" for w, _, m in bad))
        if any(r["name"].lower() == name.lower() for r in self.responses):
            return Refused(f"an option named {name!r} is made already on this run")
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

    def _response(self, n) -> dict | Refused:
        r = next((x for x in self.responses if x["n"] == n), None)
        if not r:
            made = ", ".join(str(x["n"]) for x in self.responses) or "none yet"
            return Refused(f"there is no option {n} on this run (options made: {made})")
        return r

    def restate(self, asked: dict) -> object:
        """A response's name, line and the levers it pulls said again together once its result is read (ambiguity #439 (f)
        (i)): each held to its length and marked as the agent's; the last said stands. The levers are kinds from the register,
        or one of its own in a few words. No act of the ceiling - no row of the plan changes."""
        from .agent import LOCK
        r = self._response(asked.get("response"))
        if isinstance(r, Refused):
            return r
        name, line = " ".join(str(asked.get("name") or "").split()), " ".join(str(asked.get("line") or "").split())
        said = [" ".join(str(x or "").split()) for x in asked.get("levers") or []]
        known = {f["family"]: f["family_name"] for f in q("select family, family_name from dims.ref_lever_family")}
        bad = [w for w, x, m in (("a name", name, NAME_MOST), ("a line", line, LINE_MOST)) if not x or len(x) > m]
        bad += [f"a lever of {x!r} is longer than {LEVER_MOST} characters" for x in said if len(x) > LEVER_MOST]
        if not said:
            bad.append("the levers it pulls are needed - a kind from the list, or one of your own in a few words")
        if bad:
            return Refused("; ".join(bad) + (f" (a name at most {NAME_MOST} characters, a line at most {LINE_MOST})" if any(w in ("a name", "a line") for w in bad) else ""))
        levers_ = [known.get(x, next((v for k, v in known.items() if v.lower() == x.lower()), x)) for x in said if x]
        with LOCK:
            p = W.plan(r["plan"])
            if not p:
                return Refused(f"response {asked.get('response')} is no longer there")
            with W.quiet():
                p["line"], p["line_by"] = line, self.agent
                W._save_plan(p)
            questions.say(self.run, "restated", {"name": name, "line": line, "levers": levers_, "at": _when()}, key=r["plan"])
        r["line"], r["said_name"] = line, name
        self._line(r, "said again", True, "done")
        return {"response": r["n"], "name": name, "line": line, "levers": levers_}

    def say_lever(self, asked: dict) -> object:
        """A line on a kind of lever (ambiguity #439 (f) (ii)): ruled out and why, another role's and whose, or could not be
        read and what was missing. Used is never said: it is read from the options that name the kind."""
        fam = " ".join(str(asked.get("lever") or "").split())
        said = str(asked.get("said") or "")
        why, whose = " ".join(str(asked.get("why") or "").split()), " ".join(str(asked.get("whose") or "").split())
        known = {f["family"]: f["family_name"] for f in q("select family, family_name from dims.ref_lever_family")}
        acts = q("select response, response_name, family from dims.ref_response")
        act = next((a for a in acts if fam.lower() in (a["response"].lower(), a["response_name"].lower())), None)   # one act inside a kind (#446 (e))
        name = act["response_name"] if act else known.get(fam) or next((v for v in known.values() if v.lower() == fam.lower()), None) or fam
        kind = next((k for k, v in known.items() if v == name), None)
        if said not in SAY_LEVER:
            return Refused(f"said is one of: {', '.join(SAY_LEVER)} - used is read from the options that pull it, never said")
        if not fam or len(fam) > LEVER_MOST:
            return Refused(f"a lever is needed: a kind from the list, or one of your own in at most {LEVER_MOST} characters")
        if not why or len(why) > REASON_MOST:
            return Refused(f"why is needed, at most {REASON_MOST} characters")
        if said == "another role's" and (not whose or len(whose) > WHOSE_MOST):
            return Refused(f"whose it is is needed for another role's, at most {WHOSE_MOST} characters")
        if name == known.get("accept"):
            return Refused("accept is the plan asked on: it is weighed by the recommendation, not said here")
        if said == "ruled out" and kind and not any(a["family"] == kind for a in acts):      # the build's limit, not the agent's (#446 (f))
            return Refused(f"no act is held for {name} here - that is the build's limit, not a lever you ruled out: say could not be read, "
                           "or say it as a limit no reading showed")
        if said == "ruled out" and act:
            from . import levers
            pulled = {x for r in self.responses if W.plan(r["plan"]) for x in levers.acts_of(W.plan(r["plan"]), W.history(r["plan"])["steps"])}
            if act["response"] in pulled:
                return Refused(f"{name} is pulled by an option of yours - it cannot be ruled out; another act of the same kind can")
        questions.say(self.run, "lever_lines", {"lever": name, "said": said, "why": why, "whose": whose if said == "another role's" else "", "at": _when()}, key=name)
        return {"lever": name, "said": said}

    def recommend(self, asked: dict) -> object:
        """The recommendation (ambiguity #439 (f) (iii)): one option of this run, or accept (null), with why and what it gives
        up - a field of the question the build holds to one; the last standing."""
        n = asked.get("response")
        why, gives = " ".join(str(asked.get("why") or "").split()), " ".join(str(asked.get("gives_up") or "").split())
        if n is not None:
            r = self._response(n)
            if isinstance(r, Refused):
                return r
        bad = [w for w, x, m in (("why", why, LINE_MOST), ("what it gives up", gives, REASON_MOST)) if not x or len(x) > m]
        if bad:
            return Refused("; ".join(f"{w} is needed" for w in bad) + f" (why at most {LINE_MOST} characters, what it gives up at most {REASON_MOST})")
        extra = self._recommend_extra(asked)
        if isinstance(extra, Refused):
            return extra
        rec = {"response": r["plan"] if n is not None else "accept", "name": (r.get("said_name") or r["name"]) if n is not None else "accept",
               "why": why, "gives_up": gives, "at": _when(), **extra}
        questions.say(self.run, "recommended", rec)
        return {"recommended": rec["name"]}

    def _recommend_extra(self, asked: dict) -> dict | Refused:
        """Whether the recommendation follows the business's guide or departs from it, and why in a few words (#440 (c)).
        The build refuses nothing by the guide; it asks only that the field be said."""
        g = " ".join(str(asked.get("guide") or "").split())
        why = " ".join(str(asked.get("guide_why") or "").split())
        if g not in GUIDE_SAID:
            return Refused(f"guide is one of: {', '.join(GUIDE_SAID)}")
        if not why or len(why) > REASON_MOST:
            return Refused(f"why it follows or departs from the guide is needed, at most {REASON_MOST} characters")
        st = " ".join(str(asked.get("strategy") or "").split())
        st_why = " ".join(str(asked.get("strategy_why") or "").split())
        if st not in STRATEGY_SAID:              # #456 (f): said, never judged — nothing else is refused by the strategy
            return Refused(f"strategy is one of: {', '.join(STRATEGY_SAID)}")
        if not st_why or len(st_why) > REASON_MOST:
            return Refused(f"why it follows or departs from the strategy is needed, at most {REASON_MOST} characters")
        return {"guide": g, "guide_why": why, "strategy": st, "strategy_why": st_why}

    def read_guide(self, asked: dict) -> object:
        """The business's guide for an option (#440 (c)): read, not sent — kept with the question as every reading is, and the
        guide as it stood named on the question."""
        def go():
            from . import agent_told
            rows = agent_told.standing()
            v = agent_told.version()
            questions.say(self.run, "guide", {"version": v, "statements": [r["statement"] for r in rows], "at": _when()})
            return {"guide": [{"order": r["ord"], "statement": r["statement"]} for r in rows], "as_it_stands_since": v or None,
                    "note": "the business's standing preference among options, held loosely: follow it, or depart from it and say why"
                            if rows else "the business has set no guide"}
        return self._read("the guide", asked, "plan.purchasing_plans", go)

    def read_strategy(self, asked: dict) -> object:
        """The business's strategy (ambiguity #456 (f)): its statements, and its priority for the cells the sales of the gaps
        asked from fall in — the scope narrows, it does not move. Kept with the question, the strategy as it stood named on it."""
        def go():
            from calc.gaps import priority_of
            from . import strategy as ST
            rec = questions.one(self.run) or {}
            keys = {(g["material"], g["plant"]) for g in rec.get("gaps") or []}
            cells = ST.priority()
            by = {(c["channel"], c["sub_channel"] or "", c["category_code"]): c["priority"] for c in cells}
            seen = {}
            gz = levers.worked(self._plan(None)).get("gaps") if keys else None
            acc = {r["account_code"]: (r["channel"], r["sub_channel"]) for r in q("select account_code, channel, sub_channel from dims.dim_account")}
            cat = {r["material_code"]: (r["category_code"], r["category_name"]) for r in q("select material_code, category_code, category_name from dims.dim_material")}
            for d in (gz or {}).get("detail") or []:
                if d.get("kind") == "short" and (d["input_code"], d["plant_code"]) in keys and d.get("account_code"):
                    ch, sc = acc.get(d["account_code"]) or (None, None)
                    cc, cn = cat.get(d["material_code"]) or (None, None)
                    seen[(ch, sc, cn)] = priority_of(by, ch, sc, cc)
            sts = ST.statements()
            v = ST.version()
            questions.say(self.run, "strategy", {"version": v, "statements": [r["statement"] for r in sts],
                                                 "cells": [{"channel": k[0], "sub_channel": k[1] or "", "category": k[2], "priority": p or "not said"} for k, p in sorted(seen.items(), key=str)],
                                                 "at": _when()})
            return {"statements": [r["statement"] for r in sts], "as_it_stands_since": v or None,
                    "priority_of_the_cells_the_gaps_sales_fall_in": [{"channel": k[0], "sub_channel": k[1], "category": k[2], "priority": p or "not said"}
                                                                     for k, p in sorted(seen.items(), key=str)],
                    "note": "the business's, held loosely: say with your recommendation whether it follows the strategy or departs from it, and why. "
                            "Where share is a cell's priority the sales an option would lose there are read in cases and net revenue, where margin is in profit; "
                            "the plan holds no market size, so share itself is not worked. The statements' order is the order they are read in, nothing more"
                            if sts or cells else "the business has set no strategy"}
        return self._read("the strategy", asked, "plan.purchasing_plans", go)

    def say_unseen(self, asked: dict) -> object:
        """A limit it could not see (ambiguity #439 (f) (iv)), six at most: the limit, what it saw, the two ends the truth lies
        between, and whose fact it is - in words."""
        cur = (questions.one(self.run) or {}).get("unseen") or []
        if len(cur) >= UNSEEN_MOST:
            return Refused(f"at most {UNSEEN_MOST} limits unseen are kept for a question")
        x = {k: " ".join(str(asked.get(k) or "").split()) for k in ("limit", "saw", "low_end", "high_end", "whose")}
        bad = [k for k, v in x.items() if not v or len(v) > REASON_MOST]
        if bad:
            return Refused(f"each of {', '.join(bad)} is needed, at most {REASON_MOST} characters")
        questions.say(self.run, "unseen", {**x, "at": _when()})
        return {"kept": len(cur) + 1, "left": UNSEEN_MOST - len(cur) - 1}

    # ---- the readings of #439: the levers, the lanes, storage, a response's figures ----
    def read_levers(self, asked: dict) -> object:
        def go():
            p = self._plan(None)
            mat, plant = str(asked.get("material") or ""), str(asked.get("plant") or "")
            if (mat, plant) not in {(k["input_code"], k["plant_code"]) for k in W.structures(p, "dims.ref_key_material")}:
                return Refused(f"{mat or 'that material'} is not a key material at {plant or 'that plant'} in the plan - the plan reading lists them")
            fams = q("select family, family_name, says from dims.ref_lever_family order by ord")
            resp = q("select response, response_name, fact, answers, family from dims.ref_response order by ord")
            out = []
            for f in fams:
                if f["family"] == "accept":
                    out.append({"lever": f["family_name"], "says": f["says"], "here": "the plan asked on, as it stands - no option is made for it"})
                    continue
                mine = []
                for x in resp:
                    if x["family"] != f["family"] or "short" not in str(x["answers"] or "").split(","):
                        continue
                    w = plan_acts.whose(p, x["fact"], plant)       # whose to push, from the plan's role (#449 (d))
                    mine.append({"act": x["response_name"], "fact": x["fact"].replace("_", " "),
                                 "whose": "this plan's role" if w["mine"] else f"another role's to push: {w['said']} - it may still be entered in an option",
                                 "its_room_is_read_in": ROOM.get(x["response"], "the balance")})
                out.append({"lever": f["family_name"], "says": f["says"], "here": mine or "nothing here pulls it for a shortage"})
            return {"material": mat, "plant": plant, "levers": out}
        return self._read("the levers", asked, "plan.purchasing_plans", go)

    def read_lanes(self, asked: dict) -> object:
        def go():
            from calc import freight as F
            p = self._plan(asked.get("response"))
            if isinstance(p, Refused):
                return p
            plant = str(asked.get("plant") or "")
            main = levers.source(p)
            lanes = [l for l in q("select from_plant, to_plant, mode, capacity_tonnes, note from dims.ref_plant_lane order by 1, 2") if plant in (l["from_plant"], l["to_plant"])]
            if not lanes:
                return Refused(f"no lane runs to or from {plant or 'that plant'}")
            rates = q("select from_plant, to_plant, rate_from, rate_per_pallet from dims.reg_freight_rate order by rate_from")
            moved = q("select input_code, from_plant, to_plant, period, quantity from plan.transfer_act where version_id = ?", main) if main else []
            periods = W.periods(p)["plan"]
            out = []
            for l in lanes:
                k = (l["from_plant"], l["to_plant"])
                m_main = {per: round(sum(float(t["quantity"] or 0) for t in moved if (t["from_plant"], t["to_plant"]) == k and t["period"] == per)) for per in periods}
                m_this = {per: round(sum(float(t["quantity"] or 0) for t in W.transfers(p["id"]) if (t["from_plant"], t["to_plant"]) == k and t["period"] == per)) for per in periods}
                out.append({"from": l["from_plant"], "to": l["to_plant"], "mode": l["mode"], "can_carry_a_period": l["capacity_tonnes"], "note": l["note"],
                            "rate_a_pallet_in_force": [{"from": r["rate_from"], "rate": r["rate_per_pallet"]} for r in rates if (r["from_plant"], r["to_plant"]) == k],
                            "main_plan_moves": {k_: v for k_, v in m_main.items() if v}, "this_plan_moves": {k_: v for k_, v in m_this.items() if v}})
            return {"plan": p["name"], "main_plan": main, "plant": plant, "unit": "tonnes", "lanes": out,
                    "note": "what a lane can carry is a period's; the main plan's moves are as it stands, this plan's as it holds them"}
        return self._read("the lanes", asked, "plan.transfers", go)

    def read_storage(self, asked: dict) -> object:
        def go():
            p = self._plan(asked.get("response"))
            if isinstance(p, Refused):
                return p
            plant = str(asked.get("plant") or "")
            main = levers.source(p)
            rows = q("""select storage_class, period, own_pallets, working_limit, peak_pallets, overflow_pallets, overflow_rate from plan.storage_load
                        where version_id = ? and node_code = ? order by storage_class, period""", main, plant) if main else []
            if not rows:
                return Refused(f"no storage is declared at {plant or 'that plant'} in the main plan this plan reads")
            keys = {k["input_code"] for k in W.structures(p, "dims.ref_key_material") if k["plant_code"] == plant}
            pos = [{"material": a["item_code"], "class": a["storage_class"], "units_a_position": a["units_per_pallet"], "unit": a["unit"]}
                   for a in q("select item_code, storage_class, units_per_pallet, unit from dims.ref_storage_attribute where item_kind = 'input'") if a["item_code"] in keys]
            by: dict = {}
            for r in rows:
                c = by.setdefault(r["storage_class"], {"own_positions": r["own_pallets"], "working_limit": r["working_limit"], "overflow_positions": r["overflow_pallets"],
                                                       "overflow_rate_a_position_week": r["overflow_rate"], "main_plan_at_peak": {}})
                c["main_plan_at_peak"][r["period"]] = round(float(r["peak_pallets"] or 0))
            for r in levers.storage(p):                    # its own balance's positions beside the main plan's (#446 (d)), shortages made good (#448 (c))
                if r["plant"] == plant and r["class"] in by:
                    by[r["class"]].setdefault("this_plan_at_peak", {})[r["period"]] = round(r["peak"])
                    if r.get("short", 0) > 0.5:
                        by[r["class"]].setdefault("of_which_what_it_is_short_of", {})[r["period"]] = round(r["short"])
            return {"plan": p["name"], "main_plan": main, "plant": plant, "classes": by, "key_materials_a_position": pos,
                    "note": "the main plan as it stands, stock below nothing taking no room; this plan or option with every shortage made good as it falls - "
                            "what its balance falls short in a period counted as received in that period - so what it is short of takes the room it would take"}
        return self._read("storage", asked, "plan.storage", go)

    def read_response(self, asked: dict) -> object:
        def go():
            r = self._response(asked.get("response"))
            if isinstance(r, Refused):
                return r
            own, b = self._plan(None), W.plan(r["plan"])
            mat, plant = str(asked.get("material") or ""), str(asked.get("plant") or "")
            base, w = levers.worked(own), levers.worked(b)
            ms = (w["gaps"] or {}).get("measures") or []
            rec = dict(questions.one(self.run) or {})
            rec.update(made={x["plan"]: W.plan(x["plan"]) for x in self.responses if W.plan(x["plan"])}, own_there=True, running=False)
            t = levers.table(rec, mat, plant, ms[0]["measure"] if ms else "", (mat, plant), "planned", self.who)
            row = next((x for x in t["rows"] if x["key"] == b["id"]), {})
            from . import gaps as GA
            return {"response": r["n"], "material": mat, "plant": plant,
                    "sales_lost_by_the_business_priority": {"this_option": GA.lost_by_priority(w["gaps"], {(mat, plant)}),
                                                            "the_plan_asked_on": GA.lost_by_priority(base["gaps"], {(mat, plant)})},
                    "against_accept": {m["name"]: round((levers.against(w["gaps"], mat, plant, m["measure"]) or 0) - (levers.against(base["gaps"], mat, plant, m["measure"]) or 0))
                                       for m in ms},
                    "first_short_here": row.get("first_short"), "must_be_pulled_by": row.get("pulled"), "too_late": row.get("too_late"), "the_plan_closes": t.get("close"),
                    "rows_changed": row.get("n_rows"), "other_owners_who_must_agree": next((x["owners"] for x in t["disturbs"] if x["key"] == b["id"]), []),
                    "left_to_be_bought": [{k: x[k] for k in ("fact", "how", "material", "plant", "qty", "worst", "from", "value", "role", "people") if x.get(k) not in (None, "")}
                                          for x in t["left"] if x.get("key") == b["id"]],      # planned in the option on another role's fact, and not planned (#449 (e))
                    "health": {"state": (row.get("quick") or {}).get("state"), "reached_on": (row.get("quick") or {}).get("fact")},
                    "health_by_fact": [{"fact": h["fact"], "state_as_it_stands": h["state"], "against_the_plan_asked_on": h["against"],
                                        "new_or_worse": [{"issue": i["says"], "is": i["against"], "state": i["state"], **({"whose": i["whose"]} if i.get("whose") else {})}
                                                         for i in h.get("issues") or [] if i.get("against") in ("new", "worse")],
                                        "standing_already": h.get("n_standing", 0),
                                        **({"another_roles": h["others"]} if h.get("others") else {})} for h in row.get("health") or []],
                    "standing_already_in_the_plan_asked_on": [{"fact": x["fact"], "state": x["state"], "issues": x["n"], "the_worst": x["worst"], "whose": x["whose"]}
                                                              for x in t.get("standing") or []],
                    "note": "against accept is this option's gaps at the material and plant less the plan asked on's, in each measure money is read in; figures are not added across materials. "
                            "Health is told fact by fact, each by its own test, the worst first: would be refused, over a limit, carries a gap, holds, nothing of it here. "
                            "An option answers for what it changes: its health is the worst of its issues new or worse against the plan asked on - a balance, a store, a lane or a row - "
                            "and an issue standing already there is said once, with whose it is, and held against no option. Storage is read with every shortage made good as it falls. "
                            "Sales lost by the business's priority: the sales a shortage loses here, by the priority of their cell - share read in cases and net revenue, margin and not said in profit; "
                            "the readings stand side by side and are never added"}
        return self._read("an option's figures", asked, "plan.purchasing_plans", go)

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

    def _recommend_asks(self) -> dict:
        return {"guide": {"type": "string", "enum": list(GUIDE_SAID), "description": "Whether the recommendation follows the business's guide or departs from it."},
                "guide_why": {"type": "string", "description": f"Why, in a few words, at most {REASON_MOST} characters."},
                "strategy": {"type": "string", "enum": list(STRATEGY_SAID), "description": "Whether the recommendation follows the business's strategy or departs from it."},
                "strategy_why": {"type": "string", "description": f"Why, in a few words, at most {REASON_MOST} characters."}}

    def operations(self) -> list[Operation]:
        s = {"type": "string"}
        mat = {**s, "description": "A material's code, as the plan reading names it."}
        plant = {**s, "description": "A plant's code, as the plan reading names it."}
        n_ = {"type": "integer", "description": "The number of an option made on this run."}
        return [
            Operation("read_plan", "Read the plan asked on: its plants, periods, key materials at each plant, the role it is of, the acts you are handed with whose each is to push at each plant, the options made so far and what is left of the ceiling. Read it first.",
                      {}, self.read_plan),
            Operation("read_balance", "Read the balance of one material at one plant, period by period, as the planner's material balance shows it: opening stock, receipts, planned purchases, transfers, usage, and the closing or shortfall — in the person's plan or in an option of this run; as planned, or with demand a set share above or below plan in every period.",
                      {"response": RESPONSE, "material": mat, "plant": plant,
                       "demand": {"type": "string", "enum": ["as planned", "above plan", "below plan"], "description": "The demand the balance is read at."}}, self.read_balance),
            Operation("read_sources", "Read the sources a material can be bought from at a plant: the business's register (supplier, kind, price, limits, lead time) and the plan's own sources.",
                      {"response": RESPONSE, "material": mat, "plant": plant}, self.read_sources),
            Operation("read_bills", "Read the bills of materials available at a plant other than those in use for its products, and the other bills already held in use, with their periods.",
                      {"response": RESPONSE, "plant": plant}, self.read_bills),
            Operation("start_response", "Start an option: a whole copy of the person's plan as they asked on it, which you then work with the acts. Give a short name and one line on what it trades.",
                      {"name": {**s, "description": f"A short name for the option, at most {NAME_MOST} characters."},
                       "line": {**s, "description": f"One line on what the option trades, at most {LINE_MOST} characters."}}, self.start_response),
            Operation("restate", "Say an option's name, its one line and the levers it pulls again, once you have read what it does; the last said stands. Not an act.",
                      {"response": n_, "name": {**s, "description": f"Its name, at most {NAME_MOST} characters."},
                       "line": {**s, "description": f"Its one line, at most {LINE_MOST} characters: whether it covers or eases, from when to when, what it leaves to others."},
                       "levers": {"type": "array", "items": s, "description": f"The kinds of lever it pulls, by their names in the list, or one of your own in at most {LEVER_MOST} characters."}}, self.restate),
            Operation("read_levers", "Read the levers for a material at a plant: each kind of lever, the acts this business has under it for a shortage, whether each is this plan's role's to push there or whose it is, and which reading shows its room.",
                      {"material": mat, "plant": plant}, self.read_levers),
            Operation("read_lanes", "Read the lanes to and from a plant: what each can carry in a period, its freight rate in force, what the main plan already moves on it and what the plan or option read moves, period by period.",
                      {"response": RESPONSE, "plant": plant}, self.read_lanes),
            Operation("read_storage", "Read storage at a plant: by class its own space, the working limit, the overflow and its rate, what the main plan takes at the peak each period and what this plan or option takes with its own balance, and how much of each key material goes to a position.",
                      {"response": RESPONSE, "plant": plant}, self.read_storage),
            Operation("read_guide", "Read the business's guide for an option: short statements of which options it prefers. Held loosely - follow it, or depart from it and say why with your recommendation.",
                      {}, self.read_guide),
            Operation("read_strategy", "Read the business's strategy: its statements, and whether market share or margin is its priority in the cells the sales of the gaps asked from fall in. Held loosely - say with your recommendation whether it follows the strategy or departs from it, and why.",
                      {}, self.read_strategy),
            Operation("read_response", "Read the build's own figures for an option of this run at a material and plant: against accepting in each measure money is read in, what it leaves to another role - planned in the option, or not planned - and whose, its health by what it makes new or worse, the other owners who must agree, when it must be pulled.",
                      {"response": n_, "material": mat, "plant": plant}, self.read_response),
            Operation("say_lever", "Say a line on a kind of lever, or on one act inside a kind, that no option of yours pulls: ruled out and why, another role's and whose, or could not be read and what was missing. A kind for which the business holds no act is the build's limit: say could not be read, never ruled out. Not an act.",
                      {"lever": {**s, "description": "A kind of lever or an act by its name in the list, or one of your own in a few words."},
                       "said": {"type": "string", "enum": list(SAY_LEVER), "description": "Which of the three."},
                       "why": {**s, "description": f"Why, or what was missing, at most {REASON_MOST} characters."},
                       "whose": {**s, "description": f"For another role's: whose it is, at most {WHOSE_MOST} characters; empty otherwise."}}, self.say_lever),
            Operation("recommend", "Recommend one: an option of this run, or accept (null) - why, and what it gives up. The last recommendation stands. Not an act.",
                      {"response": RESPONSE, "why": {**s, "description": f"Why, at most {LINE_MOST} characters."},
                       "gives_up": {**s, "description": f"What it gives up, at most {REASON_MOST} characters."}, **self._recommend_asks()}, self.recommend),
            Operation("say_unseen", f"Say a limit that matters which no reading showed: the limit, what you saw, the two ends the truth lies between, and whose fact it is - in words. At most {UNSEEN_MOST}. Not an act.",
                      {k: {**s, "description": d} for k, d in (("limit", "The limit."), ("saw", "What you saw of it."), ("low_end", "The low end, in words."),
                                                               ("high_end", "The high end, in words."), ("whose", "Whose fact it is."))}, self.say_unseen),
            Operation("keep_source", "Keep a source of the option's own for a material at a plant, bought on the open market at the price given; the build names it and returns its code for plan_purchases.",
                      {"response": {"type": "integer", "description": "The number of an option made on this run."}, "material": mat, "plant": plant,
                       "price": {"type": "number", "description": "The price a unit of the material."}}, self.keep_source),
            Operation("plan_purchases", "Plan purchases of a material at a plant on a source, a quantity for each period it arrives in, in an option.",
                      {"response": {"type": "integer", "description": "The number of an option made on this run."}, "material": mat, "plant": plant,
                       "source": {**s, "description": "A source's code, from read_sources or keep_source."}, "periods": PERIODS}, self.plan_purchases),
            Operation("set_transfers", "Set the transfers of a material between two plants in an option: the net quantity into the receiving plant from the other, for each period.",
                      {"response": {"type": "integer", "description": "The number of an option made on this run."}, "material": mat,
                       "to_plant": {**s, "description": "The plant receiving."}, "from_plant": {**s, "description": "The plant sending."}, "periods": PERIODS}, self.set_transfers),
            Operation("hold_bill", "Hold another bill in use for products at a plant, from one period to another, in an option, with the reason.",
                      {"response": {"type": "integer", "description": "The number of an option made on this run."}, "plant": plant,
                       "bill": {**s, "description": "A bill's code, from read_bills."},
                       "products": {"type": "array", "items": s, "description": "The products' codes, from read_bills."},
                       "from_period": {**s, "description": "The first period, a period of the plan."}, "to_period": {**s, "description": "The last period, a period of the plan."},
                       "reason": {**s, "description": f"Why, as a planner would type it, at most {REASON_MOST} characters."}}, self.hold_bill),
        ]
