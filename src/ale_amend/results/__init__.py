"""From run receipts to reported numbers: score validity, matched-seed pairing, annotations and verdicts."""

from .pairing import PairedComparison
from .scores import RunResult, collect
from .verdicts import Verdict, VerdictRules

__all__ = ["PairedComparison", "RunResult", "Verdict", "VerdictRules", "collect"]
