# Ablations

Every patch in a stack is off unless its flag is set, and an ablation switches flags off. Ablations are files in `conf/ablate/`, added with `+ablate=<name>`.

| Experiment | Cells | Command |
|---|---|---|
| Leave one out | P+CL+B minus each adopted patch (+ reference cell) | `uv run ale-amend run +experiment=leave_one_out model=qwen3_8_27b_fp8` |
| Family out | P+CL+B minus P, minus CL, minus B | `uv run ale-amend run +experiment=family_ablation model=qwen3_8_27b_fp8` |
| Ladder | U → P → CL → P+CL+B | `uv run ale-amend run +experiment=ladder model=qwen3_8_27b_fp8` |
| Candidates | P+CL+B vs +P14, P4b, NewArm, B3 | `uv run ale-amend run +experiment=candidates model=qwen3_8_27b_fp8` |

A single cell:

```bash
uv run ale-amend run arm=full +ablate=CL1 task=health_medicine/nhanes_confounder_sensitivity_analysis
```

Ablated runs land in `runs/<study>/<arm>-no<patch>/...`.

## Mechanisms shared between patches

Two checker features switch on the contract-layer mechanism they ride on:
- **B1** (`ALE_CL4B`) also enables the CL4 time checks;
- **B2** (`ALE_CL3B`) also enables the CL3 DONE gate.

So `+ablate=CL4` with B1 still on leaves the time checks running (keep-best messages only), and `+ablate=CL3` with B2 on leaves the gate running. Use `CL4_checks` or `CL3_gate` to remove the mechanism itself.

Similarly, `+ablate=P3` leaves P2 stripping `reasoning_effort` on its own, without the capability map.

## The recorded CL4 schedule

The arms run the CL4 time checks every 15 minutes. The runs reported in the paper checked at 75% and 90% of the wall clock (90 and 108 minutes of a 2-hour run). To reproduce those runs exactly, add `+ablate=CL4_recorded`, which sets `ALE_CL4_EVERY_S=0`:

```bash
uv run ale-amend run +experiment=main_study_qwen +ablate=CL4_recorded
```

## Writing a new ablation

```yaml
# conf/ablate/my_cell.yaml
# @package _global_
arm:
  variant: ${arm.name}-nomycell
  env:
    ALE_SOMETHING: "0"
```

The runner refuses any flag that no patch in the stack reads.
