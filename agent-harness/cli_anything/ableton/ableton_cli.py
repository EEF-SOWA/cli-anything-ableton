"""CLI-Anything Ableton Live 12 harness entry point (one-shot Click + REPL)."""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path
from typing import Any

import click

from cli_anything.ableton import __version__
from cli_anything.ableton.core import backend, desktop_menu, liveset, plugins_db
from cli_anything.ableton.core.session import (
    DEFAULT_SESSION_PATH,
    SessionState,
    load_session,
    save_session,
)
from cli_anything.ableton.utils.repl_skin import ReplSkin


class _Ctx:
    def __init__(self, json_mode: bool, dry_run: bool, session_path: Path) -> None:
        self.json_mode = json_mode
        self.dry_run = dry_run
        self.session_path = session_path
        self.state: SessionState = load_session(session_path)


def _emit(ctx: _Ctx, payload: Any, *, human_fn: Any = None) -> None:
    if ctx.json_mode:
        click.echo(json.dumps(payload, indent=2, default=str))
        return
    if human_fn is not None:
        human_fn(payload)
    else:
        click.echo(json.dumps(payload, indent=2, default=str))


def _fail(ctx: _Ctx, exc: Exception) -> None:
    if ctx.json_mode:
        click.echo(json.dumps({"ok": False, "error": str(exc)}))
    else:
        click.echo(f"Error: {exc}", err=True)
    sys.exit(1)


@click.group(invoke_without_command=True)
@click.option("--json", "json_mode", is_flag=True, help="Output machine-readable JSON.")
@click.option("--dry-run", is_flag=True, help="Plan mutations without saving session or files.")
@click.option(
    "--session",
    "session_path",
    type=click.Path(dir_okay=False, path_type=Path),
    default=DEFAULT_SESSION_PATH,
    help="Path to persistent session JSON.",
)
@click.version_option(__version__, prog_name="cli-anything-ableton")
@click.pass_context
def cli(ctx: click.Context, json_mode: bool, dry_run: bool, session_path: Path) -> None:
    """Agent-usable CLI harness for Ableton Live 12."""
    ctx.obj = _Ctx(json_mode=json_mode, dry_run=dry_run, session_path=session_path)
    if ctx.invoked_subcommand is None:
        ctx.invoke(repl)


# ── Session commands ──────────────────────────────────────────────────


@cli.group("session")
def session_group() -> None:
    """Manage stateful harness session, selection, and undo/redo."""


@session_group.command("status")
@click.pass_obj
def session_status(ctx: _Ctx) -> None:
    _emit(ctx, {"session_path": str(ctx.session_path), **ctx.state.to_dict()})


@session_group.command("open")
@click.argument("als_path", type=click.Path(exists=True, dir_okay=False))
@click.pass_obj
def session_open(ctx: _Ctx, als_path: str) -> None:
    try:
        resolved = str(Path(als_path).resolve())
        ctx.state.record("session.open", {"als_path": resolved})
        ctx.state.als_path = resolved
        save_session(ctx.state, ctx.session_path, dry_run=ctx.dry_run)
        _emit(ctx, {"ok": True, "dry_run": ctx.dry_run, "als_path": resolved})
    except Exception as exc:
        _fail(ctx, exc)


@session_group.command("select")
@click.option("--track", type=int, default=None, help="0-based track index.")
@click.option("--device", type=int, default=None, help="0-based device index.")
@click.pass_obj
def session_select(ctx: _Ctx, track: int | None, device: int | None) -> None:
    try:
        ctx.state.record("session.select", {"track": track, "device": device})
        if track is not None:
            ctx.state.selected_track = track
        if device is not None:
            ctx.state.selected_device = device
        save_session(ctx.state, ctx.session_path, dry_run=ctx.dry_run)
        _emit(
            ctx,
            {
                "ok": True,
                "dry_run": ctx.dry_run,
                "selected_track": ctx.state.selected_track,
                "selected_device": ctx.state.selected_device,
            },
        )
    except Exception as exc:
        _fail(ctx, exc)


@session_group.command("undo")
@click.pass_obj
def session_undo(ctx: _Ctx) -> None:
    try:
        res = ctx.state.undo()
        save_session(ctx.state, ctx.session_path, dry_run=ctx.dry_run)
        _emit(ctx, {"ok": True, "dry_run": ctx.dry_run, **res})
    except Exception as exc:
        _fail(ctx, exc)


