import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("release_check", ROOT / "tools" / "release_check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def test_tracked_files_pass_the_release_check():
    rx = [re.compile(p) for p in check.PATTERNS + check.local_terms()]
    assert check.check_files(rx) == []

