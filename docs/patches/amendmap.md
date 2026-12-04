# AmendMap rows and the patches that implement them

The AmendMap (paper Fig. 1, [`docs/images/amendmap.png`](../images/amendmap.png)) names flaws by pipeline stage: S1–S3 for the task specification, E1–E7 for the environment, A1–A9 for the agent and G1–G5 for the grader. The repository names patches by family: harness patches P*, contract-layer patches CL*, checker patches B*, and per-task grader fixes with ids G01–G32 and H01–H50. The two numbering schemes are independent. For example, grader fix G04 (butterfly) belongs to AmendMap row G3.

"Patched arm" below is the arm the paper's main comparison uses: `full` (P+CL+B), or `full_p4b` for the hosted-API models.

| Row | Flaw (tasks) | AmendMap repair | Patch(es) | In the patched arm |
|---|---|---|---|---|
| S1 | Spec and reference conflict (35, 92, 137) | Grade with reference's convention | Applied to #92 as an offline re-render of each submitted geometry at the reference's angle convention, scored with the task's own SSIM and MSE thresholds. The paper describes this repair, and the repository does not include it as a grader patch. | Rescoring only |
| S2 | Requirement underspecified (60, 135) | — | — | — |
| S3 | Task needs network declared off (108) | Pre-sync locked dependencies | [P17b](../../patches/harness/environment/P17b-network-off-presync/patch.yaml), with [P17x](../../patches/harness/environment/P17x-network-off-extra/patch.yaml) for #108's exact pins | Separate `netoff` arm |
| E1 | Open egress without a policy (8, 47, 54, 113, 117, 135, 139) | Force network off | [P17f](../../patches/harness/environment/P17f-network-off-force/patch.yaml), on top of P17 and P17b | Separate `netoff` arm (`ALE_P17_FORCE_OFF`) |
| E2 | Stopping work on time (47, 51, 66, 132) | Freeze agent processes | [P15](../../patches/harness/process/P15-freeze-at-wall/patch.yaml) | Separate `newarm` arm |
| E3 | Network-off rule unenforced (56, 108, 122) | Enforce network off | [P17](../../patches/harness/environment/P17-network-off/patch.yaml) | Separate `netoff` arm |
| E4 | OOM takes down command server (112, 139) | Protect command server | [P10](../../patches/harness/process/P10-oom-protect-server/patch.yaml) | Yes |
| E5 | Client timeout triggers duplicate command (17, 25) | Prevent command resends | [P4](../../patches/harness/transport/P4-exec-timeout/patch.yaml) and [P9](../../patches/harness/transport/P9-single-shot-evaluate/patch.yaml) ([P4b](../../patches/harness/transport/P4b-exec-return-control/patch.yaml) in `full_p4b`) | Yes |
| E6 | Bot checks on allowlisted sites (39) | — | — | — |
| E7 | VM image lacks a required library (103) | Use Python DICOM I/O (trial) | Tested on #103 as a prompt trial that points the agent to Python DICOM I/O. The paper describes this trial, and the repository does not include it. | — |
| A1 | Unwritten outputs (11 tasks) | Periodic output self-checks | [CL4](../../patches/contract/deadline/CL4-time-checks/patch.yaml), with [B1](../../patches/checker/keep_best/B1-keep-best/patch.yaml) at the same checks | Yes |
| A2 | Compaction erases task specification (11 tasks) | Restore task prompt | [CL1](../../patches/contract/compaction/CL1-task-reattach/patch.yaml) and [CL1b](../../patches/contract/compaction/CL1b-spec-reattach/patch.yaml) | Yes |
| A3 | Infinite compaction overflow loop (21, 62, 98, 104, 112, 137) | Trim oversized context | [P20](../../patches/harness/context/P20-overflow-breaker/patch.yaml) | Separate `newarm` arm |
| A4 | Later attempt overwrites better output (66, 107, 117, 128, 132) | Retain best output | [B1](../../patches/checker/keep_best/B1-keep-best/patch.yaml) | Yes |
| A5 | Timeout abandons long generation (19, 50, 74, 137) | Extend request timeout | [P11](../../patches/harness/model_server/P11-llm-timeout/patch.yaml), with the [P12](../../patches/harness/transport/P12-proxy-timeout/patch.yaml) proxy | Yes |
| A6 | Compaction yields empty summary (25, 62, 117, 142) | Disable reasoning for summaries | [P14](../../patches/harness/context/P14-compaction-summary-guard/patch.yaml) | Separate `full_p14` and `p14` arms (`full` sets `ALE_P13=0`) |
| A7 | Notes lost after compaction (25, 62, 107) | Restore run notes | [P2](../../patches/harness/model_server/P2-helper-thinking-strip/patch.yaml) lets the memory-flush helper call succeed, so the notes get written. No shipped patch re-attaches them after compaction. | P2: yes |
| A8 | Output errors unchecked at DONE (113, 131) | Check and repair outputs | [CL3](../../patches/contract/completion/CL3-done-gate/patch.yaml), with [B2](../../patches/checker/public_checker/B2-public-checker/patch.yaml) at the same gate | Yes |
| A9 | Model server and context window mismatch (142) | Set actual window and omit unsupported parameter | [P3](../../patches/harness/model_server/P3-capability-preflight/patch.yaml) and [P2](../../patches/harness/model_server/P2-helper-thinking-strip/patch.yaml) ([P3m](../../patches/harness/model_server/P3m-probe-mistral-templates/patch.yaml) for Mistral-format servers) | Yes |
| G1 | Undisclosed procedure or interface (10 tasks) | — | — (see the note on G1 and G2) | — |
| G2 | Placeholder work earns credit (9 tasks) | — | — (see the note on G1 and G2) | — |
| G3 | Equivalent answer rejected (7, 20, 22, 37, 54, 98, 109) | Accept equivalent answers | G13 #7, H19 #20, H44 #22, H18 #37, G02+H22 #54, H45 #98, H16 #109 | `graders` stack |
| G4 | Scoring logic bug (1) | Exclude headings from false positives | H15 #1 | `graders` stack |
| G5 | Tolerance tighter than printed precision (62) | Allow for rounding | H47 #62 | `graders` stack |

