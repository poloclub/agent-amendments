# Results

```bash
uv run ale-amend results roots=[runs/main_study] out=results/main_study
```

```bash
uv run ale-amend results results=hosted_api roots=[runs/hosted_api] out=results/hosted_api
```

```bash
uv run ale-amend results results=three_seed roots=[runs/model_sweep] annotations=annotations.yaml
```

Output: `results.md` (per model: summary, per-task table with verdicts, per-seed table, run errors) and `runs.csv` (every run with its valid score and mark).

## 1. Which scores count

A run's score is valid when all three hold:
- the run completed or hit the wall
- the evaluation succeeded
- the grader's score is finite and equals the score recorded on the run

| Case | Shown | Used |
|---|---|---|
| graded, completed | `0.5960` | yes |
| graded, at the wall | `0.5960†` | yes: a graded timeout keeps its score |
| failed, or ended without a valid grade | `Error` | no comparison score |
| no end time yet | `Running` | no |

## 2. Matched seeds

Runs are keyed by (model, task, seed, task revision).
- Within a key and arm, a later valid run replaces an earlier invalid one (a rerun after an infrastructure error); an earlier valid run is kept.
- A pair needs a valid score in **both** arms. Arm means and Δ (treatment − baseline) use pairs only, per task and across tasks.
- Seeds above `seed_cap` stay on disk and out of comparisons. The default cap is 5; `results=three_seed` sets 3.

## 3. Annotations

Scores stay as recorded. `annotations.yaml` lists runs with a label and a reason:

```yaml
- run: health_medicine__x-full-qwen3_8_27b_fp8-s2
  label: zero_star
  reason: post-compaction text loop consumed 81% of the remaining budget; outputs incomplete; mid-work
```

| Label | Effect |
|---|---|
| `zero_star` (`0*`) | a harness-caused zero; still 0 in every mean, labelled in tables. Applies only to a score of 0 when loops ate > 50% of the remaining budget, outputs were incomplete and the agent was mid-work. `zero_star_candidates()` proposes these from the `loop_budget` signal, with cases within 10 points of the threshold marked for review. The rule applies to zeros only. |
| `contaminated` | dropped from every comparison, as the paper's quarantined runs are |
| `traced_gain` | verdict "Gain traced to the fix" |
| `grader_fix` | verdict "Grader fix" |
| `excluded` | any other documented exclusion, also dropped from every comparison |

## 4. Verdicts

Without a `traced_gain` or `grader_fix` annotation, a verdict follows Δ alone:
- `Variance`: Δ > 0.03
- `Lower`: Δ < −0.03
- `No change`: otherwise

The paper uses four verdict names. They correspond to the repository's as follows:

| Paper | Repository |
|---|---|
| credited | `Gain traced to the fix` (`traced_gain` annotation) |
| regrade | `Grader fix` (`grader_fix` annotation) |
| variance | `Variance` |
| loss | `Lower` |

The repository adds `No change` for |Δ| ≤ 0.03, the threshold below which neither Variance nor Lower applies.

A gain without a shown mechanism stays `Variance` until more seeds settle it.
