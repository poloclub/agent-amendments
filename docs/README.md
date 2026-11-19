# Documentation

**Running**
- [Install](run/install.md): uv, the upstream submodule, task data, the sandbox image
- [Quick start](run/quickstart.md): a dry run, then one real task
- [Models and checkpoints](run/models.md): sources, revisions, serve commands, the P12 proxy
- [Main study](run/main_study.md): arms, seeds, resuming, QEMU tasks
- [Ablations](run/ablations.md): leave-one-out, family-out, ladder, candidates
- [Regrading](run/regrade.md): frozen outputs under the original and amended graders
- [Running on GPU hosts](run/remote.md): a host session, and validating a new host

**Design**
- [Architecture](architecture.md): packages, classes and the run pipeline
- [Configuration](configuration.md): the Hydra config tree and override patterns

**Analysis**
- [Signals](analysis/signals.md): per-run evidence tables and their schemas
- [Grader comparison](analysis/grader_comparison.md): when a grader-fix delta counts
- [Results](analysis/results.md): score validity, matched seeds, annotations, verdicts

**Reference**
- [Patch catalog](patches/index.md), generated from every `patch.yaml`
- [Development history](development_history.md)
- [Releasing](maintainers/release_public.md)
