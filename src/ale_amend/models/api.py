"""Hosted API models (OpenAI-compatible), optionally behind a capture proxy."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .base import Checkpoint, ModelEndpoint


@dataclass
class APIEndpoint(ModelEndpoint):
    """A hosted model. The key is read from ``api_key_env`` at run time. ``proxy_port`` points the harness at
    a local capture proxy that injects the key, as in the reported runs."""

    provider: str = "openai"
    proxy_port: int | None = None
    effort: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.checkpoint, dict):
            self.checkpoint = Checkpoint(**self.checkpoint)
        if self.proxy_port and not self.base_url:
            self.base_url = f"http://127.0.0.1:{self.proxy_port}/v1"

    def describe(self) -> dict[str, Any]:
        return {"kind": "api", "name": self.name, "provider": self.provider, "model_id": self.model_id,
                "base_url": self.base_url, "effort": self.effort, "api_key_env": self.api_key_env,
                "adapters": self.adapters}
