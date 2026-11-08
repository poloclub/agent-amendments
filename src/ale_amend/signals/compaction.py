"""Compaction signal: what context compaction did in a run, and the proximate cause of each zero or timeout.

Per attempt, from public evidence only:

* harness log: compaction starts and completions, proactive / reactive / forced
  triggers, summary-call failures, summaries cut at ``max_tokens``, context-overflow
  rejections (total, longest consecutive run, still looping at the end) and
  memory-flush attempts and writes;
* transcript: each compaction summary, classified *empty* ("", "No prior history."
  or the static "[Compaction fallback]" text, i.e. a wipe) or non-empty, and whether
  it still names every required output;
* prompt: required outputs (the contract layer's own extractor), and whether each
  exists in ``output/`` at the end;
* request logs: CL1 refreshes (distinct compacted-summary blocks whose request
  re-attached the task prompt);
* trajectory: the first spec-loss marker after the first compaction, input files
  re-read after a compaction, and re-anchoring turns.

Cause rules, applied to timeouts and score-0 runs, first match wins:

``C6``
    at least 3 consecutive length rejections with no completed agent turn after them,
    until the end (the overflow loop P20 targets);
``C-spec``
    a summary failed, was empty or lacked the output spec; then a spec-loss marker;
    then required outputs missing, and the spec was never named again;
``C-state?``
    as C-spec but the agent later named every output again; or >= 3 input files
    re-read after a compaction with outputs not all present; or re-anchoring after
    >= 3 compactions with outputs missing (for manual review);
``none``
    no compaction, or compaction with no loss marker; ``unknown``: no harness log.

A hand check of a stratified sample (quote-level) preceded these rules; the
sampler in :func:`review_sample` produces the same review pack for new runs.
"""

from __future__ import annotations

import collections
import hashlib
import os
import random
import re
from typing import Any

from .base import SignalExtractor
from .rundir import Attempt

RX = {
    "start": re.compile(r"\[Compaction\] Starting: (\d+) messages"),
    "done": re.compile(r"\[Compaction\] In-place compaction #\d+ complete"),
    "proactive": re.compile(r"\[Compaction\] Proactive trigger"),
    "forced": re.compile(r"\[ContextOverflow\] API actual prompt=.*forcing compaction"),
    "reject": re.compile(r"\[ContextOverflow\] API rejected"),
    "cap": re.compile(r"\[Compaction\] P\d+: summary hit max_tokens"),
    "flush_run": re.compile(r"\[MemoryFlush\] Running pre-compaction memory flush"),
    "flush_wrote": re.compile(r"\[MemoryFlush\] Wrote \d+ chars to TASK_MEMORY"),
}
SUMM_FAIL = re.compile(r"\[Compaction\][^\n]*(fail|error|fallback|exception)", re.I)
SUMM_FAIL_EXCLUDE = re.compile(r"without prior memory flush", re.I)
GENERIC_REJECT = re.compile(r"ContextWindowExceededError|maximum context length is \d+ tokens", re.I)
TURN_DONE = re.compile(r"^\[(Agent|Tool)\] ")
SPEC_SEARCH = re.compile(
    r"TASK\.md|(?<![\w])_spec\.json|(find|grep|locate|ls)\b[^|;\n]{0,160}"
    r"(prompt|instruction|task_?(brief|spec|description|statement))", re.I)
SPEC_LOST = re.compile(
    r"((lost|lose|losing|no longer (have|see|know)|(don't|do not|didn't|did not) (have|know|remember|see)|"
    r"can(not|'t|no longer) (see|find|recall|access)|missing|forgot(ten)?)[^.\n]{0,60}"
    r"(instruction|task (description|statement|prompt|spec|requirement|text)|original (prompt|task|request|"
    r"instruction)|schema|output (format|spec|requirement|file name)|required output|deliverable))|"
    r"((compact\w*|summar\w*)[^.\n]{0,80}(lost|dropped|removed|truncated|wiped|no (detail|information|context)))|"
    r"((confirm|figure out|work out|find out|recover)[^.\n]{0,30}(the )?(expected|exact|required) (output )?"
    r"(filename|file name|output format|deliverable|output file))|no visible task", re.I)
