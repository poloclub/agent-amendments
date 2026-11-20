# Architecture

```
conf/ (Hydra)                    patches/                              third_party/agents-last-exam (submodule @ 2e91edd)
  arm, model, harness,            harness/ contract/ checker/            │
  sandbox, data, prompt,          grader/  prompt/   stacks.yaml          │ git worktree
  ablate, experiment              │                                       ▼
        │                         ▼                               build/trees/<stack>-<key>/  (+ .venv)
        ▼                  PatchCatalog ──► StackRegistry ──► TreeBuilder ─────┐
  study.specs() ──► RunSpec ──► Runner.plan() ──► RunPlan ──► Runner.run() ────┴─► python -m ale_run run exp_<id>.yaml
                                     │                               │
                                     └─ Harness / ModelEndpoint /    └─ receipt_pre.json, flags.txt, agent.yaml,
                                        Sandbox / TaskData render       harness.log, ale-logs/, receipt.json
                                                                                     │
                     signals (Attempt ─► SignalExtractor ─► SignalStore) ◄──────────┤
                     grading (Regrader ×2 ─► GraderComparison)          ◄──────────┤ frozen output/
                     results (collect ─► PairedComparison ─► VerdictRules ─► tables)
```

## Packages

| Module | Main types | Role |
|---|---|---|
| `ale_amend.patches` | `Patch`, `PatchCatalog`, `Stack`, `StackRegistry` | Load `patch.yaml` files, validate dependencies and conflicts, and resolve stacks and their lineage (which diff a patch uses in which stack). |
| `ale_amend.tree` | `TreeBuilder`, `Tree` | A content-addressed worktree per stack (+ overlays); each diff is applied with `git apply`; `tree_receipt.json`. |
| `ale_amend.models` | `Checkpoint`, `ModelEndpoint`, `VLLMEndpoint`, `APIEndpoint` | Checkpoint provenance, serve commands, health checks, the P12 proxy. |
| `ale_amend.harness` | `Harness` | Renders the upstream agent yaml (harness defaults + model settings + per-request seed). |
| `ale_amend.sandbox` | `Sandbox` | Renders the upstream environment yaml; knows which tasks a provider excludes. |
| `ale_amend.data` | `TaskData` | Pinned data sources; hard-link staging per task. |
| `ale_amend.runner` | `Arm`, `RunSpec`, `RunPlan`, `Runner` | The central runner (below). |
| `ale_amend.study` | `specs()`, `run_study()` | Hydra config → run specs; `task=all`; skip completed runs. |
| `ale_amend.receipts` | `PreReceipt` | What was run (before) and what came out (after). |
| `ale_amend.signals` | `Attempt`, `SignalExtractor`, `SignalStore` + 7 extractors | Per-run evidence tables. |
| `ale_amend.grading` | `LocalSession`, `Regrader`, `GraderComparison` | Rescoring frozen outputs. |
| `ale_amend.results` | `RunResult`, `PairedComparison`, `Annotation`, `VerdictRules` | Score validity, pairing, verdicts, tables. |
| `ale_amend.commands` | one module per subcommand | `ale-amend <command>`; subcommands are discovered automatically. |

## The runner

`Runner.plan(spec)` is pure: it resolves the stack, adds model adapters whose dependencies the stack meets (skipped ones are reported), adds prompt-variant overlays, checks that every flag is read by some patch in the stack, and renders every file and the process environment. `Runner.run(spec)` then:

1. checks the model endpoint answers;
2. builds the tree (cached by key) and its virtualenv;
3. stages the task data;
4. writes the files and `receipt_pre.json`;
5. runs upstream with a clean environment (every inherited `ALE_*` removed);
6. stops the kept sandbox container;
7. writes `receipt.json`.

Dry runs stop after `plan`.

## Patches and stacks

Each `patch.diff` is written against the tree its predecessors in the stack produce. Stacks share prefixes:
- `full` extends `P`, which extends `U`;
- candidates extend `full`;
- the grader stack extends `full` with one patch per task.

When the same change must be applied on stacks with different surrounding code (a model adapter in both arms, or the summary guard under its earlier flag name), the patch carries one diff per lineage (`diffs: {U: ..., full_p4b: ...}`), and `Stack.diff()` picks the most specific one.

Every stack applies in order to a fresh upstream checkout (`ale-amend build <stack> --check`, and `tests/test_stacks_apply.py`). The stacks used in the reported runs reproduce the 17 recorded run trees file for file. The only differences are these:
- nine comment lines in six patches were reworded to remove internal references;
- the task file P60 protects is absent from the recorded diffs, which excluded `tasks/`.