The grader fixes are listed by task in the [grader catalog](grader.md).

## Notes

**Repairs in the patched arm.** The patched arm carries the harness, contract-layer and checker repairs marked "Yes" above. These repairs ran as separate arms on top of it, and their results are compared against the patched arm:
- P14 (A6) in `full_p14` and `p14`
- P15 (E2) and P20 (A3) in `newarm`
- P17, P17b, P17f and P17x (E1, E3, S3) in `netoff`

**A1 timing.** CL4 runs the periodic output check every 15 minutes (`ALE_CL4_EVERY_S=900`), at 15, 30, … 105 minutes of a 2-hour run. The runs reported in the paper checked at 75% and 90% of the wall clock (90 and 108 minutes); `+ablate=CL4_recorded` restores that schedule.

**The paper's "B" family.** The paper describes B as a periodic self-check of requirements. In the repository the periodic check is CL4, and the checker family adds keep-best (B1) and the public-checker pointer (B2) at CL4's checks and CL3's DONE gate. B3 and repair mode are experimental and outside the patched arm.

**G1 and G2.** The AmendMap leaves G1 and G2 without a tested repair, because repairing them would mean rewriting a task or its prompt. Several G1 tasks still carry adopted grader fixes for separate equivalence or format findings on the same task:
- H48 on #42
- H49 on #47
- G10 and H50 on #52
- H46 on #62
- H39a on #131

These fixes leave the G1 finding itself in place. G32 on #36 partly repairs the G2 finding on that task: the placeholder output scored 0.5624, and the scenario score now divides by all 67 staged scenarios.

**Further grader fixes.** The `graders` stack also holds grader fixes on tasks outside the AmendMap rows. The [grader catalog](grader.md) lists every fix by task.
