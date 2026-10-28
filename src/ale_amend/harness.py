"""Agent harness configs, rendered as upstream agent yamls.

Upstream reads one agent yaml per run (``harness``, ``executor``, ``model`` and a
``config`` block). A :class:`Harness` merges three sources, later winning:

1. the harness defaults used in every reported run (``conf/harness/*.yaml``);
2. the model's own settings (thinking levels, sampling, endpoint), plus any
   block the model keeps for this harness under ``agent_config.per_harness.<name>``;
3. the run seed, routed per request through ``extra_generation_kwargs.seed`` for
   locally served models.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

import yaml

from .models.base import ModelEndpoint


def _merge(a: dict, b: dict) -> dict:
    out = copy.deepcopy(a)
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


@dataclass
class Harness:
    name: str                               # ale_claw | codex
    executor: str | None = "local"
    config: dict[str, Any] = field(default_factory=dict)
    seed_route: str = "extra_generation_kwargs"   # where the run seed goes; "none" for hosted APIs
    model_prefix: bool = True               # codex takes the bare model id
    inject_endpoint: bool = True            # codex reads its provider settings from its own config
    use_model_config: bool = True           # False: only the model's `per_harness.<name>` block applies
    api_key_env: str | None = None          # harness-level key reference (codex reads its key itself)

    def render(self, model: ModelEndpoint, seed: int) -> str:
        shared = dict(model.agent_config or {})
        per_harness = shared.pop("per_harness", None) or {}
        own = _merge(shared if self.use_model_config else {}, per_harness.get(self.name) or {})
        cfg = _merge(self.config, own)
        if self.inject_endpoint:
            if model.base_url is not None and "base_url" not in own:
                cfg["base_url"] = model.base_url
            if model.api_key_env:
                cfg["api_key"] = "${env:" + model.api_key_env + "}"
            elif model.base_url and "api_key" not in cfg:
                cfg["api_key"] = "EMPTY"   # local server: any non-empty value satisfies the credential gate
        if self.api_key_env:
            cfg["api_key"] = "${env:" + self.api_key_env + "}"   # upstream resolves this at run time
        if self.seed_route == "extra_generation_kwargs":
            cfg.setdefault("extra_generation_kwargs", {})["seed"] = int(seed)
        model_id = model.model_id if self.model_prefix else model.model_id.split("/", 1)[-1]
        doc: dict[str, Any] = {"harness": self.name}
        if self.executor:
            doc["executor"] = self.executor
        doc["model"] = model_id
        doc["config"] = cfg
        return yaml.safe_dump(doc, sort_keys=False)
