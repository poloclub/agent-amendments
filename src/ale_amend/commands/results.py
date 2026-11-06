"""Pair runs by seed and write the result tables (Hydra: conf/results.yaml)."""

from __future__ import annotations

from pathlib import Path

from . import hydra_entry


def tables(cfg) -> int:
    from hydra.utils import instantiate

    from ..results import PairedComparison, VerdictRules, collect
    from ..results.annotations import load
    from ..results.tables import model_section, write_csv

    runs = list(collect(list(cfg.roots)))
    pc = PairedComparison(baseline=cfg.results.baseline, treatment=cfg.results.treatment,
                          seed_cap=cfg.results.seed_cap)
    rules = VerdictRules(gain_threshold=cfg.results.gain_threshold)
    numbers = dict(cfg.task_set.numbers) if "task_set" in cfg and cfg.task_set else {}
    ann = load(cfg.annotations)
    excluded = {run for run, items in ann.items() if any(a.label in ("contaminated", "excluded") for a in items)}
    used = [r for r in runs if r.id not in excluded]
    task_labels: dict[str, set[str]] = {}
    for r in used:
        for a in ann.get(r.id, []):
            task_labels.setdefault(r.task, set()).add(a.label)
    lines = [f"# Results: {pc.baseline} vs {pc.treatment}", "",
             f"{len(runs)} runs under {', '.join(map(str, cfg.roots))}; {len(excluded)} excluded by annotation. "
             f"A graded timeout keeps its score (†); a failed run has no comparison score; seeds above "
             f"{pc.seed_cap} are excluded from comparisons.", ""]
    for model in sorted({r.model for r in used}):
        lines += model_section(pc, used, model, numbers, rules, task_labels)
    out = Path(cfg.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.md").write_text("\n".join(lines) + "\n")
    write_csv(out / "runs.csv", runs)
    print(f"{len(runs)} runs -> {out / 'results.md'}, {out / 'runs.csv'}")
    return 0


def main(argv: list[str]) -> int:
    return hydra_entry("results", tables, argv)