@session_group.command("redo")
@click.pass_obj
def session_redo(ctx: _Ctx) -> None:
    try:
        res = ctx.state.redo()
        save_session(ctx.state, ctx.session_path, dry_run=ctx.dry_run)
        _emit(ctx, {"ok": True, "dry_run": ctx.dry_run, **res})
    except Exception as exc:
        _fail(ctx, exc)


# ── Offline .als & Schema commands ────────────────────────────────────


@cli.group("set")
def set_group() -> None:
    """Offline Ableton Live Set (.als) and XML Schema operations."""


@set_group.command("inspect")
@click.option("--path", "als_path", default=None, help="Path to .als (defaults to session).")
@click.pass_obj
def set_inspect(ctx: _Ctx, als_path: str | None) -> None:
    try:
        target = als_path or ctx.state.als_path
        if not target:
            raise ValueError("Pass --path or open a set first with `session open`.")
        _emit(ctx, liveset.inspect_set(target))
    except Exception as exc:
        _fail(ctx, exc)


@set_group.command("lint")
@click.option("--path", "als_path", default=None, help="Path to .als (defaults to session).")
@click.pass_obj
def set_lint(ctx: _Ctx, als_path: str | None) -> None:
    try:
        target = als_path or ctx.state.als_path
        if not target:
            raise ValueError("Pass --path or open a set first with `session open`.")
        _emit(ctx, liveset.lint_set(target))
    except Exception as exc:
        _fail(ctx, exc)


@set_group.command("diff")
@click.option("--from", "from_path", required=True, help="Earlier .als path.")
@click.option("--to", "to_path", required=True, help="Later .als path.")
@click.pass_obj
def set_diff(ctx: _Ctx, from_path: str, to_path: str) -> None:
    try:
        _emit(ctx, liveset.diff_sets(from_path, to_path))
    except Exception as exc:
        _fail(ctx, exc)


@set_group.command("tempo")
@click.option("--path", "als_path", default=None, help="Input .als path (defaults to session).")
@click.option("--out", required=True, help="New output .als path.")
@click.option("--bpm", type=float, required=True, help="Tempo in BPM (20-999).")
@click.pass_obj
def set_tempo_cmd(ctx: _Ctx, als_path: str | None, out: str, bpm: float) -> None:
    try:
        target = als_path or ctx.state.als_path
        if not target:
            raise ValueError("Pass --path or open a set first with `session open`.")
        res = liveset.set_tempo(target, out, bpm, dry_run=ctx.dry_run)
        if not ctx.dry_run:
            ctx.state.record("set.tempo", {"from": target, "out": out, "bpm": bpm})
            ctx.state.als_path = str(Path(out).resolve())
            save_session(ctx.state, ctx.session_path, dry_run=False)
        _emit(ctx, res)
    except Exception as exc:
        _fail(ctx, exc)


@set_group.command("automation")
@click.option("--path", "als_path", default=None, help="Input .als path (defaults to session).")
@click.option("--out", required=True, help="New output .als path.")
@click.option("--target", required=True, help="mixer.volume | mixer.pan | mixer.tempo | send.<n> | device.<i>.<Tag>")
@click.option("--points-json", required=True, help="JSON array of {time, value, curve_control_*}")
@click.option("--track-index", type=int, default=None)
@click.option("--track-name", type=str, default=None)
@click.option("--return-track-index", type=int, default=None)
@click.option("--main", is_flag=True)
@click.pass_obj
def set_automation_cmd(
    ctx: _Ctx,
    als_path: str | None,
    out: str,
    target: str,
    points_json: str,
    track_index: int | None,
    track_name: str | None,
    return_track_index: int | None,
    main: bool,
) -> None:
    try:
        src = als_path or ctx.state.als_path
        if not src:
            raise ValueError("Pass --path or open a set first with `session open`.")
        res = liveset.write_automation(
            src,
            out,
            target,
            points_json,
            track_index=track_index,
            track_name=track_name,
            return_track_index=return_track_index,
            main=main,
            dry_run=ctx.dry_run,
        )
        if not ctx.dry_run:
            ctx.state.record("set.automation", {"from": src, "out": out, "target": target})
            ctx.state.als_path = str(Path(out).resolve())
            save_session(ctx.state, ctx.session_path, dry_run=False)
        _emit(ctx, res)
    except Exception as exc:
        _fail(ctx, exc)


