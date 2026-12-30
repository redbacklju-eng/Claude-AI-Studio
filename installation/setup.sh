#!/bin/bash
# 1단계 설치: 이 작업공간이 쓰는 도구를 모두 설치하고 자가 테스트까지 한다.
#
#   bash installation/setup.sh            설치 (이미 된 단계는 건너뜀, 중간에 멈춰도 다시 실행하면 이어서 함)
#   bash installation/setup.sh --test     자가 테스트만 다시
#
# 방침: 설치하는 날의 최신 버전을 깐다. 자가 테스트에서 실패한 도구만 검증된 버전(installation/fallback/)으로
# 다시 깔고 테스트를 반복한다. 끝나면 실제로 깔린 버전을 installation/설치기록.md에 적는다.
#
# 시험용 환경 변수(보통은 쓰지 않음): KIT_LOCAL_WHISPER_MODEL=<ggml-large-v3.bin 경로>  모델을 내려받지 않고 복사
#                                     KIT_LOCAL_EARSHOT_HF=<earshot .cache/hf 경로>        귀 모델을 내려받지 않고 복사
set -uo pipefail

# 리눅스(Claude Code 클라우드)는 설치 방법이 달라서 따로 처리한다
[ "$(uname -s)" = Linux ] && exec bash "$(dirname "$0")/setup-linux.sh" "$@"

INST="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$INST/.." && pwd)"
LOG="$INST/setup.log"
FB="$INST/fallback"
EARSHOT_REPO="https://github.com/Leonxlnx/earshot"   # PyPI의 'earshot'은 이름만 같은 다른 프로젝트다. 반드시 이 저장소에서 받는다.
WHISPER_URL="https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3.bin"
export HYPERFRAMES_SKIP_SKILLS=1 HYPERFRAMES_TELEMETRY=0 HOMEBREW_NO_INSTALL_CLEANUP=1 HOMEBREW_NO_ENV_HINTS=1

say_() { printf '\n== %s\n' "$*"; printf '\n== %s\n' "$*" >>"$LOG"; }
ok()   { printf '   ✅ %s\n' "$*"; }
bad()  { printf '   ❌ %s\n' "$*"; }
run()  { "$@" >>"$LOG" 2>&1; }

# ---------------------------------------------------------------- 0. 기본 확인
check_base() {
  say_ "0. 맥 확인"
  [ "$(uname -s)" = Darwin ] || { bad "macOS가 아닙니다"; exit 1; }
  [ "$(uname -m)" = arm64 ] || { bad "Apple 칩(M1~) 맥이 아닙니다. 이 키트는 Apple 칩 맥 기준입니다"; exit 1; }
  xcode-select -p >/dev/null 2>&1 || { bad "Xcode 명령줄 도구가 없습니다. 터미널에서 직접 실행하세요: xcode-select --install"; exit 1; }
  if ! command -v brew >/dev/null 2>&1; then
    [ -x /opt/homebrew/bin/brew ] && eval "$(/opt/homebrew/bin/brew shellenv)"
  fi
  if ! command -v brew >/dev/null 2>&1; then
    bad "Homebrew가 없습니다. 맥 암호가 필요해서 사용자가 터미널에서 직접 설치해야 합니다:"
    echo '      /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
    echo "      설치가 끝나면 다시 실행하세요: bash installation/setup.sh"
    exit 2
  fi
  ok "macOS $(sw_vers -productVersion), $(uname -m), Homebrew $(brew --version | head -1 | awk '{print $2}')"
}

# ---------------------------------------------------------------- 1. Homebrew 도구
brew_tools() {
  say_ "1. Homebrew 도구 (ffmpeg, whisper.cpp, yt-dlp, python@3.13, node, git)"
  for f in ffmpeg whisper.cpp yt-dlp python@3.13 node git; do
    if [ "$f" = node ] && command -v node >/dev/null 2>&1 && [ "$(node -p 'process.versions.node.split(".")[0]')" -ge 22 ]; then
      ok "node 이미 있음 ($(node --version), $(command -v node))"; continue
    fi
    if [ "$f" = git ] && command -v git >/dev/null 2>&1; then ok "git 이미 있음"; continue; fi
    if brew list --versions "$f" >/dev/null 2>&1; then ok "$f 이미 있음 ($(brew list --versions "$f" | awk '{print $NF}'))"
    elif run brew install "$f"; then ok "$f 설치 ($(brew list --versions "$f" | awk '{print $NF}'))"
    else bad "$f 설치 실패 (setup.log 참고)"; exit 1; fi
  done
  PY="$(brew --prefix python@3.13)/bin/python3.13"
}

