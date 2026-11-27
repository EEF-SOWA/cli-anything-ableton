# Test Plan — cli-anything-ableton

## 1. Test Inventory Plan
- `tests/test_core.py`: 6 unit tests (session persistence, locking, undo/redo, dry-run, backend discovery, error handling)
- `tests/test_full_e2e.py`: 5 E2E & subprocess tests (real Live 12 Schema XML, real `Live-plugins-*.db` query, real `.als` Bezier curve automation write + lint, `TestCLISubprocess` with `_resolve_cli("cli-anything-ableton")`)

## 2. Unit Test Plan
- `core/session.py`: `SessionState.record/undo/redo`, `_locked_save_json`, `load_session`, `save_session(..., dry_run=True)`
- `core/backend.py`: `find_ableton_cli`, `find_ableton_app`, error propagation on non-zero/error JSON

## 3. E2E & Workflow Test Plan
- **Real Schema & Plugin DB**: Query `/Applications/Ableton Live 12 Suite.app/Contents/App-Resources/Schema/12.0_12402.txt` and `~/Library/Application Support/Ableton/Live Database/Live-plugins-1.db` via installed CLI.
- **Real `.als` Bezier Curve Workflow**: Create a valid gzipped Live 12 `.als` XML, run `set automation` with `curve_control_*` handles, verify `CurveControl1X..2Y` in output gzipped XML, and verify `set lint` passes.
- **Subprocess CLI**: `_resolve_cli("cli-anything-ableton")` with `--help`, `--json set schema`, `--json plugins list`, `--json session` auto-save + `--dry-run`.

## 4. Test Results (`CLI_ANYTHING_FORCE_INSTALLED=1 pytest -v --tb=no`)

```text
cli_anything/ableton/tests/test_core.py::test_session_record_undo_redo_and_persistence PASSED [ 12%]
cli_anything/ableton/tests/test_core.py::test_session_undo_redo_empty_raises PASSED [ 25%]
cli_anything/ableton/tests/test_core.py::test_save_session_dry_run_writes_nothing PASSED [ 37%]
cli_anything/ableton/tests/test_core.py::test_find_ableton_cli_and_app_errors PASSED [ 50%]
cli_anything/ableton/tests/test_full_e2e.py::TestCLISubprocess::test_help PASSED [ 62%]
cli_anything/ableton/tests/test_full_e2e.py::TestCLISubprocess::test_schema_and_plugins_json PASSED [ 75%]
cli_anything/ableton/tests/test_full_e2e.py::TestCLISubprocess::test_als_bezier_automation_and_session_auto_save PASSED [ 87%]
cli_anything/ableton/tests/test_full_e2e.py::test_session_dry_run_via_cli_runner PASSED [100%]

8 passed in 0.67s
```

- **Coverage Notes**: Real `Ableton Live 12 Suite.app` schema, `Live-plugins-1.db` SQLite DB, gzipped `.als` Bezier curve automation, and `cli-anything-ableton` installed subprocess verified. Live TCP Remote Script (`live ping`) requires Ableton Live running.
