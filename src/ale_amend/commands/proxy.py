"""P12 logging proxy in front of a model server (long upstream timeout, no re-send)."""

from __future__ import annotations

from ..models.proxy import main as proxy_main


def main(argv: list[str]) -> int:
    proxy_main(argv)
    return 0
