#!/bin/bash
# 1단계 설치 (리눅스 / Claude Code 클라우드용). 맥은 setup.sh가 그대로 처리하고, 리눅스면 setup.sh가 이 파일로 넘긴다.
#
#   bash installation/setup.sh                  설치 (이미 된 단계는 건너뜀) + 자가 테스트
#   bash installation/setup.sh --no-test        설치만
#   bash installation/setup.sh --test           자가 테스트만
#   bash installation/setup.sh --with-earshot   earshot(효과음 듣기·고르기·소리 점검)도 설치. GitHub에서 외부 코드를 받는다
#
# 맥과 다른 점: Homebrew 대신 시스템 ffmpeg와 직접 빌드한 whisper.cpp를 쓰고, 버전은 fallback/의 검증된 버전으로 고정한다.
# 클라우드 컨테이너는 사라지므로, 새 세션마다 같은 버전으로 다시 깔려야 하기 때문이다.
set -uo pipefail
INST="$(cd "$(dirname "$0")" && pwd)"; LOG="$INST/setup.log"; FB="$INST/fallback"; BIN="$INST/bin"
WHISPER_URL="https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3.bin"
export HYPERFRAMES_SKIP_SKILLS=1 HYPERFRAMES_TELEMETRY=0
say_() { printf '\n== %s\n' "$*" | tee -a "$LOG"; }
ok()   { printf '   ✅ %s\n' "$*"; }
die()  { printf '   ❌ %s (installation/setup.log 참고)\n' "$*"; exit 1; }
run()  { "$@" >>"$LOG" 2>&1; }

TEST=1; EARSHOT=0
for a in "$@"; do case "$a" in
  --test) exec bash "$INST/scripts/self-test.sh" ;;
  --no-test) TEST=0 ;;
  --with-earshot) EARSHOT=1 ;;
  *) echo "알 수 없는 옵션: $a" >&2; exit 2 ;;
esac; done
: > "$LOG"; mkdir -p "$BIN"

say_ "0. 기본 도구"
for c in git curl cmake g++ python3 node npm ffmpeg ffprobe; do command -v $c >/dev/null || die "$c 없음. 예: apt-get install -y ffmpeg cmake g++ python3-venv"; done
[ "$(node -p 'process.versions.node.split(".")[0]')" -ge 22 ] || die "node 22 이상이 필요합니다"
ok "ffmpeg $(ffmpeg -version | awk 'NR==1{print $3}'), node $(node --version), $(python3 --version)"

say_ "1. whisper.cpp"
tag="v$(grep '^whisper_cpp=' "$FB/versions.txt" | cut -d= -f2)"
if [ -x "$BIN/whisper-cli" ]; then ok "이미 있음"; else
  src="$INST/whisper/src"
  [ -d "$src/.git" ] || run git clone --depth 1 --branch "$tag" https://github.com/ggml-org/whisper.cpp "$src" || die "whisper.cpp 받기 실패"
  run cmake -S "$src" -B "$src/build" -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DWHISPER_BUILD_TESTS=OFF \
    && run cmake --build "$src/build" -j "$(nproc)" --target whisper-cli && cp "$src/build/bin/whisper-cli" "$BIN/" || die "whisper.cpp 빌드 실패"
  ok "$tag 빌드"
fi

say_ "2. Whisper large-v3 모델 (약 3GB)"
m="$INST/whisper/models/ggml-large-v3.bin"; mkdir -p "$(dirname "$m")"
if [ -s "$m" ]; then ok "이미 있음"; else
  run curl -fsSL --retry 3 -C - -o "$m.part" "$WHISPER_URL" && mv "$m.part" "$m" && ok "받음" || die "모델 받기 실패"
fi

npm_step() {  # 이름 폴더: 검증된 lockfile로 설치
  local d="$INST/$1"; mkdir -p "$d"
  cmp -s "$FB/$1/package-lock.json" "$d/node_modules/.kit-lock" && { ok "이미 있음"; return; }
  cp "$FB/$1/package.json" "$FB/$1/package-lock.json" "$d/"
  (cd "$d" && run npm ci) || die "$1 설치 실패"
  cp "$FB/$1/package-lock.json" "$d/node_modules/.kit-lock"; ok "설치"
}
say_ "3. Remotion";    npm_step remotion
(cd "$INST/remotion" && run npx remotion browser ensure) && ok "렌더용 브라우저" || die "렌더용 브라우저 받기 실패"
say_ "4. HyperFrames"; npm_step hyperframes

