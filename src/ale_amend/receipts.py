"""Run receipts: what was run, written before the run, and what came out of it.

``receipt_pre.json`` is written before the harness starts and is enough to
reproduce the run: tree receipt, arm and flags, model provenance, harness and
sandbox, data pins, task revision and seed. ``receipt.json`` is written after the
run and links the upstream attempt directory with its status and score.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

PRE = "receipt_pre.json"
POST = "receipt.json"


@dataclass
class PreReceipt:
    run: str
    study: str
    arm: str
    variant: str
    task: str
    seed: int
    model: dict[str, Any]
    harness: str
    sandbox: dict[str, Any]
    tree: dict[str, Any]
    flags: dict[str, str]
    data: dict[str, Any]
    wall_time_s: int
    task_revision: str | None = None
    created: float = field(default_factory=time.time)

    def write(self, run_dir: Path) -> Path:
        p = run_dir / PRE
        p.write_text(json.dumps(asdict(self), indent=1, default=str) + "\n")
        return p


def find_attempt(run_dir: Path) -> Path | None:
    """Upstream writes ``ale-logs/<...>/v0/<timestamp>/run.json``; return that attempt dir."""
    hits = sorted(run_dir.glob("ale-logs/**/v0/*/run.json"))
    return hits[-1].parent if hits else None


def write_post(run_dir: Path, rc: int | None) -> dict[str, Any]:
    att = find_attempt(run_dir)
    rec: dict[str, Any] = {"run_dir": str(run_dir), "harness_rc": rc, "attempt": str(att) if att else None}
    if att:
        run = _load(att / "run.json")
        ev = _load(att / "eval_result.json")
        rec.update(status=run.get("status"), run_score=run.get("score"), eval_status=ev.get("eval_status"),
                   score=ev.get("score"), termination=run.get("termination"))
    (run_dir / POST).write_text(json.dumps(rec, indent=1, default=str) + "\n")
    return rec


def _load(p: Path) -> dict[str, Any]:
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return {}
