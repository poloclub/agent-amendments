# Signals

A signal is a table with one row per attempt. Extractors read only public run evidence:
- harness logs, transcripts and request logs;
- the prompt, the output tree and the receipts. The optional reference-identity check reports hashes only. Signals decide which runs to audit and help explain outcomes; scores stay as recorded.

```bash
uv run ale-amend signals roots=[runs/main_study] out=signals/main_study
```

```bash
uv run ale-amend signals signals=compaction_only roots=[runs/main_study] review_sample=5
```

Output: one CSV per signal plus `schema.json` (fields and description per table) in `out`.

| Table | Extractor | What it records |
|---|---|---|
| `compaction` | `CompactionSignal` | compactions (proactive / reactive / forced), **empty summaries (wipes)** and fallbacks, summary-call failures and truncations, overflow rejections (total, longest run, still looping at the end), memory flushes, CL1 refreshes, spec-loss markers, re-read inputs, re-anchoring, required outputs present, and the **cause** of each zero or timeout |
| `text_tool_calls` | `TextToolCallSignal` | agent turns that write a tool call as text, and how many are the first turn after a compaction |
| `contamination` | `ContaminationSignal` | network fetches and hosts, web-tool calls, dataset/ground-truth mentions, network observations; optionally outputs byte-identical to a reference file (hashes only) |
| `post_stop` | `PostStopSignal` | background or long-timeout launches near the end that could still write while outputs are gathered |
| `loop_budget` | `LoopBudgetSignal` | the first post-compaction text loop: budget left, share of the remaining budget it consumed, summary that started it, outputs still missing; feeds the `0*` rule |
| `patch_receipts` | `PatchReceiptSignal` | whether an enabled patch acted: P3 capabilities, P13/P15 receipts, P17b pre-sync, CL/B event counts, P20 log lines |
| `provenance` | `ProvenanceSignal` | sha256 manifest per attempt (also `provenance_files.csv`), and whether trace, outputs, evaluation and receipt are all preserved |

## The compaction cause rules

Applied to timeouts and score-0 runs; the first rule that holds wins.

| Cause | Rule |
|---|---|
| `C6` | ≥ 3 consecutive length rejections with no completed agent turn after them, until the end |
| `C-spec` | a summary failed, was empty or lacked the output spec; then a spec-loss marker; then required outputs missing, never named again |
| `C-state?` | as C-spec but recovered later; or ≥ 3 input files re-read after a compaction with outputs incomplete; or re-anchoring after ≥ 3 compactions with outputs missing (manual review) |
| `none` | no compaction, or no loss marker |
| `unknown` | no harness log |

Two refinements came from a quote-level hand check of a stratified sample:
- re-reading the task's own input files counts as normal work;
- a spec loss counts only if no later turn names every required output again.

`review_sample=N` writes the same kind of sample (N per cause, blank verdict columns) for checking the rules on new runs.

## Adding a signal

Subclass `SignalExtractor` (`name`, `fields`, `extract(attempt) -> dict | None`), put it in `ale_amend/signals/`, and add one line to `conf/signals/default.yaml`.
