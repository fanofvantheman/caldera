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
