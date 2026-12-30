# AI Video Editor

세로 릴스(1080×1920, 30fps) 편집 작업공간이다. 편집 절차는 `skills/reel-edit/SKILL.md`
(`.claude/skills/reel-edit` 링크)를 따르고, 이 파일은 작업공간의 규칙·도구·준비 단계를 정한다.

## 가장 먼저: 진행 단계 확인 (매 대화 시작마다)

이 작업공간은 4단계로 준비된다. **대화를 시작하면 먼저 `진행상황.md`를 읽고**, 끝나지 않은 단계가 있으면 그 단계부터 사용자에게 안내한다.
사용자가 다른 걸 물어도 답한 뒤 "지금 N단계가 남아 있어요"라고 한 줄로 알린다. 단계를 건너뛰려는 요청이면 무엇이 빠지는지 알리고 확인받는다.
단계를 마칠 때마다 `진행상황.md`에 날짜와 결과를 적고, **바로 다음 단계와 사용자가 줘야 할 것을 먼저 요청한다.**

| 단계 | 하는 일 | 끝나는 조건 | 끝나면 사용자에게 |
|---|---|---|---|
| 1. 설치 | `bash installation/setup.sh` (아래 "1단계") | 자가 테스트 전부 ✅ | "편집할 영상 원본을 폴더에 넣어 주세요. 직접 편집해 둔 예시 영상이 있으면 같이 주세요. 아직 없으면 체험용 샘플로 먼저 해 볼 수 있어요" |
| 2. 컷 편집 맞추기 | 사용자 영상으로 컷 템포를 정한다 (아래 "2단계") | `brand/cut.json` 확정 | "참고하고 싶은 채널이나 릴스가 있으면 알려 주세요. 없으면 제가 후보를 만들어 보여 드릴게요" |
| 3. 브랜드 시트 | 서체·포인트 컬러·자막·모션·줌·효과음을 정한다 (아래 "3단계") | `brand/BRAND.md`의 필수 항목이 모두 확정 | "준비가 끝났어요. 영상 폴더에 원본을 넣고 '작업 시작해줘'라고 하시면 돼요" |
| 4. 편집 | 영상마다 "새 영상 편집 순서" | (계속) | |

### 1단계: 설치

- zip을 푼 폴더가 작업공간이다. `bash installation/setup.sh`를 실행한다(오래 걸리는 명령이니 백그라운드로 돌리고 단계별 결과를 사용자에게 알린다).
- 사용자가 직접 해야 하는 것은 **맥 암호가 필요한 설치뿐**이다: Xcode 명령줄 도구(`xcode-select --install`), Homebrew. setup.sh가 멈추고 알려 주면 그 명령을 사용자에게 보여 주고 끝나면 다시 실행한다.
- 방침: 설치하는 날의 **최신 버전**을 깔고 자가 테스트(`installation/scripts/self-test.sh`)로 확인한다. 실패한 도구만 검증된 버전(`installation/fallback/`)으로 다시 깐다.
  실제로 깔린 버전은 `installation/설치기록.md`에 남는다. 이후 이 맥에서는 그 버전을 유지하고, 올릴 때는 다시 테스트한다.
- 자가 테스트 결과물(`installation/.selftest/`)은 확인 후 지운다(휴지통).
- 설치를 마친 대화가 zip을 푼 그 대화라면, 2단계로 넘어가기 전에 "이 대화를 닫고 같은 폴더에서 새 대화를 열어 주세요(새 대화부터 작업 규칙과 명령 허용이 자동 적용돼요)"라고 안내한다.

### 2단계: 컷 편집 맞추기

컷 템포(말과 말 사이 쉼, 끊는 기준)를 사용자의 영상과 귀로 정한다. 정해진 값은 `brand/cut.json`에 적고, `cut-speech.py`가 그 값을 읽는다(값이 없으면 멈춘다).

