# Running on GPU hosts

The runner is host-agnostic: everything it needs is in the config and the environment. A typical host session looks like this:

1. Clone with submodules and `uv sync`; build the trees you need (`ale-amend build full --env`).
2. Stage task data once (`ale-amend data fetch`) on local disk; set `ALE_TASK_DATA` / `ALE_TASK_SNAPSHOT`.
3. Serve each model on its GPU and start its P12 proxy (`ale-amend model serve-line`, `ale-amend proxy`). Pick GPUs by UUID with `CUDA_DEVICE_ORDER=PCI_BUS_ID`; one model server per GPU slot.
4. Dry-run the exact study command and read the plan:

   ```bash
   uv run ale-amend run +experiment=main_study model=qwen3_8_27b_fp8 dry_run=true
   ```

5. Launch the same command without `dry_run`. Use one Hydra job per GPU slot (e.g. `model.port=18201 model.proxy_port=18203 seed=2`), each in its own terminal multiplexer window.
6. Collect: `ale-amend signals roots=[runs/main_study]`, then `ale-amend results roots=[runs/main_study]`.

## Rules the reported runs followed

- A fresh container per run (upstream `cleanup_mode: keep`; the runner stops the kept container after gathering).
- Task files, prompts, tools and graders stay as upstream ships them; the reference is staged after the agent stops.
- A run's flags come only from its arm, model and ablation; the runner clears every inherited `ALE_*` variable first.
- Every receipt records the tree key (a hash of the upstream commit and each applied diff), so two runs on the same stack are comparable by one value.

## Validating a new host

Before the first real run on a new host, check in this order. Each step must pass before the next.

```bash
uv run pytest
```

```bash
uv run ale-amend build full --check
```

```bash
uv run ale-amend run arm=full task=health_medicine/nhanes_confounder_sensitivity_analysis dry_run=true
```

Then run one short task in both arms (seed 1) and compare `flags.txt` and `receipt_pre.json` with the dry run.
