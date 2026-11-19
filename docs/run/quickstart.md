# Quick start

## See what a run would do (no GPU, no data)

```bash
uv run ale-amend run arm=full task=health_medicine/nhanes_confounder_sensitivity_analysis dry_run=true
```

The output shows:
- the stack and every patch in it;
- the exact `ALE_*` flags, which are the recorded P+CL+B set;
- the upstream command;
- the four rendered files: `agent.yaml`, the environment yaml, the task list and the experiment yaml.

Compare with the unpatched arm:

```bash
uv run ale-amend run arm=U task=health_medicine/nhanes_confounder_sensitivity_analysis dry_run=true
```

## Run one task for real

1. Serve the model and the P12 proxy ([models.md](models.md)):

   ```bash
   uv run ale-amend model serve-line qwen3_8_27b_fp8 --dest models/qwen3_8_27b_fp8
   ```

   ```bash
   uv run ale-amend proxy --upstream http://127.0.0.1:18101 --port 18103 --capture runs/proxy_capture.jsonl
   ```

2. Run:

   ```bash
   uv run ale-amend run arm=full task=health_medicine/nhanes_confounder_sensitivity_analysis seed=1
   ```

The run directory is `runs/adhoc/full/official/qwen3_8_27b_fp8/s1/<task>/`. It holds:
- `receipt_pre.json`: tree receipt, flags, model provenance, data pins, task revision and seed;
- `flags.txt`, `agent.yaml` and `exp.yaml`;
- `harness.log`;
- upstream's `ale-logs/`;
- `receipt.json`: status and score.

## Then

- Signals for that run: `uv run ale-amend signals roots=[runs/adhoc]`
- A paired table once both arms exist: `uv run ale-amend results roots=[runs/adhoc]`
