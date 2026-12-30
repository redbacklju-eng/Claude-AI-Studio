#!/bin/bash
# 설치 자가 테스트: 맥 내장 한국어 음성(say)으로 짧은 테스트 영상을 만들고 편집 과정 전체를 한 번 돌린다.
# 전사(whisper) → 자막 재정렬 → 컷 → 작업본 → Remotion 렌더 → 마무리 → 효과음(earshot) → 소리 점검 → HyperFrames → 인물 분리.
# 결과는 installation/.selftest/ (끝나면 지워도 된다). 실패한 도구 이름은 installation/.selftest-failed에 적는다.
# Usage: bash installation/scripts/self-test.sh
set -uo pipefail
INST="$(cd "$(dirname "$0")/.." && pwd)"
ROOT="$(cd "$INST/.." && pwd)"
T="$INST/.selftest"; V="$T/00_테스트"; W="$V/02_Work"
FAILED=(); PASS=0
rm -rf "$T"; mkdir -p "$V"; : > "$INST/.selftest-failed"
log="$T/test.log"
step() { printf '   %-34s' "$1"; }
pass() { echo "✅ ${1:-}"; PASS=$((PASS + 1)); }
fail() { echo "❌ $1  (installation/.selftest/test.log)"; FAILED+=("$2"); }
PY="$INST/python/.venv/bin/python"
export EARSHOT_HOME="$INST/earshot/.cache" EARSHOT_OFFLINE=1

# test-only cut values (NOT the brand tempo: the brand's own values are set in step 2 and stored in brand/cut.json)
CUTSET=(--set HI=-40 --set LO=-46 --set REACH=24 --set CLOSURE=20 --set BURST=-50 --set BURST_WIN=0.06 --set LEAD=0.012
        --set TAIL=0.013 --set RING=0.3 --set EDGE=-30 --set GAP=0.1 --set ONSET_KEEP=0.025 --set FADE_IN=0.004 --set FADE_OUT=0.012)

step "테스트 음성·영상 만들기"
# Some macOS voices (Eloquence: Flo, Eddy, ...) write silence to a file, so each candidate is checked for real sound.
LANG_T=ko; voice=""
KO_TEXT="안녕하세요. 설치 테스트입니다. [[slnc 1500]] 잠시 쉬고 다시 말합니다. 영상 편집 준비가 끝났습니다."
EN_TEXT="Hello. This is an installation test. [[slnc 1500]] After a short pause, I speak again. The video editor is ready."
audible() { [ -s "$1" ] && ffmpeg -i "$1" -af volumedetect -f null - 2>&1 | awk '/max_volume/ {exit !($5 > -40)}'; }
for v in Yuna $(say -v '?' | awk '/ko_KR/ {print $1}') ; do
  say -v "$v" -o "$T/voice.aiff" "$KO_TEXT" >>"$log" 2>&1 && audible "$T/voice.aiff" && { voice="$v"; break; }
done
if [ -z "$voice" ]; then
  for v in Samantha Alex $(say -v '?' | awk '/en_US/ {print $1}'); do
    say -v "$v" -o "$T/voice.aiff" "$EN_TEXT" >>"$log" 2>&1 && audible "$T/voice.aiff" && { voice="$v"; LANG_T=en; break; }
  done
fi
if [ -n "$voice" ] && ffmpeg -v error -f lavfi -i "color=c=0x334455:s=2160x3840:r=30" -i "$T/voice.aiff" -shortest -c:v libx264 -pix_fmt yuv420p -c:a aac -y "$V/원본.mp4" >>"$log" 2>&1
then pass "($voice, $LANG_T, $(ffprobe -v error -show_entries format=duration -of csv=p=0 "$V/원본.mp4" | cut -c1-4)초)"; else fail "테스트 음성을 만들 수 없음(say)" ffmpeg; fi

step "영상 폴더 만들기 (new-work)"
bash "$INST/scripts/new-work.sh" "$V" >>"$log" 2>&1 && [ -L "$W/node_modules" ] && pass || fail "new-work.sh" remotion

step "작업본 (make-work-copy)"
bash "$INST/scripts/make-work-copy.sh" "$V/원본.mp4" "$W/public/recordings/take.mp4" --size 1080x1920 >>"$log" 2>&1 && pass || fail "make-work-copy" ffmpeg

