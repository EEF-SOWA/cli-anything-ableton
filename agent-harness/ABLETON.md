# Ableton Live 12 — CLI-Anything Agent Harness SOP

## Architecture
- **Target**: `/Applications/Ableton Live 12 Suite.app` + `ableton-cli` (`~/dev/ableton-cli`)
- **Offline `.als` layer**: gzipped XML manipulation via `ableton-cli set` (`inspect`, `lint`, `diff`, `tempo`, `automation` with Bezier `CurveControl1X/1Y/2X/2Y`, `group`, `locators`) and direct XML schema inspection from `App-Resources/Schema/12.0_12402.txt`.
- **Offline Plug-in DB**: read-only SQLite queries against `~/Library/Application Support/Ableton/Live Database/Live-plugins-*.db` (`plugins`, `plugin_modules`).
- **Live Runtime layer**: TCP JSON-line Remote Script (`AbletonCliRemote` on `127.0.0.1:8766`) invoked via `ableton-cli --output json`, including Live 12.4.6 LOM bindings (`lom get/set/call/query/describe`).
- **Session layer**: file-locked JSON persistence (`_locked_save_json`) with undo/redo stack and `--dry-run`.