@set_group.command("group")
@click.option("--path", "als_path", default=None, help="Input .als path (defaults to session).")
@click.option("--out", required=True, help="New output .als path.")
@click.option("--name", required=True, help="Group track name.")
@click.option(
    "--track-index",
    "track_indices",
    type=int,
    multiple=True,
    required=True,
    help="Track indices to group (repeatable).",
)
@click.option("--color", type=int, default=0, help="Group track color index.")
@click.pass_obj
def set_group_cmd(
    ctx: _Ctx,
    als_path: str | None,
    out: str,
    name: str,
    track_indices: tuple[int, ...],
    color: int,
) -> None:
    """Create a track group in an offline .als Live Set."""
    try:
        src = als_path or ctx.state.als_path
        if not src:
            raise ValueError("Pass --path or open a set first with `session open`.")
        res = liveset.create_group(
            src, out, name, track_indices, color=color, dry_run=ctx.dry_run
        )
        if not ctx.dry_run:
            ctx.state.record(
                "set.group", {"from": src, "out": out, "name": name, "tracks": list(track_indices)}
            )
            ctx.state.als_path = str(Path(out).resolve())
            save_session(ctx.state, ctx.session_path, dry_run=False)
        _emit(ctx, res)
    except Exception as exc:
        _fail(ctx, exc)


@set_group.command("locators")
@click.option("--path", "als_path", default=None, help="Input .als path (defaults to session).")
@click.option("--out", required=True, help="New output .als path.")
@click.option("--locators-json", required=True, help="JSON array of {time, name}.")
@click.pass_obj
def set_locators_cmd(
    ctx: _Ctx, als_path: str | None, out: str, locators_json: str
) -> None:
    """Replace arrangement locators in an offline .als Live Set."""
    try:
        src = als_path or ctx.state.als_path
        if not src:
            raise ValueError("Pass --path or open a set first with `session open`.")
        res = liveset.replace_locators(src, out, locators_json, dry_run=ctx.dry_run)
        if not ctx.dry_run:
            ctx.state.record("set.locators", {"from": src, "out": out})
            ctx.state.als_path = str(Path(out).resolve())
            save_session(ctx.state, ctx.session_path, dry_run=False)
        _emit(ctx, res)
    except Exception as exc:
        _fail(ctx, exc)


@set_group.command("shape")
@click.option("--path", "als_path", default=None, help="Input .als path (defaults to session).")
@click.option("--out", required=True, help="New output .als path.")
@click.option("--target", required=True, help="Automation target.")
@click.option("--shape", "shape_name", required=True, help="ramp|exp|scurve|lfo-sine|...")
@click.option("--from", "from_value", type=float, required=True, help="Starting value.")
@click.option("--to", "to_value", type=float, required=True, help="Ending value.")
@click.option("--start", type=float, default=0.0, help="Start beat.")
@click.option("--length", type=float, default=4.0, help="Duration in beats.")
@click.option("--resolution", type=int, default=16, help="Breakpoint count.")
@click.option("--rate", type=float, default=1.0, help="Cycles over length for LFO shapes.")
@click.option("--curved", is_flag=True, help="Pass --curved through for native Bezier curves.")
@click.option("--track-index", type=int, default=None)
@click.option("--track-name", type=str, default=None)
@click.option("--return-track-index", type=int, default=None)
@click.option("--main", is_flag=True)
@click.pass_obj
def set_shape_cmd(
    ctx: _Ctx,
    als_path: str | None,
    out: str,
    target: str,
    shape_name: str,
    from_value: float,
    to_value: float,
    start: float,
    length: float,
    resolution: int,
    rate: float,
    curved: bool,
    track_index: int | None,
    track_name: str | None,
    return_track_index: int | None,
    main: bool,
) -> None:
    """Write a shaped automation lane into an offline .als Live Set."""
    try:
        src = als_path or ctx.state.als_path
        if not src:
            raise ValueError("Pass --path or open a set first with `session open`.")
        res = liveset.shape_automation(
            src,
            out,
            target,
            shape_name,
            from_value,
            to_value,
            start=start,
            length=length,
            resolution=resolution,
            rate=rate,
            curved=curved,
            track_index=track_index,
            track_name=track_name,
            return_track_index=return_track_index,
            main=main,
            dry_run=ctx.dry_run,
        )
        if not ctx.dry_run:
            ctx.state.record(
                "set.shape", {"from": src, "out": out, "target": target, "shape": shape_name}
            )
            ctx.state.als_path = str(Path(out).resolve())
            save_session(ctx.state, ctx.session_path, dry_run=False)
        _emit(ctx, res)
    except Exception as exc:
        _fail(ctx, exc)


