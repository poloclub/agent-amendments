"""Patch stacks: ordered lists of patches that together define one tree.

Patches in a stack are applied in order, each diff written against the tree the
previous patches produced. Stacks are declared in ``patches/stacks.yaml``:

.. code-block:: yaml

    stacks:
      U:    {extends: upstream, add: [R]}
      full: {extends: U, add: [P3, P2, ...]}

A stack may extend another and append patches. Arms select a stack; inside a
stack every patch is gated by its environment flags, so an ablation changes flags
(``conf/ablate``) and keeps the tree.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from ..paths import PATCHES_DIR
from .catalog import Patch, PatchCatalog


@dataclass(frozen=True)
class Stack:
    name: str
    patches: tuple[Patch, ...]
    description: str = ""
    lineage: tuple[str, ...] = ()

    def diff(self, patch: Patch) -> Path:
        """The diff of ``patch`` used in this stack."""
        return patch.diff_for(self.lineage or (self.name,))

    @property
    def ids(self) -> list[str]:
        return [p.id for p in self.patches]

    def flags(self) -> set[str]:
        """Every environment flag read by some patch in this stack."""
        return {f for p in self.patches for f in p.flags}


class StackRegistry:
    """Resolves ``stacks.yaml`` against a :class:`PatchCatalog`."""

    def __init__(self, catalog: PatchCatalog, spec: dict):
        self.catalog = catalog
        self._spec = spec.get("stacks") or {}
        self._cache: dict[str, Stack] = {
            "upstream": Stack("upstream", (), "pinned upstream, no patches", lineage=("upstream",))}

    @classmethod
    def load(cls, catalog: PatchCatalog | None = None, path: Path = PATCHES_DIR / "stacks.yaml") -> "StackRegistry":
        return cls(catalog or PatchCatalog.load(path.parent), yaml.safe_load(path.read_text()) or {})

    @property
    def names(self) -> list[str]:
        return ["upstream", *self._spec]

    def get(self, name: str, _seen: tuple[str, ...] = ()) -> Stack:
        if name in self._cache:
            return self._cache[name]
        if name not in self._spec:
            raise KeyError(f"unknown stack {name!r}; known: {', '.join(self.names)}")
        if name in _seen:
            raise ValueError(f"stack cycle: {' -> '.join(_seen + (name,))}")
        entry = self._spec[name] or {}
        parent = self.get(entry.get("extends", "upstream"), _seen + (name,))
        added = tuple(self.catalog[pid] for pid in entry.get("add") or ())
        stack = Stack(name, parent.patches + added, entry.get("description", ""),
                      lineage=(name, *parent.lineage))
        self._check(stack)
        self._cache[name] = stack
        return stack

    def _check(self, stack: Stack) -> None:
        seen: set[str] = set()
        for p in stack.patches:
            if p.id in seen:
                raise ValueError(f"stack {stack.name}: {p.id} listed twice")
            missing = [d for d in p.depends_on if d not in seen]
            if missing:
                raise ValueError(f"stack {stack.name}: {p.id} needs {missing} earlier in the stack")
            clash = [c for c in p.conflicts_with if c in seen]
            if clash:
                raise ValueError(f"stack {stack.name}: {p.id} conflicts with {clash}")
            seen.add(p.id)
