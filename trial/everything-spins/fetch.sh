#!/usr/bin/env bash
# Rebuild the clip set and song from their public sources: fetch.sh [output dir, default trial/media]
# Reads only the needed seconds of each source. Credits: CREDITS.md. Optional: ONLY='^0[1-3]_' to limit clips.
set -euo pipefail
H="$(cd "$(dirname "$0")" && pwd)"; O="${1:-$H/../media}"; mkdir -p "$O/clips"
if [ ! -s "$O/song.m4a" ]; then
  curl -sfL --retry 3 -o "$O/song.part" "https://archive.org/download/musopen-chopin/Waltz%20Op.%2064%20no.%201%20in%20D%20flat%20major.m4a"
  mv "$O/song.part" "$O/song.m4a"
fi
fail=0
while IFS=$'\t' read -r name start dur filter url; do
  [[ "$name" == \#* || ! "$name" =~ ${ONLY:-.} || -s "$O/clips/$name.mp4" ]] && continue
  if ffmpeg -nostdin -v error -y -ss "$start" -t "$dur" -i "$url" -an -vf "$filter" -c:v libx264 -crf 14 \
    -preset veryfast -pix_fmt yuv420p "$O/clips/$name.part.mp4"; then
    mv "$O/clips/$name.part.mp4" "$O/clips/$name.mp4"; echo "ok $name"
  else rm -f "$O/clips/$name.part.mp4"; echo "FAILED $name ($url)" >&2; fail=1; fi
done < "$H/clips.tsv"
exit $fail