@set_group.command("schema")
@click.option("--query", default=None, help="Filter XML type names.")
@click.pass_obj
def set_schema_cmd(ctx: _Ctx, query: str | None) -> None:
    try:
        _emit(ctx, liveset.list_schema_types(query=query))
    except Exception as exc:
        _fail(ctx, exc)


# ── Offline Plugin DB commands ────────────────────────────────────────


@cli.group("plugins")
def plugins_group() -> None:
    """Query Ableton Live's scanned plug-in SQLite database."""


@plugins_group.command("list")
@click.option("--db", "db_path", default=None, help="Explicit Live-plugins-*.db path.")
@click.option("--format", "fmt", default="all", help="all | vst2 | vst3 | au")
@click.option("--query", default=None, help="Filter by name, vendor, path, or subcategory.")
@click.option("--include-disabled", is_flag=True, help="Include disabled plug-ins.")
@click.pass_obj
def plugins_list_cmd(
    ctx: _Ctx, db_path: str | None, fmt: str, query: str | None, include_disabled: bool
) -> None:
    try:
        _emit(
            ctx,
            plugins_db.list_plugins(
                db_path=db_path, fmt=fmt, query=query, include_disabled=include_disabled
            ),
        )
    except Exception as exc:
        _fail(ctx, exc)


# ── Live Object Model (LOM) commands ──────────────────────────────────


def _flag_args(options: dict[str, Any]) -> list[str]:
    args: list[str] = []
    for key, val in options.items():
        flag = "--" + key.replace("_", "-")
        if isinstance(val, bool):
            if val:
                args.append(flag)
        elif val is not None:
            args.extend([flag, str(val)])
    return args


def _lom_selector_options(fn: Any) -> Any:
    for opt in reversed(
        [
            click.option("--track", type=int, default=None, help="Track index (0-based)."),
            click.option("--clip", type=int, default=None, help="Clip index (0-based)."),
            click.option("--scene", type=int, default=None, help="Scene index (0-based)."),
            click.option(
                "--device-track", type=int, default=None, help="Track index of the device (0-based)."
            ),
            click.option("--device", type=int, default=None, help="Device index (0-based)."),
            click.option("--chain", type=int, default=None, help="Chain index (0-based)."),
            click.option("--note", type=int, default=None, help="Drum pad MIDI note (0-127)."),
            click.option("--parameter", type=int, default=None, help="Device parameter index (0-based)."),
            click.option(
                "--index",
                type=int,
                default=None,
                help="Take lane, groove pool, or cue point index (0-based).",
            ),
        ]
    ):
        fn = opt(fn)
    return fn


@cli.group("lom")
def lom_group() -> None:
    """Live Object Model (LOM) inspection and mutation via ableton-cli."""


@lom_group.command("get")
@click.argument("kind")
@_lom_selector_options
@click.pass_obj
def lom_get_cmd(ctx: _Ctx, kind: str, **selectors: Any) -> None:
    """Read whitelisted properties of one Live object."""
    try:
        args = ["lom", "get", kind, *_flag_args(selectors)]
        res = backend.run_ableton_cli(args, dry_run=ctx.dry_run)
        _emit(ctx, res.get("result", res))
    except Exception as exc:
        _fail(ctx, exc)


@lom_group.command("set")
@click.argument("kind")
@click.argument("prop")
@click.argument("value")
@_lom_selector_options
@click.pass_obj
def lom_set_cmd(ctx: _Ctx, kind: str, prop: str, value: str, **selectors: Any) -> None:
    """Set one whitelisted property of a Live object."""
    try:
        args = ["lom", "set", kind, prop, value, *_flag_args(selectors)]
        res = backend.run_ableton_cli(args, dry_run=ctx.dry_run)
        _emit(ctx, res.get("result", res))
    except Exception as exc:
        _fail(ctx, exc)


