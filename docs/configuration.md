# Configuration

All run settings are Hydra configs under `conf/`. A run uses exactly its composed config, and `receipt_pre.json` records it.

| Group | Files | Selects |
|---|---|---|
| `arm` | `U`, `U_p11`, `P`, `CL`, `full`, `full_p4b`, `full_p14`, `full_b3`, `repair`, `p14`, `newarm`, `netoff` | stack + exact `ALE_*` flag set |
| `model` | `qwen3_8_27b_fp8`, `gemma4_31b`, `gemma4_26b_a4b`, `minimax_m3_1_flash`, `devstral_small_2_24b`, `gpt55_api`, `gpt61_terra` | endpoint class (`_target_`), checkpoint, serve args, harness settings, adapters |
| `harness` | `ale_claw`, `codex` | agent harness and its shared settings |
| `sandbox` | `docker`, `qemu` | upstream provider, image pin, excluded tasks, sandbox adapters (Q1 on QEMU) |
| `task_set` | `scope79`, `docker71`, `qemu8` | task list (with task numbers) |
| `data` | `hf_pinned`, `archive` | task-data source and pins |
| `prompt` | `official`, `gpv1` … `gpv4` | prompt variant overlays |
| `ablate` | one file per switch-off | flags only (`+ablate=<name>`) |
| `experiment` | `main_study`, `hosted_api`, `model_sweep`, `ladder`, `leave_one_out`, `family_ablation`, `candidates`, `prompt_variants`, `network_off`, `qemu_tasks` | a full sweep (`+experiment=<name>`) |
| `grader` | `original`, `patched` | grader stacks for `ale-amend regrade` |
| `signals` | `default`, `compaction_only` | extractor lists for `ale-amend signals` |
| `results` | `default`, `hosted_api`, `three_seed` | pairing and verdict rules for `ale-amend results` |

## Patterns

**Inspect the composed config** without running anything:

```bash
uv run ale-amend run arm=full_p4b model=gpt61_terra task=x --cfg job
```

**Sweep from the command line** (Hydra multirun):

```bash
uv run ale-amend run -m arm=U,full seed=1,2,3 model=gemma4_31b task=all
```

**Compose an arm from another.** `conf/arm/full.yaml` starts with `defaults: [CL, _self_]` and adds only B1/B2. New arms should follow the same pattern.

**Override one flag for a one-off** (it must still be a flag the stack reads):

```bash
uv run ale-amend run arm=full +arm.env.ALE_P13=1 task=x dry_run=true
```

**Point at other locations** with environment variables:
- `ALE_AMEND_UPSTREAM`: the upstream checkout;
- `ALE_AMEND_BUILD`: trees;
- `ALE_AMEND_RUNS`: run directories;
- `ALE_TASK_DATA` / `ALE_TASK_SNAPSHOT`: task data.

## Run directories

`runs/<study>/<arm variant>/<prompt>/<model>/s<seed>/<domain>__<task>/`. Sweeps put Hydra's own record of the composed config in `.hydra/` next to them.
