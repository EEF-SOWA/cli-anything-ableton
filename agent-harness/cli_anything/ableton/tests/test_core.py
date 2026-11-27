from __future__ import annotations

from pathlib import Path

import pytest

from cli_anything.ableton.core import backend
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
