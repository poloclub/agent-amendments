"""Hydra glue: turn a composed config into run specs and drive the runner.

One Hydra job is one (arm, model, seed) cell; ``task=all`` expands to every task
of the selected ``task_set`` inside the job, so a sweep such as
``-m arm=U,full seed=1,2,3`` covers the whole design. Each run gets its own
directory under the job directory; finished runs are skipped on re-launch when
``skip_completed`` is true (a run counts as finished once ``receipt.json`` exists).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

from hydra.utils import instantiate
from omegaconf import DictConfig, OmegaConf

from .runner import Arm, Runner, RunSpec


def _plain(node) -> dict:
    return OmegaConf.to_container(node, resolve=True) if node is not None else {}


def tasks_of(cfg: DictConfig) -> list[str]:
    if cfg.task in (None, "", "all"):
        return list(cfg.task_set.tasks)
    return [t.strip() for t in str(cfg.task).split(",") if t.strip()]


def job_dir(cfg: DictConfig) -> Path:
    try:
        from hydra.core.hydra_config import HydraConfig
        return Path(HydraConfig.get().runtime.output_dir)
    except Exception:  # composed outside a Hydra app (tests, notebooks)
        return Path(cfg.paths.runs) / cfg.study / cfg.arm.variant / cfg.prompt.name / cfg.model.name / f"s{cfg.seed}"


def specs(cfg: DictConfig) -> Iterator[RunSpec]:
    arm = Arm(**_plain(cfg.arm))
    model = instantiate(cfg.model, _convert_="all")
    harness = instantiate(cfg.harness, _convert_="all")
    sandbox = instantiate(cfg.sandbox, _convert_="all")
    data = instantiate(cfg.data, _convert_="all")
    base = job_dir(cfg)
    for task in tasks_of(cfg):
        if not sandbox.supports(task):
            continue
        yield RunSpec(study=cfg.study, arm=arm, task=task, seed=int(cfg.seed), wall_time_s=int(cfg.wall_time_s),
                      model=model, harness=harness, sandbox=sandbox, data=data,
                      run_dir=base / task.replace("/", "__"),
                      experiment=_plain(cfg.get("experiment_overrides")),
                      prompt=cfg.prompt.name, prompt_patches=list(cfg.prompt.patches))


def run_study(cfg: DictConfig, runner: Runner | None = None) -> list[dict]:
    runner = runner or Runner()
    results = []
    for spec in specs(cfg):
        if cfg.skip_completed and (spec.run_dir / "receipt.json").exists():
            results.append({"run_id": spec.run_id, "skipped": "completed"})
            continue
        results.append(runner.run(spec, dry_run=bool(cfg.dry_run)))
    if not cfg.dry_run:
        out = job_dir(cfg) / "job_summary.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(results, indent=1, default=str) + "\n")
    return results