@lom_group.command("call")
@click.argument("kind")
@click.argument("method")
@click.argument("call_args", nargs=-1)
@_lom_selector_options
@click.pass_obj
def lom_call_cmd(
    ctx: _Ctx, kind: str, method: str, call_args: tuple[str, ...], **selectors: Any
) -> None:
    """Call one whitelisted method of a Live object."""
    try:
        args = ["lom", "call", kind, method, *call_args, *_flag_args(selectors)]
        res = backend.run_ableton_cli(args, dry_run=ctx.dry_run)
        _emit(ctx, res.get("result", res))
    except Exception as exc:
        _fail(ctx, exc)


@lom_group.command("query")
@click.argument("kind")
@click.argument("method")
@click.argument("query_args", nargs=-1)
@_lom_selector_options
@click.pass_obj
def lom_query_cmd(
    ctx: _Ctx, kind: str, method: str, query_args: tuple[str, ...], **selectors: Any
) -> None:
    """Call one whitelisted read-only method of a Live object."""
    try:
        args = ["lom", "query", kind, method, *query_args, *_flag_args(selectors)]
        res = backend.run_ableton_cli(args, dry_run=ctx.dry_run)
        _emit(ctx, res.get("result", res))
    except Exception as exc:
        _fail(ctx, exc)


@lom_group.command("describe")
@click.argument("kind")
@_lom_selector_options
@click.pass_obj
def lom_describe_cmd(ctx: _Ctx, kind: str, **selectors: Any) -> None:
    """List whitelisted properties and methods of a Live object."""
    try:
        args = ["lom", "describe", kind, *_flag_args(selectors)]
        res = backend.run_ableton_cli(args, dry_run=ctx.dry_run)
        _emit(ctx, res.get("result", res))
    except Exception as exc:
        _fail(ctx, exc)


# ── Live Device commands ──────────────────────────────────────────────


def _track_target_options(fn: Any) -> Any:
    for opt in reversed(
        [
            click.option("--track-index", type=int, default=None, help="Track index (0-based)."),
            click.option("--track-name", type=str, default=None, help="Exact track name."),
            click.option("--selected-track", is_flag=True, help="Use the currently selected track."),
            click.option("--track-query", type=str, default=None, help="Unique case-insensitive track query."),
            click.option("--track-ref", type=str, default=None, help="Session-local stable track reference."),
            click.option("--return-track-index", type=int, default=None, help="Return track index (0-based)."),
            click.option("--return-track-name", type=str, default=None, help="Exact return track name."),
            click.option("--main", is_flag=True, help="Target the main/master track."),
        ]
    ):
        fn = opt(fn)
    return fn


def _device_target_options(fn: Any) -> Any:
    for opt in reversed(
        [
            click.option("--device-index", type=int, default=None, help="Device index (0-based)."),
            click.option("--device-name", type=str, default=None, help="Exact device name."),
            click.option("--selected-device", is_flag=True, help="Use the currently selected device."),
            click.option("--device-query", type=str, default=None, help="Unique case-insensitive device query."),
            click.option("--device-ref", type=str, default=None, help="Session-local stable device reference."),
        ]
    ):
        fn = opt(fn)
    return fn


def _param_target_options(fn: Any) -> Any:
    for opt in reversed(
        [
            click.option("--parameter-index", type=int, default=None, help="Parameter index (0-based)."),
            click.option("--parameter-name", type=str, default=None, help="Exact parameter name."),
            click.option("--parameter-query", type=str, default=None, help="Unique case-insensitive parameter query."),
            click.option("--parameter-key", type=str, default=None, help="Stable synth/effect parameter key."),
            click.option("--parameter-ref", type=str, default=None, help="Session-local stable parameter reference."),
        ]
    ):
        fn = opt(fn)
    return fn


@cli.group("device")
def device_group() -> None:
    """Inspect and control Live track/master devices and parameters."""