say_ "5. Python 환경, yt-dlp"
v="$INST/python/.venv"; mkdir -p "$INST/python"
if "$v/bin/python" -c "import numpy, PIL, yt_dlp" 2>/dev/null; then ok "이미 있음"; else
  run python3 -m venv "$v" && run "$v/bin/pip" install -r "$FB/python-requirements.txt" yt-dlp || die "Python 패키지 실패"
  ok "numpy, Pillow, yt-dlp"
fi
ln -sf ../python/.venv/bin/yt-dlp "$BIN/yt-dlp"

say_ "6. earshot (효과음)"
if "$INST/earshot/.venv/bin/python" -c "import earshot, torch" 2>/dev/null; then ok "이미 있음"
elif [ $EARSHOT = 0 ]; then echo "   ⏭️  건너뜀 (효과음 자동 고르기와 소리 점검은 못 씀. 설치: bash installation/setup.sh --with-earshot)"
else
  e="$INST/earshot"; etag="$(grep earshot_tag "$FB/versions.txt" | cut -d= -f2)"
  [ -d "$e/.git" ] || run git clone --depth 1 --branch "$etag" https://github.com/Leonxlnx/earshot "$e" || die "earshot 받기 실패"
  run python3 -m venv "$e/.venv" && run "$e/.venv/bin/pip" install torch --index-url https://download.pytorch.org/whl/cpu \
    && (cd "$e" && run .venv/bin/pip install -e ".[listen,images]") || die "earshot 설치 실패"
  sed -i 's/glob\.glob(os\.path\.join(BANK_DIR,/glob.glob(os.path.join(glob.escape(BANK_DIR),/' "$e/earshot/forge/bank.py"
  (cd "$e" && EARSHOT_HOME="$e/.cache" run .venv/bin/python -m earshot doctor --fetch) || die "귀 모델 받기 실패"
  ok "earshot $etag"
fi

say_ "7. 경로 기록"
cat > "$INST/paths.json" <<J
{
  "node": "$(command -v node)",
  "python": "python/.venv/bin/python",
  "ffmpeg": "$(command -v ffmpeg)",
  "ffprobe": "$(command -v ffprobe)",
  "whisper": "bin/whisper-cli",
  "model": "whisper/models/ggml-large-v3.bin"
}
J
chmod +x "$INST"/scripts/*.sh "$INST"/scripts/*.py
ok "paths.json"
if [ -x "$INST/earshot/.venv/bin/python" ]; then
  run "$INST/scripts/sfx-index.sh" && ok "효과음 창고 목록" || die "효과음 목록 실패"
fi

{
  echo "# 설치 기록 (리눅스)"; echo; echo "$(date '+%Y-%m-%d %H:%M') setup-linux.sh"; echo
  echo "| 도구 | 버전 |"; echo "|---|---|"
  echo "| ffmpeg | $(ffmpeg -version | awk 'NR==1{print $3}') |"; echo "| node | $(node --version) |"; echo "| Python | $(python3 --version) |"
  echo "| whisper.cpp | $tag |"
  echo "| Remotion | $(cd "$INST/remotion" && node -p 'require("remotion/package.json").version') |"
  echo "| HyperFrames | $("$INST/hyperframes/node_modules/.bin/hyperframes" --version 2>/dev/null | tail -1) |"
  echo "| yt-dlp | $("$BIN/yt-dlp" --version) |"
  echo "| earshot | $([ -x "$INST/earshot/.venv/bin/python" ] && echo 설치됨 || echo 미설치) |"
} > "$INST/설치기록.md"

[ $TEST = 1 ] || { say_ "설치 완료 (테스트 생략)"; exit 0; }
say_ "8. 자가 테스트"
bash "$INST/scripts/self-test.sh"
