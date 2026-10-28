"""List patches and stacks; validate the catalog (--check)."""

from __future__ import annotations

import argparse

from ..patches import PatchCatalog, StackRegistry


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="ale-amend catalog")
    ap.add_argument("--family", help="harness | contract | checker | grader | prompt")
    ap.add_argument("--stacks", action="store_true", help="list stacks and their patches")
    ap.add_argument("--check", action="store_true", help="validate the catalog and every stack; exit 1 on problems")
    a = ap.parse_args(argv)
    cat = PatchCatalog.load()
    reg = StackRegistry.load(cat)
    if a.check:
        problems = cat.validate()
        for name in reg.names:
            try:
                reg.get(name)
            except (KeyError, ValueError) as e:
                problems.append(f"stack {name}: {e}")
        for p in problems:
            print("PROBLEM", p)
        print(f"{len(cat)} patches, {len(reg.names)} stacks, {len(problems)} problems")
        return 1 if problems else 0
    if a.stacks:
        for name in reg.names:
            s = reg.get(name)
            print(f"{name:16s} {' '.join(s.ids) or '(upstream)'}")
        return 0
    for p in sorted(cat, key=lambda p: (p.family, p.category, p.id)):
        if a.family and p.family != a.family:
            continue
        flags = ",".join(p.flags) or "-"
        print(f"{p.id:8s} {p.status:13s} {p.family}/{p.category:22s} {flags:28s} {p.title}")
    return 0
