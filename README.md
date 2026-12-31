# Caldera

A planning demo for a prepared-foods manufacturer: drivers in, plan out, every number
traceable to the inputs that made it. Open-native stack, runs on a laptop.

This repository is generated from a private source and is read-only here.

## Run it

```bash
uv sync
uv run python -m generate            # the synthetic client, from its recipe, under data/generated/
uv run python -m ingest.pipeline     # load the landing into bronze (DuckDB file at data/caldera.duckdb)
uv run sqlmesh plan prod --auto-apply --no-prompts   # every model, every check
uv run python -m face.graph          # the plan as built read into its facts (data/facts) — the face's own run does this itself
uv run python -m face                # the planning face → http://localhost:8010 (--no-reload for the room)
uv run python -m face --skin         # the same face in a specimen client's colours
```

GitHub Actions runs the same three steps on every push and prints what the room would read.

Opening a page writes nothing. The planning graph reads the plan's inputs from its facts as the last run read them in; after
a rebuild made at the command line, and before `python -m face.graph`, the graph says so and opens on nothing.

With the warehouse built, `uv run python -m tests.measure_register` checks that the measure register and the finance
calculation agree (read only), and `uv run python -m tests.finance_working_copy` types into the finance grid through the
app, saves, and checks the plan after the run equals what the grid showed (it removes what it wrote);
`uv run python -m tests.schedule_working_copy` does the same for the opex schedule, and `uv run python -m tests.pay_verb`
checks that individual pay shows only to the holders of its verb (read only); `uv run python -m tests.version_acts` closes
and reopens the latest view through the app, as a holder and a non-holder of the verb (it removes what it wrote); `uv run python -m tests.version_horizon` checks
that every grid takes its actual and plan periods from the version, and that an actual period, a year and a period past
the horizon are refused (nothing saved). `uv run python -m tests.prices_terms_customer` checks that Terms and Price lists apply the customer in the context (read only); `uv run python -m tests.undo_before_save` types and undoes on Finance's grid (no redo; what left said as a toast) and types, undoes and redoes on the opex
schedule, and checks each step against the plan as saved (nothing saved). `uv run python -m tests.year_figure` types a volume and a price in Finance's year column and checks that only the year's forecast periods move, by the measure's own spread, as one step under one mark, and the refusals (nothing saved). `uv run python -m tests.revenue_rows` checks how the grid's rows show the material structure and which names open (read only). `uv run python -m tests.reload_keeps_who` checks that a restart keeps who you are acting as and the page's selections (read only). `uv run python -m tests.horizon_act` changes the latest view's horizon on the Versions page and checks every grid takes it (it removes what it wrote); `uv run python -m tests.report_declaration` makes, refuses and draws reports and checks them against the warehouse (it removes what it wrote); `uv run python -m tests.entitlement_kinds` checks the kinds of entitlement, that the labour model's rates are made from the agreements' entitlements, and the page (read only); `uv run python -m tests.role_compose` reads the rights, composes a role of the client's own and checks the kind of plan on an assignment (it removes what it wrote); `uv run python -m tests.withdrawal_acts` withdraws a Finance figure, a schedule act
and a layer entry through the confirmation page and checks the plan after the run is what the page said (it removes
what it wrote); `uv run python -m tests.version_fork` names a what-if from the latest view and checks it is a copy cell for
cell with every copy naming its original and the arrivals read, not copied, promotes it and back, and names a version from
the business plan at the last close (it removes what it wrote); `uv run python -m tests.agreement_door` takes the renegotiated
agreement in through the door with the model replaced by a stub, and checks the quotation check, the refusals, the no-key
path and that only accepted rows reach the labour model (it removes what it wrote). `uv run python -m tests.capex_plan` checks that the capital plan opens on the register as loaded and walks, the units-of-production charge, that the schedule's depreciation and lease lines are the capital plan's charge, and enters and withdraws a project through the page (it removes what it wrote); `uv run python -m tests.schedule_lock` checks a schedule month adjusted, locked and unlocked, and that every month typed before reads locked at its figure (it removes what it wrote). `uv run python -m tests.context_scope` checks that each screen's context block shows only the selections it applies and carries the rest, and is the same size on every screen, that a person reaching one cost centre lands in it, the schedule and Headcount one node at a time, and Revenue's detail under a category (read only); `uv run python -m tests.shared_page` checks that Prices and terms opened from Financial planning keeps that menu, its forms and its redirects, and that the right, not the menu, decides who amends (read only). `uv run python -m tests.workflow_acts` checks each process's plan administration, the workflow as seeded, the lock on a handed-over cost centre, submit and send back through the page, that no figure moves with a state, and a due date (it removes what it wrote); `uv run python -m tests.review_views` checks the review and compare views of the opex schedule and Headcount — the reference beside last year on the latest view, its figures its own schedule's period for period, the periods it does not cover empty and out of its total, the business plan against last year only — and an accept taken from a review (it removes what it wrote). `uv run python -m tests.planned_unit_cost` makes each component of the standard again from its source for a sample of materials, checks the fixed overhead's denominator and what it does not absorb, and that Finance's cost of goods is volume × the standard (read only). `uv run python -m tests.business_plan_standard` checks that the business plan carries its own schedule, labour and capital plan charges over its year, its lines carried from the first latest view as declared, that its fixed overhead per case is held on every plan of its year (the plan's own past it), the amount not absorbed split into cost moved and volume moved, its cost of goods valued, and its cost pages read only (read only). `uv run python -m tests.cost_components` checks that every cell of Finance's grid carries the standard's four components per case and each one's cost, that a node reads each as its cost ÷ volume, that a typed volume moves the four with cost of goods, and the Cost per case, Cost of goods and Margin tabs — rows, tiles, links and the year (read only). `uv run python -m tests.standard_variance` checks that the standard is the business plan's own roll-up over its year, that the lines against it sum to the planned unit cost less the standard on every cell and net to nil on the business plan, that Finance's grid carries each per case and in money, fixed spending and volume by pool, and the pages (read only). `uv run python -m tests.pages_open` checks that every page opens for the people who between them reach every area (read only). `uv run python -m tests.material_purchases` checks the purchase plan of the key raw materials — requirement, the stock's walk at a weighted average, purchases by source — that the costing prices a key material at its average and the rest at the price in force, and the two pages — one table, a material at its plant a row, filtered and opened — and a price typed through the old form and in its cell (it removes what it wrote). `uv run python -m tests.cost_pools` checks that every cell carrying a cost resolves to a pool, the map's order, that every pool's lines are driven as its component says, that each component of the cost of a case is the sum of its pools, and the pages and a rule set through them (it removes what it wrote). `uv run python -m tests.actual_cost` checks a planned unit cost component typed over its drivers (marked, its variance whole, typed and withdrawn through the Typed tab), that at standard plus each variance is as reported on every plant × period, and that an actual period's cost read through the pools is the ledger's at each plant to the dollar, apportioned to the materials (it removes what it wrote). `uv run python -m tests.supply_plan` checks the inventory plan's walks, the fill-rate safety stock, that the production requirement is the DCs' receipts by the sourcing rule and is what material purchases read, storage utilisation, a stress test that saves nothing, and a production quantity typed through the page (it removes what it wrote). `uv run python -m tests.stages_supersession` checks the stages as seeded, a handover that is one act and takes no figures (a demand entry after it reaches inventory: one number), and supersession links — a Replace with a gain at run-out and a Temporary on weeks at one account — moving the baseline (it removes what it wrote and runs again; three runs). `uv run python -m tests.port_overrides` checks the declared override points, a sandbox, overrides behind under manual recalculation and recalculated, a port into the Plan with a clash kept and then taken under automatic recalculation, and a Plan into the next for the periods still planned (it removes what it wrote; seven runs). `uv run python -m tests.port_drivers` ports the business plan's drivers, Finance figures and a lock into the latest view through the Port page — what is offered, the clashes, a refusal, the rows written, Finance's grid reading the ported figure — and checks a run takes them in (it removes what it wrote; two runs). `uv run python -m tests.quarters_name` checks the Plan's name on the pages, the quarter columns on Finance's grid as the sum of their periods, a volume typed on a quarter, the refusals and its save (it removes what it wrote). `uv run python -m tests.schedule_plain_lock` reads the opex schedule as a browser does and posts it back without the page script: the page as it stands changes nothing, a lock box ticked and unticked locks and frees its month, and a figure with a tick locks at the figure (nothing saved). `uv run python -m tests.grain_conform` checks that a change of a fact's grain writes nothing: the figures read at the grain set — added up where written finer, in a no member under the deepest parent they were written at where written coarser — the page before the act saying how much will read in a no member, a coarser grain over members held apart refused, the library's share in a no member and grain changes, an entry at the coarser grain refused, and a planner's spread out of a no member read at once (it removes what it wrote; two runs). `uv run python -m tests.actual_restatement` restates the actuals for one of the latest view's actual periods — a missed shipment and a correcting ledger line, added to the history in the landing — and checks the actuals move and the latest view's actual periods do not (the demand review, Finance's grain, the cost through the pools and per case, its copy of the ledgers), that a what-if named after it carries the latest view's actuals and a plan for a new cycle takes them restated (it removes what it wrote; four runs).

**What a run takes in is read from the landing** (`ingest/scope.py`): a register whose landing files are not the files its
table holds — one placed, or one removed — is loaded, and the models that read it (`READ_BY`, beside the registers in
`ingest/pipeline.py`) and everything after them are evaluated; several waiting is the union; nothing waiting is the evaluation
alone; everything is loaded and restated only when the generated inputs are newer than the warehouse or there is none.
`uv run python -m ingest.scope` says what the next run takes in, `--run` runs it, `--everything` runs the whole.
`uv run python -m tests.run_scope` checks the map against the models and the derivation (no run).

Rerunning locally: a model whose logic is unchanged is not re-evaluated inside its interval, so a plain plan after a
reload leaves it reading what was loaded before. Which way to rerun depends on what changed:

- **Only the inputs changed** (the models are as the warehouse has them): load, then restate —
  `uv run sqlmesh plan prod --restate-model "*" --auto-apply --no-prompts`.
- **Models were added or changed**: start clean. The restate refuses a model the warehouse does not hold yet, and a
  plain plan evaluates the new models against unchanged ones still holding the earlier load, which their checks refuse.

  ```bash
  uv run python -m generate
  rm -f data/*.duckdb && rm -rf data/.dlt
  uv run python -m ingest.pipeline
  uv run sqlmesh plan prod --auto-apply --no-prompts
  ```

  This removes the warehouse and the loader's state only. Everything in them is made again from `data/generated` and
  `data/landing`; what people typed (`data/landing`, `data/workspaces`, `data/facts`, `data/shared`, `data/receipts`)
  is not touched. The face fails while the warehouse is absent.

When unsure, start clean — the runner always does.

**A plan's actuals are its own.** Naming a plan with its Actual to copies the actuals for its actual periods — the
periods to its Actual to in the year its horizon starts in — into it, at the grain they are held: the shipments by
material × ship-to × week and the ledgers by entity × ledger cost centre × account, as files in the landing
(`data/landing/plan/version_shipments/`, `version_cost_actual/`; `calc/actual_copy.py`). A what-if carries its base's copy.
Every model and page reads a plan's actual periods from its copy, never from history, so a restatement of the actuals
after a plan began moves the actuals and the next plan named, not that plan. What is fitted from history — the baseline,
the safety stock's variability, the opex schedule's rate, the capital plan's units to date — is still read from history.
The plans the generator names get their copy from the generator.

**A closed plan is fact, written by the act of closing it.** Closing a plan writes out, once, each of its calculated
figures and the structures and registers they were worked from, as they stand (`data/held/<plan>/`, `calc/held.py`);
every run after puts the figures back in place of whatever it worked for that plan, so a closed plan reads the same
whatever has since changed in the bills, the routes, the rates or the calculation. Nothing is kept of a plan while it is
open. Reopening a plan sets what was written aside (`data/held/.released/`) and it is worked again. A plan that arrives
already closed in a new world is written by the first run. A clean start does not touch `data/held`. If the record says a
plan is held and its figures are gone, the run stops and says so.

## Layout

- `pyproject.toml` + `uv.lock` — the environment (uv-managed, lockfile-pinned, nothing global).
- `generate/` — the synthetic client. Caldera is a fruit and vegetable processor of about $300M net sales a year: six
  categories (canned fruit, fruit snack cups, canned tomatoes, baked beans and spaghetti, jams and spreads, pasta sauces
  and passata), 71 products in 21 formats, about 290 materials — retail sizes, multipacks, club and foodservice packs,
  the grocers' own-label packs as variants of the standard material, a handful launching and a handful delisting — with
  a Pareto volume shape (a fifth of the materials carry about four-fifths of the cases) and a long tail ranged at one
  account. Two plants: Echuca, Victoria (tomatoes, sauces, beans and spaghetti, spreads, part of the fruit) and Loxton,
  South Australia (the rest of the fruit and the snack cups); canned fruit is made at both. Four 3PL stocking DCs —
  Melbourne, Sydney, Brisbane and Adelaide — are each replenished from both plants, so any DC can be served from the nearer plant
  or the further one at a dearer lane, and each serves the customers' DCs in its region — the two major grocers have a DC in every state; Adelaide
  serves South Australia and Perth, Melbourne serves Launceston. Two
  Perth customers, Merritt and Alders, are served direct from the plants by rail container, through no DC. One reporting entity for supply and revenue; the cost side has two legal entities.
  `structures.py` is what Caldera makes, sells to, operates and is organised as, built from a product × format ×
  variant recipe;
  `calendar.py` the 4-4-5 trading calendar (fiscal year July–June, every week in exactly one period);
  `costs.py` the cost side — the two legal entities, each ledger's cost centres, the mapping onto the plan's, the chart of
  accounts, the drivers a cost line may declare, and the ledgers' actuals by entity × ledger cost centre × account ×
  period (a random stream of its own, so nothing else moves);
  the opex schedule's acts as seeded (each line's driver; a typed rate and two typed months), and labour's registers —
  each entity's agreement, on-costs, positions by role, people by name;
  the capital plan — the asset classes and their methods, the fixed-asset register as loaded, the projects, sustaining
  rates and leases on each version, and the ledgers' depreciation and lease charges made from them by `calc/capex.py`;
  `history.py` three years of shipments by material × ship-to × week — each row with what it invoiced, gross at list and net
  sales, because history is revenue and units and price is the derived figure — the price lists, and what each earlier cycle's
  latest view said (the forecast snapshots accuracy is read from); `registers.py` the
  versions, roles, capacity register and planning assumptions; `plan.py` what the people typed — layer entries on
  each version, the promotions calendar (mostly price-led, as ambient grocery is, with display-only gondola ends, a
  Christmas seasonal display, a points offer, a clearance run-out and events funded by catalogue and display fees, retail
  media and the co-op envelope), the neighbour lines declared on events, the terms register (with each major's annual
  co-op envelope); `sender.py` the promotions system that keeps Westbrook's
  and Carters' calendars and sends them in its own codes (its planning accounts, product groups, tactics, fund types,
  status words): the calendar re-issued through its two doors — their events as the export already taken in, with the
  mapping of their codes to ours accepted when the sender was connected, Merritt's typed in the plan — the mechanic,
  funding-type and status lists the mapping lands on, and the next export waiting in `data/generated/sender/` to be
  taken in (new events, one moved, one cancelled, one for an account whose promotions are typed here, and codes the
  mapping has not seen); `forecaster.py` the forecasting system that makes the statistical baseline of the three
  largest accounts and sends it as a run — a header saying what the numbers are and the series by material × account ×
  week, in the same codes as ours — with the disagreements such a system has (a renumbered pack, a product the plan has
  not got, a display shipper, two series dropped) and a next run waiting that left promotions in.
  Deterministic from a seed; output is regenerated
  every run and never committed.