@device_group.command("list")
@click.option("--main", is_flag=True, help="List devices on the master/main track.")
@click.pass_obj
def device_list_cmd(ctx: _Ctx, main: bool) -> None:
    """List track devices (`tracks list`) or master devices (`master devices list`)."""
    try:
        args = ["master", "devices", "list"] if main else ["tracks", "list"]
        res = backend.run_ableton_cli(args, dry_run=ctx.dry_run)
        _emit(ctx, res.get("result", res))
    except Exception as exc:
        _fail(ctx, exc)


@device_group.command("params")
@_track_target_options
@_device_target_options
@click.pass_obj
def device_params_cmd(ctx: _Ctx, **opts: Any) -> None:
    """List parameters of a device (`device parameters list`)."""
    try:
        args = ["device", "parameters", "list", *_flag_args(opts)]
        res = backend.run_ableton_cli(args, dry_run=ctx.dry_run)
        _emit(ctx, res.get("result", res))
    except Exception as exc:
        _fail(ctx, exc)


@device_group.command("set")
@click.argument("value", type=float)
@_track_target_options
@_device_target_options
@_param_target_options
@click.pass_obj
def device_set_cmd(ctx: _Ctx, value: float, **opts: Any) -> None:
    """Set a device parameter raw value (`device parameter set`)."""
    try:
        args = ["device", "parameter", "set", *_flag_args(opts), str(value)]
        res = backend.run_ableton_cli(args, dry_run=ctx.dry_run)
        _emit(ctx, res.get("result", res))
    except Exception as exc:
        _fail(ctx, exc)


@device_group.command("set-display")
@click.argument("value", type=float)
@_track_target_options
@_device_target_options
@_param_target_options
@click.pass_obj
def device_set_display_cmd(ctx: _Ctx, value: float, **opts: Any) -> None:
    """Set a device parameter in display units (`device parameter set-display`)."""
    try:
        args = ["device", "parameter", "set-display", *_flag_args(opts), str(value)]
        res = backend.run_ableton_cli(args, dry_run=ctx.dry_run)
        _emit(ctx, res.get("result", res))
    except Exception as exc:
        _fail(ctx, exc)


@device_group.command("select")
@click.argument("item")
@_track_target_options
@_device_target_options
@_param_target_options
@click.pass_obj
def device_select_cmd(ctx: _Ctx, item: str, **opts: Any) -> None:
    """Set a choice parameter by item name (`device parameter select`)."""
    try:
        args = ["device", "parameter", "select", *_flag_args(opts), item]
        res = backend.run_ableton_cli(args, dry_run=ctx.dry_run)
        _emit(ctx, res.get("result", res))
    except Exception as exc:
        _fail(ctx, exc)


@device_group.command("insert")
@click.argument("name")
@click.option("--index", type=int, default=None, help="Insertion index; -1 appends (Live 12.3+).")
@_track_target_options
@click.pass_obj
def device_insert_cmd(ctx: _Ctx, name: str, **opts: Any) -> None:
    """Insert a native Live device onto a track by name (`device insert`)."""
    try:
        args = ["device", "insert", *_flag_args(opts), name]
        res = backend.run_ableton_cli(args, dry_run=ctx.dry_run)
        _emit(ctx, res.get("result", res))
    except Exception as exc:
        _fail(ctx, exc)


@device_group.command("delete")
@_track_target_options
@_device_target_options
@click.pass_obj
def device_delete_cmd(ctx: _Ctx, **opts: Any) -> None:
    """Delete a top-level device from a track (`device delete`)."""
    try:
        args = ["device", "delete", *_flag_args(opts)]
        res = backend.run_ableton_cli(args, dry_run=ctx.dry_run)
        _emit(ctx, res.get("result", res))
    except Exception as exc:
        _fail(ctx, exc)


# ── Headless Menu Bar (agent-desktop) ─────────────────────────────────


@cli.group("menu")
def menu_group() -> None:
    """Trigger Ableton Live menu bar items headlessly via agent-desktop (Save, Export, Freeze...)."""


@menu_group.command("list")
@click.option("--query", default=None, help="Filter menu items by substring.")
@click.option("--enabled-only", is_flag=True, help="Show only enabled menu items.")
@click.option("--app", "app_name", default="Live", help="Target app name (default: Live).")
@click.pass_obj
def menu_list_cmd(ctx: _Ctx, query: str | None, enabled_only: bool, app_name: str) -> None:
    try:
        _emit(
            ctx,
            desktop_menu.list_menu_items(
                query=query, enabled_only=enabled_only, app_name=app_name
            ),
        )
    except Exception as exc:
        _fail(ctx, exc)


