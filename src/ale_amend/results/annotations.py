"""Run annotations: labels that change how a result is used, each with its reason.

Scores stay as recorded. An annotation file (``annotations.yaml``, one per study)
lists runs with a label:

``zero_star`` (shown ``0*``)
    a harness-caused zero. Applies only to a score of 0 when post-compaction loops
    consumed more than half of the remaining budget, outputs were incomplete and the
    agent was mid-work. It still counts as 0 in every mean; the label explains it.
    :func:`zero_star_candidates` proposes these from the ``loop_budget`` signal and
    flags cases within ``review_margin`` of the threshold for manual review. The rule
    applies to zeros only.
``contaminated``
    the run used reference material (network fetch or reference-identical output);
    it is excluded from baselines and bests.
``traced_gain``
    a gain whose mechanism is shown in the run's evidence (the fix acted and the
    outcome followed); see :mod:`ale_amend.results.verdicts`.
``grader_fix``
    a score that changed only because the grader was corrected (regrade).
``excluded``
    any other documented exclusion (for example a seed above the cap).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import yaml

LABELS = ("zero_star", "contaminated", "traced_gain", "grader_fix", "excluded")


@dataclass(frozen=True)
class Annotation:
    run: str
    label: str
    reason: str
    fix: str = ""

    def __post_init__(self):
        if self.label not in LABELS:
            raise ValueError(f"{self.run}: label {self.label!r} not in {LABELS}")


def load(path: str | Path | None) -> dict[str, list[Annotation]]:
    if not path or not Path(path).exists():
        return {}
    out: dict[str, list[Annotation]] = {}
    for a in yaml.safe_load(Path(path).read_text()) or []:
        ann = Annotation(**a)
        out.setdefault(ann.run, []).append(ann)
    return out


def zero_star_candidates(loop_rows: Iterable[dict], threshold: float = 0.5,
                         review_margin: float = 0.10) -> list[dict]:
    """Rows of the loop_budget signal that meet (or nearly meet) the 0* rule."""
    out = []
    for r in loop_rows:
        try:
            score = float(r.get("score"))
            share = float(r.get("loop_share_of_remaining"))
        except (TypeError, ValueError):
            continue
        if score != 0 or str(r.get("loop_found")).lower() not in ("true", "1"):
            continue
        missing = [m for m in str(r.get("missing_final") or "").split(";") if m]
        mid_work = bool(r.get("last_exec_before_loop"))
        if not (missing and mid_work):
            continue
        if share > threshold + review_margin:
            out.append({**r, "proposal": "zero_star"})
        elif share >= threshold - review_margin:
            out.append({**r, "proposal": "review"})
    return out
