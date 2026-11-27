"""Offline Live-plugins-*.db inspection backed by ableton-cli."""

from __future__ import annotations

from typing import Any

from .backend import run_ableton_cli


def list_plugins(
    *,
    db_path: str | None = None,
    fmt: str = "all",
    query: str | None = None,
    include_disabled: bool = False,
) -> dict[str, Any]:
    args = ["set", "plugins", "list", "--format", fmt]
    if db_path:
        args.extend(["--db", db_path])
    if query:
        args.extend(["--query", query])
    if include_disabled:
        args.append("--include-disabled")
    return run_ableton_cli(args)["result"]
