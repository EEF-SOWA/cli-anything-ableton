from __future__ import annotations

import gzip
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from click.testing import CliRunner

from cli_anything.ableton.ableton_cli import cli


def _resolve_cli(name: str) -> list[str]:
    """Resolve installed CLI command; falls back to python -m for dev."""
    force = os.environ.get("CLI_ANYTHING_FORCE_INSTALLED", "").strip() == "1"
    path = shutil.which(name)
    if path:
        print(f"[_resolve_cli] Using installed command: {path}")
        return [path]
    if force:
        raise RuntimeError(f"{name} not found in PATH. Install with: uv pip install -e .")
    module = name.replace("cli-anything-", "cli_anything.") + "." + name.split("-")[-1] + "_cli"
    print(f"[_resolve_cli] Falling back to: {sys.executable} -m {module}")
    return [sys.executable, "-m", module]


def _write_minimal_als(path: Path) -> Path:
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<Ableton MajorVersion="5" MinorVersion="12.0_12402" Creator="Ableton Live 12.4.6">
  <LiveSet>
    <NextPointeeId Value="100" />
    <Tracks>
      <MidiTrack Id="1">
        <Name><EffectiveName Value="1-MIDI" /><UserName Value="Synth" /></Name>
        <AutomationEnvelopes><Envelopes /></AutomationEnvelopes>
        <DeviceChain>
          <Mixer>
            <Volume>
              <Manual Value="0.85" />
              <MidiControllerRange><Min Value="0.0003162277571" /><Max Value="1.99526238" /></MidiControllerRange>
              <AutomationTarget Id="10" />
              <ModulationTarget Id="11" />
            </Volume>
            <Pan>
              <Manual Value="0" />
              <MidiControllerRange><Min Value="-1" /><Max Value="1" /></MidiControllerRange>
              <AutomationTarget Id="12" />
              <ModulationTarget Id="13" />
            </Pan>
          </Mixer>
          <DeviceChain><Devices /></DeviceChain>
        </DeviceChain>
      </MidiTrack>
    </Tracks>
    <MainTrack Id="2">
      <Name><EffectiveName Value="Main" /><UserName Value="" /></Name>
      <AutomationEnvelopes><Envelopes /></AutomationEnvelopes>
      <DeviceChain>
        <Mixer>
          <Tempo>
            <Manual Value="120" />
            <AutomationTarget Id="20" />
            <ModulationTarget Id="21" />
          </Tempo>
        </Mixer>
      </DeviceChain>
    </MainTrack>
  </LiveSet>
