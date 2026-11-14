"""Loop budget: how much of the remaining wall clock post-compaction text loops consumed.

After a compaction an agent can fall into a run of text-only turns (often text-form
tool calls) that execute nothing. Per attempt, the transcript is cut into segments
at each compaction; a segment with >= ``min_text_turns`` text-only turns is a loop
(a *dead* loop when no tool executed in it). For the first loop this reports the
last executed call before it, the budget left at that point, the compaction summary
that started it, and the required outputs still missing at the end.

These fields feed the harness-caused-zero rule (``0*``) in
:mod:`ale_amend.results.annotations`: a zero is labelled ``0*`` when the loop ate
more than half of the remaining budget, outputs are incomplete, and the agent was
mid-work; cases within 10 points of the threshold go to manual review.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from typing import Any

from .base import SignalExtractor
from .compaction import required_outputs
from .rundir import Attempt

TOOL_LIKE = re.compile(r"tool_use|\"name\":|<tool_call>|function_call|\{'type'|<function=")


def _ts(s: str | None) -> float | None:
    if not s:
        return None
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


class LoopBudgetSignal(SignalExtractor):
    """Post-compaction text loops: budget left when the first one began, its kind, and missing outputs."""

    name = "loop_budget"
    fields = ("task", "arm", "seed", "score", "status", "compactions", "loop_found", "loop_kind",
              "loop_summary", "last_exec_before_loop", "budget_left_s", "loop_share_of_remaining",
              "post_text_turns", "post_tool_like_turns", "required", "missing_final", "end")

    def __init__(self, wall_s: float = 7200, min_text_turns: int = 50):
        self.wall_s = wall_s
        self.min_text_turns = min_text_turns

    def extract(self, att: Attempt) -> dict[str, Any] | None:
        start = next((_ts(e.get("ts")) for e in att.events if e.get("type") == "agent_run_started"), None)
        seq, comps, last_text = [], [], ""
        for e in att.transcript_entries():
            t = _ts(e.get("timestamp"))
            if e.get("type") == "compaction":
                comps.append(e.get("summary") or "")
                seq.append((t, "C", None, len(comps) - 1))
                continue
            msg = e.get("message") or {}
            if e.get("type") != "message" or msg.get("role") != "assistant":
                continue
            c = msg.get("content")
            calls = [b for b in c if isinstance(b, dict) and b.get("type") in ("function_call", "tool_use", "toolCall")] \
                if isinstance(c, list) else []
            text = c if isinstance(c, str) else " ".join(
                b.get("text", "") for b in c or [] if isinstance(b, dict) and b.get("type") == "text")
            last_text = text or last_text
            if calls:
                b = calls[-1]
                x = b.get("arguments") or b.get("input") or {}
                x = json.loads(x) if isinstance(x, str) and x.strip().startswith("{") else x
                target = str(x.get("command") or x.get("path") or "") if isinstance(x, dict) else str(x)
                seq.append((t, "X", (b.get("name"), re.sub(r"\s+", " ", target)[-70:]), None))
            else:
                seq.append((t, "T", 1 if TOOL_LIKE.search(text) else 0, None))
        if not seq and not comps:
            return None
        segs, cur, last_exec = [], None, None
        for t, kind, val, ci in seq:
            if kind == "X":
                last_exec = (t, val)
            if kind == "C":
                cur = {"ci": ci, "c": t, "text": 0, "tool_like": 0, "exe": 0, "last_before": last_exec}
                segs.append(cur)
                continue
            if cur is None:
                continue
            if kind == "X":
                cur["exe"] += 1
            else:
                cur["text"] += 1
                cur["tool_like"] += val
        loops = [s for s in segs if s["text"] >= self.min_text_turns and s["exe"] == 0] or \
                [s for s in segs if s["text"] >= self.min_text_turns]
        first = loops[0] if loops else None
        lx = first["last_before"] if first else last_exec
        left = None if not (lx and lx[0] and start) else round(self.wall_s - (lx[0] - start))
        summary = comps[first["ci"]] if first else ""
        summ_kind = ("failed (fallback)" if summary.startswith("[Compaction fallback]") else
                     "empty" if len(summary.strip()) < 40 else f"ok ({len(summary)} chars)")
        loop_s = None
        if first and first["c"] and start:
            loop_s = max(0.0, (start + self.wall_s) - first["c"])
        req = [p.rsplit("/", 1)[-1] for p in required_outputs(att.prompt)] if att.prompt else []
        have = {p.name for p in att.output_dir.rglob("*") if p.is_file()} if att.output_dir.is_dir() else set()
        tt = sum(s["text"] for s in segs)
        tl = sum(s["tool_like"] for s in segs)
        end = "DONE" if "DONE" in last_text else (f"wall ({att.status})" if att.status == "timeout" else att.status)
        rec = att.receipt
        return {"task": att.task, "arm": rec.get("arm", ""), "seed": rec.get("seed", ""), "score": att.score,
                "status": att.status, "compactions": len(comps), "loop_found": bool(first),
                "loop_kind": ("tool-call text" if first and first["tool_like"] / max(first["text"], 1) > 0.5
                              else "plain text" if first else ""),
                "loop_summary": summ_kind if first else "",
                "last_exec_before_loop": f"{lx[1][0]}: {lx[1][1]}" if lx else "",
                "budget_left_s": left,
                "loop_share_of_remaining": round(loop_s / left, 3) if (loop_s is not None and left) else "",
                "post_text_turns": tt, "post_tool_like_turns": tl, "required": req,
                "missing_final": [n for n in req if n not in have], "end": end}