INPUT_READ = re.compile(r"/base/input/|\binput/")
EMPTY_NOTICED = re.compile(r"no prior history", re.I)
REANCHOR = re.compile(r"re-?anchor|after (the )?(compaction|compression|summari[sz]ation)|context (got|was|has been) "
                      r"(compacted|compressed|summari[sz]ed)|from (the )?compacted context|where (was|am) i\b|"
                      r"memory_search|check (my|the) memory|recall what i", re.I)
WRITE_TOOLS = {"write", "edit", "write_file", "memory_write", "str_replace_based_edit_tool"}
INPUT_PATH = re.compile(r"/base/input/[\w./+-]+")
EMPTY_SUMMARY = ("", "No prior history.")
FALLBACK_PREFIX = "[Compaction fallback]"


def required_outputs(prompt: str) -> list[str]:
    """Required outputs under ``base/output``, using the contract layer's extractor when importable."""
    try:
        from ale_run.agents.ale_claw.harness.contract_layer import extract_contract  # type: ignore
    except Exception:  # analysis host without a built tree: fall back to the prompt's absolute paths
        paths = re.findall(r"/[A-Za-z0-9_.\-/]*/base/output/[A-Za-z0-9_.\-/]+", prompt or "")
        return sorted({p.rstrip("./") for p in paths if not p.endswith("...")})
    try:
        req = extract_contract(prompt).get("required") or []
    except Exception:
        req = []
    return [r for r in req if "/base/output/" in r]


def _text(o: Any) -> str:
    if isinstance(o, dict):
        return " ".join(_text(v) for v in o.values())
    if isinstance(o, list):
        return " ".join(_text(v) for v in o)
    return o if isinstance(o, str) else ""


def _ts(s: str | None) -> str:
    return (s or "").replace("+00:00", "Z")[:26]


def log_stats(txt: str) -> dict[str, Any]:
    s: dict[str, Any] = {k: len(rx.findall(txt)) for k, rx in RX.items()}
    lines = txt.splitlines()
    fails = [l for l in lines if SUMM_FAIL.search(l) and not SUMM_FAIL_EXCLUDE.search(l)]
    s["summ_fail_log"] = len(fails)
    s["reject_generic"] = s["reject"] or sum(1 for l in lines if GENERIC_REJECT.search(l))
    run_len = best = 0
    for l in lines:
        if RX["reject"].search(l) or (s["reject"] == 0 and GENERIC_REJECT.search(l)):
            run_len += 1
            best = max(best, run_len)
        elif TURN_DONE.match(l):
            run_len = 0
    s["max_consec_reject"], s["tail_rejects"] = best, run_len
    return s


def summaries(att: Attempt) -> list[dict]:
    out = [{"ts": e.get("timestamp"), "summary": e.get("summary") or ""}
           for e in att.transcript_entries() if e.get("type") == "compaction"]
    return sorted(out, key=lambda x: _ts(x["ts"]))


def is_empty(summary: str) -> bool:
    return summary.strip() in EMPTY_SUMMARY or summary.startswith(FALLBACK_PREFIX)


def cl1_refreshes(att: Attempt) -> tuple[int | None, int | None]:
    files = att.api_starts()
    if not files:
        return None, None
    blocks, with_task = set(), set()
    for f in files:
        try:
            t = f.read_text(errors="replace")
        except OSError:
            continue
        i = t.find("## Prior Context (Compacted)")
        if i < 0:
            continue
        h = hashlib.md5(t[i:i + 600].encode()).hexdigest()
        blocks.add(h)
        if "post-compaction context refresh" in t and "## TASK.md (original task prompt" in t:
            with_task.add(h)
    return len(blocks), len(with_task)


def reanchors(steps: list[dict], comp_ts: list[str]) -> int:
    n = 0
    for ct in comp_ts:
        nxt = [s for s in steps if _ts(s.get("timestamp")) > _ts(ct)][:3]
        blob = " ".join(" ".join(str(s.get(k) or "") for k in ("message", "reasoning")) +
                        " ".join(str(c.get("name")) for c in s.get("tool_calls") or []) for s in nxt)
        n += bool(REANCHOR.search(blob))
    return n


