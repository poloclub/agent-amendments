# Harness patches (P)

Defects of the harness, transport and sandbox that change what an agent can do or whether a run can be graded. Each is gated by its own flag.

| Id | Status | Category | Flags | Title |
|---|---|---|---|---|
| [P14](../../patches/harness/context/P14-compaction-summary-guard/patch.yaml) | experimental | context | `ALE_P14`<br>`ALE_P13` | Compaction summaries: thinking off, empty reply is a failure |
| [P20](../../patches/harness/context/P20-overflow-breaker/patch.yaml) | experimental | context | `ALE_P20` | Reactive compaction that converges under the real window |
| [P21](../../patches/harness/context/P21-tool-call-renormalize/patch.yaml) | experimental | context | `ALE_P21` | Keep preserved tool calls structured after compaction |
| [P17](../../patches/harness/environment/P17-network-off/patch.yaml) | experimental | environment | `ALE_P17` | Enforce the task card's vm.network.mode: off |
| [P17b](../../patches/harness/environment/P17b-network-off-presync/patch.yaml) | experimental | environment | `ALE_P17_PRESYNC` | Network off: pre-sync the task runtime from its uv.lock, then cut |
| [P17f](../../patches/harness/environment/P17f-network-off-force/patch.yaml) | experimental | environment | `ALE_P17_FORCE_OFF` | Network off for listed tasks that declare no mode |
| [P17x](../../patches/harness/environment/P17x-network-off-extra/patch.yaml) | experimental | environment | `ALE_P17_EXTRA` | Network off: install exact extra pins before the cut |
| [P19](../../patches/harness/environment/P19-octave-qt-offscreen/patch.yaml) | experimental | environment | `ALE_P19`<br>`ALE_P19_PREV_QT_QPA_PLATFORM` | Octave Qt dialogs render offscreen |
| [P5b](../../patches/harness/environment/P5b-uv-wrapper/patch.yaml) | adopted | environment | `ALE_P5B`<br>`ALE_P5_VM_PREP` | uv wrapper keeps project environments and caches under output/ |
| [Q1](../../patches/harness/environment/Q1-qemu-reference-staging/patch.yaml) | infrastructure | environment | `ALE_Q1`<br>`ALE_Q1_REFERENCE_ROOT` | QEMU guests: stage the plaintext reference after the agent stops |
| [RESP](../../patches/harness/model_access/RESP-responses-adapter/patch.yaml) | infrastructure | model_access | `ALE_G61_RESPONSES` | Responses-API adapter for models without chat-completions support |
| [RESP2](../../patches/harness/model_access/RESP2-responses-adapter-fixes/patch.yaml) | infrastructure | model_access | — | Responses adapter: window pin, argument size, helper headroom, timeouts |
| [P11](../../patches/harness/model_server/P11-llm-timeout/patch.yaml) | adopted | model_server | `ALE_P11`<br>`ALE_P11_LLM_TIMEOUT_S` | 3600 s LLM client timeout |
| [P2](../../patches/harness/model_server/P2-helper-thinking-strip/patch.yaml) | adopted | model_server | `ALE_P2` | Strip reasoning_effort on helper calls to OpenAI-compatible servers |
| [P3](../../patches/harness/model_server/P3-capability-preflight/patch.yaml) | adopted | model_server | `ALE_P3_STRAP`<br>`ALE_STRAP_CAPS` | Model-server capability probe before the VM boots |
| [P3m](../../patches/harness/model_server/P3m-probe-mistral-templates/patch.yaml) | infrastructure | model_server | — | Capability probe: chat_template_kwargs only for Qwen templates |
| [P6](../../patches/harness/model_server/P6-set-thinking-level/patch.yaml) | experimental | model_server | `ALE_P6` | set_thinking_level tool (ported, off) |
| [P10](../../patches/harness/process/P10-oom-protect-server/patch.yaml) | adopted | process | `ALE_P10` | Keep the computer-server out of the OOM killer's reach |
| [P13](../../patches/harness/process/P13-vm-recovery/patch.yaml) | experimental | process | `ALE_P13` | Recover a wedged VM, then retry gather/stage once |
| [P15](../../patches/harness/process/P15-freeze-at-wall/patch.yaml) | experimental | process | `ALE_P15` | Freeze agent processes at the wall before gather/eval |
| [P7](../../patches/harness/process/P7-exact-done/patch.yaml) | adopted | process | `ALE_P7` | Only an exact DONE line ends the run |
| [R](../../patches/harness/routing/R-openai-routing/patch.yaml) | adopted | routing | — | Route local OpenAI-compatible models to the unified loop |
| [P60](../../patches/harness/security/P60-host-exec-pin/patch.yaml) | adopted | security | — | Load host-side grading code from the pristine task copy |
| [P12](../../patches/harness/transport/P12-proxy-timeout/patch.yaml) | infrastructure | transport | `ALE_P12` | Logging proxy: 4000 s upstream timeout, errors logged, single delivery |
| [P4](../../patches/harness/transport/P4-exec-timeout/patch.yaml) | adopted | transport | `ALE_P4` | Exec honours the requested timeout; one REST post, no re-send |
| [P4b](../../patches/harness/transport/P4b-exec-return-control/patch.yaml) | adopted | transport | `ALE_P4B` | Exec returns control at 300 s while the command keeps running |
| [P8](../../patches/harness/transport/P8-session-shim/patch.yaml) | adopted | transport | `ALE_P8` | Session shim: run_command(timeout=...) with .returncode |
| [P9](../../patches/harness/transport/P9-single-shot-evaluate/patch.yaml) | adopted | transport | `ALE_P9`<br>`ALE_P9_DEFAULT_TIMEOUT_S` | Setup/evaluate transport: one REST post per command |

