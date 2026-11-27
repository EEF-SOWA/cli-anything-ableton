# cli-anything-ableton

CLI-Anything agent harness for Ableton Live 12.

## Installation

```bash
cd ~/dev/cli-anything-ableton/agent-harness
uv pip install -e .
```

## Usage

```bash
cli-anything-ableton --help
cli-anything-ableton --json plugins list --format vst3
cli-anything-ableton --json set schema --query FloatEvent
cli-anything-ableton --json set inspect --path /path/to/Song.als
cli-anything-ableton --json set group --path in.als --out out.als --name Drums --track-index 0 --track-index 1
cli-anything-ableton --json set locators --path in.als --out out.als --locators-json '[{"time":0,"name":"Intro"}]'
cli-anything-ableton --json set shape --path in.als --out out.als --track-index 0 --target mixer.volume --shape scurve --from 0.2 --to 0.85 --curved
cli-anything-ableton --json lom get song
cli-anything-ableton --json lom describe track --track 0
cli-anything-ableton --json device list
cli-anything-ableton --json device params --track-index 0 --device-index 0
cli-anything-ableton --json device set 0.5 --track-index 0 --device-index 0 --parameter-index 1
cli-anything-ableton --json device insert "EQ Eight" --track-index 0
cli-anything-ableton --json live doctor
```
