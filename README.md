<h1 align="center">The Agent Amendments</h1>
<p align="center"><strong>Repairing Exams for Trustworthy Evaluation</strong></p>

<p align="center"><img src="docs/images/crown_jewel.png" alt="The Agent Amendments audit the task specification, environment, agent and grader" width="480"></p>

The Agent Amendments audit the entire task pipeline of [Agents' Last Exam](https://github.com/rdi-berkeley/agents-last-exam) (task specification, environment, agent and grader) and amend flawed components, holding the exam to the standards of a fair hearing. By separating what the model can do from what the test environment got wrong, the amendments restore trust in measured model capabilities.

<p align="center"><a href="https://youtu.be/L2w6IgbBPG0"><img src="https://img.youtube.com/vi/L2w6IgbBPG0/maxresdefault.jpg" alt="Video: The Agent Amendments: Repairing exams for trustworthy evaluation" width="560"></a></p>
<p align="center"><a href="https://youtu.be/L2w6IgbBPG0"><strong>▶ Watch the video</strong></a></p>

## Amendments

<p align="center"><img src="docs/images/amendmap.png" alt="AmendMap: flaws located by pipeline stage"></p>
<p align="center"><sub>The AmendMap locates each flaw by pipeline stage: task specification (S), environment (E), agent (A) and grader (G).</sub></p>

Each amendment records its defect, fix, flag and evidence, and is a diff against upstream commit `2e91edd`. They fall into four families:

- **Harness (P)**: transport, process control, model-server compatibility, context, sandbox and security fixes for the ALE-Claw harness.
- **Contract layer (CL)**: restores the task's own output contract after context compaction, at DONE and near the deadline.
- **Checker (B)**: keeps the best result at the required path and points the agent to the task's public checker.
- **Grader fixes (G)**: per-task corrections that accept the equivalent answers the public task text allows.

Browse the [catalog](docs/patches/index.md), or see [AmendMap rows](docs/patches/amendmap.md) for the patches behind each flaw in the figure.

## Results

<p align="center"><img src="docs/images/results.png" alt="Mean task scores before and after the repairs for seven models" width="560"></p>

The repairs raise scores more for every open-weight model than for either GPT model. Qwen3.8-27B gains 8.4 points to 67.4%, nearly matching GPT-6.1 Terra (67.8%). The four models with 24–31B total parameters gain 5.3 points on average and MiniMax M3.1-Flash gains 8.7, against 2.1 points on average for the two GPT models. The [main study](docs/run/main_study.md) reproduces these runs, and [results](docs/analysis/results.md) gives the scoring rules.

## Running the exams

A single [Hydra](https://hydra.cc)-configured command turns an arm, model, harness, sandbox, task and seed into the exact upstream `ale_run` invocation and writes a complete receipt. Arms, ablations, model sweeps and the full study are config files.

```bash
git clone --recursive https://github.com/poloclub/agent-amendments.git
```

```bash
cd agent-amendments && uv sync --extra dev
```

```bash
uv run ale-amend run arm=full dry_run=true \
  task=health_medicine/nhanes_confounder_sensitivity_analysis
```

The dry run prints the patch stack, the flags, the upstream command and every file it would write, with no GPU, model server or task data needed. A real run also needs a [served model](docs/run/models.md), the [task data](docs/run/install.md) and Docker with the ALE v1.1 image.

| Study | Command |
|---|---|
| Main study, Qwen3.8, seeds 1–5 | `uv run ale-amend run +experiment=main_study_qwen` |
| Main study, other models, seeds 1–3 | `uv run ale-amend run +experiment=main_study model=gemma4_31b` |
| Hosted APIs | `uv run ale-amend run +experiment=hosted_api model=gpt61_terra` |
| All local models, seeds 1–3 | `uv run ale-amend run +experiment=model_sweep` |
| Leave one amendment out | `uv run ale-amend run +experiment=leave_one_out model=qwen3_8_27b_fp8` |
| Regrade frozen outputs | `uv run ale-amend regrade cases=plan.csv` |
| Signals | `uv run ale-amend signals roots=[runs/main_study]` |
| Result tables | `uv run ale-amend results roots=[runs/main_study]` |

## Documentation

[Install](docs/run/install.md) · [Models and checkpoints](docs/run/models.md) · [Main study](docs/run/main_study.md) · [Ablations](docs/run/ablations.md) · [Regrading](docs/run/regrade.md) · [Architecture](docs/architecture.md) · [Configuration](docs/configuration.md) · [Signals](docs/analysis/signals.md) · [Results](docs/analysis/results.md)

## Credits

Led by [Matthew Hull](https://matthewdhull.github.io) and [Alex Greenhalgh](https://ahalgh.github.io/), The Agent Amendments is a result of a collaboration between the [Polo Club of Data Science](https://poloclub.github.io) at Georgia Tech and Cisco. The Agent Amendments has been created by [Matthew Hull](https://matthewdhull.github.io), [Alex Greenhalgh](https://ahalgh.github.io/), [Jonathan Bodea](https://jbodea.github.io), [Aeree Cho](https://aereeeee.github.io), [ShengYun Peng](https://shengyun-peng.github.io/), [Ali Payani](https://scholar.google.com/citations?user=9rHwD8wAAAAJ&hl=en&oi=ao) and [Duen Horng Chau](https://poloclub.github.io/polochau/).

## Citation

To learn more about The Agent Amendments, please read our [arXiv preprint](https://arxiv.org/abs/2612.04609):
```bibtex
@article{hull2026agentamendments,
    title={The Agent Amendments: Repairing Exams for Trustworthy Evaluation},
    author={Matthew Hull and Alex Greenhalgh and Jonathan Bodea and Aeree Cho
            and ShengYun Peng and Ali Payani and Duen Horng Chau},
    journal={arXiv preprint arXiv:2612.04609},
    year={2026}
}
```

## License

The Agent Amendments is released under the [MIT License](LICENSE). The patches modify [Agents' Last Exam](https://github.com/rdi-berkeley/agents-last-exam), whose code is licensed under [Apache-2.0](https://github.com/rdi-berkeley/agents-last-exam/blob/main/LICENSE) and whose benchmark data is licensed under [CC BY 4.0](https://github.com/rdi-berkeley/agents-last-exam/blob/main/LICENSE-DATA). Both are fetched at install time; upstream lines carried in the diffs remain under Apache-2.0, and [NOTICE](NOTICE) records the attribution.
