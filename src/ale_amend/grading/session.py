"""A local stand-in for the VM session that task ``evaluate()`` functions use.

Standard library only: this module runs inside a built tree's own interpreter,
where ``ale_run`` is importable but ``ale_amend`` is not.

* file operations act on the rebuilt task tree directly (``/tmp`` maps to a host
  directory that is also the container's ``/tmp``);
* ``run_command`` executes inside a container of the v1.1 task image with the tree
  and the archive bind-mounted at the same paths, so graders that shell out
  (tleap, kicad-cli, wine, ...) run with the image's tools.
"""

from __future__ import annotations

import asyncio
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any


class CommandResult(dict):
    """dict with ``.returncode`` / ``.stdout`` / ``.stderr`` (what patched sessions return)."""

    def __getattr__(self, name: str) -> Any:
        if name in ("returncode", "return_code"):
            return self.get("return_code", 0)
        if name in self:
            return self[name]
        raise AttributeError(name)


class LocalSession:
    """The subset of the remote desktop session that ``evaluate()`` calls."""

    def __init__(self, container: str | None, vm_tmp: Path) -> None:
        self.container = container
        self.vm_tmp = vm_tmp
        self.commands: list[dict[str, Any]] = []

    def _p(self, path: str) -> Path:
        if path == "/tmp" or path.startswith("/tmp/"):
            return self.vm_tmp / path[len("/tmp"):].lstrip("/")
        return Path(path)

    async def read_bytes(self, path: str) -> bytes:
        return self._p(path).read_bytes()

    async def read_file(self, path: str) -> str:
        return self._p(path).read_text(encoding="utf-8", errors="replace")

    async def write_bytes(self, path: str, data: bytes) -> None:
        self._p(path).parent.mkdir(parents=True, exist_ok=True)
        self._p(path).write_bytes(data)

    async def write_file(self, path: str, content: str) -> None:
        self._p(path).parent.mkdir(parents=True, exist_ok=True)
        self._p(path).write_text(content, encoding="utf-8")

    async def file_exists(self, path: str) -> bool:
        return self._p(path).is_file()

    async def directory_exists(self, path: str) -> bool:
        return self._p(path).is_dir()

    async def list_dir(self, path: str) -> list[str]:
        return sorted(os.listdir(self._p(path)))

    async def create_dir(self, path: str) -> None:
        self._p(path).mkdir(parents=True, exist_ok=True)

    async def delete_dir(self, path: str) -> None:
        shutil.rmtree(self._p(path), ignore_errors=True)

    async def screenshot(self) -> bytes:
        return b""

    @property
    def interface(self) -> "LocalSession":
        return self

    async def run_command(self, command: str, *, check: bool = True, timeout: float | None = None):
        if self.container:
            # One user owns everything in the VM; host and container users differ here,
            # so both sides create world-writable files.
            argv = ["docker", "exec", "-u", "user", self.container, "bash", "-lc", f"umask 000; {command}"]
        else:
            command = re.sub(r"(?<![\w/.])/tmp(?=/|\b)", str(self.vm_tmp), command)
            argv = ["bash", "-lc", command]
        t0 = time.monotonic()
        try:
            proc = await asyncio.to_thread(subprocess.run, argv, capture_output=True, text=True, errors="replace",
                                           timeout=timeout or 3600)
            rc, out, err = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as exc:
            rc, out, err = 124, exc.stdout or "", f"timeout after {timeout}s"
        self.commands.append({"cmd": command[:400], "rc": rc, "s": round(time.monotonic() - t0, 1)})
        if check and rc != 0:
            raise RuntimeError(f"Command failed with return code {rc}.\nCommand: {command}\nStdout: {out}\nStderr: {err}")
        return CommandResult(success=rc == 0, stdout=out, stderr=err, return_code=rc)

    shell_command = run_command
