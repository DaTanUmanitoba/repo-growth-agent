"""Filesystem layout for a run: runs/<owner>-<repo>/<timestamp>/*.

Plain files on purpose (Plan_MVP.md §6): readable, diffable, hand-editable —
that's what makes the HITL gates cheap to implement.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel

RUNS_ROOT = Path("runs")


def new_run_dir(owner: str, repo: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = RUNS_ROOT / f"{owner}-{repo}" / stamp
    path.mkdir(parents=True, exist_ok=False)
    return path


def write_model(path: Path, name: str, model: BaseModel) -> Path:
    out = path / name
    out.write_text(model.model_dump_json(indent=2), encoding="utf-8")
    return out


def write_text(path: Path, name: str, text: str) -> Path:
    out = path / name
    out.write_text(text, encoding="utf-8")
    return out


def read_json(path: Path, name: str) -> dict:
    return json.loads((path / name).read_text(encoding="utf-8"))
