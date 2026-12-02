"""Headless macOS menu bar automation for Ableton Live via agent-desktop AX trees."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

MENU_PRESETS: dict[str, tuple[str, str]] = {
    "save": ("File", "Save Live Set"),
    "save-as": ("File", "Save Live Set As..."),
    "collect-and-save": ("File", "Collect All and Save"),
    "export": ("File", "Export Audio/Video..."),
    "freeze": ("Edit", "Freeze Track"),
    "bounce": ("Edit", "Bounce Track in Place"),
    "bounce-new": ("Edit", "Bounce to New Track"),
    "consolidate": ("Edit", "Consolidate"),
    "group": ("Edit", "Group"),
    "ungroup": ("Edit", "Ungroup"),
    "audio-engine": ("Options", "Audio Engine On"),
}


def find_agent_desktop() -> str:
    """Locate the installed agent-desktop binary."""
    exe = shutil.which("agent-desktop")
    if exe:
        return exe
    candidate = Path.home() / ".local" / "bin" / "agent-desktop"
    if candidate.is_file():
        return str(candidate)
    raise RuntimeError(
        "agent-desktop binary not found in PATH. Install agent-desktop for Live menu automation."
    )


def _run_agent_desktop(args: list[str]) -> dict[str, Any]:
    exe = find_agent_desktop()
    proc = subprocess.run([exe, *args], capture_output=True, text=True, check=False)
    stdout = proc.stdout.strip()
    if not stdout:
        raise RuntimeError(
            f"agent-desktop exited with {proc.returncode} and no output: {proc.stderr.strip()}"
        )
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid JSON from agent-desktop: {stdout[:200]}") from exc
    if not payload.get("ok", False):
        err = payload.get("error") or {}
        code = err.get("code", "DESKTOP_ERROR")
        msg = err.get("message", "agent-desktop command failed")
        suggestion = err.get("suggestion", "")
        raise RuntimeError(f"{code}: {msg}" + (f" ({suggestion})" if suggestion else ""))
    return payload


def extract_menu_items(tree: dict[str, Any]) -> list[dict[str, Any]]:
    """Flatten an agent-desktop menubar AX tree into actionable menu items."""
    items: list[dict[str, Any]] = []

    def _walk(node: dict[str, Any], top_menu: str, trail: list[str]) -> None:
        role = str(node.get("role") or "")
        name = str(node.get("name") or "")
        children = node.get("children") or []
        next_top = top_menu
        next_trail = trail
        if role in ("menu", "menuitem") and name:
            if not next_top:
                next_top = name
            if not next_trail or next_trail[-1] != name:
                next_trail = [*next_trail, name]
        if role == "menuitem" and name and not children:
            states = node.get("states") or []
            items.append(
                {
                    "ref_id": node.get("ref_id"),
                    "menu": next_top,
                    "name": name,
                    "path": " > ".join(next_trail),
                    "enabled": "disabled" not in states,
                }
            )
        for child in children:
            if isinstance(child, dict):
                _walk(child, next_top, next_trail)

    _walk(tree, "", [])
    return items


def snapshot_live_menubar(app_name: str = "Live") -> dict[str, Any]:
    """Capture a fresh interactive menubar snapshot for Ableton Live."""
    payload = _run_agent_desktop(
        ["snapshot", "--app", app_name, "--surface", "menubar", "-i", "--compact"]
    )
    return payload["data"]


def list_menu_items(
    *,
    query: str | None = None,
    enabled_only: bool = False,
    app_name: str = "Live",
) -> dict[str, Any]:
    """List Ableton Live menubar items via agent-desktop."""
    data = snapshot_live_menubar(app_name=app_name)
    items = extract_menu_items(data.get("tree") or {})
    if enabled_only:
        items = [item for item in items if item["enabled"]]
    if query:
        needle = query.strip().lower()
        items = [
            item
            for item in items
            if needle in item["name"].lower() or needle in item["path"].lower()
        ]
    return {
        "app": app_name,
        "snapshot_id": data.get("snapshot_id"),
        "count": len(items),
        "items": items,
    }


def click_menu_item(
    menu_name: str,
    item_name: str,
    *,
    app_name: str = "Live",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Find a Live menubar item in a fresh snapshot and click it headlessly."""
    data = snapshot_live_menubar(app_name=app_name)
    items = extract_menu_items(data.get("tree") or {})
    target_menu = menu_name.strip().lower()
    target_item = item_name.strip().lower()
    matches = [
        item
        for item in items
        if item["menu"].lower() == target_menu and item["name"].lower() == target_item
    ]
    if not matches:
        raise RuntimeError(
            f"Menu item not found: {menu_name} > {item_name}. "
            "Run `cli-anything-ableton menu list` to inspect available items."
        )
    chosen = matches[0]
    if not chosen["enabled"]:
        raise RuntimeError(
            f"Menu item is currently disabled in Live: {chosen['path']} ({chosen['ref_id']})."
        )
    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "app": app_name,
            "menu": chosen["menu"],
            "item": chosen["name"],
            "path": chosen["path"],
            "ref_id": chosen["ref_id"],
            "enabled": True,
        }
    clicked = _run_agent_desktop(["click", str(chosen["ref_id"])])
    return {
        "ok": True,
        "dry_run": False,
        "app": app_name,
        "menu": chosen["menu"],
        "item": chosen["name"],
        "path": chosen["path"],
        "ref_id": chosen["ref_id"],
        "agent_desktop": clicked.get("data"),
    }