- `ingest/pipeline.py` — dlt: one resource per file into `bronze`, replaced whole on every load. A plan table is fed by
  the generated file and then every file the face has placed under `data/landing/plan/<table>/`, in file order —
  file order is time order; the face is the landing's only writer. The sender's outbox (`data/generated/sender/`) is
  read by the face, never loaded: a file reaches the landing only when someone takes it in.
- `face/` — the planning face, organised around the person. The processes in play are a register (`face/__init__.py`
  `PROCESSES`: integrated business planning, financial planning, the strategic plan, actuals, admin), each with its areas and pages and the verbs
  that make a page relevant; a person sees the processes, areas and pages their roles reach, and their home page is
  what those processes expect of them today — their entries awaiting the cycle, the gap to reference, the versions,
  the files waiting for a run. Above that, **My attention**: every row the last run routed to the person — the
  worklists under `models/worklists/` (entries refused, withdrawals refused, entries unresolved, reasons unknown,
  cells below zero, promotions held, promotions refused, mappings to review), each row carrying `whose`, with `plan.run_health` as the row-per-worklist index the run page
  shows. Nothing on the home page is typed: a row exists because the run produced it. Someone who submits the
  demand plan gets the plan as a whole as their home page, in money — a case means one thing at a material and nothing
  above it: the fiscal year's net sales against last year's invoiced, net sales against the reference on the periods both value, **forecast accuracy** (the plan judged as a forecast: what the
  cycle three periods before said against what shipped, over the last twelve closed periods, 1 − Σ|error| ÷ Σ shipped,
  with bias) and how many units are in; the year **per week** — by period (each period's total over its weeks, the week count in
  the label) or by week, net sales invoiced then planned, with the reference dashed and last year faint, because a 4-4-5
  period total steps every third point by the calendar alone and the trend only reads per week; cases offered only once
  the chart is drilled to a material; the plan by
  category opening to products and materials — the material structure, with accuracy and bias at every node; the
  units with their submission state; versions; the pages their roles reach; and the submission ladder across the
  bottom (inputs in, plans built, units submitted, plan submitted, reference declared) with the one act at its end.
  The **forecast accuracy** page under Demand reads the same judgement at every lag, by unit and by period. **Reports** (in the top bar): a report is a saved question over the measure register — measures from every
  model (the demand plan, the plan valued, Finance's plan, the schedule, labour, the strategic plan), rows by a structure
  and level, periods or years across, versions, the first less the second — drawn as whoever opens it, each measure by
  its own roll-up, individual pay withheld from those without the right. **The map** (in the top bar, and from the home page) draws the plan end to end — what
  sends, what the plan holds, what it makes, what is read — from a register beside the menu (`MAP_NODES`, `MAP_FLOWS` in
  `face/__init__.py`): every box opens the page that owns it and says what waits there after the last run, a heavy line
  from the left is a door, a dashed box is named and not yet built. "Acting as" in the top bar opens the sign-in screen: every person, the roles they hold
  and where, one click to act as them; the browser remembers the choice, so a restart or an automatic reload comes back
  acting as the same person (the page's selections are in the address and come back with it; unsaved figures do not). Pages built so far: the demand plan (grouped category → product → standard material as a collapsible tree, opening on the categories with the total beneath, group rows summed and read-only; with **inputs directly into cells**: choose an account and the layer you
  enter as, click a plan cell, type the total you want, give a reason — what is placed is an entry on that layer for the
  difference, at that material, account and period; the cell shows the run's number with the change marked pending until
  the next run; actual cells and other people's layers never open), and **submissions**: demand is planned by unit
  (Westbrook, Carters, Merritt, other independents, Horeca — a level of the customer structure between account and ALL,
  each with its own planner) and led by the head of demand planning; a submission is an act row (submit or
  reopen) on a subject (a layer, a unit's demand, the plan) at a node, never a flag; the run derives every state —
  submitted, rolled up from beneath, ready, open, nothing — and the matrix page shows layers down, units across, the plan
  at the end, with the acts a person may make where they hold the verb. Account-facing layers submit at the account and
  roll to the unit; the planner's own layers submit at the unit; material-scoped layers submit once at the plan. A
  submitted layer is closed at that scope: a cell or entry there is refused until reopened. States roll up, acts do not:
  a holder may submit over open children, on record, and the gap stays visible ("submitted · 2 open beneath") — every period across, closed periods as actuals, then each fiscal
  year's total beside the same periods a year earlier and the reference version — the entries on a
  version (a withdrawal is a later row that names the entry; the entry stays, struck through), a new entry placed as a
  file after its checks (version open, who holds the layer's enter verb, both scopes resolve, window in horizon, the
  reason offered on the layer — flagged, not refused), the revenue bridge, the gap to the reference version by period and by material, launches and exits as the
  innovation layers' entries, **promotions** — one calendar, two doors: each account says where its promotions are
  kept (`promotions_master`: the promotions system for Westbrook and Carters, typed here for every other account); a file
  from the promotions system is taken in by an act (its header and funding lines into the landing, a re-sent event
  replacing the earlier, a cancelled one removed), and every code in it no mapping has named is given a proposed target
  with a confidence and a one-line reason by the shared mapping tool (`99_core_clones/coa_map-*.whl`, a real model call
  when `ANTHROPIC_API_KEY` is set; without it the take-in says the first pass did not run and the codes wait for a
  person). The page shows the calendar with each event's source and, for a sent event, its own codes beside ours, and
  any funding the gross-to-net does not price yet; **what each event does** — gross uplift, the dip after, what it takes
  from (or lends to) the neighbouring ranges it declares, the net incremental in cases and net sales, and its return
  (net incremental net sales less the price reduction and scan funding given on every other case in its window, less its
  lump sums); the **neighbour lines** — a rate on a neighbouring range's baseline in the event's window, declared by the
  event's owner on either door, cases only, never estimated, absent meaning none declared; the **held** events (a code not mapped or not reviewed) with what each
  waits for and the cases and net sales it would bring; the **refused** (the wrong door, with the reason) and the
  cancelled; and, for an account whose promotions are typed here, a **new event** form — account, promo group, window,
  mechanic, price reduction per case, scan funding, fixed fee, retail media, co-op drawdown, status — whose window
  defaults to the account's promotional week and whose uplift and dip default from the mechanic register (one or more
  mechanics in each of seven families; one mechanic per event, a supporting catalogue page or display being a fee on the
  price event) unless overridden with a note, placed after its checks like an entry (an event typed at an account the
  promotions system keeps is refused; a drawdown with no envelope to draw on is refused; a window off the account's
  promotional week is placed and flagged). The **promotions calendar** draws our trading weeks as the grid and each event
  as a bar on its true dates, filterable by account and promo group: a grocer's promotional week runs Wednesday to
  Tuesday, so its bar starts mid-week and straddles two of our weeks, and an event opened shows the split it produces —
  days and cases in each trading week, and the periods it lands in. **Their structure to ours** lays the promotions
  system's structure against the plan's — planning account to account, product group to promo group and its materials,
  tactic to mechanic and family, fund type to the gross-to-net line it prices into, status to calendar — with one event
  read both ways. The **mapping review** lists the codes waiting for a person, lowest confidence
  first: accept, or alter to another of ours with a reason (or map a code nobody proposed); a held event enters on the
  first run after. Held, refused and to-review rows reach trade marketing through My attention. The terms register (every instrument in one table, the account on each row with every attribute, amended through one form, and each co-op envelope as committed, drawn by the events in the calendar, and remaining; **price lists** with the accounts on each, the price before and in force per material and the dated increase events) — read by every planner, amended only by whoever holds the register's maintain verb (Finance): an amendment or a price change is a new row from a date, never an edit of the row in force,
  **withdrawal** — one act on every grid: a save or one figure of it (a layer entry, a Finance figure or save, a schedule
  act or save) is named by a later act with a reason, by its author or a holder of the verb, after a page showing every
  figure that will change, calculated by the run's own arithmetic over the acts that remain; nothing is deleted, and a
  figure the withdrawn one had written over stands again; the **change history** (a tab of Versions) — every act on a
  version in order, who, when, why, and whether it stands, was withdrawn, was overwritten or was refused
  (`plan.change_record`); **plan administration** per process — the versions page listed in each process, offering its acts on the process's own kinds of plan (the latest view Integrated business planning's, the business plan Financial planning's) and the others read only, with each step's due date — and **workflow** per process: every step (demand; revenue, labour, opex, capital) at every node of the dimension it is scoped on, nothing yet · open · submitted · accepted · sent back, who and since when, late against its due date, with submit, reopen, accept and send back as acts in the demand plan's one submission register made general; a handed-over cost centre takes no entry, and nothing calculated waits on a state; the opex schedule and Headcount open on their entry view and offer **Review** (one cost centre against the plan's reference and against last year, two columns, by line and by period — a period the reference does not cover empty and out of its total, which says how many periods it compares, the mark on a line above the reference where it covers it and above last year where not; what was entered since its hand-over; accept or send back) and **Compare** (the cost centres beneath side by side with their states, the same two comparisons; Headcount against the reference's own labour, FTE and wages with on-costs; a plan with no reference reads last year only) to the holders of the step's review right; the **versions** — each open or closed, read from a register of acts: the holder of the freeze verb closes one and reopens
  it with a reason, each with a receipt and in force at once; a closed version takes no entry or change and stays readable;
  a version another is read against is not reopened. Every instance of the plan is a **Plan**, named by its planning cycle — the fiscal year and first planned period — and, after a bar, what finance calls it: the latest view is `FY27 P05 | FCST 4+8` (the plan from period 5 on: four actual months and eight forecast to the year end), the business plan `FY27 P01 | Budget`, a what-if a letter after its base's cycle; the name never carries the horizon, which is the Plan's own and shown on Plans — eighteen periods by month, then quarters to the end of FY2029, which Finance's grid draws as a column a quarter (the sum of its periods; a figure typed on one written down to them by the measure's own spread; cost of goods empty there, the cost side planning the months); the key in the data and the address is the kind and the first planned period (`F202705`, `B202701`). A Plan is worked in **stages** (Plan administration → *Stages*): demand, demand valuation, inventory, production, materials, cost, Finance's forecast, statements — each with its owner, open or handed over by the owner's act; a Plan has one number for each figure, so every stage reads the stage before it as it stands, and adjacent stages can be compressed into one in set-up. A figure is calculated unless an override stands on it, at a point the model declares (the production quantity, a key material's purchase, a unit cost component, Finance's volume or price, an opex month locked — the list on *Port*). People work in a **sandbox** — a what-if of the Plan — and **port** its overrides into the Plan (Plan administration → *Port*), or a Plan's into the next for the periods it still plans: only overrides, as typed — Finance's figures as typed at their node (the receiving Plan writes them down by its own shape) and the schedule's locks among them — and the **drivers** of demand, never a demand figure: a promotion typed here, a launch (an entry on the innovation layer, keyed on its cell), a supersession link, an amended assumption, each its row whole; the same key on the receiving Plan with different terms is a clash, shown and chosen (a launch taken withdraws the Plan's own entry); an act with a receipt. **Recalculation** after an override or a port is a setting beside the compression: automatic runs everything after it at once; manual, the default, marks the stages after it *behind* until someone recalculates on the Stages page; how soon released figures must show is not settled. **Supersession** (Launches → *Supersession*): one link between materials — shares, an optional uplift and end, the switch on a week or at the predecessor's run-out, optional accounts — offered as five presets (Replace, Replace with a gain, Merge, Split, Temporary); from the switch the predecessor's baseline moves onto the successor at its share. The holder of the naming verb changes an open version's horizon there too — an act with a reason, inside
  what the models calculate, the saved figures it would leave past it counted on the receipt first. The holder of the naming verb
