from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from cli_anything.ableton.ableton_cli import cli
from cli_anything.ableton.core import backend, liveset
from cli_anything.ableton.core.session import SessionState, load_session, save_session


def test_session_record_undo_redo_and_persistence(tmp_path: Path) -> None:
    session_file = tmp_path / "session.json"
    state = SessionState()
    state.record("session.open", {"als_path": "/tmp/demo.als"})
    state.als_path = "/tmp/demo.als"
    state.record("session.select", {"track": 2})
    state.selected_track = 2

    save_session(state, session_file)
    reloaded = load_session(session_file)
    assert reloaded.als_path == "/tmp/demo.als"
    assert reloaded.selected_track == 2

    undone = reloaded.undo()
    assert undone["undone"] == "session.select"
    assert reloaded.selected_track == 0

    redone = reloaded.redo()
    assert redone["redone"] == "session.select"
    assert reloaded.selected_track == 2


def test_session_undo_redo_empty_raises() -> None:
    state = SessionState()
    with pytest.raises(ValueError, match="Nothing to undo"):
        state.undo()
    with pytest.raises(ValueError, match="Nothing to redo"):
        state.redo()


def test_save_session_dry_run_writes_nothing(tmp_path: Path) -> None:
    session_file = tmp_path / "dry.json"
    state = SessionState(als_path="/tmp/x.als", modified=True)
    save_session(state, session_file, dry_run=True)
    assert not session_file.exists()


def test_find_ableton_cli_and_app_errors(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="not found"):
        backend.find_ableton_app(tmp_path / "Missing.app")
    assert Path(backend.find_ableton_cli()).is_file()