0. 사용자에게 아직 원본이 없으면 `00_체험용-샘플/체험용-샘플나레이션.mp4`(AI로 만든 토킹헤드, 실수 테이크와 긴 쉼이 들어 있음)로 먼저 체험하자고 제안한다.
   체험으로 정한 컷 템포는 임시값이다. 사용자 원본이 들어오면 그 녹음으로 다시 맞추자고 한다(목소리·말버릇마다 맞는 값이 다르다).
1. 사용자가 넣은 원본으로 `new-work.sh` → 작업본 → 전사 → 재정렬을 한다(아래 "새 영상 편집 순서" 1~3).
2. 사용자가 **직접 편집한 예시 영상**을 줬으면 그 영상의 컷 연결부 쉼 길이를 재서(-35dB 기준, 여러 곳) 출발점으로 삼는다. 없으면 보통 템포에서 시작한다.
3. 같은 테이크로 **쉼이 다른 버전 3개**를 만든다: `cut-speech.py ... --set GAP=<값> --out-name cut-A` 등. 짧게 / 보통 / 여유.
   나머지 값(감지 기준 HI·LO·EDGE, 페이드)은 원본 녹음 상태(잡음, 마이크)를 재서 정하고, 버전끼리는 GAP만 다르게 한다.
4. 세 버전을 들어 볼 수 있게 보여 주고(짧은 mp4, 같은 구간) 고르게 한다. "더 짧게/길게"면 한 번 더 만든다.
5. 고른 값 전체를 `brand/cut.json`에 적는다(`{"values": {"HI": .., "LO": .., ..., "GAP": ..}, "decided": "날짜", "why": "..."}`, 키는 `cut-speech.py`의 KEYS).
   `brand/BRAND.md` "1. 컷 편집"에도 사람이 읽는 말로 적는다(쉼 몇 초, 어떻게 확인하는지).
6. 결과 영상에서 연결부 쉼을 다시 재서 정한 값대로 나오는지 확인한다.

컷 편집 공통 원칙(템포 값과 상관없이 항상 지킨다):
- 말하는 속도나 재생 배속은 바꾸지 않는다. 컷 경계만 조정한다.
- 초성·받침은 자르지 않는다. 뚝 끊겨 들리는 연결부는 그 연결부만 늘린다.
- 클릭, 배경 잡음, 잔향을 발화로 판단해 불필요한 여백을 남기지 않는다. 단어 안의 짧은 폐쇄 구간과 의미상 필요한 쉼은 일괄 제거하지 않는다.
- 전사 타임스탬프만 믿지 않는다. 발화 경계는 오디오 파형(음성 대역 에너지)으로 확인한다. Whisper는 무음 속에 단어를 놓기도 한다.
- 반복 테이크는 자연스러운 쪽을 고르고, 판단이 어려우면 마지막 테이크를 쓴다.

### 3단계: 브랜드 시트 만들기

`brand/BRAND.md`의 빈 항목을 사용자와 하나씩 정한다(자세한 진행법: 스킬 `references/brand-building.md`). **정해지지 않은 요소는 임의로 만들지 말고 후보를 보여 주고 묻는다.**

- 진행 방식: **피드백 보드 라운드**. 항목별로 후보 2~4개를 실제 화면(짧은 클립이나 프레임)으로 만들어 Artifact 보드에 올리고, 사용자가 항목마다 채택 / 수정 / 빼기를 고른다.
  "완료"라고 하면 반영해서 바로 다음 라운드를 올린다. 한 번에 다 정하려 하지 않는다.
- 사용자가 참고 채널·릴스를 주면 `installation/참고영상-분석.md` 방법(HyperFrames measure·audio·diff, 로컬 무료)으로 재서 후보의 출발점으로 쓴다. 그대로 베끼지 않는다.
- 정할 것(순서는 사용자와 조정): 서체(`installation/fonts/`의 Wanted Sans·Pretendard·SUIT 중, 또는 사용자가 가진 무료 폰트), 포인트 컬러, 자막(위치·크기·강조 방식), 안전 영역,
  화면·모션 요소(번호를 매겨 BRAND.md에 추가), 줌, 효과음 역할(`brand/sfx-roles.json`), 음량, 엔딩.
