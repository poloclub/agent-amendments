"""Run ALE tasks for an arm, model and seed (Hydra overrides; -m for sweeps)."""

from __future__ import annotations

from . import hydra_entry


def main(argv: list[str]) -> int:
    from ..study import run_study

    return hydra_entry("config", run_study, argv)
