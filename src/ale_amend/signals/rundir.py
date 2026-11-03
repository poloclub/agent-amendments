"""Read-only access to one upstream run attempt.

Upstream writes each attempt to ``<run_dir>/ale-logs/<...>/v0/<timestamp>/``:

* ``run.json`` (status, termination, timings, score) and ``eval_result.json``;
* ``events.jsonl`` (lifecycle events);
* ``origin_log/ale-claw/_entry.log`` (harness log), ``_spec.json`` (the prompt),
  ``openclaw_sessions/*/transcript.jsonl`` (messages and compaction summaries),
  ``trajectories/*/turn_*/*_api_start.json`` (each request);
* ``trajectory.json`` (agent steps with tool calls) and ``output/`` (deliverables).

``receipt_pre.json`` sits in the run directory above ``ale-logs/``. Every accessor
here tolerates a missing or partial file, because the runs that matter most
(timeouts, crashes) are exactly the ones whose logs are incomplete.
"""

from __future__ import annotations

import glob
import json
import os
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any, Iterator


def _load(p: Path, default: Any = None) -> Any:
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


@dataclass(frozen=True)
class Attempt:
    path: Path

    # -- discovery --------------------------------------------------------------
    @classmethod
    def find(cls, root: Path) -> Iterator["Attempt"]:
        """Every attempt under ``root`` (``.../v0/<ts>/`` holding run.json or an entry log)."""
        seen = set()
        for pat in ("**/v0/*/run.json", "**/v0/*/origin_log/ale-claw/_entry.log"):
            for p in glob.glob(os.path.join(root, pat), recursive=True):
                a = p.split("/v0/")[0] + "/v0/" + p.split("/v0/")[1].split("/")[0]
                if "/validation/" not in a and a not in seen:
                    seen.add(a)
                    yield cls(Path(a))

    # -- identity ---------------------------------------------------------------
    @property
    def run_dir(self) -> Path | None:
        s = str(self.path)
        return Path(s.split("/ale-logs/")[0]) if "/ale-logs/" in s else None

    @property
    def id(self) -> str:
        rd = self.run_dir
        return f"{rd.name if rd else self.path.parts[-4]}/{self.path.name}"

    @cached_property
    def receipt(self) -> dict:
        rd = self.run_dir
        return (_load(rd / "receipt_pre.json", {}) or {}) if rd else {}

    @cached_property
    def run(self) -> dict:
        return _load(self.path / "run.json", {}) or {}

    @cached_property
    def eval(self) -> dict:
        return _load(self.path / "eval_result.json", {}) or {}

    @property
    def task(self) -> str:
        return self.receipt.get("task") or ((self.run.get("task") or {}).get("path") or "").replace("tasks/", "", 1)

    @property
    def status(self) -> str:
        if self.run.get("status"):
            return self.run["status"]
        return "running" if self.entry_log_path.exists() else "run_failed"

    @property
    def score(self):
        return self.eval.get("score", self.run.get("score"))

    # -- harness artefacts -------------------------------------------------------
    @property
    def origin(self) -> Path:
        return self.path / "origin_log" / "ale-claw"

    @property
    def entry_log_path(self) -> Path:
        return self.origin / "_entry.log"

    @cached_property
    def entry_log(self) -> str | None:
        try:
            return self.entry_log_path.read_text(errors="replace")
        except OSError:
            return None

    @cached_property
    def prompt(self) -> str:
        return (_load(self.origin / "_spec.json", {}) or {}).get("prompt", "")

    def transcript_entries(self) -> Iterator[dict]:
        for tr in sorted(self.origin.glob("openclaw_sessions/*/transcript.jsonl")):
            with open(tr, errors="replace") as f:
                for line in f:
                    try:
                        yield json.loads(line)
                    except ValueError:
                        continue

    def api_starts(self) -> list[Path]:
        return sorted(self.origin.glob("trajectories/*/turn_*/*_api_start.json"))

    @cached_property
    def agent_steps(self) -> list[dict]:
        d = _load(self.path / "trajectory.json", {}) or {}
        return [s for s in d.get("steps") or [] if s.get("source") == "agent"]

    @cached_property
    def events(self) -> list[dict]:
        out = []
        try:
            with open(self.path / "events.jsonl", errors="replace") as f:
                for line in f:
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        pass
        except OSError:
            pass
        return out

    @property
    def output_dir(self) -> Path:
        return self.path / "output"
