# Test Plan — cli-anything-ableton

## 1. Test Inventory Plan
- `tests/test_core.py`: 7 unit tests (session persistence, undo/redo, dry-run, backend discovery, `lom` group passthrough/selectors, `device` group passthrough, `set group`/`locators`/`shape` + `--curved` passthrough)
- `tests/test_full_e2e.py`: 6 E2E & subprocess tests (real Live 12 Schema XML, real `Live-plugins-*.db` query, real `.als` Bezier curve automation write + lint, `lom`/`device`/`set` help checks, `set locators`/`set shape` `--dry-run` subprocess tests, session `--dry-run`)

## 2. Unit Test Plan
- `core/session.py`: `SessionState.record/undo/redo`, `_locked_save_json`, `load_session`, `save_session(..., dry_run=True)`
- `core/backend.py`: `find_ableton_cli`, `find_ableton_app`, error propagation on non-zero/error JSON
- `ableton_cli.py` + `core/liveset.py`: `lom` (`get`/`set`/`call`/`query`/`describe` with all selectors), `device` (`list`/`params`/`set`/`set-display`/`select`/`insert`/`delete`), `set` (`group`/`locators`/`shape` with `--curved` passthrough)

## 3. E2E & Workflow Test Plan
- **Real Schema & Plugin DB**: Query `/Applications/Ableton Live 12 Suite.app/Contents/App-Resources/Schema/12.0_12402.txt` and `~/Library/Application Support/Ableton/Live Database/Live-plugins-1.db` via installed CLI.
- **Real `.als` Bezier Curve Workflow**: Create a valid gzipped Live 12 `.als` XML, run `set automation` with `curve_control_*` handles, verify `CurveControl1X..2Y` in output gzipped XML, and verify `set lint` passes.
- **Subprocess CLI**: `_resolve_cli("cli-anything-ableton")` with `--help`, `lom`/`device`/`set` subcommand `--help`, `--json set schema`, `--json plugins list`, `--json --dry-run set locators`/`set shape`, and `--json session` auto-save + `--dry-run`.

## 4. Test Results (`CLI_ANYTHING_FORCE_INSTALLED=1 PYTHONPATH=. uv run --with pytest --with click --with prompt-toolkit pytest -v --tb=no`)

```text
cli_anything/ableton/tests/test_core.py::test_session_record_undo_redo_and_persistence PASSED [  7%]
cli_anything/ableton/tests/test_core.py::test_session_undo_redo_empty_raises PASSED [ 15%]
cli_anything/ableton/tests/test_core.py::test_save_session_dry_run_writes_nothing PASSED [ 23%]
cli_anything/ableton/tests/test_core.py::test_find_ableton_cli_and_app_errors PASSED [ 30%]
cli_anything/ableton/tests/test_core.py::test_lom_commands_passthrough_and_selectors PASSED [ 38%]
cli_anything/ableton/tests/test_core.py::test_device_commands_passthrough PASSED [ 46%]
cli_anything/ableton/tests/test_core.py::test_set_group_locators_shape_passthrough PASSED [ 53%]
cli_anything/ableton/tests/test_full_e2e.py::TestCLISubprocess::test_help PASSED [ 61%]
cli_anything/ableton/tests/test_full_e2e.py::TestCLISubprocess::test_schema_and_plugins_json PASSED [ 69%]
cli_anything/ableton/tests/test_full_e2e.py::TestCLISubprocess::test_als_bezier_automation_and_session_auto_save PASSED [ 76%]
cli_anything/ableton/tests/test_full_e2e.py::TestCLISubprocess::test_new_groups_help PASSED [ 84%]
cli_anything/ableton/tests/test_full_e2e.py::TestCLISubprocess::test_set_locators_and_shape_dry_run_subprocess PASSED [ 92%]
cli_anything/ableton/tests/test_full_e2e.py::test_session_dry_run_via_cli_runner PASSED [100%]

13 passed in 1.17s
```

- **Coverage Notes**: Real `Ableton Live 12 Suite.app` schema, `Live-plugins-1.db` SQLite DB, gzipped `.als` Bezier curve automation, `lom`/`device`/`set` CLI delegation & help, and `cli-anything-ableton` installed subprocess verified. Live TCP Remote Script (`live ping`, live `lom`/`device` execution) requires Ableton Live running.

## 5. Live Ableton 12 Runtime Validation (`2026-12-02`)

```text
collecting ... [_resolve_cli] Using installed command: /Users/sungha/.local/bin/cli-anything-ableton
collected 14 items

cli_anything/ableton/tests/test_core.py::test_session_record_undo_redo_and_persistence PASSED
cli_anything/ableton/tests/test_core.py::test_session_undo_redo_empty_raises PASSED
cli_anything/ableton/tests/test_core.py::test_save_session_dry_run_writes_nothing PASSED
cli_anything/ableton/tests/test_core.py::test_find_ableton_cli_and_app_errors PASSED
cli_anything/ableton/tests/test_core.py::test_lom_commands_passthrough_and_selectors PASSED
cli_anything/ableton/tests/test_core.py::test_device_commands_passthrough PASSED
cli_anything/ableton/tests/test_core.py::test_set_group_locators_shape_passthrough PASSED
cli_anything/ableton/tests/test_full_e2e.py::TestCLISubprocess::test_help PASSED
cli_anything/ableton/tests/test_full_e2e.py::TestCLISubprocess::test_schema_and_plugins_json PASSED
cli_anything/ableton/tests/test_full_e2e.py::TestCLISubprocess::test_als_bezier_automation_and_session_auto_save PASSED
cli_anything/ableton/tests/test_full_e2e.py::TestCLISubprocess::test_new_groups_help PASSED
cli_anything/ableton/tests/test_full_e2e.py::TestCLISubprocess::test_set_locators_and_shape_dry_run_subprocess PASSED
cli_anything/ableton/tests/test_full_e2e.py::TestCLISubprocess::test_live_ableton_runtime_backend PASSED
cli_anything/ableton/tests/test_full_e2e.py::test_session_dry_run_via_cli_runner PASSED

14 passed in 4.19s
```

- **Backend verified**: Real running Ableton Live 12 (`127.0.0.1:8766`, `protocol_version: 3`, `remote_script_version: 0.6.0`), `lom describe song` (`mod_mapping_device`, `sync_parameter_changes`), `lom call song sync_parameter_changes`, and `device list`.

## 6. Headless `agent-desktop` Menu Integration Validation (`2026-12-02`)

```text
collecting ... [_resolve_cli] Using installed command: /Users/sungha/.local/bin/cli-anything-ableton
collected 16 items

16 passed in 6.56s (including test_desktop_menu_extract_and_click and test_live_agent_desktop_menu_dry_run)
```
