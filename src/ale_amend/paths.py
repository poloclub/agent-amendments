"""Repository-relative locations used across the package."""

from __future__ import annotations

import os
from pathlib import Path

#: Repository root (the directory holding ``pyproject.toml``).
REPO_ROOT = Path(__file__).resolve().parents[2]

#: Pinned upstream checkout (git submodule, or fetched by ``ale-amend setup``).
UPSTREAM_DIR = Path(os.environ.get("ALE_AMEND_UPSTREAM", REPO_ROOT / "third_party" / "agents-last-exam"))

#: Patch catalog root.
PATCHES_DIR = REPO_ROOT / "patches"

#: Hydra configuration root.
CONF_DIR = REPO_ROOT / "conf"

#: Built trees (one git worktree per stack); ignored by git.
BUILD_DIR = Path(os.environ.get("ALE_AMEND_BUILD", REPO_ROOT / "build"))

#: Upstream repository and the commit every patch is written against.
UPSTREAM_URL = "https://github.com/rdi-berkeley/agents-last-exam.git"
UPSTREAM_COMMIT = "2e91edd3cd26baa35a38127c90c8e5241dfbe62f"