also names a version from another: a copy of everything still standing on it — entries, Finance's figures, the schedule,
the assumptions, the promotions typed here — each under the name and time of whoever made it and marked with what it was
copied from, while the forecasting runs and the promotions system's files it reads are the same ones, read, not copied;
a what-if keeps its base's actual months, the next cycle takes a later one. The holder of the promotion verb makes a
version the latest view — the version every page opens on — whole, nothing merged; naming never moves it. The **strategic plan** is its own process: a *five-year plan*
  (FY2027–FY2031) by category × channel — the latest view rolled up where it covers a whole year, grown by Finance's rates by
  category beyond — and the five capacities it declares by year with their tiers: production computed (line hours by plant,
  from the machine register and the routes; first break, or none), working capital as receivables at terms with no limit
  declared, and storage, material and logistics saying they have no data behind them. **Projects and depreciation** under Capital: the asset register as loaded walked forward with the projects (spend even over its periods, capitalised when it goes into service), the sustaining rates and the leases (a fixed charge a period, no cash at the start) — cash out, additions, depreciation by straight-line or units of production, book value — each charge a line of the opex schedule at its cost centre filled by the capital plan, fixed factory overhead where the cost centre is a factory one; planned, not approved: a holder of the project right enters or withdraws an item and it is in the plan after the run. **Financial planning** is laid out as the chain Finance builds a plan along, one area per step in order —
  *Revenue · Cost of goods · Labour · Opex · Capital · Non-operating · Balance sheet and cash · Statements · Set-up* — a
  step not yet built shown in its place and saying so. **Revenue** is one entry with a tab per measure, *Volume · Price ·
  Revenue*, then *Versions*; *Prices and terms* is the same page as Demand's, listed under Revenue too — opened from there the menu stays in Financial planning, and the maintain right, not the menu, decides who amends it; promotions are linked to where they live under Demand; the
  *Cost of goods* entry under Cost of goods is the same grid's *Cost per case · Cost of goods · Margin* tabs on the same working copy, opening on *Cost per case*: tiles for the cost of a case and each of its four components per case, each component opening the page it is changed on; the node shown and every row beneath it read the accounting's three — standard / case, variance / case, cost / case (the standard plus the variance) — for the total or the component chosen beside the grid, and each row opens to the four components of each, so products read against each other down the page and none shows a cost without its standard; nothing is typed there, the year is the plan periods' cost per case weighted by their cases, and actual periods hold none. *Cost of goods* shows cases, cost per case and cost of goods. Each measure tab is the same grid — the material structure down (a
  node and the level beneath it), periods across, one measure per row (cost of goods and margin with the lines they are
  calculated from above them; cost per case a line a row beneath the node) — read three ways: Finance's plan with the demand plan under every figure, the demand plan,
  and the variance. The rows are the node shown (the total of the rows beneath), each level beneath it indented a step —
  under a category its products, and each product's materials — with the level under each name; a name that opens carries
  ▸ and says how many it opens to, and only those are links. Finance types volume on its tab and price on its tab, at any node (all, a unit or an account × any
  material node) in open periods — or in the year column, where the figure is the year, actual and plan together, and only
  the year's forecast periods move to make it, by the measure's own spread over all their cells at once (one step, one
  mark on the year cell, saved as the period figures it made) — and the grid recalculates on Enter or Tab with no run — totals above, children beneath,
  revenue, the variance and the year — in a working copy that is Finance's alone until saved (hatched as unsaved, the
  same on every tab, kept while they move about, dropped by Discard, lost on a restart; *Undo* takes the last figure out and
  puts the rest again as typed — one a later figure had written over comes back — until a save; **↶ on the cell a figure was typed at** takes that one figure out from wherever it sits in the steps — the rest put again in the order typed — and on a saved figure opens its withdrawal; a cell the figure reached says where it came from. There is no redo: a figure taken out comes back by typing it again, and what an undo took out is said in a toast at the foot corner of the page that fades, answered in place where the page script is on); a volume at a node is written
  down to its children by the demand plan's shape at the moment it is typed, a price moves every price beneath by one
  proportion so the node's calculated price is what was typed, and the last figure typed wins at every level. Save asks
  one reason, writes one file — each figure as typed and where, and the cells it wrote — and carries it into the plan
  with the run scoped to Finance's part. The app and the model call the same function (`calc/finance.py`), which reads
  its rules — how each measure adds up at a total, how a figure typed at a total spreads, who types it — from the
  measure register `plan.ref_grid_measure`; the formulas (revenue = volume × price, cost of goods = volume × planned unit
  cost, margin = revenue − cost of goods) are written in the function and checked against the register's words by
  `tests/measure_register.py`. The **inventory plan** under Supply gives production its requirement: each ship-to's demand routed to its serving DC, each DC replenished weekly to an order-up-to target (the demand over its review period and lead time plus a safety stock solved for its class's fill rate, the variability what it shipped a week over the last 52 closed weeks — the fallback, an upper bound, and the page says so), each DC's receipts sent by the sourcing rule (the primary route unless a rule is declared) to the plant, which holds its own buffer the same way and whose receipts are its production requirement — a quantity by material × plant × period, not sequenced against the lines. *Inventory* is one table, a material at the node chosen a row, projected stock leading and a row opening to demand, receipts, target, the period's peak and safety stock; *Supply plan* one table, a material at its plant a row, cases to make leading and a row opening to the proposal, what it ships to each DC and its finished stock, and the supply planner types a quantity in its cell over the proposal with a reason, the proposal kept beside it. The allocation of supply is a term of the plant's walk: a pack is made in its period and carried as finished stock, so the weeks after it propose less; a share takes the proposal's place and the weeks after ask again; a typed figure stands over both. Finished stock is then read by age — each product declares a useful life on the world's product row, and what each point ships takes its oldest first — and under each point's finished stock, on *Supply plan* and *Inventory*, is what of it passes its life unsold in the period (the supply planner's outcome, valued at the standard cost); nothing is written off. *Storage* and *Cost pools* are the same table — a class at a node, a pool at a plant — by period. *Storage* reads pallet positions — finished goods and the key raw materials (a campaign fruit's season held processed, at its fresh equivalent) — against each node's own positions by class at the period's peak, with a working limit and an overflow tier at its rate; its **stress test** — sales up or down, or a campaign intake above plan, from a period, for some periods, production held as planned for some — recalculates with the plan's own functions and saves nothing. A key raw material — marked so on the input material master, so a purchase is prepared for it every month; seven, at the plants whose bill draws them, each declared with how it is bought — is planned as a **material balance**: opening (the stock on hand when the plan opens), consumption (the cases the plants make through the bill, valued at the opening cost basis), contracted receipts (at the contract's price; opening and contracted are declared stand-ins for the ERP's), additional receipts (proposed by contract, spot or campaign intake at the price in force, or typed by the buyer and marked) and the closing, the next period's opening — in volume, value and cost basis. Both pages are **one table**, a key material at its plant a row and its movements beneath it, filtered by commodity, plant, the categories that use it, its type, how it is bought and part of its name. **Purchasing** is a process of its own, turned to the material planner: on **My plans** a planner keeps material plans of their own, each named, each holding copies — never connections — of its dependencies (each plant's consumption from an IBP plan, the structures, the stock and contracts at its close), refreshed only when the planner asks; one table shows each dependency received or not and whether its source has changed since the copy was taken, and why; **Material balance** is one plan's balance, where receipts are typed — a quantity and a price together. Sending a plan puts a read-only copy of its receipts into an IBP plan, replacing whatever purchasing had standing there — only one copy ever stands, in each IBP plan — and the IBP plan takes those receipts as fixed and proposes the rest again on its run; a spreadsheet of receipts is sent the same way. **Material stock** under Cost of goods is the Plan's balance, and the costing takes its consumption cost as given. Under Supply, *Material exposure* reads what each key material is worth in a case, a key material in a product a row and the periods across: at standard, revised on the Plan and the difference, per case or as a percentage of the whole cost of the case — money only, read only. The table is the face's one component for figures by row and period (`face/figures.py`), the one Finance's grid draws with: a page declares its rows, measures, filters and typed cells to it. Two unit costs stand side by side. The **planned unit cost** is each plan's own roll-up by period — material, labour, variable and fixed overhead per case at the material's primary plant, each the sum of its cost pools — and cost of goods is volume × it; margin follows. The **standard cost** is set on the business plan of each year — that plan's own roll-up over its year, over the bills it expects (an alternate among them), weighted by its cases, with the usage and price of each input, the hours and rate, and each pool's rate behind it — and held through the year; a year with no business plan has none. Each is carried on the grid per case and as cost, so a node reads it as cost ÷ volume: *Cost per case* shows the standard, the variance and the cost for the total and each component; *Against standard* shows the difference line by line — material bill, price and usage, labour bill, mix, rate and efficiency (the bill's two parts one figure where the lines are read one at a time), variable overhead, fixed overhead — per case and in money, adverse or favourable, never entered, with variable overhead and fixed spending and volume by pool beneath; *Standard by plant* is the standard itself, where it was set and what it was made from, with the planned unit cost beside it and the fixed overhead the plan's cases do not absorb. Where a component's drivers are missing, Finance types it per case at a material, its plant and a period on *Standard by plant → Typed* — an act, withdrawn like any other, marked, replacing the driven figure (kept beside it) and read against the standard whole. *Cost of goods* carries the reconciliation by plant and period: at standard, each variance, as reported — a plan period's cases made being its cases sold, so every variance is recognised as it arises. An actual period carries its cost as reported: the ledgers read through the cost pools at each plant (material consumed joins them as two accounts), the standard absorbed on the cases shipped and the variance by pool — fixed split into spending and volume, direct labour the route's hours at the standard rate — so the plant is the ledger's to the dollar, and a material's figure is its standard plus its share of each pool's variance — apportioned, said once in the tab's header rather than on every cell; the year reads actual and plan together. The fixed overhead per case is set on the business plan of each year — its own fixed costs over its own cases, the business plan carrying a schedule, labour and capital plan of its own (read only: it is frozen) — and held on every plan of that year; a later plan reads the difference, split into cost moved and volume moved, and a year with no business plan takes the plan's own.
  A figure holds its value against the demand plan, the variance moves when the demand plan moves, and a figure whose
  demand plan has moved since it was typed is marked. Fed or built is declared per account × material: Export and three
  foodservice cans at Bradfield are built by Finance, with nothing beneath; the rest is fed. *Versions* is net sales by
  fiscal year across its periods, per week — invoiced, the latest view and its reference laid over one another, last year
  faint; read against the reference only on the periods both value, with the gap by period; at the plan or any node of
  either structure, the level below as a split.
  Finance's plan never enters the demand stack or the gross-to-net; **where each number comes from** under financial planning's Set-up (the chain —
  volume, price and terms,
  promotions, delivery, cost of goods, inventory, labour, opex, capital, non-operating, balance sheet — each step filled
  by the model behind it or by a Finance assumption, declared per step; Caldera fills the first three from the model and
  says *not yet filled* for the rest; beneath, fed or built per account × material) and beside it **how each figure is
  calculated** (the measure register: every grid a person types into, each figure's rule in words — how it is set, how it
  adds up at a total, how a figure typed at a total spreads, who types it) and the **assumptions** (the one set every
  plan on a version is valued with — AUD/USD, CPI, the wage and commodity indices, returns and claims — by period, the
  reference version's beneath each, and beside each what reads it; Finance amends one as a value from a period, through the
  landing, in force after the next run, and the plan valued and the opex schedule read it by period), the rungs named but not yet built
  (supply, capacity, inventory, scenarios, management review), and the run — the same two commands the schedule runs, started by
  whoever holds `run.plan`, the log kept; under **Set-up** the **cost centres** — two legal entities, each on its
  own ledger with its own cost centres (Caldera Foods; Riverbend Fruit Co, the Loxton business bought at the start of
  FY2026), read through one set of the plan's own: *Cost centres* (each of ours with the ledger cost centres mapped to it,
  per entity, and the last twelve closed periods' actuals), *Entities and ledgers*, *Actuals* (by our cost centre or each
  ledger's own × account × closed period) and the *Mapping review* — a ledger cost centre no mapping carries is an item on
  the doors' one queue, decided as map to one of ours, open a planning cost centre for it, or leave out; intercompany
  charges between the entities are left out and the pages say so; **cost pools** — the short set of kinds of cost a case is made of, each in one of the four components (material: ingredients, packaging; labour: direct labour; variable overhead: process energy and utilities (water and effluent in), production consumables, inbound and in-plant handling (up to the finished goods store — outbound and storage after production are distribution, never a pool); fixed overhead: indirect labour, maintenance, depreciation and leases, site energy and occupancy, quality, other factory), with each pool's cost and its rate per case at each plant and other factory's share of fixed overhead, so a catch-all that has grown is seen, and *the map* — the plan's cost centres down, accounts across, each cell the pool its cost is in by the most specific rule (cost centre × account, then cost centre, then account) or *not in cost of goods*, a cell with no rule marked and routed to whoever keeps the map, a line whose driver disagrees with its pool's component marked; that person sets or removes a rule on the page, in force after the next run; past the map a rate is a pool's at a plant, never a cost centre's; the **opex schedule** — entity × our cost centre ×
  account × period for the twelve periods after the last closed, closed periods beside it as actuals: each line a driver
  (cases made at a plant, cases shipped, net sales, a flat amount, or last year × the index) and a rate, the rate
  calculated from the last twelve closed periods shown beneath the one in use; each month driver × rate until someone
  types it — a figure typed is an adjustment on top and the month goes on following its driver — or ticks its lock, which
  holds it with the calculated amount beneath it and a mark when that has moved since; typed into a
  working copy that recalculates at once (the same function as the run, `calc/schedule.py`), Save with one reason
  releasing it by a run scoped to the schedule, Discard, Undo and Redo (a step each: a month, a rate, a driver, a confirmed reset), *Recalculate* (calculated months only — it says how many typed
  months it left alone) and *Reset to base* (a confirmation naming the typed months it removes); months typed by the cost
  centre's budget holder, drivers and rates by Commercial finance; its labour lines filled by the **headcount** — *By
  role* in the factory cost centres (positions by classification priced through each entity's agreement, the increase
  from January 2027, a campaign casual pool at a loading; a name beside a position carries nothing) and *By name* in the
  overhead ones (each person's salary, incentive and dates; a named vacancy at a typed figure) — and *Entitlements*: the closed list of kinds the labour model can price (base rate, loading,
  allowance, leave accrual, on-cost, dated increase, one-off payment; which it prices today) and the entitlements beneath them organised under **Statutory** (the floor for the entity's jurisdiction) and
  **Non-statutory** (the award, and each entity's agreement), each with the clause it came from — the rates the labour model reads are made from these; then the layers in force by entity — the agreement where it speaks, the statutory floor of the
  Commonwealth and the entity's state where it does not, the floor a specimen awaiting its sources (no figure recalled),
  the on-cost the plan uses today beside it; and **agreements in** — a copy of an agreement (the renegotiated one waits in
`data/generated/documents/`) taken in by the holder of the agreement register's right, read by the shared tool's first pass
into proposed rows under the kinds, each with its clause quoted and found in the document word for word by the tool's code
(a row whose quotation is not there is refused, a clause that fits no kind is an item to resolve); each is accepted, placed
under another kind or left out, and only accepted rows are read by the labour model — collective instruments only, and
without an API key the document waits for a person;
  the by-name tab is individual pay,
  read only by the holders of `read.pay` (Commercial finance, People and culture): without it the tab is not offered and
  the name-based labour is left out of the schedule's and the cost centre pages' figures and totals, with a line saying
  so; under Admin the **roles** — every right the plan has as a closed register, by group (layers, registers, versions,
  the budget …) or by class of right (enters, keeps, decides, runs, reads); the shipped roles and the client's own beside
  them, each held by a person at a node for a kind of plan (blank: every kind — the sales director holds the Sales budget
  lines for the business plan only); and *Compose a role* from the rights, which grants nothing until it is assigned; and under Admin the **structures as loaded** — read-only: each structure's
  system, its latest load and the one before, what changed between them, the members not yet fit to plan with whom to
  ask, the members held provisionally ahead of the client's master, and the open disagreements by door. The plan does
  not maintain master data; this is what it says about the state of what it was given. Every act writes a receipt under `data/receipts/`. What a page shows is what
  the last run said: an entry placed is in the plan after the next run, and a withdrawal of an entry the warehouse has
  not yet seen is refused, honestly, until it has.
  The navigation is process → area → entry and never deeper: an object with several views is one entry that opens on
  tabs — the demand area's entries are *Demand plan* (plan · entries · new entry), *Submissions*, *Baseline*
  (statistical forecast · forecast accuracy), *Promotions* (events · calendar · mapping review · their structure to
  ours), *Prices and terms* (terms · price lists) and *Revenue bridge*; a person sees the tabs their roles reach.
  Above the menu, the **context**: version, year, customer (all, a unit or an account), material (all, a category, a
  product or a material), entity, cost centre and location, chosen once and held in the page's address — each screen shows
  the ones it applies and carries the rest, so every link carries it and a link sent opens on
  the same context. The block is the same size on every screen, so the menu beneath it never moves. A person whose assignments name customers, materials or cost centres is offered those; a cost-side screen is
  one cost centre at a time, and at a node above one reads its total by account, read only. The demand plan opens its cells when the customer is an account; Revenue,
  its versions chart, submissions (a unit by account) and the promotions calendar read it too.
  **Every door decides the same way.** The promotions system and the forecasting system are taken in by an act whose
  declarations are checked as data; each disagreement between what arrived and the plan's own structures is an item of
  a declared kind (`plan.ref_door_resolution`: per door and kind, the decisions a person may make, what each names of
  ours and the verb it needs); the mapping review and the statistical forecast page list the items the same way, a
  decision is one checked, receipted act in one register for every door (`plan/reg_door_act`), and the latest act per
  item stands for every later arrival. The mapping tool's first pass writes proposals there, never in force until a
  person accepts one. What stays per door is the query that finds its disagreements. A forecasting run arrives once
  and is **taken in account by account**: the **statistical forecast** page opens on the person's own accounts, reads
  each waiting run against our calculation before it is taken in, and the planner whose scope reaches the account takes
  it in for that account (the head of demand for any) — so a run is in force for one account and still waiting for
  another; the run's disagreements are routed to the planners of the accounts they reach and decided once.
  The face's pages and checks are here; its chrome, session, landing writer, receipts, roles, run and warehouse access
  are the **chassis** (`99_core_clones/chassis-*.whl`, a dependency in `pyproject.toml`) — the part of a face that does
  not know which method it carries, shared with the other builds. `99_core_clones/chassis_usage.md` says how it is used.
- `config.yaml` + `models/` — the SQLMesh project:
  - `dims/` the calendar (weeks, periods with relative position), versions, the mechanic, funding-type and promotion
    status registers, each account's promotional week, the four structures as hierarchy
    bridges (material, customer, location, organisation), the bill of materials, routes, lanes, the capacity
    register, the assumptions register, roles and the entitlements derived from them
  - `dims/` also the cost side: the legal entities, each ledger's cost centres, the chart of accounts, the drivers, and
    the cost centre mapping as loaded
  - `history/` the ledgers' actuals (`cost_actual`); shipments at week and period grain with gross and net sales invoiced, price lists, each earlier cycle's latest view at the plan's grain
  - `plan/` the demand plan and its money: the category trend and the history shape fitted from cleansed
    shipments; the layer entries as filed and resolved to the grid; layer 1 computed for the open version and
    entered for the frozen one — the open version's baseline is `baseline_in_force`: our own calculation
    (`baseline_reference`, kept for every account as the reference) for the accounts the plan calculates, the forecasting
    system's run (`forecast_run`, in force per account, and `forecast_series`) for the accounts that take it, spread to ship-tos by our history
    shape, and our calculation again wherever the run does not reach; what people decided where the two structures
    disagree is read from the doors' one act register (`door_act`, the latest act per item; `forecast_resolution` and
    the promotions `promo_mapping` are its two doors' views), and what nobody has decided is the worklist `forecast_queue`; the terms and price lists effective-dated (the latest act per date, each row running to the day before the
    next); the co-op envelopes drawn (`terms_envelope`); the promotions calendar resolved from both doors (`promo_sender_event` through the
    mapping register `promo_mapping` and the funding lines `promo_funding`; `promo_typed_event` with the mechanic's
    default response; `promo_event` the one calendar, each event flagged where it is off its account's promotional week) and its uplift,
    dip and neighbour lines (`promo_neighbour`), day-weighted into the weeks a dated window touches; each event's effect
    and return (`promo_event_effect`); its lump sums — fixed fee, retail media, co-op drawdown — in the long form; the stack (every layer line, keyed by version and source); the unconstrained demand plan
    at storage grain and at the review's grain with each layer beside the total; the list price and terms in force
    by week; every line valued through the gross-to-net (wide, and long with each deduction's attributes); the
    revenue bridge by layer; the gap to the version's reference; the cost side's mapping in force (`cost_centre_map`, the
    register with the ledgers' queue decisions), the plan's cost centres (`planning_cost_centre`) and the actuals read
    through them (`cost_actual`, each row mapped, unmapped or left out); the opex schedule (`opex_schedule`, a Python
    model over `calc/schedule.py`) from its acts (`schedule_edit`) and the labour model (`labour_line` position by position
    and person by person, `labour_cost` by cost centre × account — what the schedule reads); the plan judged as a forecast (`forecast_accuracy`:
    the snapshot `lag` periods before against shipments, at material × account × period, both structures beside)
- `audits/` — the checks every model runs: every member reaches its root, every week in one period, exactly one
  open period, vocabularies, references resolve, one person does not both enter demand and enter the supply
  constraint; an entry is on a known version, resolves to leaves, and was entered by the layer's owner; every
  case has a list price in force; gross less every deduction is net on every line; the long form ties to the wide; an
  event in the calendar came through its account's door; a mapping in force lands on a member of our list; a
  neighbour line names a range of ours and its sign fits its effect.

## Stack

The same open-native stack as the consolidation demo, extended in one place.

- **DuckDB** — the warehouse, a single file. Runs on a laptop; the same file runs on a GitHub runner.
- **dlt** — loads the landing: every plan entry, driver register and actuals file, read whole on every run.
- **SQLMesh** — the calculation layer. SQL models by default (layer sums, spread rules, gross-to-net,
  financialisation at standard, the 4-4-5 calendar); Python models only where the arithmetic is
  iterative and SQL would be opaque (network flow, safety stock, capacity load).
- **GitHub Actions** — the trigger: load, then calculate, on a schedule or on demand.
- **SOPS + age** — secrets as encrypted files in the repository.
- **Rill** — the reading layer: the commercial P&L, the bridge to standard, scenario against base,
  plan against actuals. Metrics as code, reading the DuckDB file.
- **The face** — a small web app, the landing's only writer: upload a sheet to a door, or enter an
  override or a scenario delta directly. Every number traces back to a file in the landing.
- **The assistant** — answers from the warehouse, creates a scenario, enters a line, reruns, explains the movement.

**Inputs are files, versions are data.** Each plan version, layer and scenario is a set of rows in
the landing, written only by the face. A version is a key on every fact, computed once; nothing
relies on database snapshots or environments to hold a scenario.

**One build, more than one engine.** After the first model runs end to end, a second SQLMesh gateway
runs the same models against a second engine (hosted DuckDB, Postgres, or a client's platform) with
a configuration change and the same numbers out. Range is shown by moving one build, not by
building twice.

## Where the build is

Foundation in place: structures, calendar, versions, registers, roles, three years of history. The demand plan as
a stack of owned layers on the version — baseline, adjustment, distribution, promotions, innovation, exit — summed to
unconstrained demand and valued through the gross-to-net at the list and terms in force, with the bridge by layer
and the gap to the business plan. Next: the supply side — the constrained sales plan as its own stack of deltas,
the capacity analysis over the registers — then the standard and the variances.
