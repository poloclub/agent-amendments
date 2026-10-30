"""Model checkpoints: download, verify, or print the serve command (model=<name>)."""

from __future__ import annotations

import argparse
import json
import subprocess

from hydra import compose, initialize_config_dir
from hydra.utils import instantiate

from ..paths import CONF_DIR


def load(name: str):
    with initialize_config_dir(config_dir=str(CONF_DIR), version_base="1.3"):
        cfg = compose(config_name="config", overrides=[f"model={name}"])
    return instantiate(cfg.model, _convert_="all")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="ale-amend model")
    ap.add_argument("action", choices=["show", "download", "verify", "serve-line"])
    ap.add_argument("model", help="a name from conf/model, e.g. qwen3_8_27b_fp8")
    ap.add_argument("--dest", help="weights directory (download target / serve source)")
    a = ap.parse_args(argv)
    m = load(a.model.removeprefix("model="))
    if a.action == "show":
        print(m.to_json())
    elif a.action == "download":
        cmd = m.checkpoint.download_command(a.dest or f"models/{m.name}")
        print(" ".join(cmd))
        return subprocess.run(cmd).returncode
    elif a.action == "verify":
        print(json.dumps(m.checkpoint.verify(a.dest or f"models/{m.name}"), indent=1))
    else:
        if not hasattr(m, "serve_line"):
            raise SystemExit(f"{m.name} is a hosted API model; nothing to serve")
        print(m.serve_line(a.dest or f"models/{m.name}"))
    return 0
