"""Rescore frozen outputs with the original and amended graders (Hydra: conf/regrade.yaml)."""

from __future__ import annotations

from pathlib import Path

from . import hydra_entry


def compare(cfg) -> int:
    from ..grading import GraderComparison, Regrader
    from ..grading.comparison import load_cases

    def regrader(g):
        return Regrader(stack=g.stack, archive=cfg.archive, image=cfg.image, docker=cfg.docker,
                        network=cfg.network or None)

    cases = load_cases(Path(cfg.cases))
    results = GraderComparison(regrader(cfg.original), regrader(cfg.patched)).run(cases, Path(cfg.out))
    counted = [r for r in results if r.counts]
    print(f"{len(results)} cases; original reproduces the recorded score in {sum(r.reproduces for r in results)}; "
          f"{sum(1 for r in counted if r.delta)} counted deltas -> {cfg.out}")
    return 0


def main(argv: list[str]) -> int:
    return hydra_entry("regrade", compare, argv)
