# Models and checkpoints

Each model is one file in `conf/model/` with:
- `checkpoint`: source, repo and revision;
- the serve command arguments, exactly as recorded;
- the settings the harness sends;
- optional model-access `adapters` and their `env` flags.

| Config | Model | Weights | Revision / pin | Serving |
|---|---|---|---|---|
| `qwen3_8_27b_fp8` | Qwen3.8-27B, FP8 | Hugging Face FP8 snapshot, served as `Qwen3.8-27B` | `017b9c7af6b5689d5dd426a76e0bc077eb5ca20a` + sha256 of all 66 weight shards (`conf/model/manifests/qwen3_8_27b_fp8.sha256`) | vLLM, 131,072 context, `qwen3_xml` tool parser, `qwen3` reasoning parser |
| `devstral_small_2_24b` | Devstral Small 2 24B | `mistralai/Devstral-Small-2-24B-Instruct-2512` | `55c5b41e98c2dbd21b0c8afffc540dcfc9eb5128` (+ weight manifest) | vLLM, mistral tokenizer/config/load formats |
| `minimax_m3_1_flash` | MiniMax-M3.1-Flash | `MiniMaxAI/MiniMax-M3.1-Flash` | `ce7f4df87d2e05262f5775f373dac4772f134041` | digest-pinned vLLM image, tensor-parallel 4 |
| `gemma4_31b` | Gemma 4 31B (dense), bf16 | Hugging Face snapshot | `fe7afdce63e4e0a8f060e1f30ed6082cc99ec2c7` | vLLM, 65,536 context, `gemma4` parsers |
| `gemma4_26b_a4b` | Gemma 4 26B-A4B (MoE), bf16 | Hugging Face snapshot | `8c3be456947020ed8829eaa9687ff9aa7d355fd2` | vLLM, 65,536 context, `gemma4` parsers |
| `gpt55_api` | GPT-5.5 | hosted API | — | local capture proxy injects the key |
| `gpt61_terra` | GPT-6.1 Terra | hosted API | — | Responses adapters in both arms |

All locally served models ran with thinking level `high` for the main loop, the GUI subagent and vision, as their configs set. Gemma and MiniMax also sent temperature 1.0 and top_p 0.95.

The receipts recorded the Qwen and Gemma snapshots by revision only. Before `ale-amend model download`, set `checkpoint.repo_id` to the Hugging Face repository that carries that revision. For Qwen, `ale-amend model verify` then compares every downloaded shard with the manifest.

## Download, verify, serve

```bash
uv run ale-amend model download devstral_small_2_24b --dest models/devstral_small_2_24b
```

```bash
uv run ale-amend model verify devstral_small_2_24b --dest models/devstral_small_2_24b
```

```bash
uv run ale-amend model serve-line devstral_small_2_24b --dest models/devstral_small_2_24b
```

`serve-line` prints the full `vllm serve` command (or `docker run` for MiniMax, with `MM_IMAGE` set to the pinned image). You start the server on the GPU you choose; the runner connects to it.

## The P12 proxy

The locally served models in the reported runs were reached through a pass-through logging proxy. It has a 4000 s upstream timeout (above P11's 3600 s client timeout), logs every error, and sends each request once. The model configs point the harness at `proxy_port`:

```bash
uv run ale-amend proxy --upstream http://127.0.0.1:18101 --port 18103 --capture runs/capture.jsonl
```

Several servers on one host follow the pattern `18<slot>01` (server) and `18<slot>03` (proxy). Override per run with `model.port=18201 model.proxy_port=18203`.

## Seeds

For locally served models the run seed goes per request (`extra_generation_kwargs.seed`). The server itself always runs with `--seed 1`. Hosted APIs take no seed.

## Hosted APIs

Keys come from the environment. For GPT-5.5 and Terra the harness talks to a local capture proxy on `proxy_port`, which adds the key. The Codex harness reads `OPENAI_API_KEY` itself. Terra needs the Responses API, so its two adapters (`RESP`, `RESP2`) are added to the tree in **both** arms. `ALE_G61_RESPONSES=1` is set in both. Both arms carry them, so the comparison is unaffected.