- 후보는 사용자 영상(없으면 체험용 샘플)에 실제로 입혀 만든다. 사용자가 채택하면 **그 클립을 바로 등록한다**:
  `/usr/bin/python3 installation/scripts/brand-element.py add <번호> "<이름>" <확정 클립.mp4> --slug <영문-이름>` →
  예시 영상·이미지(`brand/references/`), 스토리보드 썸네일 선택지, BRAND.md 항목 틀이 한 번에 생긴다. 이어서 BRAND.md 내용과 `brand/theme/` 코드를 채우고,
  "다음 스토리보드부터 썸네일로 고를 수 있어요"라고 알린다.
- `theme.ts`의 `POINT`, `FONT_CHOICE`는 이 단계에서 채운다. 그 전에는 비어 있는 게 맞다.

## 만든 곳

롤스토리디자인연구소 (https://www.youtube.com/rollstory). 설치를 마쳤다는 안내에서 한 번만 알린다. 사용자의 완성 영상과 스토리보드에는 넣지 않는다.

## 최우선 목표

- **Claude 구독비 외 추가 비용 0원**으로 편집을 자동화한다. 기준은 "비용이 드는가"다.
  외부 서비스나 AI 기능도 무료로 쓸 수 있으면 후보로 검토하되, 쓰기 전에 실제 비용(무료 한도, 키·결제 필요 여부)을 확인하고, 비용이 들거나 불확실하면 사용자에게 묻는다.
- **별도의 편집 프로그램 없이** 코드(Remotion·FFmpeg·HyperFrames)로 완성본까지 만든다.
- 색 보정(LUT, 피부 보정)은 하지 않는다. 촬영 원본의 색 그대로 쓴다.
- 음악·효과음·이미지·폰트는 저작권상 쓸 수 있는 것만 쓴다.

## 사용자와 일하는 방식

- 사용자에게 보이는 글은 **전부 한국어**다(요약, 질문, 선택 버튼 포함).
- 되돌릴 수 없는 일(삭제, 전송, 게시)은 먼저 묻는다. 지울 때는 완전 삭제 대신 휴지통을 쓴다.
- 계획만 말해 달라고 하면 실행하지 않는다.
- 줌 위치 같은 세부는 Claude가 판단해 넣고, 사용자는 스토리보드에서 고친다.

## 작업공간 구조 (최상위를 깔끔하게 유지한다)

```
<작업공간>/
  CLAUDE.md  시작하기.md  진행상황.md
  installation/   설치 도구·스크립트·폰트·모델 (setup.sh, scripts/, remotion/work-template/, fallback/, 설치기록.md)
  skills/         편집 스킬 (reel-edit)
  00_체험용-샘플/  체험용 원본(AI로 만든 토킹헤드). 원본이 없을 때 2단계를 먼저 체험하는 데 쓴다
  brand/          BRAND.md(브랜드 시트), cut.json(컷 템포), sfx-roles.json(효과음 역할), theme/(Remotion 재사용 코드), references/(확정 예시), storyboard/(검토 키트)
  SFX/            공용 효과음 창고 (kenney/ = Kenney CC0 10묶음, openverse/ = earshot이 고른 CC0, catalog.json·catalog-emb.npy = earshot이 들은 목록, taste.json = 사용자 취향 기록)
  01_이름/ 02_이름/ …   영상 폴더 (두 자리 번호_이름)
```

- 최상위에는 위 항목만 둔다. `src/`, `public/`, `out/`, `package.json`, `node_modules` 등을 최상위에 만들지 않는다.
- 공용 원본(`SFX/`, `brand/`, `installation/`)은 영상 작업 중에 수정·이동하지 않는다(2·3단계에서 정하는 브랜드 내용은 예외).

## 영상 폴더

```
01_이름/
  01_Output/               완성본만, 버전별 파일명 (예: 01_이름-v001.mp4). 하위 폴더 금지, 기존 버전 덮어쓰기 금지
  02_Work/                 이 영상의 Remotion 프로젝트 = 실행 루트
    src/  public/recordings/  public/sfx/  data/  tmp/  package.json  node_modules → installation/remotion
  <사용자가 넣은 원본·애셋>  그대로 보존 (이름·위치 변경 금지, 별도 폴더로 묶지 않음)
```

- "02_이름 폴더로 작업 시작해줘"처럼 요청받으면 그 폴더를 실제로 확인하고, 모호하면 묻는다. 새 영상 폴더는 마지막 번호 다음 두 자리 번호로 만든다.
- 처음 시작할 때 `installation/scripts/new-work.sh <영상 폴더>`로 `02_Work/`와 `01_Output/`을 만든다(원본은 건드리지 않음).
- 모든 생성물(변환본, 전사, 측정값, 검토 프레임, 로그, 캐시, 스토리보드)은 `02_Work/`에 둔다. 영상 폴더 하나를 지워도 다른 영상과 공용 도구는 영향을 받지 않아야 한다.

## 결과물 버전

- 01_Output에는 `<영상 폴더 이름>-v001.mp4`, `-v002.mp4`처럼 번호를 올려 낸다. 이전 버전을 덮어쓰지 않는다(`finish-video.sh`가 막는다).
- 다 끝난 영상의 `02_Work/tmp` 같은 중간 파일을 지우고 싶다고 하면 목록과 용량을 먼저 보여 주고, 확인받은 뒤 휴지통으로 옮긴다.

## 스토리보드

- 검토 페이지 틀은 `brand/storyboard/page.example.html`, 확정/수정 버튼과 브랜드 요소 고르기는 `brand/storyboard/review-kit.html`. 만드는 법은 스킬 `references/storyboard.md`.
- 페이지와 클립은 `02_Work/tmp/storyboard/`에 둔다. 완성본은 스토리보드 컨펌 후에만 01_Output에 낸다.

## 도구: 새로 설치하지 말고 아래를 쓴다

경로는 `installation/paths.json`에 있다(`model`·`python`은 `installation/` 기준 상대경로). 설치·업데이트는 `installation/setup.sh`로만 한다.

| 할 일 | 사용할 것 |
|---|---|
| Remotion | `02_Work/`에서 그대로 실행. 렌더 브라우저는 `remotion.config.ts`가 정한다(Chrome이 있으면 Chrome) |
| HyperFrames | `installation/hyperframes/node_modules/.bin/hyperframes …` (`02_Work/`에서는 `npm run hyperframes -- …`). bare `npx hyperframes` 금지. `init`에는 `--skip-skills` |
| 전사 | `node installation/scripts/transcribe.mjs <mp4> <words.json> [--lang ko]` |
| 자막 시각 맞추기 | `installation/python/.venv/bin/python installation/scripts/retime-captions.py <mp4> <words.json> <out.json> [--lang ko]` |
| 그 밖의 Python | `installation/python/.venv/bin/python` (numpy, Pillow) |
| Whisper | `whisper-cli`(Homebrew) + `installation/whisper/models/ggml-large-v3.bin`. DTW는 `-dtw large.v3 -nfa` |
| ffmpeg / ffprobe | Homebrew 공용 |
| 작업본 만들기 | `installation/scripts/make-work-copy.sh <원본> <02_Work/public/recordings/이름.mp4> [--size WxH] [--ss 초] [--t 초]`. 기본 1440×2560, 30fps, H.264, 색 보정 없음. 화면 녹화본은 `--size 2560x1440`처럼 |
| 컷 편집 | `installation/python/.venv/bin/python installation/scripts/cut-speech.py <02_Work> <작업본.mp4> --takes a-b,c-d,...` → `data/cut.json`, `public/recordings/voice-cut.wav`. 템포는 `brand/cut.json`(2단계) |
| 마무리 (완성본) | `installation/scripts/finish-video.sh <렌더본.mp4> <01_Output/이름-vNNN.mp4> [--overlay 블록.mov@초[:hold]]`. HyperFrames 합성, 오디오 리미터, Rec.709(tv) 색 규격 태그를 한 번에 처리한다. 이미 있는 파일은 덮어쓰지 않는다 |
| 소리 점검 | `installation/scripts/earshot.sh critique <mp4> --video <mp4>`, `measure`, `timeline`. 렌더 후 매번 실행해서 싱크·음량·과한 효과음을 확인한다. `llm` 명령은 유료 키가 필요하니 쓰지 않는다 |
| 효과음 | 아래 "효과음" |
| 브랜드 요소 등록 | `/usr/bin/python3 installation/scripts/brand-element.py` (add · thumbs · list) (3단계, 스토리보드 썸네일) |
| 머리 뒤 텍스트 | `installation/python/.venv/bin/python installation/scripts/person-cutout.py <02_Work> <작업본.mp4> <시작초> <프레임수>` |
| 인물 분리 | `hyperframes remove-background` 또는 Apple Vision 도구 `installation/bin/segment-person`(설치 때 `installation/segment-person/main.swift`를 빌드한 것) |
| 참고 영상 스타일 분석 | `installation/참고영상-분석.md`. HyperFrames `measure`·`audio`·`diff`(로컬, 무료). 스킬 `reverse-any-video`·`style-sampling`은 유료(HyperFrames Pro, HeyGen 크레딧)라 사용자가 구독하기 전에는 쓰지 않는다 |
| yt-dlp | Homebrew 공용. 남의 참고 영상은 필요할 때만 `02_Work/tmp/`에 받아 보고 `brand/`에 보관하지 않는다. 브라우저 쿠키(`--cookies-from-browser`)는 매번 사용자 허락을 받은 뒤에만 쓴다 |

- `02_Work/`나 최상위에서 `npm install`을 실행하지 않는다. 패키지 변경은 `installation/remotion`에서 하고 테스트 렌더 후 고정한다.

## 효과음

소리는 **영상마다 새로 고른다**(고정 키트를 모든 영상에 쓰면 매번 같은 소리가 나와서 사용자가 싫어한다).

1. 창고: `SFX/` 전체. earshot(오프라인 듣기 모델)이 모든 소리를 한 번 듣고 태그·측정값·실제 녹음 여부·소리 지문을 `SFX/catalog.json`에 적어 둔다(`installation/scripts/sfx-index.sh`, 새 소리만 추가로 듣는다).
   징글·음성은 `kind`로 나눠 기본 효과음 역할에는 섞지 않는다.
2. 고르기: `installation/scripts/brand-sfx.sh <02_Work> [--reroll [역할]]`가 `brand/sfx-roles.json`의 역할마다 창고 전체를 earshot 점수 + 파일 이름으로 순위 매기고, 상위 후보 중에서 무작위로 뽑는다.
   결과는 `public/sfx/<역할>-N.wav`, `data/sfx-picks.json`(어디서 왔는지), `src/brand/sfx-picks.ts`. 장면에서는 `<Sfx at role n />`(`SfxKit.tsx`)로 쓴다. 역할이 비어 있으면(3단계 전) 아무것도 뽑지 않는다.
3. 창고에 맞는 소리가 없으면: `installation/scripts/sfx-pick.sh --find "<영어 설명>"`으로 찾아보고, 없으면 `installation/scripts/openverse-sfx.sh <종류> "<검색어>" --want "<원하는 소리>"`
   (CC0만, 후보를 받아 earshot이 듣고 좋은 것만 `SFX/openverse/`에 남기고 출처를 `credits.json`에 기록).
4. **earshot으로 소리를 만드는 경우는 이것뿐**: 길이를 화면에 맞춰야 할 때(전환 전 부풀기), 방향이 있을 때(좌우 휙), 박자를 맞출 때, 단순한 소리(낮은 서브, 글리치), 창고와 Openverse에 없을 때.
   earshot의 주 역할은 **귀**(듣고 고르고 점검하기)다.
5. **취향 배우기**: 사용자가 결과물을 보고 "효과음 별로"라고 하면 그 영상 `data/sfx-picks.json`에서 해당 소리를 찾아 `SFX/taste.json`의 `disliked`에, "좋았다"면 `liked`에 넣는다
   (다음부터 별로인 소리와 거의 같은 소리는 빠지고, 좋았던 소리와 비슷한 소리가 먼저 나온다). 어느 소리인지 애매할 때만 묻는다.
- earshot은 비슷한 결의 다른 소리를 헷갈린다(금속 쨍 ↔ 마림바). 역할을 정할 때 `names`(파일 이름 힌트)와 `exclude`를 함께 쓴다.

## 기본값

- 대화·전사·자막의 기본 언어는 한국어다. 폰트 원본은 `installation/fonts/`에 있고 `new-work.sh`가 `02_Work/public/`에 복사한다.
- 스타일은 `brand/BRAND.md`를 따른다. 비어 있는 항목은 임의로 채우지 않고 묻는다.
- 원본 소스: 촬영 원본은 보통 4K 세로(2160×3840)다. 작업용 사본은 원본에서 바로 만들고, 최대 줌 배율만큼 여유 있는 해상도로 만든다(최대 1.33배 줌이면 1440×2560). 1080으로 줄인 사본을 확대하지 않는다.
- 영상과 함께 나레이션 오디오 파일이 있으면 그 오디오를 쓴다. 파형 상호상관으로 싱크를 맞추고(여러 구간에서 같은 값인지 확인), 원본 영상의 소리는 쓰지 않는다. 나레이션은 작업용 사본에서 -16 LUFS로 맞추고 원본 파일은 건드리지 않는다.
- 엔딩 카드는 기본으로 넣지 않는다. 사용자가 엔딩 영상을 주거나 요청할 때만 붙인다.

### 새 영상 편집 순서 (4단계부터)

1. `new-work.sh`로 02_Work를 만든다.
2. `make-work-copy.sh`로 4K 원본에서 작업본을 만들고, 나레이션이 있으면 싱크한다.
3. 전사(`transcribe.mjs`)와 재정렬(`retime-captions.py`)을 한 뒤 무음 속 단어를 바로잡는다.
4. 테이크를 고르고 `cut-speech.py`로 컷한다(템포는 `brand/cut.json`). 결과물에서 연결부 쉼을 재서 확인한다.
5. `brand-sfx.sh`로 이 영상의 효과음을 뽑는다.
6. `brand/theme`로 구성한다. 구간마다 말이 하는 일에 맞춰 BRAND.md의 요소 중에서 고르고, 효과음은 역할로 넣는다.
7. **스토리보드(기본, 생략 금지)**: 구간별 클립과 `brand/storyboard/review-kit.html` 스토리보드 페이지(Artifact)를 만들어 보여 주고 컨펌을 받는다.
   미리보기 mp4만 보내는 것은 스토리보드가 아니다. 컨펌 전에는 완성본을 01_Output에 내지 않는다. 사용자가 그 영상에서 "스토리보드 생략"이라고 할 때만 건너뛴다.
8. 렌더하고 `finish-video.sh`로 마무리한 뒤 연결부 쉼, 깜박임, earshot, 색 규격(Rec.709 tv), 마지막 프레임을 점검한다.

## 전사·자막 타이밍

- `transcribe.mjs`와 `retime-captions.py`는 단어 시작을 whisper 구간 offset이 아니라 DTW 토큰 시각(`-ojf`)에서 읽는다. whisper-cli의 offset은 DTW를 반영하지 않아 크게 어긋난다.
