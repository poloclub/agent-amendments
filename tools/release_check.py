#!/usr/bin/env python3
"""Pre-release checks on tracked files (and optionally the git history).

Flags internal paths, run and tree names, decision ids and personal e-mail
addresses, text files over 1 MB, images over 5 MB and other binary files. Project-specific terms are read
from ``tools/release_terms.local`` (one regex per line, kept out of git).

    python tools/release_check.py            # working tree
    python tools/release_check.py --history  # also every committed blob and commit message
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = [
    r"/(home|Users|localscratch)/[A-Za-z0-9_.-]+",                              # personal or host paths
    r"\btree-(full|cl\d|p\d+|faithful|g\d+|newarm)", r"\bD\d{1,3}\b(?![\w-])",   # internal tree names, decision ids
    r"(?i)\b(remote-runner|patches-2|results-coordinator)\b",                    # session names
    r"\(user[ ,:]", r"\bslate v\d", r"\bL\d{1,2} (arm|lab)\b",
    r"\b\d+_s\d-(u|full|cl\d|p\d+)", r"\bs\d-cl\d\b",                           # run tags
    r"[A-Za-z0-9._%+-]+@(?!example\.invalid)[A-Za-z0-9.-]+\.(edu|com|org|net)\b",
]
SKIP_DIRS = {".git", ".venv", "build", "runs", "__pycache__", ".pytest_cache", "third_party"}
SELF = {Path("tools/release_check.py")}
MAX_BYTES = 1_000_000
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
MAX_IMAGE_BYTES = 5_000_000


def local_terms() -> list[str]:
    p = ROOT / "tools" / "release_terms.local"
    return [l.strip() for l in p.read_text().splitlines() if l.strip() and not l.startswith("#")] if p.exists() else []


def scan_text(name: str, text: str, rx: list[re.Pattern]) -> list[str]:
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        for r in rx:
            m = r.search(line)
            if m:
                hits.append(f"{name}:{i}: {m.group(0)!r} in {line.strip()[:120]}")
    return hits


def tracked_files() -> list[Path]:
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        return [Path(l) for l in out.splitlines() if l]
    except (subprocess.CalledProcessError, FileNotFoundError):
        return [p.relative_to(ROOT) for p in ROOT.rglob("*")
                if p.is_file() and not (set(p.relative_to(ROOT).parts) & SKIP_DIRS)]


def check_files(rx) -> list[str]:
    problems = []
    for rel in tracked_files():
        if rel in SELF or set(rel.parts) & SKIP_DIRS or rel.name == "release_terms.local":
            continue
        p = ROOT / rel
        if not p.is_file():
            continue
        data = p.read_bytes()
        if rel.suffix.lower() in IMAGE_EXT:
            if len(data) > MAX_IMAGE_BYTES:
                problems.append(f"{rel}: {len(data)} bytes (image limit {MAX_IMAGE_BYTES})")
            continue
        if len(data) > MAX_BYTES:
            problems.append(f"{rel}: {len(data)} bytes (limit {MAX_BYTES})")
        if b"\0" in data[:8192]:
            problems.append(f"{rel}: binary file (the review mirror processes text files only)")
            continue
        problems += scan_text(str(rel), data.decode("utf-8", errors="replace"), rx)
    return problems


def check_history(rx) -> list[str]:
    log = subprocess.run(["git", "log", "--all", "--format=%H%n%an <%ae>%n%cn <%ce>%n%B"], cwd=ROOT,
                         capture_output=True, text=True).stdout
    problems = scan_text("git-log", log, rx)
    objs = subprocess.run(["git", "rev-list", "--all", "--objects"], cwd=ROOT, capture_output=True, text=True).stdout
    seen = set()
    for line in objs.splitlines():
        sha, _, path = line.partition(" ")
        if not path or Path(path) in SELF or sha in seen:
            continue
        seen.add(sha)
        if subprocess.run(["git", "cat-file", "-t", sha], cwd=ROOT, capture_output=True, text=True).stdout.strip() != "blob":
            continue
        body = subprocess.run(["git", "cat-file", "-p", sha], cwd=ROOT, capture_output=True).stdout
        if b"\0" not in body[:8192]:
            problems += scan_text(f"history:{path}", body.decode("utf-8", errors="replace"), rx)
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--history", action="store_true")
    a = ap.parse_args()
    rx = [re.compile(p) for p in PATTERNS + local_terms()]
    problems = check_files(rx) + (check_history(rx) if a.history else [])
    for p in problems:
        print(p)
    print(f"release_check: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
