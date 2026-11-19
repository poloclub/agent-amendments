# The main study

**Design.** Unpatched (`arm=U`) against patched (`arm=full`, P+CL+B) on every in-scope v1.1 task, with literal seeds 1, 2 and 3. The scope is 79 tasks: Linux, no LLM judge, `conf/task_set/scope79.yaml`. Each (arm, seed) is a Hydra job, and each job runs every task.

```bash
uv run ale-amend run +experiment=main_study model=qwen3_8_27b_fp8
```

To see all runs first:

```bash
uv run ale-amend run +experiment=main_study model=qwen3_8_27b_fp8 dry_run=true
```

## The arms

| Arm | Stack | Flags | What it is |
|---|---|---|---|
| `U` | `U` | none | upstream + routing fix (+ P60 grading safety) |
| `U_p11` | `U_p11` | P11 | the unpatched arm as recorded on QEMU |
| `P` | `P` | P2-P12 | harness patches |
| `CL` | `full` | P + CL1, CL1b, CL3, CL4 | + contract layer |
| `full` | `full` | CL + B1, B2 | **P+CL+B**, the patched arm (P14, B3 and repair off) |
| `full_p4b` | `full_p4b` | full + P4b | patched arm for hosted APIs |
| `full_p14` | `full` | full + summary guard | candidate |
| `newarm` | `newarm` | full + P15, P19, P20, CL7 | candidate |
| `p14` | `p14` | P + P13, P14 | harness patches with VM recovery and summary guard |
| `full_b3`, `repair` | `full` | + B3 (and repair mode) | checker-agent candidates |
| `netoff` | `netoff` | full + P17, P17b | network-off tasks |

The flag sets are the recorded ones; `tests/test_configs.py` pins them. Arms build on each other through Hydra defaults (`conf/arm/full.yaml` starts from `CL`, which starts from `P`), so each file shows only what it adds.

## Restarting and resuming

A run that wrote `receipt.json` is skipped when the same command is launched again (`skip_completed=true`). A failed run keeps its directory; to rerun it, delete that directory. The result rules then use the later valid run ([results.md](../analysis/results.md)).

## QEMU tasks

Eight scope tasks are outside upstream's Docker profile (nested containers, systemd, Apptainer). The Docker sandbox skips them. Run them on a KVM host:

```bash
uv run ale-amend run +experiment=qemu_tasks model=qwen3_8_27b_fp8
```

The QEMU sandbox adds the Q1 reference-staging fix in every arm. The recorded unpatched QEMU arm ran with only the P11 client timeout on (`arm=U_p11`), so the experiment compares `U_p11` with `full`. No frozen launcher was preserved for the QEMU P+CL+B arm; the experiment uses the Docker P+CL+B flag set with Q1 added.

## Wall clock and the contract layer

`wall_time_s=7200`. The contract layer's time checks read the same value (`ALE_CL_WALL_S`), and the runner refuses a run where the two differ.
