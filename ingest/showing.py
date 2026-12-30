"""The showing in force (ambiguity #452): what a demonstration assumes, declared once and read from one place.

A **story** is a file beside the build (`demo/*.yaml`): what arrives from others while the planners work, the agent's
script, and — where it says so — the day, who the face opens as and which plans stand at its start. A **showing** is one
run of a story from the world as built: started from the Demonstration page, its record kept in `data/showing.json` —
the story, the day and who declared it, who the face opens as, what answers a question, when it was started and by whom,
and which of the story's arrivals have been applied in it.

Until a showing is first started nothing is written and the showing is read by rule: the story the face was started
with (`CALDERA_STORY`, or the older `CALDERA_DEMO_SCENARIO` read beside it), else `demo/plan_on_a_page.yaml`; the
world's day; whoever was last chosen. Once one is started, its record decides, and the variables are not read.

What a start sets aside is every folder of `data/` written after the world is built (`SIX`), kept whole under
`data/showings/<when>/` with its own record; nothing here deletes one. Read by the face and by the check of what is
supplied, so it imports nothing of either.
"""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path

SIX = ("landing", "workspaces", "shared", "facts", "receipts", "held")      # everything written after the world is built
DEFAULT_STORY = "demo/plan_on_a_page.yaml"
RECORD = "showing.json"                                                    # beside the six, in data/
ASIDE = "showings"                                                         # data/showings/<when>/, each with its own record


def data(root: Path) -> Path:
    return Path(root) / "data"


def record(root: Path) -> dict | None:
    """The showing in force as recorded when it was started; None until one has been."""
    f = data(root) / RECORD
    try:
        r = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return r if isinstance(r, dict) and r.get("story") else None


def _resolve(root: Path, path: str | os.PathLike) -> Path:
    p = Path(path)
    return p if p.is_absolute() else Path(root) / p


def story_given(root: Path) -> str:
    """The story the face was started with, by rule: the variable, the older one beside it, else the default file."""
    return os.environ.get("CALDERA_STORY") or os.environ.get("CALDERA_DEMO_SCENARIO") or DEFAULT_STORY


def story_path(root: Path) -> Path:
    """The one reading of which story is in force: the showing's, else the story the face was started with."""
    r = record(root)
    return _resolve(root, r["story"] if r else story_given(root))


def story(root: Path, path: str | os.PathLike | None = None) -> dict:
    """A story's file as declared (the one in force when no path is given); {} where it cannot be read."""
    import yaml
    try:
        with open(_resolve(root, path) if path else story_path(root), encoding="utf-8") as f:
            d = yaml.safe_load(f) or {}
    except (OSError, yaml.YAMLError):
        return {}
    return d if isinstance(d, dict) else {}


def stories(root: Path) -> list[dict]:
    """The stories supplied beside the build, by file: {file, name}."""
    out = []
    for f in sorted((Path(root) / "demo").glob("*.yaml")):
        out.append({"file": f"demo/{f.name}", "name": str(story(root, f).get("name") or f.stem)})
    return out


def world_day(root: Path) -> str:
    """The day the world declares, in the generator's rows (`data/generated/plan/reg_the_day.csv`)."""
    try:
        with open(data(root) / "generated" / "plan" / "reg_the_day.csv", encoding="utf-8") as f:
            rows = [r for r in csv.DictReader(f) if (r.get("day") or "").strip()]
    except OSError:
        return ""
    return rows[-1]["day"].strip() if rows else ""


def counts(folder: Path) -> dict:
    """What a showing holds, in counts, read from its folders (those in force, or one set aside): plans, questions, pushes
    standing, acts placed in the landing. Reads only."""
    folder = Path(folder)
    ws = folder / "workspaces" / "purchasing"
    acts = 0
    for f in (folder / "landing").rglob("*.csv") if (folder / "landing").is_dir() else []:
        try:
            with f.open(encoding="utf-8") as fh:
                acts += max(0, sum(1 for line in fh if line.strip()) - 1)
        except OSError:
            pass
    return {"plans": len(list((ws / "plans").glob("*/plan.json"))) if (ws / "plans").is_dir() else 0,
            "questions": len(list((ws / "questions").glob("*.json"))) if (ws / "questions").is_dir() else 0,
            "pushes": len(list((folder / "shared" / "standing").rglob("*.json"))) if (folder / "shared" / "standing").is_dir() else 0,
            "acts": acts}


def aside(root: Path) -> list[dict]:
    """The showings set aside, latest first: {id, folder, record, counts}. Reads only."""
    base = data(root) / ASIDE
    out = []
    for d in sorted(base.iterdir(), reverse=True) if base.is_dir() else []:
        if not d.is_dir():
            continue
        try:
            rec = json.loads((d / RECORD).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rec = {}
        out.append({"id": d.name, "folder": d, "record": rec, "counts": rec.get("counts") or counts(d)})
    return out
