# installation

도구 설치와 편집 스크립트. 설치·업데이트는 `bash installation/setup.sh` 하나로 한다(이미 된 단계는 건너뛴다).

| 경로 | 내용 |
|---|---|
| `setup.sh` | 1단계 설치: Homebrew 도구(ffmpeg, whisper.cpp, yt-dlp, python@3.13, node) → Remotion → HyperFrames → Python 환경 → earshot → Whisper 모델 → 경로 기록 → 효과음 목록 → 자가 테스트. 최신 버전으로 깔고, 자가 테스트에서 실패한 도구만 `fallback/`의 검증된 버전으로 다시 깐다 |
| `설치기록.md` | setup.sh가 실제로 깐 버전 (설치 후 생김) |
| `fallback/` | 검증된 예비 버전: Remotion·HyperFrames lockfile, Python·earshot 패키지 목록, earshot 태그(v1.0.0), Node 24 |
| `paths.json` | node, ffmpeg, whisper-cli, 모델 경로 (setup.sh가 씀) |
| `remotion/` | 공용 Remotion 패키지. 영상마다 `02_Work/node_modules`가 여기를 가리킨다. `work-template/`은 `02_Work/`에 복사되는 기본 파일 |
| `hyperframes/` | HyperFrames CLI. `init`에는 `--skip-skills`(안 붙이면 에이전트 스킬을 전역 설치함) |
| `python/.venv/` | 자막 재정렬, 컷, 인물 분리용 Python |
| `earshot/` | earshot (MIT, GitHub `Leonxlnx/earshot`. PyPI의 같은 이름 패키지는 다른 프로젝트): 소리 듣기·평가·만들기. 전용 `.venv`, 모델 `.cache/hf`. 실행은 `scripts/earshot.sh` |
| `whisper/models/` | ggml-large-v3.bin (다국어, 한국어 포함) |
| `fonts/` | Wanted Sans, Pretendard, SUIT 가변 폰트 (모두 OFL) |
| `segment-person/main.swift` | Apple Vision 인물 분리 소스. setup.sh가 이 맥에서 빌드해 `bin/segment-person`을 만든다 |
| `scripts/` | 편집 스크립트. 쓰는 법은 작업공간 `CLAUDE.md` "도구" 표 |
| `scripts/brand-element.py` | 확정한 브랜드 요소 등록: 예시 영상·이미지, 스토리보드 썸네일 선택지, BRAND.md 틀 |
| `scripts/self-test.sh` | 설치 자가 테스트 (맥 내장 한국어 음성으로 테스트 영상을 만들어 전 과정을 한 번 돌림) |
| `참고영상-분석.md` | 참고 영상 스타일을 무료 도구로 재는 방법 |
