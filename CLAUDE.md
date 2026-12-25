# CLAUDE.md — Caldera demo (projection)

If you are reading this in the GitHub repository: this is a **projection** of a directory in
a private repository. Do not commit here; changes are overwritten on the next push.

If you are reading this inside the cortex repository: the binding instructions are the
cortex root `CLAUDE.md` and this manifestation's `../00_intake/charter.md`. In particular:
build from the precepts, and where none exists yet, name it before building; log every
ambiguity before resolving it (`../20_working/ambiguity_log.md`); nothing the audience sees
uses the practice's vocabulary.

## Finding your way around the face

Before searching the code for where a page or a shared function lives, run the map — it reads
the app as it stands, in about a second:

    .venv/bin/python -m face.where            # every page the menu lists → file:line; other routes; shared modules
    .venv/bin/python -m face.where reads      # one module's functions, each with its line

## Rules every page follows

Standing rules for the face. Each has been asked for more than once; do not wait to be asked
again.

- **A list is one table.** Never a table under each of several headings or cards. What would have
  been the heading is a column of the one table, and a filter on it. This holds for a page of one
  thing's attributes as much as for a list of things: the group an attribute belongs to is a
  column. A table a heading reads as several things to maintain; one table reads as one list.
- **Each dimension has a filter of its own.** Material, plant, product, customer and the rest each
  get their own control, never a combined picker.
- **A cell holds one field.** Never several fields stacked in one cell or column — a state, a grain
  and an owner as three lines. A list gives each field a column. In a grid of one thing against
  another, a closed column shows one field and a plus beside it opens the others, each in a column
  of its own (CH, 2026-12-18: "I don't like tables that include multiple data fields in the same
  column / cell"; "a plus next to each column that opens the other fields").
- **A column of sentences gets room.** Where a column's entries are typically discursive — a
  meaning, a reason, what something does, a note — it is wide enough to read in two or three
  lines, never left at the width of its heading. A table's headings do not wrap by default, so a
  table of many columns sits at the width of its headings and a sentence beside them runs to eight
  lines. Three moves, in order, on that table alone: let its headings wrap; give the sentence column
  a minimum width (about 20rem); and where the columns still do not fit, let the page take the
  window's width in place of its usual one. The Dimensions page does all three
  (`face/dimensions.py`, `STYLE` and `WIDE`). Codes, numbers and short names give the width up
  (CH, 2026-12-25: wider columns "when discursive entries are typical").
