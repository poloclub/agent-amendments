## The Agent Amendments: Repairing Exams for Trustworthy Evaluation

![AmendMap](docs/images/amendmap.png)

#### The Agent Amendments locate defects at each stage of [Agents' Last Exam](https://github.com/rdi-berkeley/agents-last-exam) (task specification, environment, agent and grader) and repair them, so a score reflects the work the agent did. These repairs lift ALE scores more for every open-weight model than for either GPT model: Qwen3.8-27B gains 8.4 points to 67.4%, nearly matching GPT-6.1 Terra (67.8%), while the two GPT models gain about 2 points.
---

#### Amendments, each with its defect, fix, flag and evidence


- **Harness (P)**: transport, process control, model-server compatibility, context, sandbox and security fixes for the ALE-Claw harness.
- **Contract layer (CL)**: restores the task's own output contract after context compaction, at DONE and near the deadline.
- **Checker (B)**: keeps the best result at the required path and points the agent to the task's public checker.
- **Grader fixes (G)**: per-task corrections that accept the equivalent answers the public task text allows.

#### Browse repairs in the [catalog](docs/patches/index.md), and see [AmendMap rows](docs/patches/amendmap.md) for which patches repair each flaw in the figure. Each amendment is a diff against upstream commit `2e91edd`.
---

#### One runner for unpatched and patched exams

A single [Hydra](https://hydra.cc)-configured command turns an arm, model, harness, sandbox, task and seed into the exact upstream `ale_run` invocation and writes a complete receipt. Arms, ablations, model sweeps and the full study are config files.

```bash
git clone --recursive https://github.com/poloclub/agent-amendments.git
```

```bash
cd agent-amendments && uv sync --extra dev
```

```bash
uv run ale-amend run arm=full task=health_medicine/nhanes_confounder_sensitivity_analysis dry_run=true
```

The dry run prints the patch stack, the flags, the upstream command and every file it would write, with no GPU, model server or task data needed. A real run also needs a [served model](docs/run/models.md), the [task data](docs/run/install.md) and Docker with the ALE v1.1 image.

| Study | Command |
|---|---|
| Unpatched vs patched on the 71 Docker tasks, Qwen3.8 seeds 1-5 | `uv run ale-amend run +experiment=main_study_qwen` |
| The same for another model, seeds 1-3 | `uv run ale-amend run +experiment=main_study model=gemma4_31b` |
| Hosted APIs | `uv run ale-amend run +experiment=hosted_api model=gpt61_terra` |
| Every local model, three seeds | `uv run ale-amend run +experiment=model_sweep` |
| Leave one amendment out | `uv run ale-amend run +experiment=leave_one_out model=qwen3_8_27b_fp8` |
| Rescore frozen outputs with the original and amended graders | `uv run ale-amend regrade cases=plan.csv` |
| Per-run signals and paired result tables | `uv run ale-amend signals roots=[runs/main_study]` · `uv run ale-amend results roots=[runs/main_study]` |
---

#### [Documentation](docs/README.md)
[Install](docs/run/install.md) · [Models and checkpoints](docs/run/models.md) · [Main study](docs/run/main_study.md) · [Ablations](docs/run/ablations.md) · [Regrading](docs/run/regrade.md) · [Architecture](docs/architecture.md) · [Configuration](docs/configuration.md) · [Signals](docs/analysis/signals.md) · [Results](docs/analysis/results.md)

---

### Credits
Led by [Matthew Hull](https://matthewdhull.github.io) and [Alex Greenhalgh](https://ahalgh.github.io/), The Agent Amendments is a result of a collaboration between the [Polo Club of Data Science](https://poloclub.github.io) at Georgia Tech and Cisco. The Agent Amendments has been created by [Matthew Hull](https://matthewdhull.github.io), [Alex Greenhalgh](https://ahalgh.github.io/), [Jonathan Bodea](https://jbodea.github.io), [Aeree Cho](https://aereeeee.github.io), [ShengYun Peng](https://shengyun-peng.github.io/), [Ali Payani](https://scholar.google.com/citations?user=9rHwD8wAAAAJ&hl=en&oi=ao) and [Duen Horng Chau](https://poloclub.github.io/polochau/).

### Citation
To learn more about The Agent Amendments, please read our arXiv preprint:
```bibtex
@article{hull2026agentamendments,
    title={The Agent Amendments: Repairing Exams for Trustworthy Evaluation},
    author={Matthew Hull and Alex Greenhalgh and Jonathan Bodea and Aeree Cho and ShengYun Peng and Ali Payani and Duen Horng Chau},
    journal={arXiv preprint},
    year={2026}
}
```

## License
Apache-2.0 ([LICENSE](LICENSE), [NOTICE](NOTICE)). Agents' Last Exam is Apache-2.0 and its benchmark data CC BY 4.0; both are fetched from upstream.
