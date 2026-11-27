"""Offline .als Live Set & Schema inspection/mutation backed by ableton-cli and Live 12."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .backend import find_ableton_app, run_ableton_cli


def inspect_set(path: str) -> dict[str, Any]:
    return run_ableton_cli(["set", "inspect", "--path", path])["result"]


def lint_set(path: str) -> dict[str, Any]:
    return run_ableton_cli(["set", "lint", "--path", path])["result"]


def diff_sets(from_path: str, to_path: str) -> dict[str, Any]:
    return run_ableton_cli(["set", "diff", "--from", from_path, "--to", to_path])["result"]


def set_tempo(path: str, out: str, bpm: float, *, dry_run: bool = False) -> dict[str, Any]:
    return run_ableton_cli(
        ["set", "tempo", "set", "--path", path, "--out", out, "--bpm", str(bpm)],
        dry_run=dry_run,
    )["result"]


def write_automation(
    path: str,
    out: str,
    target: str,
    points_json: str,
    *,
    track_index: int | None = None,
    track_name: str | None = None,
    return_track_index: int | None = None,
    main: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    args = ["set", "automation", "write", "--path", path, "--out", out, "--target", target]
    if track_index is not None:
        args.extend(["--track-index", str(track_index)])
    if track_name is not None:
        args.extend(["--track-name", track_name])
    if return_track_index is not None:
        args.extend(["--return-track-index", str(return_track_index)])
    if main:
        args.append("--main")
    args.extend(["--points-json", points_json])
    return run_ableton_cli(args, dry_run=dry_run)["result"]


def create_group(
    path: str,
    out: str,
    name: str,
    track_indices: list[int] | tuple[int, ...],
    *,
    color: int = 0,
    dry_run: bool = False,
) -> dict[str, Any]:
    args = ["set", "group", "create", "--path", path, "--out", out, "--name", name]
    for idx in track_indices:
        args.extend(["--track-index", str(idx)])
    args.extend(["--color", str(color)])
    return run_ableton_cli(args, dry_run=dry_run)["result"]


def replace_locators(
    path: str,
    out: str,
    locators_json: str,
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    args = [
        "set",
        "locators",
        "replace",
        "--path",
        path,
        "--out",
        out,
        "--locators-json",
        locators_json,
    ]
    return run_ableton_cli(args, dry_run=dry_run)["result"]


def shape_automation(
    path: str,
    out: str,
    target: str,
    shape: str,
    from_value: float,
    to_value: float,
    *,
    start: float = 0.0,
    length: float = 4.0,
    resolution: int = 16,
    rate: float = 1.0,
    curved: bool = False,
    track_index: int | None = None,
    track_name: str | None = None,
    return_track_index: int | None = None,
    main: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    args = [
        "set",
        "automation",
        "shape",
        "--path",
        path,
        "--out",
        out,
        "--target",
        target,
        "--shape",
        shape,
        "--from",
        str(from_value),
        "--to",
        str(to_value),
        "--start",
        str(start),
        "--length",
        str(length),
        "--resolution",
        str(resolution),
        "--rate",
        str(rate),
    ]
    if curved:
        args.append("--curved")
    if track_index is not None:
        args.extend(["--track-index", str(track_index)])
    if track_name is not None:
        args.extend(["--track-name", track_name])
    if return_track_index is not None:
        args.extend(["--return-track-index", str(return_track_index)])
    if main:
        args.append("--main")
    return run_ableton_cli(args, dry_run=dry_run)["result"]


def list_schema_types(
    app_path: Path | None = None,
    *,
    query: str | None = None,
) -> dict[str, Any]:
    """Read the latest Live 12 .als XML schema shipped inside Ableton Live 12.app."""
    app = find_ableton_app(app_path)
    schema_dir = app / "Contents" / "App-Resources" / "Schema"
    files = sorted(schema_dir.glob("*.txt"))
    if not files:
        raise RuntimeError(f"No schema files found in {schema_dir}")
    latest = files[-1]
    text = latest.read_text(encoding="utf-8", errors="ignore")
    tags = re.findall(r"^\t<([A-Za-z0-9_]+)>", text, re.MULTILINE)
    if query:
        needle = query.strip().lower()
        tags = [t for t in tags if needle in t.lower()]
    return {"schema_file": str(latest), "count": len(tags), "types": tags}
