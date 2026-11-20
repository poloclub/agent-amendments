# ale-amend

Amendments to the [Agents' Last Exam](https://github.com/rdi-berkeley/agents-last-exam) (ALE) harness and graders, and a research interface for running **unpatched and patched** ALE tasks side by side.

The repository holds three things:

- **Patches**: 86 diffs against upstream commit `2e91edd` (37 harness, contract-layer and checker patches, each gated by its own flag except the routing fix and P60, which every arm carries; 44 per-task grader fixes; 5 prompt variants), grouped into five families:
  - harness (P): transport, process control, model-server compatibility, context, sandbox, security;
  - contract layer (CL);
  - checker (B);
  - grader fixes (G);
  - labelled prompt variants (GPV).

  Each patch states the defect it addresses, the fix, its flags and its evidence ([catalog](docs/patches/index.md)).
- **A central runner**, configured with [Hydra](https://hydra.cc). One command turns an arm, model, harness, sandbox, task and seed into the exact upstream `ale_run` invocation, with a complete receipt. Arms, ablations, model sweeps and the full study are config files.
- **The analysis pipeline**:
  - per-run signals: compaction wipes, overflow loops, text-form tool calls, contamination, post-stop writers, patch receipts, provenance;
  - regrading of frozen outputs with the original and amended graders;
  - the score-validity and matched-seed rules behind the reported tables.

Upstream ALE is a git submodule pinned to `2e91edd`; patches are applied to throwaway worktrees under `build/`.

## Quick start

```bash
git clone --recursive <this repository> ale-amend
```

```bash
cd ale-amend && uv sync --extra dev
```

```bash
uv run ale-amend catalog --check
```

```bash
uv run ale-amend run arm=full task=health_medicine/nhanes_confounder_sensitivity_analysis dry_run=true
```

The dry run prints the stack, the flags, the upstream command and every file it would write. It needs no GPU, model server or task data. Downloaded as a ZIP (no submodule)? Run `uv run ale-amend setup` first.

A real run additionally needs:
- a served model: [docs/run/models.md](docs/run/models.md);
- the task data: [docs/run/install.md](docs/run/install.md);
- Docker with the ALE v1.1 image.

## The study in one line each

| What | Command |
|---|---|
| Main study: U vs P+CL+B, all scope tasks, seeds 1-3 | `uv run ale-amend run +experiment=main_study model=qwen3_8_27b_fp8` |
| Hosted APIs: U vs P+CL+B (P4b) | `uv run ale-amend run +experiment=hosted_api model=gpt61_terra` |
| Every local model, three seeds | `uv run ale-amend run +experiment=model_sweep` |
| Leave one patch out | `uv run ale-amend run +experiment=leave_one_out model=qwen3_8_27b_fp8` |
| One family out (P, CL, B) | `uv run ale-amend run +experiment=family_ablation model=qwen3_8_27b_fp8` |
| Cumulative ladder U → P → CL → P+CL+B | `uv run ale-amend run +experiment=ladder model=qwen3_8_27b_fp8` |
| Rescore frozen outputs, original vs amended graders | `uv run ale-amend regrade cases=plan.csv` |
| Signals from run directories | `uv run ale-amend signals roots=[runs/main_study]` |
| Paired result tables | `uv run ale-amend results roots=[runs/main_study]` |

Add `dry_run=true` to any `run` command to see every planned run without executing it.

## Documentation

- [Install](docs/run/install.md) · [Quick start](docs/run/quickstart.md) · [Models and checkpoints](docs/run/models.md)
- [Main study](docs/run/main_study.md) · [Ablations](docs/run/ablations.md) · [Regrading](docs/run/regrade.md) · [Running on GPU hosts](docs/run/remote.md)
- [Architecture](docs/architecture.md) · [Configuration](docs/configuration.md)
- [Signals](docs/analysis/signals.md) · [Grader comparison](docs/analysis/grader_comparison.md) · [Results](docs/analysis/results.md)
- [Patch catalog](docs/patches/index.md) · [Development history](docs/development_history.md)

## License

Apache-2.0 ([LICENSE](LICENSE), [NOTICE](NOTICE)). Upstream ALE code is Apache-2.0 and its benchmark data CC BY 4.0; both are fetched from upstream.
