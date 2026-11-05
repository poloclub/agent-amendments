"""Compare the original and the amended graders on frozen outputs.

For every case (a preserved run's ``output/`` and its recorded score) both graders
rescore the same output. A grader-fix delta *counts* only when the original grader
reproduces the recorded score; otherwise the replay environment could explain the
difference, and the case is reported as not reproduced.
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable

from .regrader import Regrader

TOLERANCE = 1e-6


@dataclass
class RegradeCase:
    run: str
    task: str
    output_dir: str
    recorded: float | None
    variant: int = 0
    arm: str = ""
    seed: int | None = None


@dataclass
class RegradeOutcome:
    case: RegradeCase
    original: float | None
    patched: float | None
    reproduces: bool
    counts: bool
    delta: float | None
    errors: dict[str, str] = field(default_factory=dict)

    def row(self) -> dict[str, Any]:
        return {**asdict(self.case), "original": self.original, "patched": self.patched,
                "reproduces": self.reproduces, "counts": self.counts, "delta": self.delta,
                "errors": json.dumps(self.errors) if self.errors else ""}


def _score(rec: dict) -> float | None:
    res = rec.get("result")
    if isinstance(res, dict):
        res = res.get("score", res.get("reward"))
    try:
        return float(res) if res is not None else None
    except (TypeError, ValueError):
        return None


class GraderComparison:
    def __init__(self, original: Regrader, patched: Regrader):
        self.original, self.patched = original, patched

    def compare(self, case: RegradeCase) -> RegradeOutcome:
        o = self.original.regrade(case.task, case.output_dir, case.variant)
        p = self.patched.regrade(case.task, case.output_dir, case.variant)
        so, sp = _score(o), _score(p)
        reproduces = so is not None and case.recorded is not None and abs(so - float(case.recorded)) <= TOLERANCE
        delta = (sp - so) if (so is not None and sp is not None) else None
        errors = {k: v["error"] for k, v in (("original", o), ("patched", p)) if "error" in v}
        return RegradeOutcome(case, so, sp, reproduces, reproduces and delta is not None, delta, errors)

    def run(self, cases: Iterable[RegradeCase], out: Path) -> list[RegradeOutcome]:
        results = [self.compare(c) for c in cases]
        out.parent.mkdir(parents=True, exist_ok=True)
        rows = [r.row() for r in results]
        with open(out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["run"])
            w.writeheader()
            w.writerows(rows)
        return results


def load_cases(path: Path) -> list[RegradeCase]:
    """Cases from a CSV/JSON plan: run, task, output_dir, recorded[, variant, arm, seed]."""
    if path.suffix == ".json":
        raw = json.loads(path.read_text())
    else:
        with open(path, newline="") as f:
            raw = list(csv.DictReader(f))
    out = []
    for r in raw:
        rec = r.get("recorded")
        out.append(RegradeCase(run=r["run"], task=r["task"], output_dir=r["output_dir"],
                               recorded=float(rec) if rec not in (None, "") else None,
                               variant=int(r.get("variant") or 0), arm=r.get("arm", ""),
                               seed=int(r["seed"]) if r.get("seed") not in (None, "") else None))
    return out
