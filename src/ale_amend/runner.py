"""The central runner: one Hydra config in, one upstream ``ale_run`` invocation out.

:class:`Runner` performs every step the per-run launchers used to do by hand,
in a fixed order, and records each in the run directory:

1. resolve the arm's stack (plus model adapters whose dependencies the stack
   meets) and build the tree (:mod:`ale_amend.tree`);
2. render the agent yaml (harness + model + seed), the environment yaml
   (sandbox + task data) and the task list;
3. build the process environment from a clean slate: every inherited ``ALE_*``
   variable is removed, then exactly the arm's flags are set;
4. write ``flags.txt`` and ``receipt_pre.json``;
5. run ``python -m ale_run run exp_<id>.yaml`` inside the tree, then write
   ``receipt.json`` with the attempt's status and score.

``dry_run=true`` stops after step 4 and prints the command, the environment and
every file it would write; it needs no model server, GPU or task data.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .data import TaskData
from .harness import Harness
from .models.base import ModelEndpoint
from .patches import PatchCatalog, Stack, StackRegistry
from .receipts import PreReceipt, write_post
from .sandbox import Sandbox
from .tree import Tree, TreeBuilder

#: Flags that carry a value (timeouts, paths, wall budget); they must still be
#: declared by a patch in the stack.
_CLEAR_ALSO = ("CONTEXT_WINDOW_OVERRIDE",)


class RunConfigError(ValueError):
    pass


@dataclass
class Arm:
    """One experimental arm: a stack and the exact flag set used with it."""

    name: str
    label: str
    stack: str
    env: dict[str, str] = field(default_factory=dict)
    variant: str = ""
    description: str = ""

    def __post_init__(self) -> None:
        self.env = {str(k): str(v) for k, v in (self.env or {}).items()}
        self.variant = self.variant or self.name


@dataclass
class RunSpec:
    study: str
    arm: Arm
    task: str
    seed: int
    wall_time_s: int
    model: ModelEndpoint
    harness: Harness
    sandbox: Sandbox
    data: TaskData
    run_dir: Path
    experiment: dict[str, Any] = field(default_factory=dict)   # extra upstream experiment keys
    prompt: str = "official"
    prompt_patches: list[str] = field(default_factory=list)    # labelled prompt-variant patches

    @property
    def run_id(self) -> str:
        slug = self.task.replace("/", "__")
        variant = self.arm.variant if self.prompt == "official" else f"{self.arm.variant}-{self.prompt}"
        return f"{slug}-{variant}-{self.model.name}-s{self.seed}"


@dataclass
class RunPlan:
    spec: RunSpec
    stack: Stack
    overlays: list[str]
    skipped_adapters: list[str]
    tree_path: Path
    files: dict[str, str]          # path (relative to run_dir, or "tree:<path>") -> content
    env: dict[str, str]
    command: list[str]

    def describe(self) -> str:
        flags = " ".join(f"{k}={v}" for k, v in sorted(self.env.items()) if k.startswith("ALE_"))
        lines = [f"run       {self.spec.run_id}",
                 f"stack     {self.stack.name}: {' '.join(self.stack.ids) or '(upstream)'}"
                 + (f" + adapters {' '.join(self.overlays)}" if self.overlays else ""),
                 f"tree      {self.tree_path}",
                 f"flags     {flags or '(none)'}",
                 f"cwd       {self.tree_path}",
                 f"command   {shlex.join(self.command)}",
                 f"run_dir   {self.spec.run_dir}"]
        if self.skipped_adapters:
            lines.append(f"skipped   adapters {self.skipped_adapters} (their dependencies are not in this stack)")
        return "\n".join(lines)


class Runner:
    def __init__(self, catalog: PatchCatalog | None = None, stacks: StackRegistry | None = None,
                 builder: TreeBuilder | None = None):
        self.catalog = catalog or PatchCatalog.load()
        self.stacks = stacks or StackRegistry.load(self.catalog)
        self.builder = builder or TreeBuilder()

    # -- planning -------------------------------------------------------------
    def plan(self, spec: RunSpec) -> RunPlan:
        stack = self.stacks.get(spec.arm.stack)
        overlays, skipped = self._adapters(spec.model, stack, spec.sandbox)
        overlays += [p for p in spec.prompt_patches if p not in overlays]
        self._check_flags(spec.arm, stack, overlays, {**(spec.model.env or {}), **(spec.sandbox.env or {})})
        if not spec.sandbox.supports(spec.task):
            raise RunConfigError(f"{spec.task} is excluded by sandbox {spec.sandbox.name}")
        tree_path = self.builder.path_for(stack, [self.catalog[o] for o in overlays])
        rid = spec.run_id
        env = self._environment(spec)
        exp_name = f"exp_{rid}.yaml"
        files = {
            "agent.yaml": spec.harness.render(spec.model, spec.seed),
            f"tree:configs/environments/ale_amend/{rid}.yaml": spec.sandbox.render(spec.data.root),
            f"tree:selected_tasks/ale_amend/{rid}.txt": spec.task + "\n",
            f"tree:{exp_name}": self._experiment(spec, rid),
            "flags.txt": "".join(f"{k}={v}\n" for k, v in sorted(env.items()) if k.startswith("ALE_")),
        }
        command = [str(Tree(tree_path, stack.name, {}).python), "-m", "ale_run", "run", exp_name]
        return RunPlan(spec, stack, overlays, skipped, tree_path, files, env, command)

    def _adapters(self, model: ModelEndpoint, stack: Stack, sandbox: Sandbox | None = None) -> tuple[list[str], list[str]]:
        have, use, skip = set(stack.ids), [], []
        for a in [*(model.adapters or []), *((sandbox.adapters if sandbox else None) or [])]:
            patch = self.catalog[a]
            (use if set(patch.depends_on) <= have | set(use) else skip).append(a)
        return use, skip

    def _check_flags(self, arm: Arm, stack: Stack, overlays: list[str], model_env: dict | None = None) -> None:
        known = stack.flags() | {f for o in overlays for f in self.catalog[o].flags}
        unknown = sorted(k for k in [*arm.env, *(model_env or {})] if k.startswith("ALE_") and k not in known)
        if unknown:
            raise RunConfigError(f"arm {arm.name}: flags {unknown} are not read by any patch in stack {stack.name}")

    def _environment(self, spec: RunSpec) -> dict[str, str]:
        env = {k: v for k, v in os.environ.items() if not k.startswith("ALE_") and k not in _CLEAR_ALSO}
        env.update(PYTHONUNBUFFERED="1", CUDA_DEVICE_ORDER="PCI_BUS_ID")
        env.update(spec.arm.env)
        env.update({str(k): str(v) for k, v in (spec.model.env or {}).items()})
        env.update({str(k): str(v) for k, v in (spec.sandbox.env or {}).items()})
        if spec.arm.env.get("ALE_P3_STRAP") == "1":
            env["ALE_STRAP_CAPS"] = str(spec.run_dir / "capabilities.json")
        wall = spec.arm.env.get("ALE_CL_WALL_S")
        if wall is not None and int(wall) != int(spec.wall_time_s):
            raise RunConfigError(f"ALE_CL_WALL_S={wall} differs from wall_time_s={spec.wall_time_s}; "
                                 "the contract layer's time checks would fire at the wrong moments")
        return env

    def _experiment(self, spec: RunSpec, rid: str) -> str:
        import yaml
        doc = {"name": rid,
               "agents": [str(spec.run_dir / "agent.yaml")],
               "environment": f"configs/environments/ale_amend/{rid}.yaml",
               "tasks": f"selected_tasks/ale_amend/{rid}.txt",
               "output": {"root": str(spec.run_dir / "ale-logs")},
               "concurrency": 1, "wall_time_s": int(spec.wall_time_s),
               "auto_resume": False, "max_attempts": 1, "cleanup_mode": "keep"}
        doc.update(spec.experiment or {})
        return yaml.safe_dump(doc, sort_keys=False)

    # -- execution ------------------------------------------------------------
    def materialize(self, plan: RunPlan, tree: Path) -> None:
        plan.spec.run_dir.mkdir(parents=True, exist_ok=True)
        for rel, content in plan.files.items():
            dest = tree / rel[5:] if rel.startswith("tree:") else plan.spec.run_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content)
        exp = next(r for r in plan.files if r.startswith("tree:exp_"))
        (plan.spec.run_dir / "exp.yaml").write_text(plan.files[exp])

    def run(self, spec: RunSpec, dry_run: bool = False) -> dict[str, Any]:
        plan = self.plan(spec)
        if dry_run:
            print(plan.describe())
            for rel, content in plan.files.items():
                print(f"--- {rel}\n{content.rstrip()}")
            return {"run_id": spec.run_id, "dry_run": True, "rc": 0}
        if spec.model.base_url and not spec.model.health():
            raise RunConfigError(f"model endpoint {spec.model.base_url} is not serving; start it first "
                                 f"(`ale-amend model serve-line model={spec.model.name}` prints the command)")
        overlays = [self.catalog[o] for o in plan.overlays]
        tree = self.builder.build(plan.stack, overlays)
        self.builder.ensure_env(tree)
        spec.data.stage(spec.task)
        self.materialize(plan, tree.path)
        PreReceipt(run=spec.run_id, study=spec.study, arm=spec.arm.name, variant=spec.arm.variant,
                   task=spec.task, seed=spec.seed, model=spec.model.describe(), harness=spec.harness.name,
                   sandbox=spec.sandbox.describe(), tree=tree.receipt,
                   flags={k: v for k, v in plan.env.items() if k.startswith("ALE_")},
                   data=spec.data.describe(), wall_time_s=spec.wall_time_s,
                   task_revision=self._task_revision(tree, spec.task)).write(spec.run_dir)
        rd = spec.run_dir
        (rd / "start_time.txt").write_text(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "\n")
        with open(rd / "harness.log", "w") as log:
            rc = subprocess.run(plan.command, cwd=tree.path, env=plan.env, stdout=log, stderr=subprocess.STDOUT).returncode
        (rd / "end_time.txt").write_text(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "\n")
        self._stop_kept_container(rd / "harness.log")
        post = write_post(rd, rc)
        return {"run_id": spec.run_id, "rc": rc, **post}

    @staticmethod
    def _task_revision(tree: Tree, task: str) -> str | None:
        code = ("from pathlib import Path; from ale_run.tasks.revision import task_revision; "
                f"print(task_revision(Path('tasks/{task}')))")
        r = subprocess.run([str(tree.python), "-c", code], cwd=tree.path, capture_output=True, text=True)
        return r.stdout.strip() or None

    @staticmethod
    def _stop_kept_container(log: Path) -> None:
        """``cleanup_mode: keep`` leaves the sandbox up for gathering; stop it once the run is over."""
        try:
            hits = re.findall(r"Container ([a-z0-9-]+) kept alive", log.read_text(errors="replace"))
        except OSError:
            return
        if hits:
            subprocess.run(["docker", "stop", hits[-1]], capture_output=True)

    def summary(self, spec: RunSpec) -> str:
        return json.dumps({"run_id": spec.run_id, "arm": spec.arm.name, "stack": spec.arm.stack,
                           "model": spec.model.name, "task": spec.task, "seed": spec.seed}, indent=1)
