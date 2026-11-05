"""Regrade one frozen output inside a built tree's interpreter (``python worker.py job.json``).

Rebuilds the VM data tree for one task variant from the v1.1 archive (every staged
directory except ``output/``; very large ones are symlinked) plus a copy of the
frozen ``output/``, then calls the task's own ``evaluate()`` through upstream's
``TaskDriver`` with a :class:`LocalSession`. Writes the result JSON (mode 600).
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shlex
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from session import LocalSession  # noqa: E402

COPY_LIMIT_BYTES = 5 * 1024**3


def _du(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file() and not p.is_symlink())


def _variant_rel(task_cfg: Any, root: Path) -> Path:
    found = set()

    def walk(v: Any) -> None:
        if isinstance(v, str) and v.startswith(str(root) + "/"):
            parts = Path(v).relative_to(root).parts
            if len(parts) >= 3:
                found.add(Path(*parts[:3]))
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, (list, tuple)):
            for x in v:
                walk(x)

    walk(getattr(task_cfg, "metadata", None) or {})
    if len(found) != 1:
        raise SystemExit(f"cannot determine the task dir from metadata: {sorted(map(str, found))}")
    return found.pop()


def _build_tree(task_dir: Path, archive_variant: Path, output_dir: Path) -> Path:
    if task_dir.exists():
        shutil.rmtree(task_dir)
    task_dir.mkdir(parents=True)
    for child in sorted(archive_variant.iterdir()):
        if child.name == "output":
            continue
        if _du(child) <= COPY_LIMIT_BYTES:
            (shutil.copytree if child.is_dir() else shutil.copy2)(child, task_dir / child.name,
                                                                  **({"symlinks": True} if child.is_dir() else {}))
        else:
            (task_dir / child.name).symlink_to(child.resolve())
    shutil.copytree(output_dir, task_dir / "output", symlinks=True)
    return task_dir


async def regrade(job: dict) -> dict:
    work = Path(job["work"]).resolve()
    root = work / "agenthle"
    os.environ["REMOTE_ROOT_DIR"] = str(root)
    tree = Path(job["tree"]).resolve()
    sys.path.insert(0, str(tree))
    from ale_run.tasks.driver import TaskDriver  # noqa: E402

    vm_tmp = work / "vmtmp"
    vm_tmp.mkdir(parents=True, exist_ok=True)
    session = LocalSession(None, vm_tmp)
    driver = TaskDriver(task_path=str(tree / "tasks" / job["task"]), session=session, variant=job.get("variant", 0),
                        skip_setup=True, os_type="linux")
    rel = _variant_rel(driver._make_task_cfg(), root)
    archive_variant = Path(job["archive"]) / rel
    if not archive_variant.is_dir():
        raise SystemExit(f"archive variant dir missing: {archive_variant}")
    task_dir = _build_tree(root / rel, archive_variant, Path(job["output_dir"]))
    container = None
    if job.get("docker", True):
        container = f"regrade-{uuid.uuid4().hex[:10]}"
        archive = str(Path(job["archive"]).resolve())
        cmd = ["docker", "run", "-d", "--rm", "--name", container, "--entrypoint", "sleep",
               "-v", f"{work}:{work}", "-v", f"{vm_tmp}:/tmp", "-v", f"{archive}:{archive}:ro"]
        if job.get("network"):
            cmd[4:4] = ["--network", job["network"]]
        subprocess.run([*cmd, job["image"], "infinity"], check=True, capture_output=True)
        subprocess.run(["docker", "exec", "-u", "root", container, "bash", "-c",
                        f"chown -R user:user {shlex.quote(str(work))} && chmod -R a+rwX {shlex.quote(str(work))} && "
                        f"chmod 1777 /tmp && find {shlex.quote(str(task_dir / 'software'))} -type f "
                        "-exec chmod a+x {} + 2>/dev/null; true"], capture_output=True)
        session.container = container
    t0 = time.monotonic()
    try:
        res = await driver.evaluate()
    finally:
        if container:
            # hand the tree back to the host user, then drop the container
            subprocess.run(["docker", "exec", "-u", "root", container, "bash", "-c",
                            f"chown -R {os.getuid()}:{os.getgid()} {shlex.quote(str(work))} && "
                            f"chmod -R go-rwx {shlex.quote(str(work))}"], capture_output=True)
            subprocess.run(["docker", "rm", "-f", container], capture_output=True)
    return {"task": job["task"], "variant": job.get("variant", 0), "tree": str(tree),
            "output_dir": job["output_dir"], "eval_duration_s": round(time.monotonic() - t0, 1),
            "result": res, "commands": session.commands}


def main() -> None:
    job = json.loads(Path(sys.argv[1]).read_text())
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    os.umask(0)
    rec = asyncio.run(regrade(job))
    os.umask(0o077)
    out = Path(job["out"])
    out.write_text(json.dumps(rec, indent=1, default=str))
    os.chmod(out, 0o600)
    print("REGRADE", json.dumps(rec["result"], default=str)[:400])


if __name__ == "__main__":
    main()
