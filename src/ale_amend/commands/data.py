"""Task data: fetch the pinned sources, or stage one task (data=<name>)."""

from __future__ import annotations

import argparse
import subprocess

from hydra import compose, initialize_config_dir
from hydra.utils import instantiate

from ..paths import CONF_DIR


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="ale-amend data")
    ap.add_argument("action", choices=["show", "fetch", "stage"])
    ap.add_argument("--data", default="hf_pinned", help="a name from conf/data")
    ap.add_argument("--task", help="domain/task to stage")
    ap.add_argument("overrides", nargs="*", help="Hydra overrides, e.g. data.root=/var/tmp/ale-data")
    a = ap.parse_args(argv)
    with initialize_config_dir(config_dir=str(CONF_DIR), version_base="1.3"):
        cfg = compose(config_name="config", overrides=[f"data={a.data}", *a.overrides])
    data = instantiate(cfg.data, _convert_="all")
    if a.action == "show":
        print(data.describe())
    elif a.action == "fetch":
        for cmd in data.fetch_commands():
            print(" ".join(cmd))
            subprocess.run(cmd, check=True)
    else:
        if not a.task:
            raise SystemExit("--task is required")
        print(data.stage(a.task))
    return 0
