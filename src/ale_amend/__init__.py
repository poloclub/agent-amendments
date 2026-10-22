"""ale_amend: amendments to the Agents' Last Exam (ALE) harness and graders.

The package has four parts:

* ``patches`` and ``tree``: a catalog of flag-gated patches against a pinned
  upstream commit, and a builder that turns a patch *stack* into a runnable tree.
* ``runner`` and ``study``: one central :class:`~ale_amend.runner.Runner` that
  turns a Hydra configuration (arm, model, harness, sandbox, task, seed) into an
  upstream ``ale_run`` invocation with a complete receipt.
* ``signals`` and ``grading``: per-run evidence extracted from run directories,
  and regrading of frozen outputs with the original or amended graders.
* ``results``: score validity, matched-seed pairing and verdict rules that turn
  receipts into the reported tables.
"""

__version__ = "0.9.0"
