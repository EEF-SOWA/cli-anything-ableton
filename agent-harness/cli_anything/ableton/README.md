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
cli-anything-ableton --json live doctor
```
