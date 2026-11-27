"""CLI-Anything Ableton Live 12 harness entry point (one-shot Click + REPL)."""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path
from typing import Any

import click

from cli_anything.ableton import __version__
from cli_anything.ableton.core import backend, liveset, plugins_db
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
        "set inspect|lint|diff|tempo|automation|schema": "Offline .als & Live 12 schema tools",
        "plugins list": "Query scanned VST2/VST3/AU plug-in database",
        "live <args...>": "Forward to ableton-cli Remote Script (ping, doctor, lom, transport...)",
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
