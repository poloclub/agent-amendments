import os
from pathlib import Path

import pytest
from hydra import compose, initialize_config_dir

from ale_amend.paths import CONF_DIR, UPSTREAM_DIR


def has_upstream() -> bool:
    return (Path(UPSTREAM_DIR) / ".git").exists()


def pytest_collection_modifyitems(config, items):
    if has_upstream():
        return
    skip = pytest.mark.skip(reason="upstream checkout missing (ale-amend setup)")
    for item in items:
        if "upstream" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
def cfg_for():
    def _compose(*overrides, config="config"):
        with initialize_config_dir(config_dir=str(CONF_DIR), version_base="1.3"):
            return compose(config_name=config, overrides=["task=demo/x", *overrides] if config == "config" else list(overrides))
    return _compose


@pytest.fixture(autouse=True)
def _no_ale_env(monkeypatch):
    for k in list(os.environ):
        if k.startswith("ALE_") and k not in ("ALE_AMEND_UPSTREAM", "ALE_AMEND_BUILD"):
            monkeypatch.delenv(k, raising=False)
