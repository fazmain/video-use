#!/usr/bin/env bash
# Usage: run_keyed.sh videoagent|crayotter "<brief>"   Costs money and uploads clips:
#   videoagent -> OpenRouter (OPENROUTER_API_KEY)    crayotter -> Alibaba DashScope (DASHSCOPE_API_KEY)
# If a proxy injects the real key, set the variable to any placeholder.
set -euo pipefail
T="${TRIAL_HOME:-$HOME/trial}"; R="$T/runs"; tool="$1"; brief="$2"
[ -d "$R" ] || { echo "run prepare.sh first" >&2; exit 1; }
case "$tool" in
videoagent)
  : "${OPENROUTER_API_KEY:?not set}"
  cd "$R/videoagent"
  "$T/venv-videoagent/bin/videoagent" run --mode light --allow-media \
    --prompt "$brief Use only clip*.mp4 and song.wav here. Choose the shots yourself, preview, fix problems, then render final.mp4."
  ;;
crayotter)
  # Its video analysis calls DashScope's own API for any remote endpoint, so OpenRouter cannot be used here.
  : "${DASHSCOPE_API_KEY:?not set}"
  url="${DASHSCOPE_BASE_URL:-https://dashscope-intl.aliyuncs.com/compatible-mode/v1}"
  cd "$R/crayotter"
  printf '%s Use only the local clips. No narration, no subtitles.' "$brief" >task.txt
  # Direct phase 3 is the switch that disables online footage search. The key goes via the environment, not this file.
  cat >config.json <<J
{"base_url": "$url", "model_name": "qwen3.8-flash",
 "video_base_url": "$url", "video_model_name": "qwen3.8-omni-flash",
 "direct_phase3_execution": true, "enable_plan_review": false, "short_form_optimizations": false,
 "post_task_review_mode": "off", "youtube_mode": "off", "default_deadline_seconds": 1800}
J
  CRAYOTTER_API_KEY="$DASHSCOPE_API_KEY" CRAYOTTER_VIDEO_API_KEY="$DASHSCOPE_API_KEY" \
    CRAYOTTER_RUNTIME_ROOT="$PWD" CRAYOTTER_USER_WORKSPACE="$PWD/user_temp" \
    "$T/venv-crayotter/bin/python" "$T/src/crayotter/script/run_agent_worker.py" --task-file task.txt --config-file config.json
  ;;
*) echo "unknown tool: $tool" >&2; exit 1 ;;
esac
