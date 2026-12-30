#!/bin/bash
# Finish a Remotion render into the deliverable (BRAND.md "출력").
#  - optional HyperFrames overlays (transparent MOV) composited at a start second; the blend runs in RGB with
#    explicit Rec.709 conversion, so overlay colours are not shifted by a BT.601 default
#  - audio: true-peak style limiter (alimiter 0.79) -> about -2 dBTP
#  - video: H.264, yuv420p, Rec.709 limited range, tagged bt709 (primaries/transfer/matrix)
#  - prints the stream colour tags; anything other than tv/bt709 is an error
#
# Usage: installation/scripts/finish-video.sh <base.mp4> <out.mp4> [--overlay <file.mov>@<start-sec>[:hold]] ...
#   :hold keeps the overlay's last frame to the end of the film (closing scene, BRAND.md "엔딩")
set -euo pipefail
base="${1:?usage: finish-video.sh <base.mp4> <out.mp4> [--overlay file.mov@sec[:hold]] ...}"
out="${2:?출력 경로가 필요합니다}"
shift 2
[ -e "$out" ] && { echo "이미 있는 파일입니다(덮어쓰지 않음): $out" >&2; exit 1; }

# Accurate rounding: the default fast conversion darkens the picture by about 2/255.
sws="flags=bicubic+accurate_rnd+full_chroma_int+full_chroma_inp"
inputs=(-i "$base"); chain="[0:v]scale=in_color_matrix=bt709:in_range=tv:$sws,format=gbrp[v0]"; n=0
while [ $# -gt 0 ]; do
  case "$1" in
    --overlay)
      spec="$2"; shift 2
      file="${spec%@*}"; rest="${spec#*@}"; sec="${rest%%:*}"; eof=pass
      [ "$rest" != "${rest%:hold}" ] && eof=repeat
      n=$((n + 1))
      inputs+=(-itsoffset "$sec" -i "$file")
      chain="$chain;[$n:v]format=gbrap[o$n];[v$((n - 1))][o$n]overlay=0:0:eof_action=$eof:format=gbrp[v$n]"
      ;;
    *) echo "알 수 없는 옵션: $1" >&2; exit 2 ;;
  esac
done
chain="$chain;[v$n]scale=out_color_matrix=bt709:out_range=tv:$sws,format=yuv420p[vout];[0:a]alimiter=limit=0.79:attack=1:release=50:level=disabled,aresample=48000[aout]"

ffmpeg -hide_banner -loglevel error -y "${inputs[@]}" -filter_complex "$chain" -map "[vout]" -map "[aout]" \
  -c:v libx264 -preset medium -crf 17 -profile:v high -pix_fmt yuv420p \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  -c:a aac -b:a 192k -movflags +faststart "$out"

tags="$(ffprobe -v error -select_streams v:0 -show_entries stream=pix_fmt,color_range,color_space,color_primaries,color_transfer -of compact=p=0:nk=0 "$out")"
echo "색 규격: $tags"
case "$tags" in
  *"pix_fmt=yuv420p|color_range=tv|color_space=bt709|color_transfer=bt709|color_primaries=bt709"*)
    echo "완성본: $out" ;;
  *) echo "색 규격이 Rec.709(tv)가 아닙니다" >&2; exit 1 ;;
esac
