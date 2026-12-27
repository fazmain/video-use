#!/usr/bin/env bash
# Usage: run_videoagent.sh "<brief>"   Uploads the prepared clips to OpenRouter and costs money.
# Needs OPENROUTER_API_KEY; if a proxy injects the real key, set it to any placeholder.
set -euo pipefail
T="${TRIAL_HOME:-$HOME/trial}"; brief="${1:?give the brief as one quoted argument}"
: "${OPENROUTER_API_KEY:?not set}"
cd "$T/runs/videoagent" || { echo "run prepare.sh first" >&2; exit 1; }
"$T/venv-videoagent/bin/videoagent" run --mode light --allow-media \
  --prompt "$brief Use only clip*.mp4 and song.wav here. Choose the shots yourself, preview, fix problems, then render final.mp4."
