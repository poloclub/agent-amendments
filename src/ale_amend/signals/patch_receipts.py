"""Patch receipts: did a patch that was switched on actually act in this run?

Whether a patch's code path ran is recorded separately from its flag. Several patches
write their own evidence, which this signal collects per attempt:

* P3: ``capabilities.json`` (probed context window, accepted thinking values);
* P13: ``p13.json`` (``fired``, probe result, retries);
* P15: ``p15.json`` / a ``p15_freeze`` event (processes stopped at the wall);
* P17/P17b: ``p17_presync`` events (lock hashes, return codes, verified cut);
* CL/B: ``contract_layer_events.jsonl`` (rejections, time checks, keep-best,
  public-checker and checker-agent firings);
* P20: ``[P20]`` lines in the harness log.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from .base import SignalExtractor
from .rundir import Attempt


def _json(p: Path) -> dict:
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return {}


class PatchReceiptSignal(SignalExtractor):
    """Evidence that enabled patches acted: P3 capabilities, P13/P15 receipts, P17b pre-sync, CL/B events, P20 lines."""

    name = "patch_receipts"
    fields = ("task", "arm", "seed", "flags_on", "p3_context_window", "p13_fired", "p15_stopped", "p17_presync_rc",
              "cl_events", "cl3_rejections", "cl4_checkpoints", "b1_keep_best", "b2_public_checker", "b3_checker",
              "p20_lines")

    def extract(self, att: Attempt) -> dict[str, Any]:
        rd = att.run_dir or att.path
        flags = att.receipt.get("flags") or {}
        caps = _json(rd / "capabilities.json")
        p13 = _json(rd / "p13.json")
        p15 = _json(rd / "p15.json")
        ev_types = Counter(e.get("type") for e in att.events)
        presync = [e for e in att.events if e.get("type") == "p17_presync"]
        cl = Counter()
        for f in list(att.path.rglob("contract_layer_events.jsonl"))[:1]:
            for line in open(f, errors="replace"):
                try:
                    cl[json.loads(line).get("event")] += 1
                except ValueError:
                    pass
        log = att.entry_log or ""
        rec = att.receipt
        return {"task": att.task, "arm": rec.get("arm", ""), "seed": rec.get("seed", ""),
                "flags_on": sorted(k for k, v in flags.items() if str(v) == "1"),
                "p3_context_window": caps.get("context_window", ""),
                "p13_fired": p13.get("fired", "") if p13 else "",
                "p15_stopped": len(p15.get("procs") or []) if p15 else ("event" if ev_types.get("p15_freeze") else ""),
                "p17_presync_rc": [e.get("rc") for e in presync],
                "cl_events": sum(cl.values()), "cl3_rejections": cl.get("reject", 0),
                "cl4_checkpoints": cl.get("cl4_checkpoint", 0), "b1_keep_best": cl.get("cl4b_keep_best", 0),
                "b2_public_checker": cl.get("cl3b_public_checker", 0), "b3_checker": cl.get("cl5_raw", 0),
                "p20_lines": log.count("[P20]")}