</Ableton>
"""
    path.write_bytes(gzip.compress(xml.encode("utf-8")))
    return path


class TestCLISubprocess:
    CLI_BASE = _resolve_cli("cli-anything-ableton")

    def _run(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(self.CLI_BASE + args, capture_output=True, text=True, check=False)

    def test_help(self) -> None:
        res = self._run(["--help"])
        assert res.returncode == 0
        assert "Ableton Live 12" in res.stdout

    def test_schema_and_plugins_json(self) -> None:
        schema_res = self._run(["--json", "set", "schema", "--query", "FloatEvent"])
        assert schema_res.returncode == 0, schema_res.stderr
        schema_data = json.loads(schema_res.stdout)
        assert "FloatEvent" in schema_data["types"]

        plugins_res = self._run(["--json", "plugins", "list", "--format", "vst3"])
        assert plugins_res.returncode == 0, plugins_res.stderr
        plugins_data = json.loads(plugins_res.stdout)
        assert plugins_data["count"] > 0

    def test_als_bezier_automation_and_session_auto_save(self, tmp_path: Path) -> None:
        src = _write_minimal_als(tmp_path / "in.als")
        out = tmp_path / "out.als"
        sess = tmp_path / "session.json"

        res = self._run(
            [
                "--json",
                "--session",
                str(sess),
                "set",
                "automation",
                "--path",
                str(src),
                "--out",
                str(out),
                "--track-index",
                "0",
                "--target",
                "mixer.volume",
                "--points-json",
                '[{"time":0,"value":0.5,"curve_control_1_x":0.5,"curve_control_1_y":0.0,'
                '"curve_control_2_x":0.5,"curve_control_2_y":1.0},{"time":8,"value":1.0}]',
            ]
        )
        assert res.returncode == 0, res.stderr
        assert out.is_file() and out.stat().st_size > 0
        root = ET.fromstring(gzip.decompress(out.read_bytes()))
        events = list(root.iter("FloatEvent"))
        assert events[1].get("CurveControl1X") == "0.5"
        assert events[1].get("CurveControl2Y") == "1"

        lint_res = self._run(["--json", "--session", str(sess), "set", "lint"])
        assert lint_res.returncode == 0, lint_res.stderr
        assert "findings" in json.loads(lint_res.stdout)

    def test_new_groups_help(self) -> None:
        for args, expected in (
            (["lom", "--help"], "describe"),
            (["device", "--help"], "set-display"),
            (["set", "--help"], "locators"),
            (["set", "group", "--help"], "--track-index"),
            (["set", "locators", "--help"], "--locators-json"),
            (["set", "shape", "--help"], "--curved"),
        ):
            res = self._run(args)
            assert res.returncode == 0, res.stderr
            assert expected in res.stdout

    def test_set_locators_and_shape_dry_run_subprocess(self, tmp_path: Path) -> None:
        src = _write_minimal_als(tmp_path / "in.als")
        out = tmp_path / "out.als"
        sess = tmp_path / "session.json"

        loc_res = self._run(
            [
                "--json",
                "--dry-run",
                "--session",
                str(sess),
                "set",
                "locators",
                "--path",
                str(src),
                "--out",
                str(out),
                "--locators-json",
                '[{"time":0,"name":"Intro"}]',
            ]
        )
        assert loc_res.returncode == 0, loc_res.stderr
        assert json.loads(loc_res.stdout)
        assert not out.exists()
        assert not sess.exists()

        shape_res = self._run(
            [
                "--json",
                "--dry-run",
                "--session",
                str(sess),
                "set",
                "shape",
                "--path",
                str(src),
                "--out",
                str(out),
                "--track-index",
                "0",
                "--target",
                "mixer.volume",
                "--shape",
                "scurve",
                "--from",
                "0.2",
                "--to",
                "0.85",
            ]
        )
        assert shape_res.returncode == 0, shape_res.stderr
        assert json.loads(shape_res.stdout)
        assert not out.exists()
        assert not sess.exists()

    def test_live_ableton_runtime_backend(self) -> None:
        ping_res = self._run(["--json", "live", "ping"])
        assert ping_res.returncode == 0, ping_res.stderr
        ping_data = json.loads(ping_res.stdout)
        assert ping_data["ok"] is True
        assert ping_data["result"]["protocol_version"] == 3

        desc_res = self._run(["--json", "lom", "describe", "song"])
        assert desc_res.returncode == 0, desc_res.stderr
        desc_data = json.loads(desc_res.stdout)
        assert "mod_mapping_device" in desc_data["props"]
        assert "sync_parameter_changes" in desc_data["methods"]

        sync_res = self._run(["--json", "lom", "call", "song", "sync_parameter_changes"])
        assert sync_res.returncode == 0, sync_res.stderr

        dev_res = self._run(["--json", "device", "list"])
        assert dev_res.returncode == 0, dev_res.stderr
        assert isinstance(json.loads(dev_res.stdout).get("tracks"), list)

    def test_live_agent_desktop_menu_dry_run(self) -> None:
        list_res = self._run(["--json", "menu", "list", "--query", "Save Live Set"])
        assert list_res.returncode == 0, list_res.stderr
        list_data = json.loads(list_res.stdout)
        assert list_data["count"] >= 1

        for preset in ("save", "export", "freeze"):
            dry_res = self._run(["--json", "--dry-run", "menu", preset])
            assert dry_res.returncode == 0, dry_res.stderr
            dry_data = json.loads(dry_res.stdout)
            assert dry_data["dry_run"] is True
            assert dry_data["enabled"] is True
            assert str(dry_data["ref_id"]).startswith("@")


def test_session_dry_run_via_cli_runner(tmp_path: Path) -> None:
    sess = tmp_path / "sess.json"
    runner = CliRunner()
    res = runner.invoke(
        cli, ["--json", "--dry-run", "--session", str(sess), "session", "select", "--track", "3"]
    )
    assert res.exit_code == 0, res.output
    assert json.loads(res.output)["dry_run"] is True
    assert not sess.exists()
