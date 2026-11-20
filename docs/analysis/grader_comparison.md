# Grader comparison

**Question.** Does a grader fix change a score, and does it only accept what the public task text already allows?

**Procedure.** For each preserved run (frozen `output/` + recorded score):

1. rebuild the VM data tree for the task variant from the archive and copy the frozen output in;
2. call the task's own `evaluate()` from the **original** tree (`grader=original`) and from the **amended** tree (`grader=patched`), with the same session, in a container of the v1.1 image with networking off;
3. record original, patched, `reproduces` (original equals the recorded score) and `delta`.

**Counting rule.** A delta counts only when the original grader reproduces the recorded score. Every grader fix also came with positive and negative controls (an accepted equivalent form, plus wrong answers in that form): a wrong answer written in a newly accepted form must earn exactly what its canonical twin earns.

```bash
uv run ale-amend regrade cases=plan.csv out=regrade/results.csv
```

The fixes themselves, by task and id (G01–G32, H01–H50), are in the [grader catalog](../patches/grader.md). Findings that need an owner decision (a policy change), and refuted candidates, are not patched.
