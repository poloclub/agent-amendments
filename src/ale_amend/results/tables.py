"""Markdown and CSV renderings of paired results (per model: summary, per task, per seed, errors)."""

from __future__ import annotations

import csv
from pathlib import Path

from .pairing import PairedComparison
from .scores import RunResult
from .verdicts import VerdictRules


def _n(x: float | None) -> str:
    return f"{x:.4f}" if x is not None else "—"


def _d(x: float | None) -> str:
    if x is None:
        return "—"
    return f"**{x:+.4f}**" if abs(x) >= 0.00005 else "0.0000"


def model_section(pc: PairedComparison, runs: list[RunResult], model: str, numbers: dict[str, int],
                  rules: VerdictRules, labels: dict[str, set[str]] | None = None) -> list[str]:
    s = pc.summary(runs, model)
    lines = [f"### {model}", "",
             f"**{s['runs']} runs** on {s['tasks']} tasks · {s['graded']} graded · {s['errors']} errors · "
             f"{s['running']} active · {s['matched_seeds']} matched seeds.", ""]
    if "delta" in s:
        lines += [f"Across matched seeds, the mean is **{_n(s['baseline_mean'])} → {_n(s['treatment_mean'])}** "
                  f"({_d(s['delta'])}).", ""]
    lines += [f"| Task | {pc.baseline} | {pc.treatment} | Δ | Matched | Verdict |", "|---|---:|---:|---:|---:|---|"]
    for row in pc.task_rows(runs, model):
        name = f"#{numbers[row.task]} {row.task}" if row.task in numbers else row.task
        verdict = rules.decide(row.delta, (labels or {}).get(row.task, set())).value if row.matched else "—"
        lines.append(f"| {name} | {_n(row.baseline)} | {_n(row.treatment)} | {_d(row.delta)} | {row.matched} "
                     f"| {verdict} |")
    lines += ["", "**Run scores by seed**", "", f"| Task | Seed | {pc.baseline} | {pc.treatment} | Δ |",
              "|---|---:|---:|---:|---:|"]
    for (m, task, seed, _rev), arms in sorted(pc.slots([r for r in runs if r.model == model]).items(),
                                              key=lambda kv: (numbers.get(kv[0][1], 10**6), kv[0][2] or 0)):
        cells = []
        for a in (pc.baseline, pc.treatment):
            r = arms.get(a)
            v, mark = r.validity() if r else (None, "—")
            cells.append((v, mark))
        (bv, bm), (tv, tm) = cells
        lines.append(f"| {task} | {seed} | {bm if bv is None else _n(bv) + bm} | {tm if tv is None else _n(tv) + tm} "
                     f"| {_d(tv - bv) if bv is not None and tv is not None else '—'} |")
    errors = [r for r in runs if r.model == model and r.validity()[1] == "Error"]
    if errors:
        lines += ["", "**Run errors**", ""]
        lines += [f"- `{r.id}` · {' '.join((r.error or 'No valid evaluation.').split())[:200]}" for r in errors]
    return lines + [""]


def write_csv(path: Path, runs: list[RunResult]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["run", "model", "task", "arm", "seed", "revision", "status", "eval_status", "score", "valid_score",
                    "mark"])
        for r in runs:
            v, mark = r.validity()
            w.writerow([r.id, r.model, r.task, r.arm, r.seed, r.revision, r.status, r.eval_status, r.score, v, mark])