## P14: Compaction summaries: thinking off, empty reply is a failure

*experimental; introduced 2026-11-05; harness/context*

**Defect.** Compaction summaries came back empty (497 of 611 calls) because the summarizer inherited the main thinking level with `max_tokens=2048` and spent the budget thinking; an empty reply was accepted as "No prior history.", which dropped the task prompt.

**Fix.** Compaction thinking defaults to off unless configured; an empty summary is a failed attempt (retry, then the tier fallback); a truncated summary is logged.

**Evidence.** In the full stack the same code is gated by ALE_P13 (its first name); every P+CL+B launcher set ALE_P13=0.

**Flags.** `ALE_P14`: 1 = on (p14 stack); `ALE_P13`: 1 = on (full stack, earlier flag name)

## P20: Reactive compaction that converges under the real window

*experimental; introduced 2026-11-07; harness/context*

**Defect.** After an API length rejection, reactive compaction cannot get under the real 131,072-token window and loops to the wall (up to 1,396 rejections): chars/4 undercounts numeric output, preserved turns never shrink, and the compaction cap is effectively unbounded. Seen in unpatched runs too.

**Fix.** Inactive until a rejection. Then: calibrate the window from the error, preserve one turn, halve per further rejection, shorten the largest kept tool outputs (saving each original in the VM with exact recovery commands), and stop after four rejections in a row.

**Evidence.** Offline replay: all 8 looping runs fit at level 1.

**Flags.** `ALE_P20`: 1 = on

## P21: Keep preserved tool calls structured after compaction

*experimental; introduced 2026-11-08; harness/context*

**Defect.** The first request after an in-place compaction serializes preserved tool calls and results as text, so the model copies the text form and its next calls never run (135 such turns, all the first turn after a compaction).

**Fix.** Re-normalize `tool_use` blocks to function calls and user messages holding only tool results to tool messages.

**Evidence.** Offline: every compaction's first request rebuilt; text calls become structured.

**Flags.** `ALE_P21`: 1 = on

## P17: Enforce the task card's vm.network.mode: off

*experimental; introduced 2026-11-06; harness/environment*

**Defect.** Four task cards declare `vm.network.mode: off`, but the loader never reads the field, so every sandbox had open internet; agents downloaded reference labels and annotations.

**Fix.** Carry the field through the loader and sandbox spec; attach the container to an isolated bridge (masquerade, no inter-container traffic) while published ports stay on 127.0.0.1. Enforcement sits outside the VM because the agent has passwordless sudo.

**Flags.** `ALE_P17`: 1 = on

## P17b: Network off: pre-sync the task runtime from its uv.lock, then cut

*experimental; introduced 2026-11-07; harness/environment*

**Defect.** Under P17 a task that ships its runtime only as `pyproject.toml` + `uv.lock` (and tells the agent to `uv sync`) cannot be installed offline.

**Fix.** Before the agent phase, connect a temporary bridge, run `uv sync --frozen` for each staged lock through the agent's own uv wrapper, then disconnect and verify the cut. Failure fails the run.

**Flags.** `ALE_P17_PRESYNC`: 1 = on (with ALE_P17)

**Depends on.** P17, P5b

## P17f: Network off for listed tasks that declare no mode

