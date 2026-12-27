#!/usr/bin/env bash
# Install the four trial tools, pinned, into $TRIAL_HOME (default ~/trial). Needs git, uv, Node 22.19+, ffmpeg.
set -euo pipefail
T="${TRIAL_HOME:-$HOME/trial}"; mkdir -p "$T/src" "$T/hf"; cd "$T"
export DO_NOT_TRACK=1 HYPERFRAMES_NO_TELEMETRY=1 GIT_LFS_SKIP_SMUDGE=1

pin() { # repo dir commit
  [ -d "src/$2/.git" ] || git init -q "src/$2"
  git -C "src/$2" cat-file -e "$3^{commit}" 2>/dev/null ||
    git -C "src/$2" fetch -q --depth 1 "https://github.com/$1" "$3"
  git -C "src/$2" checkout -q "$3"
}
pin idwts/Crayotter            crayotter   f7d17d7cbe228d300d3c6aaae0854764374d3e0e
pin OpenMontageInc/OpenMontage openmontage cdf36a075870201b164c1d865c00dbf7243c9ac0
pin HKUDS/VideoAgent           videoagent  1775389794e0117b35e17ff5ee7562dd4d94b48a
pin heygen-com/hyperframes     hyperframes e632441f460f36461756c177456c9fe513f0783e   # agent skills; the CLI comes from npm below

for v in crayotter openmontage videoagent; do [ -d "venv-$v" ] || uv venv -q -p 3.12 "venv-$v"; done
uv pip install -q -p venv-crayotter   -r src/crayotter/requirements.txt
uv pip install -q -p venv-openmontage -r src/openmontage/requirements.txt
uv pip install -q -p venv-videoagent  -e src/videoagent
venv-videoagent/bin/videoagent setup-pi
(cd src/openmontage/remotion-composer && npm ci --no-audit --no-fund)
(cd hf && { [ -f package.json ] || npm init -y >/dev/null; } && npm install --no-audit --no-fund hyperframes@0.10.75)
echo "ready: $T"