def test_lom_commands_passthrough_and_selectors(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: list[tuple[list[str], bool]] = []

    def fake_run(args: list[str], *, dry_run: bool = False) -> dict[str, Any]:
        calls.append((args, dry_run))
        return {"ok": True, "result": {"forwarded": args, "dry_run": dry_run}}

    monkeypatch.setattr(backend, "run_ableton_cli", fake_run)
    runner = CliRunner()
    sess = str(tmp_path / "sess.json")

    cases = [
        (
            ["--json", "--session", sess, "lom", "get", "track", "--track", "1", "--clip", "2"],
            ["lom", "get", "track", "--track", "1", "--clip", "2"],
            False,
        ),
        (
            [
                "--json",
                "--dry-run",
                "--session",
                sess,
                "lom",
                "set",
                "song",
                "tempo",
                "128",
                "--scene",
                "0",
            ],
            ["lom", "set", "song", "tempo", "128", "--scene", "0"],
            True,
        ),
        (
            [
                "--json",
                "--session",
                sess,
                "lom",
                "call",
                "clip",
                "fire",
                "arg1",
                "--device-track",
                "0",
                "--device",
                "1",
                "--chain",
                "2",
                "--note",
                "36",
                "--parameter",
                "3",
                "--index",
                "4",
            ],
            [
                "lom",
                "call",
                "clip",
                "fire",
                "arg1",
                "--device-track",
                "0",
                "--device",
                "1",
                "--chain",
                "2",
                "--note",
                "36",
                "--parameter",
                "3",
                "--index",
                "4",
            ],
            False,
        ),
        (
            ["--json", "--session", sess, "lom", "query", "song", "get_beats", "4"],
            ["lom", "query", "song", "get_beats", "4"],
            False,
        ),
        (
            ["--json", "--session", sess, "lom", "describe", "device", "--track", "0", "--device", "0"],
            ["lom", "describe", "device", "--track", "0", "--device", "0"],
            False,
        ),
    ]

    for argv, expected_args, expected_dry in cases:
        res = runner.invoke(cli, argv)
        assert res.exit_code == 0, res.output
        data = json.loads(res.output)
        assert data["forwarded"] == expected_args
        assert data["dry_run"] is expected_dry

    assert len(calls) == len(cases)


def test_device_commands_passthrough(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def fake_run(args: list[str], *, dry_run: bool = False) -> dict[str, Any]:
        return {"ok": True, "result": {"forwarded": args, "dry_run": dry_run}}

    monkeypatch.setattr(backend, "run_ableton_cli", fake_run)
    runner = CliRunner()
    sess = str(tmp_path / "sess.json")

    cases = [
        (["--json", "--session", sess, "device", "list"], ["tracks", "list"], False),
        (
            ["--json", "--session", sess, "device", "list", "--main"],
            ["master", "devices", "list"],
            False,
        ),
        (
            ["--json", "--session", sess, "device", "params", "--track-index", "0", "--device-index", "1"],
            ["device", "parameters", "list", "--track-index", "0", "--device-index", "1"],
            False,
        ),
        (
            [
                "--json",
                "--dry-run",
                "--session",
                sess,
                "device",
                "set",
                "0.75",
                "--track-index",
                "0",
                "--device-name",
                "EQ Eight",
                "--parameter-index",
                "2",
            ],
            [
                "device",
                "parameter",
                "set",
                "--track-index",
                "0",
                "--device-name",
                "EQ Eight",
                "--parameter-index",
                "2",
                "0.75",
            ],
            True,
        ),
        (
            [
                "--json",
                "--session",
                sess,
                "device",
                "set-display",
                "--track-index",
                "0",
                "--device-index",
                "0",
                "--parameter-name",
                "Threshold",
                "--",
                "-6.0",
            ],
            [
                "device",
                "parameter",
                "set-display",
                "--track-index",
                "0",
                "--device-index",
                "0",
                "--parameter-name",
                "Threshold",
                "-6.0",
            ],
            False,
        ),
        (
            [
                "--json",
                "--session",
                sess,
                "device",
                "select",
                "Peak",
                "--main",
                "--device-index",
                "0",
                "--parameter-name",
                "Model",
            ],
            [
                "device",
                "parameter",
                "select",
                "--main",
                "--device-index",
                "0",
                "--parameter-name",
                "Model",
                "Peak",
            ],
            False,
        ),
        (
            [
                "--json",
                "--dry-run",
                "--session",
                sess,
                "device",
                "insert",
                "Compressor",
                "--track-index",
                "1",
                "--index",
                "0",
            ],
            ["device", "insert", "--track-index", "1", "--index", "0", "Compressor"],
            True,
        ),
        (
            [
                "--json",
                "--dry-run",
                "--session",
                sess,
                "device",
                "delete",
                "--track-index",
                "1",
                "--device-index",
                "0",
            ],
            ["device", "delete", "--track-index", "1", "--device-index", "0"],
            True,
        ),
    ]

    for argv, expected_args, expected_dry in cases:
        res = runner.invoke(cli, argv)
        assert res.exit_code == 0, res.output
        data = json.loads(res.output)
        assert data["forwarded"] == expected_args
        assert data["dry_run"] is expected_dry


def test_set_group_locators_shape_passthrough(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def fake_run(args: list[str], *, dry_run: bool = False) -> dict[str, Any]:
        return {"ok": True, "result": {"forwarded": args, "dry_run": dry_run}}

    monkeypatch.setattr(liveset, "run_ableton_cli", fake_run)
    runner = CliRunner()
    sess = tmp_path / "sess.json"

    res_group = runner.invoke(
        cli,
        [
            "--json",
            "--dry-run",
            "--session",
            str(sess),
            "set",
            "group",
            "--path",
            "in.als",
            "--out",
            "out.als",
            "--name",
            "Drums",
            "--track-index",
            "0",
            "--track-index",
            "1",
            "--color",
            "5",
        ],
    )
    assert res_group.exit_code == 0, res_group.output
    assert json.loads(res_group.output)["forwarded"] == [
        "set",
        "group",
        "create",
        "--path",
        "in.als",
        "--out",
        "out.als",
        "--name",
        "Drums",
        "--track-index",
        "0",
        "--track-index",
        "1",
        "--color",
        "5",
    ]

    res_loc = runner.invoke(
        cli,
        [
            "--json",
            "--dry-run",
            "--session",
            str(sess),
            "set",
            "locators",
            "--path",
            "in.als",
            "--out",
            "out.als",
            "--locators-json",
            '[{"time":0,"name":"Intro"}]',
        ],
    )
    assert res_loc.exit_code == 0, res_loc.output
    assert json.loads(res_loc.output)["forwarded"] == [
        "set",
        "locators",
        "replace",
        "--path",
        "in.als",
        "--out",
        "out.als",
        "--locators-json",
        '[{"time":0,"name":"Intro"}]',
    ]

    res_shape = runner.invoke(
        cli,
        [
            "--json",
            "--dry-run",
            "--session",
            str(sess),
            "set",
            "shape",
            "--path",
            "in.als",
            "--out",
            "out.als",
            "--target",
            "mixer.volume",
            "--shape",
            "scurve",
            "--from",
            "0.2",
            "--to",
            "0.85",
            "--track-index",
            "0",
            "--curved",
        ],
    )
    assert res_shape.exit_code == 0, res_shape.output
    forwarded = json.loads(res_shape.output)["forwarded"]
    assert forwarded[:5] == ["set", "automation", "shape", "--path", "in.als"]
    assert "--curved" in forwarded
    assert "--track-index" in forwarded
    assert not sess.exists()


def test_desktop_menu_extract_and_click(monkeypatch: pytest.MonkeyPatch) -> None:
    from cli_anything.ableton.core import desktop_menu

    fake_tree = {
        "role": "menu",
        "children": [
            {
                "role": "menuitem",
                "name": "File",
                "children": [
                    {
                        "role": "menu",
                        "name": "File",
                        "children": [
                            {"role": "menuitem", "name": "Save Live Set", "ref_id": "@s1:e1"},
                            {
                                "role": "menuitem",
                                "name": "Export MIDI Clip...",
                                "ref_id": "@s1:e2",
                                "states": ["disabled"],
                            },
                        ],
                    }
                ],
            }
        ],
    }
    clicked: list[list[str]] = []

    def _fake_run(args: list[str]) -> dict[str, object]:
        if args[0] == "snapshot":
            return {"ok": True, "data": {"snapshot_id": "s1", "tree": fake_tree}}
        clicked.append(args)
        return {"ok": True, "data": {"clicked": args[1]}}

    monkeypatch.setattr(desktop_menu, "_run_agent_desktop", _fake_run)

    listed = desktop_menu.list_menu_items(query="save")
    assert listed["count"] == 1
    assert listed["items"][0]["ref_id"] == "@s1:e1"

    dry = desktop_menu.click_menu_item("File", "Save Live Set", dry_run=True)
    assert dry["dry_run"] is True
    assert clicked == []

    live_click = desktop_menu.click_menu_item("File", "Save Live Set", dry_run=False)
    assert live_click["ok"] is True
    assert clicked == [["click", "@s1:e1"]]

    with pytest.raises(RuntimeError, match="disabled"):
        desktop_menu.click_menu_item("File", "Export MIDI Clip...")