*experimental; introduced 2026-11-10; harness/environment*

**Defect.** A task that declares no network mode let an agent fetch a tutorial's reference outputs before computing.

**Fix.** For listed tasks whose card declares no mode, set network mode off so P17 (and P17b) apply; declared modes are kept.

**Flags.** `ALE_P17_FORCE_OFF`: comma-separated task paths

**Depends on.** P17

## P17x: Network off: install exact extra pins before the cut

*experimental; introduced 2026-11-07; harness/environment*

**Defect.** A task's own helper imports a binding at module level that the image lacks, and the task ships no lock.

**Fix.** While the P17b bridge is up, install only the listed exact pins into the VM user's site for system python3; the added files are recorded.

**Flags.** `ALE_P17_EXTRA`: JSON map task -> exact pins

**Depends on.** P17b

## P19: Octave Qt dialogs render offscreen

*experimental; introduced 2026-11-07; harness/environment*

**Defect.** Octave 6.4's Qt dialogs (waitbar, errordlg) abort the process with "stack smashing detected" under the image's DISPLAY=:0, so a prompted matRad launcher dies with no message.

**Fix.** Before the agent phase, give every conda/micromamba env that ships Octave an activation script exporting `QT_QPA_PLATFORM=offscreen` (restored on deactivate).

**Evidence.** Offline: the abort is gone; grader replay unchanged.

**Flags.** `ALE_P19`: 1 = on; `ALE_P19_PREV_QT_QPA_PLATFORM`: internal (restore value)

## P5b: uv wrapper keeps project environments and caches under output/

*adopted; introduced 2026-11-01; harness/environment*

**Defect.** `uv sync --project input/...` writes into the read-only input directory, and exec shells do not persist environment variables.

**Fix.** Install a `uv` wrapper at the same path that defaults `UV_PROJECT_ENVIRONMENT` and `UV_CACHE_DIR` under `output/`. The older P5 cache/PATH steps stay behind `ALE_P5_VM_PREP` (not needed on the v1.1 image).

**Evidence.** Active in every patched arm; no score effect has been shown.

**Flags.** `ALE_P5B`: 1 = on; `ALE_P5_VM_PREP`: 1 = also run the cache/PATH provisioning of P5 (off in every arm)

## Q1: QEMU guests: stage the plaintext reference after the agent stops

*infrastructure; introduced 2026-11-11; harness/environment*

**Defect.** On QEMU guests the reference is staged by decrypting a reference archive inside the guest, which needs the archive password in the run environment and leaves the archive in the guest; without it the reference never arrives and the run cannot be graded.

**Fix.** Before the agent starts, remove the encrypted reference archives from the guest (the agent works without them); after it stops, copy the host's plaintext reference/ into the guest through the QEMU exchange share and verify the guest file list matches the host's. A task without a host reference/ is skipped exactly as on Docker. Sandbox-access fix applied in both arms of a QEMU comparison.

**Evidence.** The guest file list is checked against the host after every copy-in; a mismatch fails the run.

**Flags.** `ALE_Q1`: 1 = on; `ALE_Q1_REFERENCE_ROOT`: host task-data root holding <domain>/<task>/<variant>/reference

## RESP: Responses-API adapter for models without chat-completions support

*infrastructure; introduced 2026-11-17; harness/model_access*

**Defect.** A hosted model that rejects reasoning parameters on chat completions cannot run the main loop or the general subagent.

**Fix.** Route the main loop and the general subagent through `/v1/responses` with the effort level. Applied identically to both arms of the comparison.

**Flags.** `ALE_G61_RESPONSES`: 1 = on

## RESP2: Responses adapter: window pin, argument size, helper headroom, timeouts

*infrastructure; introduced 2026-11-18; harness/model_access*

**Defect.** Using the adapter surfaced: a reported 922K window that made the arms compact at different points; tool-call arguments padded past the API's 1 MB string limit; helper calls whose reasoning consumed the token cap; and client timeouts shorter than upstream's.

**Fix.** Pin a 262,144-token window in both arms; trim only oversized arguments; add reasoning headroom to helper calls; match upstream's timeout and retry only 5xx; resolve a deny-list of hosts to 0.0.0.0 in the container. Applied identically to both arms.

**Depends on.** RESP

## P11: 3600 s LLM client timeout

*adopted; introduced 2026-11-02; harness/model_server*

**Defect.** litellm's OpenAI client inherits the SDK's 600 s request timeout. Long high-effort replies from a local server (30-40K tokens at ~50 tok/s) are abandoned and regenerated, and after three retries the loop dies.

