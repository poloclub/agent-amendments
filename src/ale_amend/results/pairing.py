"""Matched-seed pairing of a baseline arm against a treatment arm.

Runs are keyed by (model, task, seed, task revision). Within a key and arm, a later
valid run replaces an earlier invalid one (a rerun after an infrastructure error);
an earlier valid run is kept. A pair exists only when both arms hold a valid score
for the same key; arm means and Δ (treatment − baseline) use pairs only. Seeds above
``seed_cap`` are kept as evidence but excluded from every comparison.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from statistics import mean
from typing import Iterable

from .scores import RunResult


@dataclass
class TaskRow:
    task: str
    baseline: float | None
    treatment: float | None
    matched: int

    @property
    def delta(self) -> float | None:
        if self.matched == 0 or self.baseline is None or self.treatment is None:
            return None
        return self.treatment - self.baseline


@dataclass
class PairedComparison:
    baseline: str = "U"
    treatment: str = "full"
    seed_cap: int | None = 5
    aliases: dict[str, str] = field(default_factory=lambda: {"FULL": "full", "P+CL+B": "full"})

    def arm(self, r: RunResult) -> str:
        return self.aliases.get(r.arm, r.arm)

    def slots(self, runs: Iterable[RunResult]) -> dict[tuple, dict[str, RunResult]]:
        slots: dict[tuple, dict[str, RunResult]] = defaultdict(dict)
        for r in sorted(runs, key=lambda r: r.start):
            a = self.arm(r)
            if a not in (self.baseline, self.treatment):
                continue
            if self.seed_cap is not None and r.seed is not None and int(r.seed) > self.seed_cap:
                continue
            slot = slots[(r.model, r.task, r.seed, r.revision)]
            if a not in slot or slot[a].valid_score is None:
                slot[a] = r
        return slots

    def pairs(self, runs: Iterable[RunResult]) -> dict[tuple, list[tuple[float, float]]]:
        """(model, task) -> list of (baseline, treatment) valid pairs."""
        out: dict[tuple, list[tuple[float, float]]] = defaultdict(list)
        for (model, task, _seed, _rev), arms in self.slots(runs).items():
            b = arms.get(self.baseline)
            t = arms.get(self.treatment)
            bs, ts = (b.valid_score if b else None), (t.valid_score if t else None)
            if bs is not None and ts is not None:
                out[(model, task)].append((bs, ts))
        return out

    def summary(self, runs: list[RunResult], model: str) -> dict:
        rs = [r for r in runs if r.model == model]
        pairs = [p for (m, _), ps in self.pairs(rs).items() if m == model for p in ps]
        marks = [r.validity()[1] for r in rs]
        out = {"model": model, "runs": len(rs), "tasks": len({r.task for r in rs}),
               "graded": sum(m in ("", "†") for m in marks), "errors": marks.count("Error"),
               "running": marks.count("Running"), "matched_seeds": len(pairs)}
        if pairs:
            b, t = (mean(x) for x in zip(*pairs))
            out.update(baseline_mean=b, treatment_mean=t, delta=t - b)
        return out

    def task_rows(self, runs: list[RunResult], model: str) -> list[TaskRow]:
        rs = [r for r in runs if r.model == model]
        pairs = self.pairs(rs)
        slots = self.slots(rs)
        rows = []
        for task in sorted({r.task for r in rs}):
            ps = pairs.get((model, task), [])
            if ps:
                b, t = (mean(x) for x in zip(*ps))
            else:   # no pair: show a single observed score per arm, if there is exactly one
                obs = {a: [s for (m, tk, _, _), arms in slots.items() if tk == task and a in arms
                           and (s := arms[a].valid_score) is not None] for a in (self.baseline, self.treatment)}
                b = obs[self.baseline][0] if len(obs[self.baseline]) == 1 else None
                t = obs[self.treatment][0] if len(obs[self.treatment]) == 1 else None
            rows.append(TaskRow(task, b, t, len(ps)))
        rows.sort(key=lambda r: (r.matched == 0, -(r.delta or 0), r.task))
        return rows