# ---------------------------------------------------------------- 2. Remotion
remotion_latest() {
  local d="$INST/remotion"; mkdir -p "$d"; cd "$d" || exit 1
  cat > package.json <<'J'
{ "name": "studio-remotion", "private": true, "description": "Shared Remotion toolchain (installation/setup.sh)", "allowScripts": {"esbuild": false} }
J
  rm -rf node_modules package-lock.json
  local v; v="$(npm view remotion version 2>>"$LOG")" || return 1
  run npm install --save-exact "remotion@$v" "@remotion/cli@$v" "@remotion/bundler@$v" "@remotion/renderer@$v" "@remotion/google-fonts@$v" react@latest react-dom@latest || return 1
  run npm install --save-exact --save-dev typescript@latest @types/react@latest @types/web@latest || return 1
}
remotion_fallback() {
  local d="$INST/remotion"; cd "$d" || exit 1
  rm -rf node_modules; cp "$FB/remotion/package.json" "$FB/remotion/package-lock.json" . && run npm ci
}
remotion_step() {
  say_ "2. Remotion"
  if [ -d "$INST/remotion/node_modules/remotion" ] && [ "${1:-}" != force ]; then ok "이미 있음 ($(cd "$INST/remotion" && node -p 'require("remotion/package.json").version'))"; else
    if remotion_latest; then ok "최신 설치 $(cd "$INST/remotion" && node -p 'require("remotion/package.json").version')"
    else bad "최신 설치 실패 → 검증된 버전으로"; remotion_fallback && ok "검증된 버전 설치" || { bad "Remotion 설치 실패"; exit 1; }; fi
  fi
  sync_template
  if [ ! -x "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" ]; then
    cd "$INST/remotion" && run npx remotion browser ensure && ok "렌더용 브라우저 준비(Chrome 없음 → Remotion 자체 브라우저)"
  else ok "렌더는 설치된 Chrome을 씀"; fi
}
sync_template() {  # 02_Work 템플릿의 package.json 버전을 설치된 버전과 맞춘다
  node -e '
    const fs=require("fs"); const p=process.argv[1], t=process.argv[2];
    const a=JSON.parse(fs.readFileSync(p)), b=JSON.parse(fs.readFileSync(t));
    b.dependencies=a.dependencies; b.devDependencies=a.devDependencies; fs.writeFileSync(t, JSON.stringify(b,null,2)+"\n");
  ' "$INST/remotion/package.json" "$INST/remotion/work-template/package.json"
}

# ---------------------------------------------------------------- 3. HyperFrames
hyperframes_step() {
  say_ "3. HyperFrames"
  local d="$INST/hyperframes"; mkdir -p "$d"; cd "$d" || exit 1
  if [ -x node_modules/.bin/hyperframes ] && [ "${1:-}" != force ]; then ok "이미 있음 ($(node_modules/.bin/hyperframes --version 2>/dev/null | tail -1))"; return; fi
  cat > package.json <<'J'
{ "name": "studio-hyperframes", "private": true, "description": "Shared HyperFrames CLI (installation/setup.sh)", "allowScripts": {"esbuild": false} }
J
  rm -rf node_modules package-lock.json
  if [ "${1:-}" != fallback ] && run npm install --save-exact hyperframes@latest; then ok "최신 설치 $(node_modules/.bin/hyperframes --version 2>/dev/null | tail -1)"
  else cp "$FB/hyperframes/package.json" "$FB/hyperframes/package-lock.json" . && run npm ci && ok "검증된 버전 설치" || { bad "HyperFrames 설치 실패"; exit 1; }; fi
}

# ---------------------------------------------------------------- 4. Python (자막 재정렬, 컷, 인물 분리)
python_step() {
  say_ "4. Python 환경"
  local v="$INST/python/.venv"; mkdir -p "$INST/python"
  if [ -x "$v/bin/python" ] && [ "${1:-}" != force ] && "$v/bin/python" -c "import numpy, PIL" 2>/dev/null; then ok "이미 있음"; return; fi
  rm -rf "$v"; run "$PY" -m venv "$v" || { bad "venv 실패"; exit 1; }
  run "$v/bin/pip" install --upgrade pip
  if [ "${1:-}" != fallback ] && run "$v/bin/pip" install numpy pillow; then ok "최신 numpy, Pillow"
  else run "$v/bin/pip" install -r "$FB/python-requirements.txt" && ok "검증된 버전" || { bad "Python 패키지 실패"; exit 1; }; fi
  "$v/bin/pip" freeze > "$INST/python/requirements.txt"
}

