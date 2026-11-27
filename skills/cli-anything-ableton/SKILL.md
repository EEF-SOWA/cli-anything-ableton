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
cli-anything-ableton --json plugins list --format vst3
cli-anything-ableton --json live ping                  # Forward to AbletonCliRemote
```
