"""Verdicts for a task under a fix family.

A traced gain or a grader fix comes from an annotation: the evidence shows the fix
acting. Without one, the verdict follows Δ alone:

* ``Variance``  when Δ > ``gain_threshold``  (a gain no fix is shown to explain);
* ``Lower``     when Δ < -``gain_threshold``;
* ``No change`` otherwise.

The threshold defaults to 0.03 on the 0-1 score scale.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Verdict(str, Enum):
    TRACED = "Gain traced to the fix"
    GRADER = "Grader fix"
    VARIANCE = "Variance"
    LOWER = "Lower"
    NONE = "No change"
    NA = "—"


@dataclass(frozen=True)
class VerdictRules:
    gain_threshold: float = 0.03

    def decide(self, delta: float | None, labels: set[str] = frozenset()) -> Verdict:
        if "traced_gain" in labels:
            return Verdict.TRACED
        if "grader_fix" in labels:
            return Verdict.GRADER
        if delta is None:
            return Verdict.NA
        if delta > self.gain_threshold:
            return Verdict.VARIANCE
        if delta < -self.gain_threshold:
            return Verdict.LOWER
        return Verdict.NONE
