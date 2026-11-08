from ale_amend.signals import Attempt, SignalStore
from ale_amend.signals.compaction import CompactionSignal
from ale_amend.signals.text_tools import TextToolCallSignal

from .fixtures.rundirs import make_attempt

REJECT = "[ContextOverflow] API rejected the request\n"


def attempts(root):
    return list(Attempt.find(root))


def test_overflow_loop_to_the_wall_is_c6(tmp_path):
    make_attempt(tmp_path, "loop", log="[Compaction] Starting: 40 messages\n" + "[Agent] turn\n" + REJECT * 5,
                 compactions=[("2026-11-01T01:00:00Z", "summary")])
    row = CompactionSignal().rows(attempts(tmp_path))[0]
    assert row["cause"] == "C6" and row["tail_rejections"] == 5


def test_wiped_summary_then_lost_spec_is_c_spec(tmp_path):
    make_attempt(tmp_path, "wipe", log="[Compaction] Starting: 40 messages\n",
                 compactions=[("2026-11-01T01:00:00Z", "No prior history.")],
                 steps=[{"step_id": 9, "timestamp": "2026-11-01T01:05:00Z",
                         "message": "I no longer have the original task instructions.", "tool_calls": []}],
                 outputs=["report.json"])
    row = CompactionSignal().rows(attempts(tmp_path))[0]
    assert row["summ_empty"] == 1 and row["cause"] == "C-spec" and row["required_present"] == 1


def test_nonzero_completed_runs_get_no_cause(tmp_path):
    make_attempt(tmp_path, "ok", status="completed", score=0.8, log="")
    assert CompactionSignal().rows(attempts(tmp_path))[0]["cause"] == ""


def test_text_tool_turn_first_after_compaction(tmp_path):
    make_attempt(tmp_path, "tt", compactions=[("2026-11-01T01:00:00Z", "s")],
                 steps=[{"step_id": 1, "timestamp": "2026-11-01T01:00:05Z",
                         "message": "{'type': 'tool_use', 'name': 'exec'}"},
                        {"step_id": 2, "timestamp": "2026-11-01T01:00:09Z", "message": "ok",
                         "tool_calls": [{"name": "exec", "arguments": {"command": "ls"}}]}])
    row = TextToolCallSignal().rows(attempts(tmp_path))[0]
    assert row["text_tool_turns"] == 1 and row["text_tool_first_after"] == 1


def test_store_writes_csv_and_schema(tmp_path):
    make_attempt(tmp_path / "runs", "s", log="", steps=[{"step_id": 1, "timestamp": "2026-11-01T00:01:00Z", "message": "hi"}])
    ex = TextToolCallSignal()
    store = SignalStore(tmp_path / "out")
    store.write(ex, ex.rows(attempts(tmp_path / "runs")))
    assert (tmp_path / "out" / "schema.json").exists()
    assert store.read("text_tool_calls")[0]["attempt"].startswith("s/")
