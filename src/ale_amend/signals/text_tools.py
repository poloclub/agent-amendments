"""Text-form tool calls: agent turns that write a tool call out as text.

After an in-place compaction the first request can carry preserved tool calls as
text (``{'type': 'tool_use', ...}``); the model copies that form and its next calls
never execute (the defect P21 addresses). Per attempt this counts agent steps whose
message carries a tool call as text and no structured call, and how many of them
are the first agent step after a compaction.
"""

from __future__ import annotations

import re
from typing import Any

from .base import SignalExtractor
from .rundir import Attempt

TEXT_CALL = re.compile(r"\{'type': 'tool_use'|\{\"type\": \"tool_use\"|<tool_call>")


def _ts(s: str | None) -> str:
    return (s or "")[:26].replace("+00:00", "")


class TextToolCallSignal(SignalExtractor):
    """Agent steps with a text-form tool call and no structured call; and those that are the first after a compaction."""

    name = "text_tool_calls"
    fields = ("task", "arm", "seed", "compactions", "agent_steps", "text_tool_turns", "text_tool_first_after")

    def extract(self, att: Attempt) -> dict[str, Any] | None:
        steps = att.agent_steps
        if not steps:
            return None
        comps = [_ts(e.get("timestamp")) for e in att.transcript_entries() if e.get("type") == "compaction"]
        firsts = set()
        for ct in comps:
            nxt = [s for s in steps if _ts(s.get("timestamp")) > ct]
            if nxt:
                firsts.add(nxt[0].get("step_id"))
        hits = [s for s in steps if TEXT_CALL.search(str(s.get("message") or "")) and not s.get("tool_calls")]
        rec = att.receipt
        return {"task": att.task, "arm": rec.get("arm", ""), "seed": rec.get("seed", ""), "compactions": len(comps),
                "agent_steps": len(steps), "text_tool_turns": len(hits),
                "text_tool_first_after": sum(s.get("step_id") in firsts for s in hits)}
