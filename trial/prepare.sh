#!/usr/bin/env bash
# Give each tool an identical, isolated copy of media/clips/* and media/song.*; originals are never touched.
set -euo pipefail
K="$(cd "$(dirname "$0")" && pwd)"; T="${TRIAL_HOME:-$HOME/trial}"; R="$T/runs"
shopt -s nullglob nocaseglob
clips=("$K"/media/clips/*.{mp4,mov,mkv,webm,m4v}); song=("$K"/media/song.*)
((${#clips[@]})) || { echo "no clips in $K/media/clips" >&2; exit 1; }
((${#song[@]} == 1)) || { echo "need exactly one $K/media/song.<ext>, found ${#song[@]}" >&2; exit 1; }
[ -e "$R" ] && { echo "$R exists; move it away first so earlier results are not mixed in" >&2; exit 1; }

mkdir -p "$R"/{hyperframes/assets,openmontage/source,videoagent,crayotter/user_temp}
i=0
for c in "${clips[@]}"; do
  i=$((i + 1)); n=$(printf 'clip%02d' $i)
  # iPhone HDR (HLG/PQ) must be tone-mapped or it turns washed out; same chain as helpers/render.py.
  case "$(ffprobe -v error -select_streams v:0 -show_entries stream=color_transfer -of csv=p=0 "$c")" in
    arib-std-b67*|smpte2084*) hdr="zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p," ;;
    *) hdr="" ;;
  esac
  # Same upright, 30 fps H.264 (max 1920 px) for all four, so codecs do not decide the result.
  ffmpeg -nostdin -v error -y -i "$c" -map 0:v:0 -map '0:a:0?' -c:v libx264 -preset veryfast -crf 16 \
    -pix_fmt yuv420p -vf "${hdr}scale='if(gt(iw,ih),min(1920,iw),-2)':'if(gt(iw,ih),-2,min(1920,ih))'" -r 30 \
    -c:a aac -b:a 192k "$R/hyperframes/assets/$n.mp4"
  printf '%s\t%s\t%ss\n' "$n" "$(basename "$c")" \
    "$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$R/hyperframes/assets/$n.mp4")" >>"$R/clips.tsv"
done
ffmpeg -nostdin -v error -y -i "${song[0]}" -vn -ar 48000 -ac 2 "$R/hyperframes/assets/song.wav"
cp "$R"/hyperframes/assets/* "$R/openmontage/source/"
cp "$R"/hyperframes/assets/* "$R/videoagent/"
cp "$R"/hyperframes/assets/clip*.mp4 "$R/crayotter/user_temp/"   # it has no music input; see README
(cd "$T/hf" && DO_NOT_TRACK=1 HYPERFRAMES_NO_TELEMETRY=1 npx --no-install hyperframes audio \
  "$R/hyperframes/assets/song.wav" --only beats,downbeats,bpm,sections --json >"$R/song.json")
cat "$R/clips.tsv"; echo "ready: $R"
