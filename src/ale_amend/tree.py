"""Build runnable upstream trees from patch stacks.

A tree is a detached ``git worktree`` of the pinned upstream checkout with the
stack's diffs applied in order. Trees are content-addressed: the directory name
carries a hash of the upstream commit and every applied diff, so a tree is built
once and reused by every run on the same stack. ``tree_receipt.json`` inside the
tree records exactly what was applied.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .patches import Patch, Stack
from .paths import BUILD_DIR, PATCHES_DIR, UPSTREAM_COMMIT, UPSTREAM_DIR

RECEIPT = "tree_receipt.json"


class TreeBuildError(RuntimeError):
    pass


@dataclass(frozen=True)
class Tree:
    """A built tree and the receipt describing it."""

    path: Path
    stack: str
    receipt: dict

    @property
    def python(self) -> Path:
        return self.path / ".venv" / "bin" / "python"


def _rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(PATCHES_DIR.resolve()))
    except ValueError:
        return str(path)


def _run(cmd: list[str], cwd: Path | None = None, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True, **kw)


class TreeBuilder:
    """Turns a :class:`Stack` (plus optional overlay patches) into a :class:`Tree`."""

    def __init__(self, upstream: Path = UPSTREAM_DIR, build_root: Path = BUILD_DIR,
                 commit: str = UPSTREAM_COMMIT):
        self.upstream = Path(upstream)
        self.build_root = Path(build_root) / "trees"
        self.commit = commit

    # -- identity -------------------------------------------------------------
    def layers(self, stack: Stack, overlays: Iterable[Patch] = ()) -> list[tuple[Patch, Path]]:
        out = [(p, stack.diff(p)) for p in stack.patches if p.has_code]
        out += [(p, stack.diff(p)) for p in overlays if p.has_code]   # adapters follow the same lineage rule
        return out

    def key(self, stack: Stack, overlays: Iterable[Patch] = ()) -> str:
        h = hashlib.sha256(self.commit.encode())
        for p, diff in self.layers(stack, overlays):
            h.update(p.id.encode() + b"\0" + hashlib.sha256(diff.read_bytes()).digest())
        return h.hexdigest()[:12]

    def path_for(self, stack: Stack, overlays: Iterable[Patch] = ()) -> Path:
        tag = "+".join([stack.name, *[p.id for p in overlays]])
        return self.build_root / f"{tag}-{self.key(stack, overlays)}"

    # -- build ----------------------------------------------------------------
    def build(self, stack: Stack, overlays: Iterable[Patch] = (), *, force: bool = False) -> Tree:
        overlays = tuple(overlays)
        dest = self.path_for(stack, overlays)
        receipt_path = dest / RECEIPT
        if receipt_path.is_file() and not force:
            return Tree(dest, stack.name, json.loads(receipt_path.read_text()))
        if dest.exists():
            self._remove(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        self._checkout(dest)
        applied = []
        for patch, diff in self.layers(stack, overlays):
            try:
                _run(["git", "apply", "--whitespace=nowarn", str(diff)], cwd=dest)
            except subprocess.CalledProcessError as e:
                raise TreeBuildError(
                    f"{patch.id} ({diff}) does not apply on stack {stack.name} after "
                    f"{[a['id'] for a in applied] or 'upstream'}:\n{e.stderr.strip()}") from e
            applied.append({"id": patch.id, "diff": _rel(diff),
                            "sha256": hashlib.sha256(diff.read_bytes()).hexdigest(),
                            "status": patch.status})
        receipt = {"stack": stack.name, "lineage": list(stack.lineage), "upstream_commit": self.commit,
                   "key": self.key(stack, overlays), "patches": applied,
                   "overlays": [p.id for p in overlays]}
        receipt_path.write_text(json.dumps(receipt, indent=1) + "\n")
        return Tree(dest, stack.name, receipt)

    def ensure_env(self, tree: Tree) -> Path:
        """Create the tree's own virtualenv from upstream's ``uv.lock`` (idempotent)."""
        if not tree.python.exists():
            _run(["uv", "sync", "--frozen", "--project", str(tree.path)])
        return tree.python

    def _checkout(self, dest: Path) -> None:
        if (self.upstream / ".git").exists():
            _run(["git", "-C", str(self.upstream), "worktree", "add", "--detach", "--force", str(dest), self.commit])
        else:
            raise TreeBuildError(
                f"upstream checkout missing at {self.upstream}; run `ale-amend setup` "
                "(or `git submodule update --init --recursive`)")

    def _remove(self, dest: Path) -> None:
        if (self.upstream / ".git").exists():
            subprocess.run(["git", "-C", str(self.upstream), "worktree", "remove", "--force", str(dest)],
                           capture_output=True)
        shutil.rmtree(dest, ignore_errors=True)
