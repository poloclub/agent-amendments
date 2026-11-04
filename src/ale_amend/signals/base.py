"""Signal extractors and the store they write to.

A signal is a table with one row per attempt and a documented schema. Each
:class:`SignalExtractor` reads only public run evidence (logs, transcripts, the
prompt, the output tree, receipts), so its results can be shared and used to
decide which runs to audit.

Extractors are listed in ``conf/signals/*.yaml`` (Hydra ``_target_``); adding one
is a new module plus one config line.
"""

from __future__ import annotations

import csv
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar, Iterable

from .rundir import Attempt


class SignalExtractor(ABC):
    """Computes one signal table."""

    #: Table name (file stem in the store).
    name: ClassVar[str]
    #: Column order; the first column is always ``attempt``.
    fields: ClassVar[tuple[str, ...]]

    @abstractmethod
    def extract(self, att: Attempt) -> dict[str, Any] | None:
        """One row for this attempt, or None when the signal does not apply."""

    def rows(self, attempts: Iterable[Attempt]) -> list[dict[str, Any]]:
        out = []
        for a in attempts:
            r = self.extract(a)
            if r is not None:
                out.append({"attempt": a.id, **r})
        return out


@dataclass
class SignalStore:
    """CSV tables under ``root`` (one file per signal) plus a ``schema.json``."""

    root: Path

    def write(self, extractor: SignalExtractor, rows: list[dict[str, Any]]) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.root / f"{extractor.name}.csv"
        cols = ("attempt", *extractor.fields)
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for r in rows:
                w.writerow({k: _cell(r.get(k)) for k in cols})
        schema_path = self.root / "schema.json"
        schema = json.loads(schema_path.read_text()) if schema_path.exists() else {}
        schema[extractor.name] = {"fields": list(cols), "doc": (type(extractor).__doc__ or "").strip()}
        schema_path.write_text(json.dumps(schema, indent=1) + "\n")
        return path

    def read(self, name: str) -> list[dict[str, str]]:
        with open(self.root / f"{name}.csv", newline="") as f:
            return list(csv.DictReader(f))


def _cell(v: Any) -> Any:
    if isinstance(v, (list, tuple)):
        return ";".join(map(str, v))
    if isinstance(v, dict):
        return json.dumps(v, sort_keys=True)
    return v