**Fix.** Pass `timeout=3600` to the main-loop completion call when none is set. Prompt, `max_tokens` and retries are unchanged.

**Flags.** `ALE_P11`: 1 = on; `ALE_P11_LLM_TIMEOUT_S`: timeout in seconds (3600)

## P2: Strip reasoning_effort on helper calls to OpenAI-compatible servers

*adopted; introduced 2026-11-01; harness/model_server*

**Defect.** Compaction and memory-flush helper calls send litellm's `reasoning_effort`, which vLLM/litellm reject; the summary call fails and the task prompt is lost from context.

**Fix.** On `openai/` models, drop `reasoning_effort` from helper chat calls (with `drop_params`) unless the P3 capability map translates it.

**Flags.** `ALE_P2`: 1 = on

**Depends on.** P3

## P3: Model-server capability probe before the VM boots

*adopted; introduced 2026-11-01; harness/model_server*

**Defect.** The harness assumes a 200K context window and the provider's thinking vocabulary; against a local server the flush goes over the Responses path with `reasoning.effort` and gets a 400, and nothing checks the server first.

**Fix.** A preflight probes the context window, the accepted thinking values per transport and whether tool calls come back structured; writes `capabilities.json`; maps thinking levels onto what the server accepts; and aborts before any sandbox starts on a mismatch.

**Flags.** `ALE_P3_STRAP`: 1 = on; `ALE_STRAP_CAPS`: path of capabilities.json (set by the runner)

## P3m: Capability probe: chat_template_kwargs only for Qwen templates

*infrastructure; introduced 2026-11-12; harness/model_server*

**Defect.** The P3 tool-protocol probe always sends `chat_template_kwargs={enable_thinking: false}`. vLLM's mistral tokenizer mode returns 400 for any request carrying `chat_template_kwargs`, so every patched run against a Mistral-format server stops in preflight.

**Fix.** Send `chat_template_kwargs` only when the served model id names Qwen. Model-access adapter for Devstral; applied only to stacks that contain P3.

**Depends on.** P3

## P6: set_thinking_level tool (ported, off)

*experimental; introduced 2026-11-01; harness/model_server*

**Defect.** The thinking level is fixed for the whole run.

**Fix.** A `set_thinking_level` tool changes the main-loop level from the next call, mapped through the P3 capability map; every change is logged to the transcript.

**Evidence.** Off in every reported arm; the model never called it when enabled.

**Flags.** `ALE_P6`: 1 = on

**Depends on.** P3

## P10: Keep the computer-server out of the OOM killer's reach

*adopted; introduced 2026-11-02; harness/process*

**Defect.** When the agent's own jobs exhaust container memory, the OOM killer can take the computer-server, the agent loop crashes and the run cannot be graded.

**Fix.** Create the container with `--oom-score-adj -1000` (Docker drops CAP_SYS_RESOURCE, so it must be set at creation) and reset every agent or task command to 0, so agent processes stay the OOM candidates.

**Evidence.** Live test: a memory hog was OOM-killed while the server survived and staging still worked.

**Flags.** `ALE_P10`: 1 = on

**Depends on.** P9

## P13: Recover a wedged VM, then retry gather/stage once

*experimental; introduced 2026-11-03; harness/process*

**Defect.** The agent's leftover processes can exhaust the container's memory after it finishes; the computer-server stops answering, the output pull and reference staging fail, and the run is never evaluated.

**Fix.** Only after the agent has finished, and only when a post-agent step failed and a trivial probe also fails: kill every process that did not exist before the agent started (PID snapshot), wait for memory to drop, confirm the server answers, and retry the failed step once. Writes `p13.json`.

**Evidence.** 17/17 tests; it never fired in recorded runs.

**Flags.** `ALE_P13`: 1 = on (in the p14 stack; in the full stack this flag gates the earlier form of P14)

## P15: Freeze agent processes at the wall before gather/eval

*experimental; introduced 2026-11-06; harness/process*

**Defect.** Agent processes still running at the wall (an in-flight exec or a detached job) keep writing during gather and evaluation, so a transient state gets graded.

**Fix.** Right after the agent stops, a privileged host-side exec stops every VM process not in the pre-agent snapshot, except verified image services and the computer-server; writes a `p15.json` receipt.

**Evidence.** 20/20 live tests; smoke runs passed.

**Flags.** `ALE_P15`: 1 = on

## P7: Only an exact DONE line ends the run

*adopted; introduced 2026-11-01; harness/process*

