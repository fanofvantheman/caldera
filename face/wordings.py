"""What an agent is told of how to answer — the model's part (ambiguity #440 (a)): how the work goes, the levers, what a good
answer has. The same at any business, and the model's (#427): nobody at a business changes it; it changes with the build.

Held as a file a wording in `face/instructions/`, named by its date and a letter, its first line saying what changed, the rest
the text as sent (its fields filled in at the ask). A wording is never edited: `wordings.list` beside the files holds each one's
digest, oldest first, and the newest listed is the one in force. Refused at import — so the face does not start, and the page
check fails — where a file no longer matches its digest, a file is not listed or a listed one is missing, or the newest file is
not the last listed."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

DIR = Path(__file__).resolve().parent / "instructions"
LIST = DIR / "wordings.list"
NAME = re.compile(r"^\d{4}-\d{2}-\d{2}[a-z]$")


def _listed() -> list[tuple[str, str]]:
    out = []
    for line in LIST.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            name, _, digest = line.partition(" ")
            out.append((name, digest.strip()))
    return out


def check() -> list[dict]:
    """Every wording, oldest first, each checked against its digest; refuses where the list and the files disagree."""
    listed = _listed()
    files = {f.stem: f for f in DIR.glob("*.txt")}
    bad = [f"{n} is not named by its date and a letter" for n in files if not NAME.match(n)]
    bad += [f"{n} is listed and has no file" for n, _ in listed if n not in files]
    bad += [f"{n} has a file and is not listed" for n in files if n not in {x for x, _ in listed}]
    out = []
    for n, d in listed:
        if n not in files:
            continue
        raw = files[n].read_bytes()
        if hashlib.sha256(raw).hexdigest() != d:
            bad.append(f"{n} no longer matches its digest — a wording is never edited; a change is a new wording")
        first, _, text = raw.decode("utf-8").partition("\n\n")
        out.append({"name": n, "dated": n[:10], "letter": n[10:], "changed": first.strip(), "text": text.rstrip("\n"), "digest": d})
    if files and listed and max(files) != listed[-1][0]:
        bad.append(f"the newest wording, {max(files)}, is not the last listed")
    if not out:
        bad.append("no wording is held")
    if bad:
        raise RuntimeError("what an agent is told is not as listed: " + "; ".join(bad))
    return out


WORDINGS = check()


def in_force() -> dict:
    """The wording in force: the newest listed."""
    return WORDINGS[-1]


def of(name: str | None) -> dict | None:
    return next((w for w in WORDINGS if w["name"] == name), None)
