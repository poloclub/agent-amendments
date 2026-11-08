"""Synthetic run directories in upstream's layout, for signal and results tests."""

from __future__ import annotations

import json
from pathlib import Path

PROMPT = ("Write the report to /media/user/data/agenthle/x/task/base/output/report.json and the table to "
          "/media/user/data/agenthle/x/task/base/output/table.csv.")


def make_attempt(root: Path, name: str, *, status="timeout", score=0.0, eval_status="success", arm="full", seed=1,
                 log="", compactions=(), steps=(), outputs=(), events=(), task="x/task", run_score=None,
                 ended=True) -> Path:
    rd = root / name
    att = rd / "ale-logs" / "ale_claw" / "m" / task.replace("/", "__") / "v0" / "20261101T000000Z"
    (att / "origin_log" / "ale-claw" / "openclaw_sessions" / "s").mkdir(parents=True)
    (rd / "receipt_pre.json").write_text(json.dumps({"run": name, "task": task, "arm": arm, "seed": seed,
                                                     "model": {"name": "m"}, "task_revision": "r1"}))
    (rd / "start_time.txt").write_text("2026-11-01T00:00:00Z\n")
    if ended:
        (rd / "end_time.txt").write_text("2026-11-01T02:00:00Z\n")
    (att / "run.json").write_text(json.dumps({"status": status, "score": score if run_score is None else run_score,
                                              "termination": {"reason": status}, "timings": {"duration_s": 7200}}))
    (att / "eval_result.json").write_text(json.dumps({"score": score, "eval_status": eval_status}))
    o = att / "origin_log" / "ale-claw"
    (o / "_entry.log").write_text(log)
    (o / "_spec.json").write_text(json.dumps({"prompt": PROMPT}))
    with open(o / "openclaw_sessions" / "s" / "transcript.jsonl", "w") as f:
        for ts, summary in compactions:
            f.write(json.dumps({"type": "compaction", "timestamp": ts, "summary": summary}) + "\n")
    (att / "trajectory.json").write_text(json.dumps({"steps": [{"source": "agent", **s} for s in steps]}))
    (att / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
    (att / "output").mkdir()
    for name_ in outputs:
        (att / "output" / name_).write_text("{}")
    return rd
