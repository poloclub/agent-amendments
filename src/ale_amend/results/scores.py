"""Run results and the rule that decides whether a score is valid.

A run's score counts only when

* the run completed or hit the wall (``status`` ``completed`` or ``timeout``),
* the evaluation succeeded (``eval_status == "success"``), and
* the grader's score is finite and equals the score recorded on the run.

A graded timeout keeps its score and is marked ``†``. A run that failed, or ended
without a valid grade, is an **error** and has no comparison score; a run without
an end time is still **running**.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

DAGGER = "†"


@dataclass(frozen=True)
class RunResult:
    id: str
    model: str
    task: str
    arm: str
    seed: int | None
    revision: str | None
    status: str | None
    eval_status: str | None
    score: float | None
    run_score: float | None
    ended: bool
    error: str = ""
    start: str = ""

    def validity(self) -> tuple[float | None, str]:
        """(score or None, mark) where mark is "" (graded), "†" (graded timeout), "Error" or "Running"."""
        s = self.score
        if self.status in ("completed", "timeout") and self.eval_status == "success":
            if isinstance(s, (int, float)) and not isinstance(s, bool) and math.isfinite(s) and s == self.run_score:
                return float(s), DAGGER if self.status == "timeout" else ""
        if self.status == "failed" or self.ended:
            return None, "Error"
        return None, "Running"

    @property
    def valid_score(self) -> float | None:
        return self.validity()[0]


def _load(p: Path) -> dict[str, Any]:
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return {}


def from_run_dir(run_dir: Path) -> RunResult | None:
    """Build a result from a runner run directory (receipt_pre.json + the upstream attempt)."""
    pre = _load(run_dir / "receipt_pre.json")
    if not pre:
        return None
    records = sorted(run_dir.glob("ale-logs/**/v0/*/run.json"))
    if len(records) > 1:
        raise ValueError(f"multiple attempts in {run_dir}; one attempt per run directory is expected")
    run = _load(records[0]) if records else {}
    grade = _load(records[0].with_name("eval_result.json")) if records else {}
    term = run.get("termination") or {}
    err = term.get("error") or {}
    model = pre.get("model") or {}
    return RunResult(
        id=run_dir.name, model=model.get("name") if isinstance(model, dict) else str(model),
        task=pre.get("task", ""), arm=pre.get("arm", ""), seed=pre.get("seed"),
        revision=pre.get("task_revision"), status=run.get("status"), eval_status=grade.get("eval_status"),
        score=grade.get("score"), run_score=run.get("score"), ended=(run_dir / "end_time.txt").is_file(),
        error=(err.get("message") if isinstance(err, dict) else str(err)) or "",
        start=(run_dir / "start_time.txt").read_text().strip() if (run_dir / "start_time.txt").is_file() else "")


def collect(roots: list[str | Path]) -> Iterator[RunResult]:
    """Every run directory (one holding receipt_pre.json) under the roots."""
    seen = set()
    for root in roots:
        for pre in sorted(Path(root).rglob("receipt_pre.json")):
            rd = pre.parent
            if rd in seen or "ale-logs" in rd.parts:
                continue
            seen.add(rd)
            r = from_run_dir(rd)
            if r is not None:
                yield r
