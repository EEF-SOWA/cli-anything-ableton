"""Stateful session management with locked JSON persistence and undo/redo."""

from __future__ import annotations

import copy
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_SESSION_PATH = Path.home() / ".config" / "cli-anything-ableton" / "session.json"


def _locked_save_json(path: str | Path, data: Any, **dump_kwargs: Any) -> None:
    """Atomically write JSON with exclusive file locking."""
    target = os.path.abspath(str(path))
    try:
        f = open(target, "r+", encoding="utf-8")
    except FileNotFoundError:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        f = open(target, "w", encoding="utf-8")
    with f:
        locked = False
        try:
            import fcntl

            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            locked = True
        except (ImportError, OSError):
            pass
        try:
            f.seek(0)
            f.truncate()
            json.dump(data, f, **dump_kwargs)
            f.flush()
        finally:
            if locked:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)


@dataclass
class SessionState:
    als_path: str | None = None
    selected_track: int = 0
    selected_device: int = 0
    modified: bool = False
    history: list[dict[str, Any]] = field(default_factory=list)
    redo_stack: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "als_path": self.als_path,
            "selected_track": self.selected_track,
            "selected_device": self.selected_device,
            "modified": self.modified,
            "history": self.history,
            "redo_stack": self.redo_stack,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> SessionState:
        return cls(
            als_path=raw.get("als_path"),
            selected_track=int(raw.get("selected_track", 0)),
            selected_device=int(raw.get("selected_device", 0)),
            modified=bool(raw.get("modified", False)),
            history=list(raw.get("history", [])),
            redo_stack=list(raw.get("redo_stack", [])),
        )

    def _snapshot(self) -> dict[str, Any]:
        return {
            "als_path": self.als_path,
            "selected_track": self.selected_track,
            "selected_device": self.selected_device,
            "modified": self.modified,
        }

    def record(self, action: str, details: dict[str, Any] | None = None) -> None:
        self.history.append(
            {
                "action": action,
                "timestamp": time.time(),
                "details": copy.deepcopy(details or {}),
                "prev": self._snapshot(),
            }
        )
        self.redo_stack.clear()
        self.modified = True

    def undo(self) -> dict[str, Any]:
        if not self.history:
            raise ValueError("Nothing to undo")
        entry = self.history.pop()
        self.redo_stack.append(
            {
                "action": entry["action"],
                "timestamp": entry["timestamp"],
                "details": entry["details"],
                "next": self._snapshot(),
            }
        )
        prev = entry["prev"]
        self.als_path = prev["als_path"]
        self.selected_track = int(prev["selected_track"])
        self.selected_device = int(prev["selected_device"])
        self.modified = bool(prev["modified"])
        return {"undone": entry["action"], "state": self._snapshot()}

    def redo(self) -> dict[str, Any]:
        if not self.redo_stack:
            raise ValueError("Nothing to redo")
        entry = self.redo_stack.pop()
        self.history.append(
            {
                "action": entry["action"],
                "timestamp": entry["timestamp"],
                "details": entry["details"],
                "prev": self._snapshot(),
            }
        )
        nxt = entry["next"]
        self.als_path = nxt["als_path"]
        self.selected_track = int(nxt["selected_track"])
        self.selected_device = int(nxt["selected_device"])
        self.modified = bool(nxt["modified"])
        return {"redone": entry["action"], "state": self._snapshot()}


def load_session(path: Path | None = None) -> SessionState:
    target = path or DEFAULT_SESSION_PATH
    if not target.is_file():
        return SessionState()
    raw = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return SessionState()
    return SessionState.from_dict(raw)


def save_session(state: SessionState, path: Path | None = None, *, dry_run: bool = False) -> Path:
    target = path or DEFAULT_SESSION_PATH
    if not dry_run:
        _locked_save_json(target, state.to_dict(), indent=2)
    return target
