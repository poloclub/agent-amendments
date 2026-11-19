# Install

Everything installs with [uv](https://docs.astral.sh/uv/). Python 3.12 is used throughout, the version upstream requires.

## 1. Get the code

There are two ways to get the repository.

From git (public release), with the upstream submodule:

```bash
git clone --recursive <repository URL> ale-amend
```

From a ZIP (review mirror): unpack it, then fetch upstream at the pinned commit. The ZIP carries no submodule contents.

```bash
cd ale-amend && uv run ale-amend setup
```

Either way the upstream checkout ends up at `third_party/agents-last-exam`, at commit `2e91edd3cd26baa35a38127c90c8e5241dfbe62f`. Set `ALE_AMEND_UPSTREAM` to use a checkout somewhere else.

## 2. This package

```bash
uv sync --extra dev
```

```bash
uv run pytest
```

The extras are `analysis` (pandas/pyarrow, for your own notebooks) and `hf` (`huggingface_hub`, for checkpoint and data downloads).

vLLM is kept out of this environment because of its size and its CUDA coupling. Serve models from a separate environment; one recorded host used vLLM 0.31.0:

```bash
uv venv .venv-vllm && uv pip install --python .venv-vllm/bin/python vllm==0.31.0
```

## 3. A runnable tree

Trees are built on demand by `ale-amend run`. To build one ahead of time, together with its own virtualenv (from upstream's `uv.lock`):

```bash
uv run ale-amend build full --env
```

To check only that every patch of a stack applies, in order, to a scratch copy:

```bash
uv run ale-amend build full --check
```

## 4. Task data

Upstream reads `local:<root>/<domain>/<task>/<variant>/{input,software,reference}`. The default source is the pinned v1.1 Hugging Face repos (`conf/data/hf_pinned.yaml`):

| Repo | Revision |
|---|---|
| `agents-last-exam/agents-last-exam-data` | `e9a2674a62f7d8069f136e642c10e8d8e9979dbf` |
| `agents-last-exam/agents-last-exam-reference` | `e6a990308d79da249d596871c2cc9a40396e4e22` |

Both repos are access-gated on Hugging Face. Log in with `hf auth login` after access is granted. Then download them once:

```bash
uv run ale-amend data fetch
```

Each run then hard-links only its own task into the data root. Set `ALE_TASK_DATA` (the staged root) and `ALE_TASK_SNAPSHOT` (the download dir) to move them. The official archive works too (`data=archive`, sha256-checked; see `conf/data/archive.yaml`).

## 5. Sandbox image

Runs use upstream's Docker provider with `agentslastexam/ale-ubuntu22-docker:v1.1`. The digest is pinned in `conf/sandbox/docker.yaml` and recorded in every receipt. Eight scope tasks need QEMU/KVM instead (`conf/task_set/qemu8.yaml`), and the Docker sandbox skips them.
