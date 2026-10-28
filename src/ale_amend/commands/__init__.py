"""Subcommands of ``ale-amend``; each module exposes ``main(argv) -> int``."""

from __future__ import annotations

import sys
from typing import Callable

from ..paths import CONF_DIR


def hydra_entry(config_name: str, task: Callable, argv: list[str]) -> int:
    """Run ``task(cfg)`` as a Hydra app over ``conf/<config_name>.yaml`` with ``argv`` as overrides."""
    import hydra

    result = {}

    @hydra.main(version_base="1.3", config_path=str(CONF_DIR), config_name=config_name)
    def _app(cfg):
        result["value"] = task(cfg)

    saved = sys.argv
    sys.argv = [f"ale-amend {config_name}", *argv]
    try:
        _app()
    finally:
        sys.argv = saved
    return 0
