"""What an agent is told of how to answer, the model's part (ambiguity #440 (a)): a row a wording, oldest first — its name, the
date and letter it is named by, what changed, and its digest — read from the build's own files (face/instructions/, checked
against their list by face/wordings.py). The model's: a business does not change it; it changes with the build."""
from __future__ import annotations

import hashlib
import typing as t
from datetime import datetime
from pathlib import Path

import pandas as pd
from sqlmesh import ExecutionContext, model

_DIR = Path(__file__).resolve().parents[2] / "face" / "instructions"


def _rows() -> list[dict]:
    out = []
    for i, line in enumerate([x.strip() for x in (_DIR / "wordings.list").read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")], 1):
        name, _, digest = line.partition(" ")
        f = _DIR / f"{name}.txt"
        first = f.read_text(encoding="utf-8").partition("\n\n")[0].strip() if f.is_file() else ""
        held = hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else ""
        out.append({"wording": name, "dated": name[:10], "letter": name[10:], "changed": first, "digest": digest.strip(), "matches": held == digest.strip(), "ord": i})
    return out


ROWS = _rows()        # read when the model is loaded, so a new wording changes the model


@model(
    name="dims.agent_wording",
    kind="FULL",
    grain=["wording"],
    columns={"wording": "TEXT", "dated": "TEXT", "letter": "TEXT", "changed": "TEXT", "digest": "TEXT", "matches": "BOOLEAN", "ord": "INT"},
    description="Each wording of what an agent is told of how to answer, oldest first; the last is in force.",
)
def execute(context: ExecutionContext, start: datetime, end: datetime, execution_time: datetime, **kwargs: t.Any) -> t.Iterator[pd.DataFrame]:
    yield pd.DataFrame(ROWS)
