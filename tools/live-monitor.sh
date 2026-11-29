#!/bin/sh
# Sample the game's own perf overlay while a session runs, and keep evidence
# when it dips. AFC/log transfer stalls while the game is presenting, so the
# overlay (screenshot + OCR) is the channel that keeps working.
#
#   tools/live-monitor.sh out-dir [interval-seconds] [dip-below-fps]
#
# Writes:
#   out-dir/fps.csv        ts,fps,ms,gpu_pct,gpu_ms
#   out-dir/dip-<ts>.png   screenshot of every sampled window below the dip fps
#   out-dir/dip-<ts>.log   15 s of syslog captured at that moment
#
# prints one line per sample so a tail of the task output is the timeline.
set -u
OUT=${1:?out dir}
EVERY=${2:-15}
DIP=${3:-50}
mkdir -p "$OUT"
CSV="$OUT/fps.csv"
[ -f "$CSV" ] || echo "ts,fps,ms,gpu_pct,gpu_ms" > "$CSV"

while :; do
  TXT=$(iosdev see 2>/dev/null) || { sleep "$EVERY"; continue; }
  # the overlay prints each value on its own OCR line next to its label
  fps=$(printf '%s\n' "$TXT" | awk '/^ *[0-9]+ +FPS$/ || /FPS$/ {print; exit}' | awk '{print $(NF-1)}')
  ms=$(printf '%s\n' "$TXT"       | awk '/ MS$/ {print $(NF-1); exit}')
  gpu_pct=$(printf '%s\n' "$TXT"  | awk '/ GPU$/ {print $(NF-1); exit}')
  gpu_ms=$(printf '%s\n' "$TXT"   | awk '/ GPU MS$/ {print $(NF-1); exit}')
  ts=$(date +%H:%M:%S)
  case "$fps" in ''|*[!0-9.]*) sleep "$EVERY"; continue;; esac
  printf '%s,%s,%s,%s,%s\n' "$ts" "$fps" "${ms:-}" "${gpu_pct:-}" "${gpu_ms:-}" >> "$CSV"
  echo "$ts fps=$fps ms=${ms:-?} gpu=${gpu_pct:-?}% gpu_ms=${gpu_ms:-?}"
  if awk -v f="$fps" -v d="$DIP" 'BEGIN{exit !(f<d)}'; then
    stamp=$(date +%H%M%S)
    iosdev shot "$OUT/dip-$stamp.png" >/dev/null 2>&1
    iosdev logs 15 2>/dev/null > "$OUT/dip-$stamp.log"
    echo "$ts DIP $fps fps -> $OUT/dip-$stamp.png"
  fi
  sleep "$EVERY"
done