def markers(steps: list[dict], comp_ts: list[str]):
    """First spec-loss marker after the first compaction, and re-read input files after compactions."""
    loss = redo = None
    redo_files: list[str] = []
    if not comp_ts:
        return loss, redo, redo_files
    first = comp_ts[0]
    read_before: dict[int, set] = collections.defaultdict(set)
    after = {i: 0 for i in range(len(comp_ts))}
    for st in steps:
        t = _ts(st.get("timestamp"))
        calls = st.get("tool_calls") or []
        call_txt = _text([c.get("arguments") for c in calls])
        search_txt = _text([c.get("arguments") for c in calls if c.get("name") not in WRITE_TOOLS])
        words = " ".join(str(st.get(k) or "") for k in ("message", "reasoning"))
        paths = set(INPUT_PATH.findall(call_txt))
        if t > _ts(first) and (loss is None or loss[3] == "empty-noticed"):
            for kind, rx, src in (("search", SPEC_SEARCH, search_txt), ("lost", SPEC_LOST, words),
                                  ("empty-noticed", EMPTY_NOTICED, words)):
                m = rx.search(src)
                if m and kind == "search" and INPUT_READ.search(src[max(0, m.start() - 120):m.end() + 40]):
                    m = None   # re-reading the task's own brief counts as normal work
                if m and (loss is None or kind != "empty-noticed"):
                    a = max(0, m.start() - 60)
                    loss = (st.get("step_id"), st.get("timestamp"), src[a:a + 200].replace("\n", " "), kind)
                    break
        for i, ct in enumerate(comp_ts):
            if t <= _ts(ct):
                read_before[i] |= paths
            elif after[i] < 20:
                after[i] += 1
                for p in paths & read_before[i]:
                    if p not in redo_files:
                        redo_files.append(p)
                if redo is None and len(redo_files) >= 3:
                    redo = (st.get("step_id"), st.get("timestamp"), call_txt[:200].replace("\n", " "))
    return loss, redo, redo_files


class CompactionSignal(SignalExtractor):
    """Compaction events, summary wipes, overflow loops and the proximate cause of zeros and timeouts."""

    name = "compaction"
    fields = ("task", "arm", "seed", "status", "termination", "score", "wall_s", "compactions", "compactions_done",
              "proactive", "reactive", "forced", "summaries", "summ_empty", "summ_nonempty", "summ_with_spec",
              "summ_fail_log", "summ_cap_truncated", "overflow_rejections", "max_consec_rejections",
              "tail_rejections", "flush_attempts", "flush_wrote", "cl1_summary_blocks", "cl1_refreshes",
              "spec_loss_step", "spec_loss_kind", "spec_loss_quote", "spec_recovered", "redo_step", "redo_files",
              "reanchors", "required_n", "required_present", "outputs_all_present", "cause", "cause_note")

    def __init__(self, request_logs: bool = True):
        self.request_logs = request_logs

    def extract(self, att: Attempt) -> dict[str, Any]:
        rec, rj = att.receipt, att.run
        r: dict[str, Any] = {"task": att.task, "arm": rec.get("arm", ""), "seed": rec.get("seed", ""),
                             "status": att.status, "termination": (rj.get("termination") or {}).get("reason", ""),
                             "score": att.score, "wall_s": (rj.get("timings") or {}).get("duration_s", "")}
        req = required_outputs(att.prompt) if att.prompt else []
        present = [p for p in req if (att.output_dir / p.split("/base/output/", 1)[1]).exists()]
        r.update(required_n=len(req), required_present=len(present),
                 outputs_all_present=(len(present) == len(req)) if req else "")
        txt = att.entry_log
        if txt is None:
            r.update(cause="unknown", cause_note="no harness log")
            return r
        s = log_stats(txt)
        summ = summaries(att)
        base = [os.path.basename(p) for p in req]
        empty = [x for x in summ if is_empty(x["summary"])]
        with_spec = [x for x in summ if base and all(b in x["summary"] for b in base)]
        r.update(compactions=s["start"], compactions_done=s["done"], proactive=s["proactive"],
                 reactive=s["reject_generic"], forced=s["forced"], summaries=len(summ), summ_empty=len(empty),
                 summ_nonempty=len(summ) - len(empty), summ_with_spec=len(with_spec) if base else "",
                 summ_fail_log=s["summ_fail_log"], summ_cap_truncated=s["cap"],
                 overflow_rejections=s["reject_generic"], max_consec_rejections=s["max_consec_reject"],
                 tail_rejections=s["tail_rejects"], flush_attempts=s["flush_run"], flush_wrote=s["flush_wrote"])
        if self.request_logs and (s["start"] or summ):
            r["cl1_summary_blocks"], r["cl1_refreshes"] = cl1_refreshes(att)
        comp_ts = [x["ts"] for x in summ]
        steps = att.agent_steps
        loss, redo, redo_files = markers(steps, comp_ts)
        r["reanchors"] = reanchors(steps, comp_ts)
        recovered = False
        if loss:
            r.update(spec_loss_step=loss[0], spec_loss_quote=loss[2], spec_loss_kind=loss[3])
            if base:
                later = " ".join(" ".join(str(x.get(k) or "") for k in ("message", "reasoning"))
                                 for x in steps if _ts(x.get("timestamp")) > _ts(loss[1]))
                recovered = all(b in later for b in base)
            r["spec_recovered"] = recovered
        if redo:
            r.update(redo_step=redo[0], redo_files=[os.path.basename(p) for p in redo_files[:6]])
        r.update(zip(("cause", "cause_note"), classify(r, s, summ, empty, with_spec, base, loss, redo, redo_files,
                                                         recovered, present, req)))
        return r


