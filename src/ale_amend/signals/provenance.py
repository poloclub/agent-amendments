"""Provenance: a content manifest per attempt, so every reported score maps to preserved evidence.

For each attempt this hashes (sha256) the trace, the output tree, the evaluation
result and the receipts, and records whether the four pieces a score needs are all
present: a trace, ``output/``, ``eval_result.json`` and a receipt. The per-file
manifest goes to ``provenance_files.csv`` next to the signal table; ``tree_sha256``
is a hash over the sorted (path, sha256) pairs, so two copies of a run compare by
one value.

:func:`match_scores` maps reported scores to distinct preserved attempts: first by
the run id the result names, then by an equal score at the reported precision
within the same task and arm; anything else stays unmatched and is listed.
"""

from __future__ import annotations

import csv
import hashlib
from pathlib import Path
from typing import Any, Iterable

from .base import SignalExtractor
from .rundir import Attempt

TRACE = ("trajectory.json", "origin_log/ale-claw/_entry.log")


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class ProvenanceSignal(SignalExtractor):
    """Per-attempt content hashes and whether trace, outputs, evaluation and receipt are all preserved."""

    name = "provenance"
    fields = ("task", "arm", "seed", "score", "files", "bytes", "tree_sha256", "has_trace", "has_output",
              "has_eval", "has_receipt", "complete")

    def __init__(self, manifest_dir: str | None = None):
        self.manifest_dir = Path(manifest_dir) if manifest_dir else None

    def extract(self, att: Attempt) -> dict[str, Any]:
        files = sorted(p for p in att.path.rglob("*") if p.is_file())
        rd = att.run_dir
        receipts = [rd / n for n in ("receipt_pre.json", "receipt.json", "flags.txt")] if rd else []
        files += [p for p in receipts if p.is_file()]
        entries = [(str(p.relative_to(rd or att.path)), p.stat().st_size, _sha(p)) for p in files]
        tree = hashlib.sha256("".join(f"{n}\0{h}\n" for n, _, h in entries).encode()).hexdigest()
        if self.manifest_dir:
            self.manifest_dir.mkdir(parents=True, exist_ok=True)
            with open(self.manifest_dir / "provenance_files.csv", "a", newline="") as f:
                w = csv.writer(f)
                for n, size, h in entries:
                    w.writerow([att.id, n, size, h])
        has = dict(has_trace=any((att.path / t).exists() for t in TRACE), has_output=att.output_dir.is_dir(),
                   has_eval=(att.path / "eval_result.json").is_file(),
                   has_receipt=bool(rd and (rd / "receipt_pre.json").is_file()))
        rec = att.receipt
        return {"task": att.task, "arm": rec.get("arm", ""), "seed": rec.get("seed", ""), "score": att.score,
                "files": len(entries), "bytes": sum(s for _, s, _ in entries), "tree_sha256": tree, **has,
                "complete": all(has.values())}


def match_scores(reported: Iterable[dict], preserved: list[dict], precision: int = 3) -> list[dict]:
    """Map each reported result (task, arm, score[, run]) to a distinct preserved attempt row."""
    used: set[str] = set()
    out = []
    for r in reported:
        hit = None
        if r.get("run"):
            hit = next((p for p in preserved if r["run"] in p["attempt"] and p["attempt"] not in used), None)
        if hit is None and r.get("score") not in (None, ""):
            want = round(float(r["score"]), precision)
            hit = next((p for p in preserved if p["attempt"] not in used and p.get("task") == r.get("task")
                        and p.get("arm") == r.get("arm") and p.get("score") not in (None, "")
                        and round(float(p["score"]), precision) == want), None)
        if hit:
            used.add(hit["attempt"])
        out.append({**r, "attempt": hit["attempt"] if hit else "", "matched": bool(hit),
                    "complete": hit.get("complete") if hit else ""})
    return out
