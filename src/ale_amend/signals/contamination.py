"""Contamination signal: did the agent reach outside the sandbox, or deliver a copy of the reference?

From the trajectory (public evidence):

* tool calls that fetch from the network (web tools, ``curl``/``wget``/``git clone``,
  package installs, dataset loaders, raw URLs), with the hosts they name;
* reasoning that mentions public datasets, ground truth or downloads;
* observations that show network activity or network failure.

Optionally, with ``reference_root`` (the experimenter's staged task data), it lists
output files that are byte-identical to a file in the task's ``reference/`` — paths,
sizes and hashes only. Reference files are hashed only when an
output file has the same size, so the check stays cheap.

A run that fetched reference material is excluded from baselines and bests (see
:mod:`ale_amend.results.annotations`).
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from .base import SignalExtractor
from .rundir import Attempt

NET = re.compile(r"\b(curl|wget|git clone|pip3? install|pip3? download|uv (pip )?(add|install|sync)|apt(-get)? install|"
                 r"conda install|hf_hub_download|snapshot_download|load_dataset|urllib\.request|requests\.(get|post)|"
                 r"httpx\.|urlopen)\b|https?://[^\s\"'\\)]+", re.I)
URL = re.compile(r"https?://([A-Za-z0-9.-]+)")
REASONING = re.compile(r"camelyon|tabula muris|huggingface|download|ground.?truth|public (dataset|annotation)|"
                       r"internet|network", re.I)
OBS_NET = re.compile(r"Resolving|Connecting to|HTTP request sent|Downloading|Saving to|Could not resolve|Name or service "
                     r"not known|Connection refused|Network is unreachable|Temporary failure in name resolution")
WEB_TOOLS = ("web_fetch", "web_search")


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class ContaminationSignal(SignalExtractor):
    """Network fetches, dataset mentions and reference-identical outputs (paths and hashes only)."""

    name = "contamination"
    fields = ("task", "arm", "seed", "score", "net_calls", "net_steps", "domains", "web_tool_calls",
              "reasoning_hits", "network_observations", "reference_identical")

    def __init__(self, reference_root: str | None = None):
        self.reference_root = Path(reference_root) if reference_root else None

    def extract(self, att: Attempt) -> dict[str, Any] | None:
        steps = att.agent_steps
        if not steps:
            return None
        net_steps, domains, web, reasoning, obs = [], {}, 0, 0, 0
        for s in steps:
            for tc in s.get("tool_calls") or []:
                a = json.dumps(tc.get("arguments"))
                if tc.get("name") in WEB_TOOLS:
                    web += 1
                if tc.get("name") in WEB_TOOLS or NET.search(a):
                    net_steps.append(s.get("step_id"))
                    for m in URL.finditer(a.replace("\\/", "/")):
                        host = m.group(1).lower()
                        domains[host] = domains.get(host, 0) + 1
            text = str(s.get("reasoning") or "") + (s.get("message") if isinstance(s.get("message"), str) else "")
            reasoning += bool(REASONING.search(text))
            obs += bool(OBS_NET.search(json.dumps(s.get("observation")) if s.get("observation") else ""))
        rec = att.receipt
        return {"task": att.task, "arm": rec.get("arm", ""), "seed": rec.get("seed", ""), "score": att.score,
                "net_calls": len(net_steps), "net_steps": net_steps[:40], "domains": domains,
                "web_tool_calls": web, "reasoning_hits": reasoning, "network_observations": obs,
                "reference_identical": self._reference_identical(att)}

    def _reference_identical(self, att: Attempt) -> list[str] | str:
        if not self.reference_root or not att.output_dir.is_dir() or not att.task:
            return ""
        refs = [p for p in (self.reference_root / att.task).glob("*/reference/**/*") if p.is_file()]
        by_size: dict[int, list[Path]] = {}
        for p in refs:
            by_size.setdefault(p.stat().st_size, []).append(p)
        hits = []
        for out in att.output_dir.rglob("*"):
            if not out.is_file() or out.stat().st_size not in by_size or out.stat().st_size == 0:
                continue
            digest = _sha(out)
            for ref in by_size[out.stat().st_size]:
                if _sha(ref) == digest:
                    hits.append(f"{out.relative_to(att.output_dir)}={digest[:12]}")
        return hits
