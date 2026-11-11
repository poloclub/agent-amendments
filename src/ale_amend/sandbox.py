"""Sandbox providers, rendered as upstream environment configs.

Upstream ``ale_run`` reads an environment yaml (``configs/environments/*.yaml``).
A :class:`Sandbox` renders one for the run, pointing ``task_data_source`` at the
staged task data. Docker is the default; QEMU/KVM covers the tasks the Docker
profile excludes (nested containers, systemd, Apptainer).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import yaml


@dataclass
class Sandbox:
    name: str
    provider: str                          # docker | qemu
    snapshot: str = "cpu-free-ubuntu"
    image: str = "ale-ubuntu22-docker-v1-1"
    image_ref: str | None = None           # digest pin recorded in the receipt
    options: dict[str, Any] = field(default_factory=dict)
    excludes_tasks: list[str] = field(default_factory=list)
    output_path: str | None = None         # "local": upstream copies each run's output/ back to the host
    adapters: list[str] = field(default_factory=list)   # sandbox-access patches added to the stack in every arm
    env: dict[str, str] = field(default_factory=dict)   # flags those adapters need

    def render(self, task_data_root: str) -> str:
        """The environment yaml for one run."""
        snap = {"provider": self.provider, "image": self.image}
        if self.options:
            snap[self.provider] = dict(self.options)
        doc = {"snapshots": {self.snapshot: snap},
               "task_data_source": f"local:{task_data_root}",
               "output_path": self.output_path}
        return yaml.safe_dump(doc, sort_keys=False)

    def supports(self, task: str) -> bool:
        return task not in self.excludes_tasks

    def describe(self) -> dict[str, Any]:
        return {"name": self.name, "provider": self.provider, "image": self.image, "image_ref": self.image_ref,
                "options": self.options}
