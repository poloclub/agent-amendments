"""``ale-amend``: one entry point, one subcommand per module in ``ale_amend.commands``.

Hydra-backed subcommands (``run``, ``signals``, ``regrade``, ``results``) take
Hydra overrides after the subcommand, e.g.::

    ale-amend run arm=full model=qwen3_8_27b_fp8 task=health_medicine/nhanes_confounder_sensitivity_analysis
    ale-amend run -m +experiment=main_study model=gemma4_31b dry_run=true

Plain subcommands (``setup``, ``catalog``, ``build``, ``model``, ``data``, ``proxy``)
take ordinary options; ``ale-amend <command> --help`` lists them.
"""

from __future__ import annotations

import importlib
import pkgutil
import sys

from . import commands


def available() -> dict[str, str]:
    """Subcommand name -> one-line help, discovered from ``ale_amend.commands``."""
    out = {}
    for m in pkgutil.iter_modules(commands.__path__):
        if m.name.startswith("_"):
            continue
        mod = importlib.import_module(f"{commands.__name__}.{m.name}")
        out[m.name.replace("_", "-")] = (mod.__doc__ or "").strip().splitlines()[0] if mod.__doc__ else ""
    return out


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    cmds = available()
    if not argv or argv[0] in ("-h", "--help"):
        print("usage: ale-amend <command> [options | hydra overrides]\n\ncommands:")
        for name, doc in sorted(cmds.items()):
            print(f"  {name:10s} {doc}")
        return 0
    name, rest = argv[0], argv[1:]
    if name not in cmds:
        print(f"unknown command {name!r}; one of: {', '.join(sorted(cmds))}", file=sys.stderr)
        return 2
    mod = importlib.import_module(f"{commands.__name__}.{name.replace('-', '_')}")
    return int(mod.main(rest) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
