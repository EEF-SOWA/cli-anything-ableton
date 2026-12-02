---
name: "cli-anything-ableton"
description: "CLI-Anything stateful agent harness for Ableton Live 12 (.als, Live-plugins-*.db, XML Schema, and Remote Script runtime)."
---

# cli-anything-ableton

Stateful Click + REPL harness wrapping Ableton Live 12 (`Ableton Live 12 Suite.app` + `ableton-cli`).

## Key Commands

```bash
cli-anything-ableton                                   # Start interactive REPL
cli-anything-ableton --json session status             # Inspect active .als & selection
cli-anything-ableton --json set schema --query FloatEvent
cli-anything-ableton --json set inspect --path Song.als
cli-anything-ableton --json set automation --path in.als --out out.als --track-index 0 --target mixer.volume --points-json '[...]'
cli-anything-ableton --json set shape --path in.als --out out.als --track-index 0 --target mixer.volume --shape scurve --from 0.2 --to 0.85 --curved
cli-anything-ableton --json set group --path in.als --out out.als --name Drums --track-index 0 --track-index 1
cli-anything-ableton --json set locators --path in.als --out out.als --locators-json '[{"time":0,"name":"Intro"}]'
cli-anything-ableton --json lom get song
cli-anything-ableton --json lom describe track --track 0
cli-anything-ableton --json device list                # or --main for master devices
cli-anything-ableton --json device params --track-index 0 --device-index 0
cli-anything-ableton --json device set 0.5 --track-index 0 --device-index 0 --parameter-index 1
cli-anything-ableton --json device set-display -6.0 --track-index 0 --device-index 0 --parameter-name Threshold
cli-anything-ableton --json device select Peak --track-index 0 --device-index 0 --parameter-name Model
cli-anything-ableton --json device insert "EQ Eight" --track-index 0
cli-anything-ableton --json device delete --track-index 0 --device-index 0
cli-anything-ableton --json plugins list --format vst3
cli-anything-ableton --json menu list --query Save     # Headless Live menu bar via agent-desktop
cli-anything-ableton --json menu save                  # File > Save Live Set (supports --dry-run)
cli-anything-ableton --json menu export                # File > Export Audio/Video...
cli-anything-ableton --json menu freeze                # Edit > Freeze Track
cli-anything-ableton --json menu bounce                # Edit > Bounce Track in Place
cli-anything-ableton --json live ping                  # Forward to AbletonCliRemote
```
