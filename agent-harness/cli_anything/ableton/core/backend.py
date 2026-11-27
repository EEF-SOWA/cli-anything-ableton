"""Real Ableton Live 12 + ableton-cli backend discovery and invocation."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

DEFAULT_ABLETON_APP = Path("/Applications/Ableton Live 12 Suite.app")


def find_ableton_cli() -> str:
    """Locate the installed ableton-cli binary or raise with install instructions."""
    exe = shutil.which("ableton-cli")
    if exe:
        return exe
    candidate = Path.home() / ".local" / "bin" / "ableton-cli"
    if candidate.is_file():
        return str(candidate)
    raise RuntimeError(
        "ableton-cli executable not found in PATH. Install it from ~/dev/ableton-cli "
        "(e.g. `uv tool install -e ~/dev/ableton-cli`)."
    )


def find_ableton_app(app_path: Path | None = None) -> Path:
    """Locate Ableton Live 12.app bundle on macOS."""
    if app_path is not None:
        if app_path.exists():
            return app_path
        raise RuntimeError(f"Ableton Live app not found at: {app_path}")
    for candidate in (
        DEFAULT_ABLETON_APP,
        Path("/Applications/Ableton Live 12 Standard.app"),
        Path("/Applications/Ableton Live 12 Intro.app"),
        Path("/Applications/Ableton Live 12 Lite.app"),
    ):
        if candidate.exists():
            return candidate
    raise RuntimeError("Ableton Live 12.app not found in /Applications.")


def run_ableton_cli(
    args: list[str],
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Invoke `ableton-cli --output json <args>` and return the decoded envelope."""
    exe = find_ableton_cli()
    cmd = [exe, "--output", "json"]
    if dry_run:
        cmd.append("--dry-run")
    cmd.extend(args)
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    stdout = proc.stdout.strip()
    if not stdout:
        raise RuntimeError(
            f"ableton-cli exited with {proc.returncode} and no output: {proc.stderr.strip()}"
        )
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid JSON from ableton-cli: {stdout[:200]}") from exc
    if not payload.get("ok", False):
        err = payload.get("error") or {}
        code = err.get("code", "EXECUTION_FAILED")
        msg = err.get("message", "Command failed")
        hint = err.get("hint", "")
        raise RuntimeError(f"{code}: {msg}" + (f" ({hint})" if hint else ""))
    return payload
