"""Regrade a frozen output with the graders of a given stack.

The original and the amended graders are two built trees (``conf/grader``:
``original`` = the full stack, ``patched`` = the ``graders`` stack, which adds every
adopted grader fix). Both see the same rebuilt VM tree, the same frozen output and
the same session, so a score difference comes from the grader alone.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..patches import StackRegistry
from ..tree import TreeBuilder

WORKER = Path(__file__).with_name("worker.py")
DEFAULT_IMAGE = "agentslastexam/ale-ubuntu22-docker:v1.1"


@dataclass
class Regrader:
    stack: str
    archive: str                 # v1.1 task data root (<domain>/<task>/<variant>/...)
    image: str = DEFAULT_IMAGE
    docker: bool = True
    network: str | None = "none"  # graders that would fetch packages cannot

    def tree(self, builder: TreeBuilder | None = None):
        builder = builder or TreeBuilder()
        tree = builder.build(StackRegistry.load().get(self.stack))
        builder.ensure_env(tree)
        return tree

    def regrade(self, task: str, output_dir: str | Path, variant: int = 0, work: str | Path | None = None,
                builder: TreeBuilder | None = None) -> dict[str, Any]:
        tree = self.tree(builder)
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            out = Path(tmp) / "result.json"
            job = {"tree": str(tree.path), "task": task, "variant": variant, "output_dir": str(output_dir),
                   "archive": self.archive, "work": str(Path(tmp) / "work"), "out": str(out),
                   "image": self.image, "docker": self.docker, "network": self.network}
            (Path(tmp) / "job.json").write_text(json.dumps(job))
            r = subprocess.run([str(tree.python), str(WORKER), str(Path(tmp) / "job.json")],
                               cwd=tree.path, capture_output=True, text=True)
            if r.returncode or not out.exists():
                return {"task": task, "stack": self.stack, "error": (r.stderr or r.stdout)[-2000:]}
            rec = json.loads(out.read_text())
        rec["stack"] = self.stack
        rec["tree_key"] = tree.receipt.get("key")
        return rec
