# Regrading frozen outputs

Grader fixes are applied to preserved outputs; the agents' runs are reused as they are. A case is one frozen `output/` with its recorded score:

```csv
run,task,output_dir,recorded,arm,seed
nhanes-full-s1,health_medicine/nhanes_confounder_sensitivity_analysis,/data/runs/nhanes-full-s1/output,0.596,full,1
```

```bash
uv run ale-amend regrade cases=plan.csv archive=/var/tmp/ale-task-data-v1.1 out=regrade/results.csv
```

Each case is rescored by two built trees:
- `grader=original`, the full stack;
- `grader=patched`, the `graders` stack, which adds the 44 grader patches.

For each, the VM data tree is rebuilt from the task archive plus a copy of the frozen output, and the task's own `evaluate()` is called in a container of the v1.1 image with networking off.

The output has one row per case: original, patched, `reproduces`, `counts` and `delta`. **A delta counts only when the original grader reproduces the recorded score.** Otherwise the difference could come from the replay environment rather than the fix. See [grader comparison](../analysis/grader_comparison.md).
