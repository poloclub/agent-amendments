"""Build (or check) the tree for a stack: ale-amend build full [--check]."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from ..patches import PatchCatalog, StackRegistry
from ..paths import UPSTREAM_COMMIT, UPSTREAM_DIR
from ..tree import TreeBuilder


def check_applies(stack_name: str, upstream: Path = UPSTREAM_DIR) -> list[str]:
    """Apply every layer of a stack to a scratch copy of upstream; return per-layer results."""
    cat = PatchCatalog.load()
    stack = StackRegistry.load(cat).get(stack_name)
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "tree"
        work.mkdir()
        archive = subprocess.run(["git", "-C", str(upstream), "archive", UPSTREAM_COMMIT],
                                 check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", str(work)], input=archive, check=True)
        for p in stack.patches:
            if not p.has_code:
                out.append(f"{p.id:8s} (no code: {p.status})")
                continue
            diff = stack.diff(p)
            r = subprocess.run(["git", "apply", "--whitespace=nowarn", str(diff)], cwd=work,
                               capture_output=True, text=True)
            out.append(f"{p.id:8s} {'ok' if r.returncode == 0 else 'FAILED: ' + r.stderr.strip()[:300]}")
            if r.returncode:
                break
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="ale-amend build")
    ap.add_argument("stack")
    ap.add_argument("--check", action="store_true", help="only check that every layer applies, in order")
    ap.add_argument("--force", action="store_true", help="rebuild even if the tree exists")
    ap.add_argument("--env", action="store_true", help="also create the tree's virtualenv (uv sync --frozen)")
    a = ap.parse_args(argv)
    if a.check:
        res = check_applies(a.stack)
        print("\n".join(res))
        return 1 if any("FAILED" in r for r in res) else 0
    if shutil.which("git") is None:
        raise SystemExit("git is required")
    builder = TreeBuilder()
    stack = StackRegistry.load().get(a.stack)
    tree = builder.build(stack, force=a.force)
    if a.env:
        builder.ensure_env(tree)
    print(json.dumps({"tree": str(tree.path), **tree.receipt}, indent=1))
    return 0
