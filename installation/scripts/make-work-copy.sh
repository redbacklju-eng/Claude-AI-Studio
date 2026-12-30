#!/bin/bash
# Make an H.264 working copy from an original source (4K camera footage or a screen recording).
# Colours are kept as shot: no grading is applied. The original file is never modified.
# Time base is kept (fps=30 duplicates frames, duration unchanged).
#
# Usage:
#   installation/scripts/make-work-copy.sh <원본> <02_Work/public/recordings/이름.mp4> [옵션]
# Options:
#   --size WxH      output size (default 1440x2560 = max 1.33x zoom headroom for a 1080x1920 reel)
#   --ss <sec>      start time in the source;  --t <sec> duration
#   --crf <n>       x264 quality (default 18)
set -euo pipefail

src="${1:?usage: make-work-copy.sh <원본> <출력.mp4> [--size WxH] [--ss s] [--t s]}"
out="${2:?출력 경로가 필요합니다}"
shift 2

size="1440x2560"; crf=18; trim=()
while [ $# -gt 0 ]; do
  case "$1" in
    --size) size="$2"; shift 2 ;;
    --ss) trim+=(-ss "$2"); shift 2 ;;
    --t) trim+=(-t "$2"); shift 2 ;;
    --crf) crf="$2"; shift 2 ;;
    *) echo "알 수 없는 옵션: $1" >&2; exit 2 ;;
  esac
done

[ -f "$src" ] || { echo "원본이 없습니다: $src" >&2; exit 1; }
[ "$(cd "$(dirname "$src")" && pwd)/$(basename "$src")" != "$(cd "$(dirname "$out")" 2>/dev/null && pwd)/$(basename "$out")" ] \
  || { echo "원본과 출력이 같은 파일입니다" >&2; exit 1; }
mkdir -p "$(dirname "$out")"

w="${size%x*}"; h="${size#*x}"
# Fit inside WxH then center-crop, so a slightly different source aspect never letterboxes.
vf="scale=${w}:${h}:force_original_aspect_ratio=increase:in_color_matrix=bt709:out_color_matrix=bt709:flags=lanczos,crop=${w}:${h},fps=30,format=yuv420p"

ffmpeg -hide_banner -loglevel error -stats -y ${trim[@]+"${trim[@]}"} -i "$src" \
  -map 0:v:0 -map '0:a:0?' -vf "$vf" \
  -c:v libx264 -preset medium -crf "$crf" -profile:v high \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  -c:a aac -b:a 192k -movflags +faststart "$out"

echo "작업본: $out ($size)"