step "전사 (whisper large-v3)"
if node "$INST/scripts/transcribe.mjs" "$W/public/recordings/take.mp4" "$W/data/words.json" --lang "$LANG_T" >>"$log" 2>&1 \
   && grep -qi "테스트\|안녕\|영상\|test\|hello\|video" "$W/data/words.json"; then pass "$(grep -o '"text"' "$W/data/words.json" | wc -l | tr -d ' ')단어"; else fail "transcribe" whisper; fi

step "자막 재정렬 (retime-captions)"
"$PY" "$INST/scripts/retime-captions.py" "$W/public/recordings/take.mp4" "$W/data/words.json" "$W/data/words.retimed.json" --lang "$LANG_T" >>"$log" 2>&1 && pass || fail "retime-captions" python

step "컷 (cut-speech, 테스트용 값)"
dur="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$W/public/recordings/take.mp4")"
if "$PY" "$INST/scripts/cut-speech.py" "$W" "$W/public/recordings/take.mp4" --takes "0-$dur" "${CUTSET[@]}" >>"$log" 2>&1 && [ -s "$W/public/recordings/voice-cut.wav" ]; then
  pass "$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$W/public/recordings/voice-cut.wav" | cut -c1-4)초 (원본 ${dur%.*}초)"
else fail "cut-speech" python; fi

step "효과음 듣기·만들기 (earshot)"
k="$(find "$ROOT/SFX/kenney" -name '*.ogg' | head -1)"
if "$INST/scripts/earshot.sh" describe "$k" >>"$log" 2>&1 && "$INST/scripts/earshot.sh" sfx render swish/soft -o "$W/public/sfx/test-swish.wav" >>"$log" 2>&1 \
   && "$INST/scripts/sfx-pick.sh" --find "a glass ting" --top 3 >>"$log" 2>&1; then pass; else fail "earshot" earshot; fi

step "Remotion 렌더"
cat > "$W/src/Root.tsx" <<'TSX'
import React from 'react';
import {AbsoluteFill, Audio, Composition, Sequence, staticFile, useCurrentFrame, interpolate} from 'remotion';
import {FONT} from './brand/theme';
const T: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{background: '#20242b', alignItems: 'center', justifyContent: 'center'}}>
      <div style={{fontFamily: FONT, color: 'white', fontSize: 96, fontWeight: 700, opacity: interpolate(f, [0, 15], [0, 1], {extrapolateRight: 'clamp'})}}>설치 테스트</div>
      <Audio src={staticFile('recordings/voice-cut.wav')} />
      <Sequence from={20}><Audio src={staticFile('sfx/test-swish.wav')} volume={0.3} /></Sequence>
    </AbsoluteFill>
  );
};
export const RemotionRoot: React.FC = () => <Composition id="T" component={T} durationInFrames={90} fps={30} width={1080} height={1920} />;
TSX
if (cd "$W" && npx remotion render T "$W/tmp/render.mp4" --log=error >>"$log" 2>&1) && [ -s "$W/tmp/render.mp4" ]; then pass; else fail "remotion render" remotion; fi

step "마무리 (finish-video, Rec.709)"
if bash "$INST/scripts/finish-video.sh" "$W/tmp/render.mp4" "$V/01_Output/00_테스트-v001.mp4" >>"$log" 2>&1; then pass; else fail "finish-video" ffmpeg; fi

step "소리 점검 (earshot critique)"
"$INST/scripts/earshot.sh" critique "$V/01_Output/00_테스트-v001.mp4" >>"$log" 2>&1 && pass || fail "earshot critique" earshot

step "HyperFrames"
"$INST/hyperframes/node_modules/.bin/hyperframes" --version >>"$log" 2>&1 && pass "$("$INST/hyperframes/node_modules/.bin/hyperframes" --version 2>/dev/null | tail -1)" || fail "hyperframes" hyperframes

step "인물 분리 (segment-person)"
"$INST/bin/segment-person" "$W/public/recordings/take.mp4" "$T/seg" 0 30 1 2 540 >>"$log" 2>&1; rc=$?
[ $rc -eq 0 ] && pass || fail "segment-person (exit $rc)" segment

step "yt-dlp"
yt-dlp --version >>"$log" 2>&1 && pass || fail "yt-dlp" ytdlp

echo
if [ ${#FAILED[@]} -eq 0 ]; then
  echo "   자가 테스트 통과: $PASS개 모두 ✅  (결과물: installation/.selftest/00_테스트/01_Output/)"
  exit 0
fi
printf '%s\n' "${FAILED[@]}" | sort -u | tr '\n' ' ' > "$INST/.selftest-failed"
echo "   자가 테스트 실패: ${#FAILED[@]}개 ❌ ($(cat "$INST/.selftest-failed"))"
exit 1