def classify(r, s, summ, empty, with_spec, base, loss, redo, redo_files, recovered, present, req) -> tuple[str, str]:
    score, status = r["score"], r["status"]
    compacted = bool(summ or s["start"])
    bad_summary = len(empty) > 0 or s["summ_fail_log"] > 0 or (base and len(with_spec) < len(summ))
    real_loss = bool(loss) and loss[3] != "empty-noticed"
    if not (status == "timeout" or (isinstance(score, (int, float)) and score == 0)):
        return "", ""
    if s["tail_rejects"] >= 3:
        return "C6", f"{s['tail_rejects']} rejections at the end with no completed turn"
    if compacted and bad_summary and real_loss and r["outputs_all_present"] is False and not recovered:
        return "C-spec", f"{loss[3]} marker at step {loss[0]}; {len(present)}/{len(req)} outputs"
    if compacted and bad_summary and real_loss and r["outputs_all_present"] is False:
        return "C-state?", f"spec lost at step {loss[0]}, then recovered; {len(present)}/{len(req)} outputs"
    if compacted and redo and r["outputs_all_present"] is not True:
        return "C-state?", f"re-read {len(redo_files)} input files after a compaction"
    if r["reanchors"] >= 3 and r["outputs_all_present"] is False:
        return "C-state?", f"re-anchored after {r['reanchors']} compactions; {len(present)}/{len(req)} outputs"
    if not compacted:
        return "none", "no compaction"
    note = "compaction, no loss marker"
    if loss:
        note = f"{loss[3]} marker but " + (
            "only an empty summary was noticed" if loss[3] == "empty-noticed" else
            "outputs present" if r["outputs_all_present"] else
            "summaries kept the spec" if not bad_summary else "no required list")
    return "none", note


def review_sample(rows: list[dict], per_cause: int = 5, seed: int = 0) -> list[dict]:
    """A stratified sample (by cause) for quote-level hand review of the cause rules."""
    rng = random.Random(seed)
    by = collections.defaultdict(list)
    for r in rows:
        if r.get("cause"):
            by[r["cause"]].append(r)
    out = []
    for cause, grp in sorted(by.items()):
        out += rng.sample(grp, min(per_cause, len(grp)))
    return [{**r, "hand_verdict": "", "hand_note": ""} for r in out]
