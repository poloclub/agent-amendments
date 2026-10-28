"""Model checkpoints and endpoints.

A model config (``conf/model/*.yaml``) names a :class:`ModelEndpoint` subclass
through Hydra's ``_target_`` and carries everything needed to reproduce the
served model: checkpoint provenance, the serve command, and the generation
settings the agent harness sends.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Checkpoint:
    """Where the weights come from, pinned to one revision."""

    source: str = "huggingface"          # huggingface | api
    repo_id: str | None = None
    revision: str | None = None
    quantization: str | None = None
    local_dir: str | None = None
    manifest: str | None = None          # optional sha256 manifest (one "<sha256>  <file>" per line)

    def download_command(self, dest: str | Path) -> list[str]:
        if self.source != "huggingface" or not self.repo_id:
            raise ValueError(f"no downloadable checkpoint (source={self.source})")
        cmd = ["uv", "run", "--with", "huggingface_hub", "hf", "download", self.repo_id, "--local-dir", str(dest)]
        if self.revision:
            cmd += ["--revision", self.revision]
        return cmd

    def verify(self, directory: str | Path) -> dict[str, Any]:
        """Check files against the manifest; returns a small report."""
        directory = Path(directory)
        if not self.manifest:
            return {"checked": 0, "ok": None, "note": "no manifest pinned"}
        manifest = Path(self.manifest)
        if not manifest.is_absolute():
            from ..paths import REPO_ROOT
            manifest = REPO_ROOT / manifest
        bad, n = [], 0
        for line in manifest.read_text().splitlines():
            if not line.strip():
                continue
            digest, name = line.split(maxsplit=1)
            n += 1
            f = directory / name.strip()
            if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != digest:
                bad.append(name.strip())
        return {"checked": n, "ok": not bad, "mismatched": bad}


@dataclass
class ModelEndpoint(ABC):
    """An OpenAI-compatible endpoint the harness talks to."""

    name: str
    model_id: str                       # id the harness sends, e.g. "openai/Qwen3.8-27B"
    base_url: str | None = None
    api_key_env: str | None = None      # name of the environment variable holding the key
    checkpoint: Checkpoint = field(default_factory=Checkpoint)
    agent_config: dict[str, Any] = field(default_factory=dict)   # merged into the harness `config:` block
    adapters: list[str] = field(default_factory=list)            # model-access patches appended to the stack
    env: dict[str, str] = field(default_factory=dict)            # flags the adapters need, set in every arm

    @abstractmethod
    def describe(self) -> dict[str, Any]:
        """Provenance for the run receipt."""

    def health(self, timeout: float = 5.0) -> bool:
        if not self.base_url:
            return False
        r = subprocess.run(["curl", "-sf", "-m", str(timeout), f"{self.base_url.rstrip('/')}/models"],
                           capture_output=True)
        return r.returncode == 0

    def to_json(self) -> str:
        return json.dumps(self.describe(), indent=1, default=str)
