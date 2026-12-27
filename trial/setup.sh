#!/usr/bin/env bash
# Install the two trial tools, pinned, into $TRIAL_HOME (default ~/trial). Needs git, uv, Node 22.19+, ffmpeg.
set -euo pipefail
T="${TRIAL_HOME:-$HOME/trial}"; mkdir -p "$T/src" "$T/hf"; cd "$T"
export DO_NOT_TRACK=1 HYPERFRAMES_NO_TELEMETRY=1 GIT_LFS_SKIP_SMUDGE=1

pin() { # repo dir commit
  [ -d "src/$2/.git" ] || git init -q "src/$2"
  git -C "src/$2" cat-file -e "$3^{commit}" 2>/dev/null ||
    git -C "src/$2" fetch -q --depth 1 "https://github.com/$1" "$3"
  git -C "src/$2" checkout -q "$3"
}
pin OpenMontageInc/OpenMontage openmontage cdf36a075870201b164c1d865c00dbf7243c9ac0
pin heygen-com/hyperframes     hyperframes e632441f460f36461756c177456c9fe513f0783e   # agent skills; the CLI comes from npm below

[ -d venv-openmontage ] || uv venv -q -p 3.12 venv-openmontage
uv pip install -q -p venv-openmontage -r src/openmontage/requirements.txt
(cd src/openmontage/remotion-composer && npm ci --no-audit --no-fund)
(cd hf && { [ -f package.json ] || npm init -y >/dev/null; } && npm install --no-audit --no-fund hyperframes@0.10.75)
echo "ready: $T"
