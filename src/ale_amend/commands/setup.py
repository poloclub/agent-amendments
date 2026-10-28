"""Fetch the pinned upstream checkout when the submodule is absent (e.g. from a ZIP download)."""

from __future__ import annotations

import argparse
import subprocess

from ..paths import UPSTREAM_COMMIT, UPSTREAM_DIR, UPSTREAM_URL


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="ale-amend setup")
    ap.add_argument("--url", default=UPSTREAM_URL)
    ap.add_argument("--commit", default=UPSTREAM_COMMIT)
    a = ap.parse_args(argv)
    if (UPSTREAM_DIR / ".git").exists():
        head = subprocess.run(["git", "-C", str(UPSTREAM_DIR), "rev-parse", "HEAD"],
                              capture_output=True, text=True).stdout.strip()
        print(f"upstream present at {UPSTREAM_DIR} (HEAD {head[:12]})")
        if not head.startswith(a.commit[:12]):
            subprocess.run(["git", "-C", str(UPSTREAM_DIR), "fetch", "--quiet", "origin", a.commit], check=True)
            subprocess.run(["git", "-C", str(UPSTREAM_DIR), "checkout", "--quiet", a.commit], check=True)
            print(f"checked out {a.commit[:12]}")
        return 0
    UPSTREAM_DIR.parent.mkdir(parents=True, exist_ok=True)
    if UPSTREAM_DIR.exists() and any(UPSTREAM_DIR.iterdir()):
        raise SystemExit(f"{UPSTREAM_DIR} exists and is not a git checkout; remove it first")
    subprocess.run(["git", "clone", "--quiet", a.url, str(UPSTREAM_DIR)], check=True)
    subprocess.run(["git", "-C", str(UPSTREAM_DIR), "checkout", "--quiet", a.commit], check=True)
    print(f"cloned {a.url} at {a.commit[:12]} into {UPSTREAM_DIR}")
    return 0
