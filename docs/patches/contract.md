# Contract layer (CL)

Restates the task's own output contract to the agent when the harness would otherwise lose it (compaction) or end the run before it is met (DONE, deadline). Evidence is the public prompt and the VM file system only.

| Id | Status | Category | Flags | Title |
|---|---|---|---|---|
| [CL1](../../patches/contract/compaction/CL1-task-reattach/patch.yaml) | adopted | compaction | `ALE_CL1` | Re-attach the task prompt after every compaction |
| [CL1b](../../patches/contract/compaction/CL1b-spec-reattach/patch.yaml) | adopted | compaction | `ALE_CL1B` | Also re-attach the public spec files the prompt names |
| [CL3](../../patches/contract/completion/CL3-done-gate/patch.yaml) | adopted | completion | `ALE_CL3`<br>`ALE_CL_WALL_S` | Bounded DONE gate over the prompt's named outputs |
| [CL7](../../patches/contract/completion/CL7-rerun-stated-check/patch.yaml) | experimental | completion | `ALE_CL7`<br>`ALE_CL7_BUDGET_S`<br>`ALE_CL7_CASE_S`<br>`ALE_CL7_FOLDS`<br>`ALE_CL7_TMP` | Rerun the evaluator command the task states, and flag stale checks |
| [CL4](../../patches/contract/deadline/CL4-time-checks/patch.yaml) | adopted | deadline | `ALE_CL4`<br>`ALE_CL4_EVERY_S` | Time checks every 15 minutes |

## CL1: Re-attach the task prompt after every compaction

*adopted; introduced 2026-11-02; contract/compaction*

**Defect.** An empty or lossy compaction summary erases the output paths and rules the prompt stated.

**Fix.** The post-compaction context refresh re-attaches the original task prompt verbatim as `TASK.md`.

**Flags.** `ALE_CL1`: 1 = on

## CL1b: Also re-attach the public spec files the prompt names

*adopted; introduced 2026-11-04; contract/compaction*

**Defect.** Prompts often delegate the output contract to a spec file (e.g. `problem_spec.md`) that compaction drops as well.

**Fix.** Re-attach up to six public spec/contract files named in the prompt, each capped at a 12 KB prefix with a truncation note.

**Flags.** `ALE_CL1B`: 1 = on

**Depends on.** CL1, CL3

## CL3: Bounded DONE gate over the prompt's named outputs

*adopted; introduced 2026-11-04; contract/completion*

**Defect.** Runs ended with DONE while outputs the prompt names were missing, empty, malformed, or broke a format rule the prompt itself states.

**Fix.** At DONE, check each required output path the prompt names (exists, non-empty, JSON parses, stated CSV columns and JSON keys). A failure keeps the run going with one message naming the path, quoting the prompt line and listing what exists; after two rejections the next DONE is accepted. Evidence is the public prompt and the VM file system only.

**Flags.** `ALE_CL3`: 1 = on; `ALE_CL_WALL_S`: wall budget in seconds (time checks and messages)

## CL7: Rerun the evaluator command the task states, and flag stale checks

*experimental; introduced 2026-11-07; contract/completion*

**Defect.** Agents ran the task's own public check early, then changed their code and never re-ran it.

**Fix.** After the named outputs pass, re-run the entry command the task's public text states (bounded, until it passes or hits its cap); at the time checks, add a notice when the last run of that command is older than the agent's latest code change.

**Flags.** `ALE_CL7`: 1 = on; `ALE_CL7_BUDGET_S`: time budget; `ALE_CL7_CASE_S`: per-case budget; `ALE_CL7_FOLDS`: folds; `ALE_CL7_TMP`: scratch dir

**Depends on.** CL3, CL4, CL1b

## CL4: Time checks every 15 minutes

*adopted; introduced 2026-11-04; contract/deadline*

**Defect.** Runs reached the wall with required outputs never written although the work to produce them existed.

**Fix.** Every 15 minutes of the wall budget, if required outputs are missing or failing, list them and ask the agent to write them from its existing work, with values it computed; each check reports what changed since the previous one. The recorded runs checked at 75% and 90% of the wall budget (ALE_CL4_EVERY_S=0).

**Flags.** `ALE_CL4`: 1 = on; `ALE_CL4_EVERY_S`: seconds between time checks (default 900); 0 = the recorded checks at 75% and 90% of the wall clock

**Depends on.** CL3
