# The main study

**Design.** Unpatched (`arm=U`) against patched (`arm=full`, P+CL+B) on the same tasks and seeds. The paper's numbers use the 71 tasks of `conf/task_set/docker71.yaml`: the 86 Linux tasks of ALE v1.1, less 7 that need an LLM judge and 8 that run only in a nested virtual machine. Those 8 ran separately on QEMU/KVM (`conf/task_set/qemu8.yaml`) and are outside the paper's numbers. `scope79.yaml` holds both sets. Each (arm, seed) is a Hydra job, and each job runs every task.

Seeds follow the paper: up to five for Qwen3.8 and up to three for the other models.

```bash
uv run ale-amend run +experiment=main_study model=gemma4_31b
```

Qwen3.8, with seeds 1–5:

```bash
uv run ale-amend run +experiment=main_study_qwen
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

The flag sets are the recorded ones, and `tests/test_configs.py` pins them. The paper's patched configuration is `full` (`full_p4b` for the hosted APIs). It carries every harness, contract-layer and checker repair the paper evaluates in the main comparison. P14 (A6), P15 (E2), P17 with P17b, P17f and P17x (E1, E3, S3), and P20 (A3) ran as separate arms on top of it: `full_p14`, `newarm` and `netoff`. [AmendMap rows](../patches/amendmap.md) shows which arm holds each repair.

Arms build on each other through Hydra defaults (`conf/arm/full.yaml` starts from `CL`, which starts from `P`), so each file shows only what it adds.

## Restarting and resuming

A run that wrote `receipt.json` is skipped when the same command is launched again (`skip_completed=true`). A failed run keeps its directory; to rerun it, delete that directory. The result rules then use the later valid run ([results.md](../analysis/results.md)).

## QEMU tasks

Eight scope tasks are outside upstream's Docker profile (nested containers, systemd, Apptainer). The Docker sandbox skips them. Run them on a KVM host:

```bash
uv run ale-amend run +experiment=qemu_tasks model=qwen3_8_27b_fp8
```

The QEMU sandbox adds the Q1 reference-staging fix in every arm. The recorded unpatched QEMU arm ran with only the P11 client timeout on (`arm=U_p11`), so the experiment compares `U_p11` with `full`. No frozen launcher was preserved for the QEMU P+CL+B arm; the experiment uses the Docker P+CL+B flag set with Q1 added.

## Wall clock and the contract layer

Every run uses `wall_time_s=7200`, a 2-hour limit. The value goes into the upstream experiment yaml, where it overrides each task card's own `vm.timeout`. Six scope task cards allow more: #24 and #136 (4 h), #51 and #80 (5 h), and #74 and #131 (8 h). Of these, #80 is a QEMU task. The recorded runs of these tasks also ended at about 2 hours (at most 7,245 s), so they ran under the same 2-hour limit as the rest, and the configs reproduce that.

The contract layer's time checks read the same value (`ALE_CL_WALL_S`), and the runner refuses a run where the two differ. CL4 checks every 15 minutes, at 15, 30, … 105 minutes. The runs reported in the paper checked at 90 and 108 minutes (75% and 90%); add `+ablate=CL4_recorded` to reproduce them exactly ([ablations](ablations.md)).
