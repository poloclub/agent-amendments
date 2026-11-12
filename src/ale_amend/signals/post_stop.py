"""Post-stop writers: agent processes that could still be running when the agent stops.

Upstream gathers ``output/`` and evaluates after the agent stops, but anything the
agent started in the background (``nohup ... &``, ``setsid``) or under a long
``timeout`` keeps running and can change the outputs while they are gathered or
graded (the defect P15 addresses). This signal lists such launches per attempt:

``kind``
    ``bg`` for a detached launch, ``timeout`` for a foreground command whose own
    timeout extends past the agent's end;
``min_before_end``
    minutes between the launch and the agent's last step (0 = launched at the end);
``later_ps``
    whether a later ``ps``/``pgrep`` observation still showed the command running;
``qualifying``
    launches that could still be running at the end (no later evidence it finished).

A qualifying run is a candidate for review; the reported runs were
scored as written when time ran out, and post-stop writes were confirmed against the
output tree before any change to a score.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from typing import Any

from .base import SignalExtractor
from .rundir import Attempt

DETACHED = re.compile(r"\bnohup\b|\bsetsid\b|\bdisown\b|&\s*(?:$|;|\n)|\b(screen|tmux)\s+(-d|new)", re.M)
TIMEOUT = re.compile(r"\btimeout\s+(\d+)")
PS = re.compile(r"\b(ps|pgrep)\b")


def _t(s: str | None) -> float | None:
    if not s:
        return None
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _command(tc: dict) -> str:
    a = tc.get("arguments")
    if isinstance(a, str):
        try:
            a = json.loads(a)
        except ValueError:
            return a
    if isinstance(a, dict):
        return str(a.get("command") or a.get("cmd") or "")
    return ""


class PostStopSignal(SignalExtractor):
    """Background or long-timeout launches that could still write after the agent stopped."""

    name = "post_stop"
    fields = ("task", "arm", "seed", "status", "score", "launches", "qualifying", "kind", "launch_step",
              "min_before_end", "later_ps", "command")

    def __init__(self, window_min: float = 30.0):
        self.window_min = window_min

    def extract(self, att: Attempt) -> dict[str, Any] | None:
        steps = att.agent_steps
        times = [t for s in steps if (t := _t(s.get("timestamp"))) is not None]
        if not times:
            return None
        end = max(times)
        launches = []
        for i, s in enumerate(steps):
            t0 = _t(s.get("timestamp"))
            for tc in s.get("tool_calls") or []:
                cmd = _command(tc)
                if not cmd:
                    continue
                kind = None
                if DETACHED.search(cmd):
                    kind = "bg"
                elif (m := TIMEOUT.search(cmd)) and t0 is not None and t0 + int(m.group(1)) > end:
                    kind = "timeout"
                if kind is None or t0 is None or (end - t0) / 60 > self.window_min:
                    continue
                key = cmd.strip().split()[-1][:40] if cmd.strip() else ""
                later = [x for x in steps[i + 1:] for c in x.get("tool_calls") or [] if PS.search(_command(c))]
                seen_running = any(key and key in json.dumps(x.get("observation") or "") for x in later)
                launches.append({"kind": kind, "step": s.get("step_id"), "min_before_end": round((end - t0) / 60, 1),
                                 "later_ps": "yes" if seen_running else ("checked" if later else "no"),
                                 "command": cmd.replace("\n", " ")[:200]})
        rec = att.receipt
        row = {"task": att.task, "arm": rec.get("arm", ""), "seed": rec.get("seed", ""), "status": att.status,
               "score": att.score, "launches": len(launches),
               "qualifying": sum(1 for l in launches if l["later_ps"] != "checked")}
        if launches:
            last = launches[-1]
            row.update(kind=last["kind"], launch_step=last["step"], min_before_end=last["min_before_end"],
                       later_ps=last["later_ps"], command=last["command"])
        return row
