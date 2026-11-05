import asyncio

from ale_amend.grading.comparison import GraderComparison, RegradeCase
from ale_amend.grading.session import LocalSession


def test_local_session_maps_tmp(tmp_path):
    s = LocalSession(None, tmp_path)

    async def go():
        await s.write_file("/tmp/a/b.txt", "hi")
        r = await s.run_command("cat /tmp/a/b.txt")
        return r
    r = asyncio.run(go())
    assert (tmp_path / "a" / "b.txt").read_text() == "hi" and r.returncode == 0 and r.stdout == "hi"


class FakeRegrader:
    def __init__(self, score):
        self.score = score

    def regrade(self, task, output_dir, variant=0):
        return {"result": {"score": self.score}}


def test_delta_counts_only_when_original_reproduces():
    case = RegradeCase(run="r", task="t", output_dir="o", recorded=0.6)
    ok = GraderComparison(FakeRegrader(0.6), FakeRegrader(0.8)).compare(case)
    assert ok.reproduces and ok.counts and abs(ok.delta - 0.2) < 1e-9
    off = GraderComparison(FakeRegrader(0.5), FakeRegrader(0.8)).compare(case)
    assert not off.reproduces and not off.counts
