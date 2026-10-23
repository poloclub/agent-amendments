"""Patch metadata (``patch.yaml``) and the catalog that indexes it.

Every patch lives in its own directory under ``patches/<family>/<category>/<ID>-<slug>/``
with a ``patch.yaml`` describing it and one or more diffs. A patch can carry more
than one diff when the same change is applied to stacks whose surrounding code
differs (for example a model adapter applied to both the unpatched and the patched
tree); ``diffs`` maps a stack name to a file, and ``default`` covers the rest.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import yaml

from ..paths import PATCHES_DIR

#: Allowed values of ``status``.
STATUSES = ("adopted", "experimental", "superseded", "infrastructure")

#: Allowed families (top-level directories of ``patches/``).
FAMILIES = ("harness", "contract", "checker", "grader", "prompt")


@dataclass(frozen=True)
class Patch:
    """One amendment, as described by its ``patch.yaml``."""

    id: str
    title: str
    family: str
    category: str
    status: str
    directory: Path
    flags: dict[str, str] = field(default_factory=dict)
    diffs: dict[str, str] = field(default_factory=dict)
    defect: str = ""
    fix: str = ""
    evidence: str = ""
    introduced: str = ""
    depends_on: tuple[str, ...] = ()
    conflicts_with: tuple[str, ...] = ()
    tasks: tuple[str, ...] = ()
    module: str = ""
    fixes: tuple[dict, ...] = ()        # grader patches: the individual fix ids bundled in the diff

    @classmethod
    def from_yaml(cls, path: Path) -> "Patch":
        raw = yaml.safe_load(path.read_text()) or {}
        missing = [k for k in ("id", "title", "family", "category", "status") if k not in raw]
        if missing:
            raise ValueError(f"{path}: missing keys {missing}")
        if raw["status"] not in STATUSES:
            raise ValueError(f"{path}: status {raw['status']!r} not in {STATUSES}")
        if raw["family"] not in FAMILIES:
            raise ValueError(f"{path}: family {raw['family']!r} not in {FAMILIES}")
        return cls(
            id=str(raw["id"]),
            title=raw["title"],
            family=raw["family"],
            category=raw["category"],
            status=raw["status"],
            directory=path.parent,
            flags={str(k): str(v) for k, v in (raw.get("flags") or {}).items()},
            diffs={str(k): str(v) for k, v in (raw.get("diffs") or {}).items()},
            defect=(raw.get("defect") or "").strip(),
            fix=(raw.get("fix") or "").strip(),
            evidence=(raw.get("evidence") or "").strip(),
            introduced=str(raw.get("introduced") or ""),
            depends_on=tuple(raw.get("depends_on") or ()),
            conflicts_with=tuple(raw.get("conflicts_with") or ()),
            tasks=tuple(raw.get("tasks") or ()),
            module=raw.get("module") or "",
            fixes=tuple(raw.get("fixes") or ()),
        )

    @property
    def has_code(self) -> bool:
        """Infrastructure entries may point to a module and carry no diff."""
        return bool(self.diffs)

    def diff_for(self, lineage: Iterable[str]) -> Path:
        """The diff to apply in a stack whose lineage (itself first, then its parents) is given."""
        for name in (*lineage, "default"):
            if name in self.diffs:
                return self.directory / self.diffs[name]
        raise KeyError(f"patch {self.id} has no diff for stacks {list(lineage)}")

    def digest(self, lineage: Iterable[str]) -> str:
        """sha256 of the diff used in that lineage (recorded in tree receipts)."""
        return hashlib.sha256(self.diff_for(lineage).read_bytes()).hexdigest()


class PatchCatalog:
    """All patches under a root directory, indexed by id."""

    def __init__(self, patches: Iterable[Patch]):
        self._by_id: dict[str, Patch] = {}
        for p in patches:
            if p.id in self._by_id:
                raise ValueError(f"duplicate patch id {p.id}: {p.directory} and {self._by_id[p.id].directory}")
            self._by_id[p.id] = p

    @classmethod
    def load(cls, root: Path = PATCHES_DIR) -> "PatchCatalog":
        return cls(Patch.from_yaml(p) for p in sorted(root.rglob("patch.yaml")))

    def __getitem__(self, pid: str) -> Patch:
        try:
            return self._by_id[pid]
        except KeyError:
            raise KeyError(f"unknown patch id {pid!r}") from None

    def __contains__(self, pid: str) -> bool:
        return pid in self._by_id

    def __iter__(self):
        return iter(self._by_id.values())

    def __len__(self) -> int:
        return len(self._by_id)

    def by_family(self, family: str) -> list[Patch]:
        return [p for p in self if p.family == family]

    def flag_owner(self, flag: str) -> list[Patch]:
        """Patches that read the environment variable ``flag``."""
        return [p for p in self if flag in p.flags]

    def validate(self) -> list[str]:
        """Return a list of problems (empty when the catalog is consistent)."""
        problems = []
        for p in self:
            for dep in p.depends_on:
                if dep not in self:
                    problems.append(f"{p.id}: depends on unknown patch {dep}")
            for c in p.conflicts_with:
                if c not in self:
                    problems.append(f"{p.id}: conflicts with unknown patch {c}")
            for stack, name in p.diffs.items():
                if not (p.directory / name).is_file():
                    problems.append(f"{p.id}: diff for {stack} missing ({name})")
            if not p.has_code and p.status != "infrastructure" and p.family != "grader":
                problems.append(f"{p.id}: no diff and not marked infrastructure")
        return problems