# ---------------------------------------------------------------- 5. earshot (소리 듣기·점검·만들기)
earshot_step() {
  say_ "5. earshot (GitHub $EARSHOT_REPO)"
  local e="$INST/earshot"
  if [ ! -d "$e/.git" ]; then run git clone "$EARSHOT_REPO" "$e" || { bad "earshot 받기 실패"; exit 1; }; fi
  cd "$e" || exit 1
  run git fetch --tags
  local tag
  if [ "${1:-}" = fallback ]; then tag="$(grep earshot_tag "$FB/versions.txt" | cut -d= -f2)"
  else tag="$(git tag --sort=-v:refname | head -1)"; fi
  if [ -x .venv/bin/python ] && [ "$(git describe --tags 2>/dev/null)" = "$tag" ] && [ "${1:-}" != force ] && [ "${1:-}" != fallback ] \
     && .venv/bin/python -c "import earshot, torch" 2>/dev/null; then ok "이미 있음 ($tag)"
  else
    run git checkout -q -- earshot/forge/bank.py   # 아래에서 고친 줄을 되돌려야 다른 버전으로 바꿀 수 있다
    run git checkout -q "$tag" || { bad "git checkout $tag 실패"; exit 1; }
    rm -rf .venv; run "$PY" -m venv .venv
    run .venv/bin/pip install --upgrade pip
    if [ "${1:-}" = fallback ]; then run .venv/bin/pip install -r "$FB/earshot-requirements.txt"; fi
    run .venv/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu || { bad "PyTorch 실패"; exit 1; }
    run .venv/bin/pip install -e ".[listen,images]" || { bad "earshot 설치 실패"; exit 1; }
    ok "earshot $tag 설치"
  fi
  # 폴더 경로에 대괄호 [ ]가 있으면 earshot이 자기 소리 목록을 찾지 못한다. 그 한 줄만 고친다(이미 고쳤으면 그대로)
  sed -i '' 's/glob\.glob(os\.path\.join(BANK_DIR,/glob.glob(os.path.join(glob.escape(BANK_DIR),/' earshot/forge/bank.py
  export EARSHOT_HOME="$e/.cache"
  if [ -n "${KIT_LOCAL_EARSHOT_HF:-}" ] && [ ! -d "$e/.cache/hf" ]; then mkdir -p "$e/.cache"; cp -cR "$KIT_LOCAL_EARSHOT_HF" "$e/.cache/hf" 2>/dev/null || ditto "$KIT_LOCAL_EARSHOT_HF" "$e/.cache/hf"; ok "귀 모델 복사(시험용)"; fi
  if run .venv/bin/python -m earshot doctor --fetch; then ok "귀 모델 준비 ($(du -sh "$e/.cache/hf" 2>/dev/null | cut -f1))"
  else bad "귀 모델 받기 실패 (인터넷 확인 후 다시 실행)"; exit 1; fi
}

# ---------------------------------------------------------------- 6. Whisper 모델
whisper_model() {
  say_ "6. Whisper large-v3 모델 (약 3GB)"
  local m="$INST/whisper/models/ggml-large-v3.bin"; mkdir -p "$(dirname "$m")"
  if [ -s "$m" ] && [ "$(stat -f %z "$m")" -gt 3000000000 ]; then ok "이미 있음"; return; fi
  if [ -n "${KIT_LOCAL_WHISPER_MODEL:-}" ]; then { cp -c "$KIT_LOCAL_WHISPER_MODEL" "$m" 2>/dev/null || cp "$KIT_LOCAL_WHISPER_MODEL" "$m"; } && ok "복사(시험용)"; return; fi
  curl -fL --retry 3 -C - -o "$m.part" "$WHISPER_URL" && mv "$m.part" "$m" && ok "받음" || { bad "모델 받기 실패 (다시 실행하면 이어 받음)"; exit 1; }
}

