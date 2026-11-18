from ale_amend.results import PairedComparison, VerdictRules, collect
from ale_amend.results.annotations import zero_star_candidates
from ale_amend.results.scores import RunResult
from ale_amend.results.verdicts import Verdict

from .fixtures.rundirs import make_attempt


def rr(**kw):
    base = dict(id="r", model="m", task="t", arm="U", seed=1, revision="r1", status="completed",
                eval_status="success", score=0.5, run_score=0.5, ended=True)
    return RunResult(**{**base, **kw})


def test_validity_rules():
    assert rr().validity() == (0.5, "")
    assert rr(status="timeout").validity() == (0.5, "†")
    assert rr(eval_status="failed").validity() == (None, "Error")
    assert rr(run_score=0.4).validity() == (None, "Error")          # grader and run disagree
    assert rr(status=None, ended=False, eval_status=None).validity() == (None, "Running")


def test_later_valid_run_replaces_an_error_and_pairs_match():
    runs = [rr(id="u1", arm="U", score=0.2, run_score=0.2, start="1"),
            rr(id="f-err", arm="full", eval_status="failed", start="2"),
            rr(id="f-rerun", arm="full", score=0.6, run_score=0.6, start="3"),
            rr(id="u2", arm="U", seed=2, score=0.1, run_score=0.1, start="4")]   # no partner: excluded
    pc = PairedComparison()
    s = pc.summary(runs, "m")
    assert s["matched_seeds"] == 1 and abs(s["delta"] - 0.4) < 1e-9 and s["errors"] == 1


def test_seed_cap_excludes_extra_seeds():
    runs = [rr(arm="U", seed=6), rr(arm="full", seed=6, score=1.0, run_score=1.0)]
    assert PairedComparison(seed_cap=5).summary(runs, "m")["matched_seeds"] == 0


def test_verdicts():
    v = VerdictRules()
    assert v.decide(0.2) is Verdict.VARIANCE and v.decide(-0.2) is Verdict.LOWER and v.decide(0.01) is Verdict.NONE
    assert v.decide(0.2, {"traced_gain"}) is Verdict.TRACED


def test_zero_star_rule():
    rows = [{"score": "0", "loop_found": "True", "loop_share_of_remaining": "0.8", "missing_final": "a.json",
             "last_exec_before_loop": "exec: python run.py"},
            {"score": "0", "loop_found": "True", "loop_share_of_remaining": "0.45", "missing_final": "a.json",
             "last_exec_before_loop": "exec: x"},
            {"score": "0.3", "loop_found": "True", "loop_share_of_remaining": "0.9", "missing_final": "a.json",
             "last_exec_before_loop": "exec: x"}]
    assert [r["proposal"] for r in zero_star_candidates(rows)] == ["zero_star", "review"]


def test_collect_reads_runner_directories(tmp_path):
    make_attempt(tmp_path, "u", arm="U", status="completed", score=0.25)
    make_attempt(tmp_path, "f", arm="full", status="timeout", score=0.75)
    runs = list(collect([tmp_path]))
    s = PairedComparison().summary(runs, "m")
    assert s["matched_seeds"] == 1 and abs(s["treatment_mean"] - 0.75) < 1e-9
