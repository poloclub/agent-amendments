"""Locally served models (vLLM, OpenAI-compatible)."""

from __future__ import annotations

import shlex
from dataclasses import dataclass, field
from typing import Any

from .base import Checkpoint, ModelEndpoint


@dataclass
class VLLMEndpoint(ModelEndpoint):
    """A model served by ``vllm serve`` on this host.

    ``serve_args`` are passed verbatim; together with the checkpoint revision
    they define the served model. ``proxy_port`` enables the P12 logging proxy
    in front of the server (see :mod:`ale_amend.models.proxy`).
    """

    served_name: str = ""
    port: int = 18001
    serve_args: list[str] = field(default_factory=list)
    serve_env: dict[str, str] = field(default_factory=dict)
    container_image: str | None = None   # optional digest-pinned vLLM image to serve from
    proxy_port: int | None = None

    def __post_init__(self) -> None:
        if isinstance(self.checkpoint, dict):
            self.checkpoint = Checkpoint(**self.checkpoint)
        if not self.base_url:
            port = self.proxy_port or self.port
            self.base_url = f"http://127.0.0.1:{port}/v1"

    def serve_command(self, weights_dir: str) -> list[str]:
        if self.container_image:
            return ["docker", "run", "--rm", "--gpus", "all", "--ipc=host",
                    "-p", f"127.0.0.1:{self.port}:8000", "-v", f"{weights_dir}:/model:ro",
                    *[a for k, v in self.serve_env.items() for a in ("-e", f"{k}={v}")],
                    self.container_image, "--model", "/model", "--served-model-name", self.served_name,
                    *self.serve_args]
        return ["vllm", "serve", weights_dir, "--served-model-name", self.served_name,
                "--host", "127.0.0.1", "--port", str(self.port), *self.serve_args]

    def serve_line(self, weights_dir: str) -> str:
        env = " ".join(f"{k}={shlex.quote(v)}" for k, v in self.serve_env.items())
        cmd = shlex.join(self.serve_command(weights_dir))
        return f"{env} {cmd}".strip() if not self.container_image else cmd

    def describe(self) -> dict[str, Any]:
        return {"kind": "vllm", "name": self.name, "model_id": self.model_id, "served_name": self.served_name,
                "base_url": self.base_url, "checkpoint": vars(self.checkpoint), "serve_args": self.serve_args,
                "container_image": self.container_image, "proxy_port": self.proxy_port,
                "adapters": self.adapters}