# ---------------------------------------------------------------- 7. 경로 기록, 권한, 효과음 목록
finish_setup() {
  say_ "7. 경로 기록과 효과음 창고 목록"
  cat > "$INST/paths.json" <<J
{
  "node": "$(command -v node)",
  "python": "python/.venv/bin/python",
  "ffmpeg": "$(command -v ffmpeg)",
  "ffprobe": "$(command -v ffprobe)",
  "whisper": "$(command -v whisper-cli)",
  "model": "whisper/models/ggml-large-v3.bin"
}
J
  ok "paths.json"
  chmod +x "$INST"/scripts/*.sh "$INST"/scripts/*.py 2>/dev/null
  # 인물 분리(Apple Vision): 소스(installation/segment-person/main.swift)를 이 맥에서 빌드한다
  mkdir -p "$INST/bin"
  if [ -x "$INST/bin/segment-person" ] && [ "$INST/bin/segment-person" -nt "$INST/segment-person/main.swift" ]; then ok "인물 분리 도구 이미 있음"
  elif run swiftc -O -o "$INST/bin/segment-person" "$INST/segment-person/main.swift"; then ok "인물 분리 도구 빌드 (Apple Vision)"
  else bad "인물 분리 도구 빌드 실패 (setup.log). 머리 뒤 글자만 못 쓰고 나머지는 됩니다"; fi
  if [ -f "$ROOT/SFX/catalog.json" ] && [ -f "$ROOT/SFX/catalog-emb.npy" ]; then ok "효과음 목록 이미 있음 (새 소리만 추가로 들음)"; fi
  "$INST/scripts/sfx-index.sh" 2>>"$LOG" | grep -v Warning | tail -1 && ok "효과음 창고 목록 (SFX/catalog.json)" || { bad "효과음 목록 실패"; exit 1; }
}

record_versions() {
  local f="$INST/설치기록.md"
  {
    echo "# 설치 기록"
    echo
    echo "setup.sh가 $(date '+%Y-%m-%d %H:%M')에 실제로 설치·확인한 버전이다. 이 맥에서는 이 버전을 유지한다(올릴 때는 다시 테스트)."
    echo
    echo "| 도구 | 버전 |"
    echo "|---|---|"
    echo "| macOS | $(sw_vers -productVersion) ($(sysctl -n machdep.cpu.brand_string)) |"
    for f2 in ffmpeg whisper.cpp yt-dlp python@3.13; do echo "| $f2 (Homebrew) | $(brew list --versions $f2 | awk '{print $NF}') |"; done
    echo "| node | $(node --version) ($(command -v node)) |"
    echo "| Remotion | $(cd "$INST/remotion" && node -p 'require("remotion/package.json").version') |"
    echo "| React | $(cd "$INST/remotion" && node -p 'require("react/package.json").version') |"
    echo "| TypeScript | $(cd "$INST/remotion" && node -p 'require("typescript/package.json").version') |"
    echo "| HyperFrames | $("$INST/hyperframes/node_modules/.bin/hyperframes" --version 2>/dev/null | tail -1) |"
    echo "| earshot | $(cd "$INST/earshot" && git describe --tags) (torch $("$INST/earshot/.venv/bin/python" -c 'import torch;print(torch.__version__)')) |"
    echo "| Python 패키지 | $(tr '\n' ' ' < "$INST/python/requirements.txt") |"
    echo "| Whisper 모델 | ggml-large-v3.bin |"
    echo
    echo "버전 고정 파일: remotion/package-lock.json, hyperframes/package-lock.json, python/requirements.txt, earshot 태그."
    echo "검증된 예비 버전(설치에 실패하면 쓰는 것): fallback/."
  } > "$f"
  ok "설치기록.md"
}

# ---------------------------------------------------------------- 자가 테스트
selftest() {
  say_ "8. 자가 테스트 (installation/scripts/self-test.sh)"
  bash "$INST/scripts/self-test.sh"
}

: > "$LOG"
if [ "${1:-}" = --test ]; then selftest; exit $?; fi
check_base
brew_tools
remotion_step
hyperframes_step
python_step
earshot_step
whisper_model
finish_setup

selftest; rc=$?
if [ $rc -ne 0 ]; then
  failed="$(cat "$INST/.selftest-failed" 2>/dev/null)"
  say_ "실패한 도구를 검증된 버전으로 다시 설치합니다: $failed"
  for t in $failed; do
    case "$t" in
      remotion) remotion_fallback && sync_template ;;
      hyperframes) hyperframes_step fallback ;;
      python) python_step fallback ;;
      earshot) earshot_step fallback ;;
      node) run brew install node@24 && run brew unlink node && run brew link --overwrite node@24 && finish_setup ;;
    esac
  done
  selftest; rc=$?
fi
record_versions
if [ $rc -eq 0 ]; then say_ "1단계 설치 완료 ✅"; else say_ "설치는 끝났지만 테스트 실패가 남았습니다 ❌ (setup.log, installation/.selftest/ 참고)"; fi
exit $rc
