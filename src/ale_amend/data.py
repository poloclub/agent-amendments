"""Task data: pinned public inputs and private references for ALE v1.1.

Upstream reads ``local:<root>/<domain>/<task>/<variant>/{input,software,reference}``.
Two pinned sources were used and either reproduces the same tree:

* ``hf``: the public data repo and the reference repo at fixed revisions,
  downloaded once and hard-linked per task (no copies);
* ``archive``: the official v1.1 data archive, checked by sha256 before use.

The reference is staged into the VM only after the agent stops (upstream
behaviour, unchanged by any patch).
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class TaskData:
    root: str
    source: str = "hf"                       # hf | archive | prestaged
    snapshot_dir: str = ""                   # where the hf repos were downloaded
    public_repo: str = ""
    public_revision: str = ""
    reference_repo: str = ""
    reference_revision: str = ""
    archive: str = ""
    archive_sha256: str = ""

    def fetch_commands(self) -> list[list[str]]:
        """Commands that download the pinned sources (``ale-amend data fetch``)."""
        if self.source != "hf":
            return []
        snap = Path(self.snapshot_dir)
        return [["uv", "run", "--with", "huggingface_hub", "hf", "download", repo, "--repo-type", "dataset",
                 "--revision", rev, "--local-dir", str(snap / sub)]
                for repo, rev, sub in ((self.public_repo, self.public_revision, "public"),
                                       (self.reference_repo, self.reference_revision, "reference"))]

    def stage(self, task: str) -> list[str]:
        """Hard-link one task's variants into ``root`` (idempotent). Returns staged variants."""
        if self.source != "hf":
            return []
        snap, root = Path(self.snapshot_dir), Path(self.root)
        pub = snap / "public" / "tasks" / task
        if not pub.is_dir():
            raise FileNotFoundError(f"{pub} missing; run `ale-amend data fetch` first")
        staged = []
        for variant in sorted(p.name for p in pub.iterdir() if p.is_dir()):
            dest = root / task / variant
            dest.mkdir(parents=True, exist_ok=True)
            for sub, base in (("input", pub), ("software", pub),
                              ("reference", snap / "reference" / "tasks" / task)):
                src = base / variant / sub
                if src.is_dir() and not (dest / sub).exists():
                    shutil.copytree(src, dest / sub, copy_function=os.link)
            staged.append(variant)
        return staged

    def describe(self) -> dict[str, Any]:
        if self.source == "archive":
            return {"archive": self.archive, "archive_sha256": self.archive_sha256, "root": self.root}
        return {"public": f"{self.public_repo}@{self.public_revision}",
                "reference": f"{self.reference_repo}@{self.reference_revision}", "root": self.root}