**Defect.** The completion regex matches text such as "Done in 55s", and a DONE sent in the same turn as tool calls ends the run before those calls take effect.

**Fix.** DONE must be the whole line (optionally `DONE: summary`), and a turn that carries tool calls continues the run.

**Flags.** `ALE_P7`: 1 = on

## R: Route local OpenAI-compatible models to the unified loop

*adopted; introduced 2026-11-01; harness/routing*

**Defect.** The unified agent loop is registered only for `openrouter/.*` model ids, so an `openai/<model>` id served by a local OpenAI-compatible server (vLLM) never reaches it.

**Fix.** Register the loop for `(openrouter|openai)/.*`. This is the only change in the unpatched (U) arm.

**Evidence.** One line; U arm baseline for every model.

## P60: Load host-side grading code from the pristine task copy

*adopted; introduced 2026-11-11; harness/security*

**Defect.** One task's evaluate() runs on the host and loads `input/reference_model/model.py` read back from the VM via `exec_module`; with passwordless sudo in the container, an agent-edited file would run on the run host.

**Fix.** Load the model files from the pristine host staging copy (owner-checked, pinned by sha256); with no host copy, use the VM copy only if it matches the pin, otherwise fail evaluation. Applied in every arm.

**Evidence.** 8/8 tests; recorded scores unchanged on regression replays.

## P12: Logging proxy: 4000 s upstream timeout, errors logged, single delivery

*infrastructure; introduced 2026-11-02; harness/transport*

**Defect.** The logging proxy in front of the model server capped upstream calls at 1800 s, shorter than P11's client budget, and dropped upstream exceptions unlogged.

**Fix.** Upstream timeout 4000 s, every error logged with a 504 to the client, no re-send. Runs outside the harness: `ale-amend proxy`.

**Flags.** `ALE_P12`: 1 = marker that traffic goes through the proxy

**Module.** `ale_amend.models.proxy`

## P4: Exec honours the requested timeout; one REST post, no re-send

*adopted; introduced 2026-11-01; harness/transport*

**Defect.** The exec tool clamps timeouts to 300 s, and the computer-server client posts with aiohttp's default 300 s total timeout and then silently re-sends over WebSocket, so a command longer than 300 s is cut off and can run twice.

**Fix.** Raise the clamp to the wall budget and post `run_command` once over REST with timeout + 30 s and no fallback.

**Evidence.** Live check: `sleep 400` with timeout 500 returns rc 0 at 400.1 s; upstream re-started the same command exactly 300 s after the first start.

**Flags.** `ALE_P4`: 1 = on

## P4b: Exec returns control at 300 s while the command keeps running

*adopted; introduced 2026-11-14; harness/transport*

**Defect.** Under P4 a long foreground command holds the agent until it finishes; the agent cannot inspect or stop it, and inherited descriptors keep detached children attached.

**Fix.** Return control at 300 s with the command still running (no re-send), report how to poll it, and close inherited file descriptors. Used as the patched arm for the hosted-API models.

**Flags.** `ALE_P4B`: 1 = on (with ALE_P4)

**Depends on.** P4

## P8: Session shim: run_command(timeout=...) with .returncode

*adopted; introduced 2026-11-01; harness/transport*

**Defect.** Task setup and grading call `session.run_command(cmd, timeout=...)` and read `.returncode`; the installed client rejects `timeout` and returns a dict. v1.1 tasks catch the TypeError and retry without the timeout.

**Fix.** Wrap the session so `run_command` accepts `timeout` and returns an object with `returncode`, `stdout` and `stderr`. On v1.1 this only enforces the timeout.

**Flags.** `ALE_P8`: 1 = on

## P9: Setup/evaluate transport: one REST post per command

*adopted; introduced 2026-11-01; harness/transport*

**Defect.** Setup and evaluate go through the same client: the REST call is cut at 300 s, the WebSocket fallback re-executes the command, and the driver's retries repeat it (six concurrent copies of one evaluation were observed). A detached `nohup ... &` launch also blocks because the child inherits the server's pipe descriptors.

**Fix.** One REST post per command, with the caller's timeout plus a margin, for every caller (setup, evaluate, driver); detached launches use `Popen(close_fds=True, start_new_session=True)`.

**Evidence.** 11/11 unit tests; live launch returns in 0.1 s with exactly one process.

**Flags.** `ALE_P9`: 1 = on; `ALE_P9_DEFAULT_TIMEOUT_S`: default timeout when the caller gives none (3600)

**Depends on.** P8