@menu_group.command("click")
@click.argument("menu_name")
@click.argument("item_name")
@click.option("--app", "app_name", default="Live", help="Target app name (default: Live).")
@click.pass_obj
def menu_click_cmd(ctx: _Ctx, menu_name: str, item_name: str, app_name: str) -> None:
    """Click an arbitrary Ableton Live menu bar item (e.g. `menu click File "Save Live Set"`)."""
    try:
        _emit(
            ctx,
            desktop_menu.click_menu_item(
                menu_name, item_name, app_name=app_name, dry_run=ctx.dry_run
            ),
        )
    except Exception as exc:
        _fail(ctx, exc)


def _register_menu_preset(cmd_name: str, menu_name: str, item_name: str) -> None:
    @menu_group.command(cmd_name, help=f"Trigger `{menu_name} > {item_name}` via agent-desktop.")
    @click.option("--app", "app_name", default="Live", help="Target app name (default: Live).")
    @click.pass_obj
    def _preset_cmd(ctx: _Ctx, app_name: str) -> None:
        try:
            _emit(
                ctx,
                desktop_menu.click_menu_item(
                    menu_name, item_name, app_name=app_name, dry_run=ctx.dry_run
                ),
            )
        except Exception as exc:
            _fail(ctx, exc)


for _preset_cmd_name, (_m_name, _i_name) in desktop_menu.MENU_PRESETS.items():
    _register_menu_preset(_preset_cmd_name, _m_name, _i_name)


# ── Live Runtime passthrough ──────────────────────────────────────────


@cli.command(
    "live",
    context_settings={"ignore_unknown_options": True, "allow_extra_args": True},
)
@click.argument("subargs", nargs=-1, type=click.UNPROCESSED)
@click.pass_obj
def live_passthrough(ctx: _Ctx, subargs: tuple[str, ...]) -> None:
    """Forward any live Remote Script command to `ableton-cli` (e.g. `live ping`, `live song info`)."""
    try:
        if not subargs:
            raise ValueError("Pass an ableton-cli subcommand, e.g. `live ping` or `live doctor`.")
        res = backend.run_ableton_cli(list(subargs), dry_run=ctx.dry_run)
        _emit(ctx, res)
    except Exception as exc:
        _fail(ctx, exc)


# ── REPL ──────────────────────────────────────────────────────────────


@cli.command("repl")
@click.pass_obj
def repl(ctx: _Ctx) -> None:
    """Start the interactive CLI-Anything REPL."""
    skin = ReplSkin("ableton", version=__version__)
    skin.print_banner()
    pt_session = skin.create_prompt_session()
    commands_help = {
        "session status|open|select|undo|redo": "Manage active .als & selection state",
        "set inspect|lint|diff|tempo|automation|group|locators|shape|schema": "Offline .als & Live 12 schema tools",
        "lom get|set|call|query|describe": "Live Object Model (LOM) inspection and mutation",
        "device list|params|set|set-display|select|insert|delete": "Live device & parameter control",
        "menu list|click|save|save-as|collect-and-save|export|freeze|bounce": "Headless Live menu bar via agent-desktop",
        "plugins list": "Query scanned VST2/VST3/AU plug-in database",
        "live <args...>": "Forward to ableton-cli Remote Script (ping, doctor, transport...)",
        "help": "Show this help",
        "exit / quit": "Exit REPL",
    }
    while True:
        try:
            proj = Path(ctx.state.als_path).name if ctx.state.als_path else ""
            raw = skin.get_input(pt_session, project_name=proj, modified=ctx.state.modified).strip()
        except (EOFError, KeyboardInterrupt):
            skin.print_goodbye()
            break
        if not raw:
            continue
        if raw in ("exit", "quit"):
            skin.print_goodbye()
            break
        if raw == "help":
            skin.help(commands_help)
            continue
        try:
            argv = shlex.split(raw)
            cli.main(args=argv, prog_name="cli-anything-ableton", standalone_mode=False)
        except SystemExit:
            pass
        except Exception as exc:
            skin.error(str(exc))


def main() -> None:
    cli()
