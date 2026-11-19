# Checker / second pass (B)

A second look at finished outputs, using only public task text.

| Id | Status | Category | Flags | Title |
|---|---|---|---|---|
| [B3](../../patches/checker/checker_agent/B3-checker-agent/patch.yaml) | experimental | checker_agent | `ALE_CL5` | Fresh-context checker call at DONE |
| [B1](../../patches/checker/keep_best/B1-keep-best/patch.yaml) | adopted | keep_best | `ALE_CL4B` | Keep the best result at the required path |
| [B2](../../patches/checker/public_checker/B2-public-checker/patch.yaml) | adopted | public_checker | `ALE_CL3B` | Point the agent to an unused public checker at DONE |
| [REPAIR](../../patches/checker/repair/REPAIR-repair-mode/patch.yaml) | experimental | repair | `ALE_REPAIR`<br>`ALE_REPAIR_SEED` | Repair mode: checker review of a seeded attempt |

## B3: Fresh-context checker call at DONE

*experimental; introduced 2026-11-04; checker/checker_agent*

**Defect.** Outputs passed the structural gate while missing stated requirements that only a reading of the task text reveals.

**Fix.** Once at DONE, a fresh-context call to the same model (thinking off) sees only the public prompt, spec files and output heads, and returns up to four stated requirements the outputs violate, each with a verbatim quote that must occur in the public text and a suggested check.

**Flags.** `ALE_CL5`: 1 = on (also switches on the CL3 gate and CL1b loading)

**Depends on.** CL3, CL1b

## B1: Keep the best result at the required path

*adopted; introduced 2026-11-04; checker/keep_best*

**Defect.** Late experiments overwrote a required output with a worse or unfinished result just before the wall.

**Fix.** At the time checks, when outputs already exist, ask the agent to make sure each required file holds its best result so far and to keep a copy; the agent decides which result is better.

**Flags.** `ALE_CL4B`: 1 = on (also switches on the CL4 time checks)

**Depends on.** CL4

## B2: Point the agent to an unused public checker at DONE

*adopted; introduced 2026-11-04; checker/public_checker*

**Defect.** Prompts that ship a public evaluator, validator or output contract were often finished without running it.

**Fix.** Once at DONE, if the prompt names such a file and no tool call has used it, point the agent to it.

**Flags.** `ALE_CL3B`: 1 = on (also switches on the CL3 gate)

**Depends on.** CL3

## REPAIR: Repair mode: checker review of a seeded attempt

*experimental; introduced 2026-11-05; checker/repair*

**Defect.** A finished attempt with fixable gaps had to be rerun from scratch.

**Fix.** Seed the previous attempt's outputs into the output root, run the B3 checker once, and start from the original prompt plus one harness message listing the checker's quoted items and what to do.

**Flags.** `ALE_REPAIR`: 1 = on (with ALE_CL5); `ALE_REPAIR_SEED`: frozen output directory to seed

**Depends on.** B3
