# chassis — usage

The method-neutral part of a build's face, as a wheel. A build imports it; it supplies nothing the build's method would
recognise — no checks, no vocabulary, no models.

## Install

The wheel sits beside this file and is declared in `pyproject.toml`:

```toml
dependencies = ["chassis[agent]", "anthropic>=2.8", ...]     # the agent extra only where a model answers

[tool.uv.sources]
chassis = { path = "99_core_clones/chassis-0.28.0-py3-none-any.whl" }
```

`uv sync` installs it. A new wheel version: replace the file, bump the path, `uv lock && uv sync`.

## Inputs

Configure once, before any page is served or any landing is written:

```python
import chassis
chassis.configure(root=ROOT, db="data/caldera.duckdb", receipts="data/receipts", landing="data/landing",
                  run_commands=[["uv", "run", "python", "-m", "ingest.pipeline"],
                                ["uv", "run", "sqlmesh", "plan", "prod", "--restate-model", "*", "--auto-apply", "--no-prompts"]])
```

## What it gives

| Module | Use |
|---|---|
| `chassis.ui.Shell` | `Shell(brand, strapline, home, processes, who="select"|"label")` — the product as a register of `Process` → `Area` → `Section(key, label, endpoint, args, verbs)`; `.page(body, title=, active=, who=, held=, flash=, principals=)` shows the person only the sections whose verbs they hold; `.reach(held)` is the same filter for a home page; `/static/face.css` is served by the app factory; the top bar carries the person's colour scheme (`Shell(schemes=[(key, label), …])`, default paper · night · slate · contrast), kept per person in a cookie and applied as `<html data-scheme>` over the stylesheet's tokens — a build's own markup that reads only `var(--…)` follows; a client's colours as `Shell(skin={"primary": "#hex", "secondary": …, "bar": …})` land on the stylesheet's object tokens only (`--brand`, `--bar`/`--on-bar`, `--side`, `--accent`/`--on-accent`, `--edge`, `--series-1…4`), derived by rule per scheme, a colour short of contrast falling back to its default — markup draws a chart series or a selected control through those tokens, a state or verdict through the tonal ones |
| `chassis.ui.Tab` | an object with several views is one entry with tabs, never a third menu level: `Section(key, label, endpoint, tabs=[Tab(key, label, endpoint, args, verbs), …])`; a tab shows on its verbs, the entry when any tab does and opens on the first the person sees (`section.href(held)`); a page passes its tab's key as `active` and the shell draws the tabs under its title. `Shell(links=[(label, endpoint)])` offers pages to everyone in the top bar after the processes |
| `chassis.ui.Choice` | the context — selections that mean the same on every page: `Shell(context=[Choice(key, label, options, default=None, note=None, strict=False, known=None), …])`. `options(who, chosen)` → `[{"value", "label", "depth"}]`, bounded by the person, given the choices before it; `default(who, chosen, options)` the value with none chosen (else the first option); `strict` replaces a value not offered by the default, otherwise it is kept and marked. `known(value)` says whether a value exists at all: one it does not know is replaced by the default and the block says it was not recognised (`shell.unrecognised(who)` lists them); "not offered" is kept for a real value outside the person's choices. Chosen once in a plain GET form at the top of the left navigation; held in the address (`?key=value`) and carried on every `url_for` the app builds (`create_app` installs it; pass `key=None` to drop one); read by a page with `shell.chosen(who)`. Declare what a page applies with `Section(…, uses=(keys))` (a `Tab` inherits unless it says) or `page(…, uses=…)`; the block lists only the keys the page applies and marks a value not offered. The block is one size on every page, so the navigation beneath it never moves: a slot per selection up to the most any listed entry or tab applies (`shell.context_slots(uses)`), the page's own in the first, the rest empty, each slot its label with the note beside it on the same line (whole on hover) and its list; on a narrow screen no slot is kept. A page's own GET form keeps the context with `{{ context_fields() }}` |
| `chassis.door` | one resolution model for every door: `ACT_COLUMNS` (the one act register — a decision or a proposal per row, latest per door × kind × item × scope in force), `QUEUE_COLUMNS` (what a door's queue surface carries per undecided item; `reaches` names the nodes whose holders may decide), `RESOLUTION_COLUMNS` (the reference table: per door × kind, each resolution's label, what it names of ours, whether it takes the proposal or needs a reason, its verb); `kinds_from(rows)`; `Declaration(check, holds, ok, no)` and `declared(decls, header, rows)` for a take-in's checks; `Door(key, label, acts, kinds, master)` with `.offer(items, who, may)`, `.decide(who=, kind=, item_code=, scope_code=, resolution=, target=, reason=, waiting=, ours=, may=)` (checks, one act, the receipt), `.propose(rows, who)`, `.latest()`, `.known()`; page components `door.QUEUE` and `door.DECIDED` read `door_items`, `door_kinds`, `door_ours`, `door_action`, `door_next`, `door_decided`. The comparison that finds the disagreements stays the build's query |
| `chassis.working` | typing into a view without a run: `Copies()` keeps a build's working copy per person and per view in the face's memory — `.open(who, key, make)` (made on the first edit), `.get`, `.drop` (discard, or after a save), `.held(who)`, `.lock(who)`; lost on restart by design. `History()` is a copy's undo and redo before a save: `.take(step, join=False)` records one act of the person's (a list — one cell, or a confirmed reset of several), `.undo()` / `.redo()` return the step moved, `.flat()` every edit still done in order, `.can_undo()` / `.can_redo()`; taking a step drops what was undone. The build rebuilds its copy from the steps done (or re-applies a redone step) — the history only keeps the order. The edit endpoint renders the view's parts as `{element id: html}` before and after one edit and returns `reply(before, after, always=())` — only the parts that changed; `is_live()` tells a post from the script from a plain form post. On the page, `script()` loads `static/live.js`: a container `<div data-live-post="/edit" data-live-context='{json}'>` around inputs `<input name=... data-live='{json}'>` — Enter, Tab or leaving a changed input posts context + data-live + `{"value"}` as JSON (header `X-Live: 1`), one post at a time, and swaps each returned element by id; the cursor stays in its cell, and an element repainted under it is found again by name, id or its place in the part. A form submitted on the page waits until every typed cell has been sent and answered, so a Save or Discard always acts on the last figure typed — the build's save should still take the person's lock before reading the copy. Give links inside a grid `tabindex="-1"` so Tab goes cell to cell. Keep the container itself outside the swapped parts |
| `chassis.session.Session` | who the face acts as, what it last said (`say` / `flash`), the last receipt, the run log; `default_holder(verb, actions_held)` picks the default principal |
| `chassis.warehouse` | `q(sql, *params)`, `one`, `exists(relation)`; `Busy` when the file is held by a run or not yet built |
| `chassis.roles.WarehouseRoles(q)` | `principals()`, `may(who, action, scope=None, as_at=None, dimension=None, kind=None)`, `actions_held(who)`, `layers_enterable(who)` over `dims.effective_entitlements` — `kind` is the kind of plan the act is on: where the surface has a `version_kind` column, an entitlement held for one kind answers for it only, a null one for every kind; no kind asked means held for some kind |
| `chassis.roles.FileRoles(reference_dir, scope_ancestors)` | the same questions answered from the register files, for a face that must judge before any run |
| `chassis.landing.LogLanding(group, table, columns)` | `place(rows, who)` — one act, one CSV under `<landing>/<group>/<table>/`, never edited; `files()`, `pending()`, `rows()` |
| `chassis.landing.SetLanding(folder)` | `place(src)`, `withdraw(name)`, `present(name)` — the file set is the state |
| `chassis.receipts` | `judge(checks)`, `write(kind, who, subject, checks, placed)`, `act(kind, who, subject, ok, says)`, `recent(n)` — a check is `{"check", "ok", "says"[, "flag"]}`; a flagged check is told, not refused |
| `chassis.run.Runner` | `Runner().run()` — the configured commands in order, stop at the first failure, the log returned; `health(q, surface)` reads a run-health surface if the build has one |
| `chassis.app` | `create_app(shell, session, roles, blueprints)` — registers the acting-as endpoint when the shell selects (the choice also set as the `chassis_who` cookie and taken back when the face has nobody chosen, so a restart or reload keeps who you are acting as), and carries the shell's context on every address and on every GET form as it is sent (a key the form supplies itself is sent once, its own value); `serve(app, port, watch)` with `--no-reload` honoured |
| `chassis.agent` | a model answering through operations a build declares (`chassis[agent]` extra, the provider's SDK): `Operation(name, does, asks, run)` — `asks` the input's properties (all required, nothing else allowed; the tool is sent strict), `run(**input)` returns what was found or raises `Refused(reason)`, which goes back to the model as the reason; `Ceiling(minutes, cost, price_in, price_out)` — prices a million tokens; `Loop(client, model, effort, system, opening, operations, ceiling, fallback=None, max_tokens=16000, stop=Event, on_call=fn).run()` → `{"ended", "part", "says"}` — ended is `finished`, `ceiling` (part `minutes` or `cost`, checked after each call), `stopped`, `declined` (the provider's category and explanation said) or `failed` (the provider's error said). One hand-written loop over the Messages API: the model and effort are the caller's, `thinking` is not sent, `tool_choice` is left to the model, every tool result of a turn goes back in one message and each response's content is appended whole; `schema_enforcement_failed` is discarded and asked once more, `pause_turn` resumed. `fallback` names the provider's beta carrying the server-side fallback, run in its `"default"` form. Counts `calls`, `tokens_in`, `tokens_out`, `cost` (at the prices given — not the provider's bill) and `served` (every model that answered a call); `on_call({n, at, model, fell_back_to, stop_reason, tokens_in, tokens_out, cost})` after each. The client is the build's: `anthropic.Anthropic()` with no arguments reads the sign-in on the machine |
| `chassis.behind.Behind` | a function run behind a page, one at a time per key: `.start(key, fn(stop_event), tag)` → False when one is running for the key; `.running(key)` → its tag or None; `.stop(key)` sets its stop; `.wait(key, seconds)`; `.error(key)`. A daemon thread in the face's process — it dies with the process (a reload included), so the build says what a run the face did not see end left |
| `chassis.ingest` | `rows`, `columns`, `log_resource(master, placed, name, numeric, integer)`, `set_resource([(path, face)], ...)` — dlt resources over the two landing kinds (`chassis[ingest]` extra) |
| `static/face.css` (the one stylesheet) | a page of an act: `.make` (the act's panel, then what stands), `.card.lead` (the act, heavier), `.stands.quiet` (what already stands, on the soft ground); `.ctx` / `.ctxrow` (filters directly above the table they narrow); `.inplace .edit` (a cell edited in place, shown editable only under the pointer or in focus); `.field`, `.fields`, `.applying` |

## Run

```bash
uv run python -m face                 # Bash
```
```powershell
uv run python -m face                 # PowerShell
```

## After a change to the chassis

Rebuild the wheel in the core repository through its gate, copy it here, bump the path in `pyproject.toml`, lock and
sync. Both builds consume the same wheel; a change one build needs is made in the chassis and reaches the other.

A mark that carries a note in `data-says` shows the note beside it on hover and on keyboard focus (the shell's script, `.saysbox`), above anything that would clip it. The look-again mark (`.again`, a ring with a point) has a tone of its own, `--again`, set in each scheme and never skinned.
