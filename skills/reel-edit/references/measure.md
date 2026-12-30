# 촬영본 재기

구성을 제안하기 전에 한다. 모든 명령은 `02_Work/`에서 실행하고, 결과 이미지는 `tmp/check/`에 둔다.

## 컷 지점

사용자가 이미 자른 곳(점프 컷)을 찾는다. 기준을 낮게 잡아야 부드러운 컷도 잡힌다.

```bash
ffmpeg -v error -i public/recordings/take.mp4 -vf "select='gt(scene,0.05)',metadata=print:file=-" -f null - 2>&1 \
  | grep -E "pts_time|scene_score" | paste - -
```

- 초를 프레임으로: `round(초 × 30)`.
- 놓친 컷은 나중에 "자막이 컷을 넘어가는" 문제로 돌아온다.
- 영상이 다시 내보내진 것이면 컷 위치가 고르게 밀리지 않는다. 기준점을 전부 다시 찾고, 일정한 값으로 밀어 맞추지 않는다.

## 원본에 이미 들어간 것

영상 전체에서 2초 간격으로 프레임을 모아 한 장(콘택트 시트)으로 본다. 사용자가 이미 넣은 자막, 제목, B롤이 있으면 그 위에 덮지 않고 피해서 배치한다.

```bash
ffmpeg -v error -i public/recordings/take.mp4 -vf "fps=1/2,scale=180:-2,tile=8x6" -frames:v 1 tmp/check/sheet.jpg
```

## 얼굴 위치

격자를 그린 프레임 몇 장(말 시작, 중간, 끝)에서 픽셀 행을 읽는다.

```bash
ffmpeg -v error -i public/recordings/take.mp4 -vf "select=eq(n\,200),scale=1080:1920,drawgrid=w=108:h=96:t=2:c=red@0.5,drawgrid=w=540:h=480:t=4:c=yellow@0.9" \
  -frames:v 1 tmp/check/grid-200.png
```

적어 둘 것(1080×1920 기준 y값): 머리 위, 눈, 입, 턱, 어깨, (있으면) 마이크 위·아래. 몸이 많이 움직이면 구간별로 잰다.
이 숫자로 자막 위치, 머리 위 글자, 줌 중심을 정한다. 이전 영상 숫자를 그대로 쓰지 않는다.

## 안전 영역

인스타그램 그리드 미리보기는 4:5로 잘려서 1920 높이 중 대략 y285~y1635만 보인다. 꼭 보여야 하는 글자는 이 안에 둔다.
릴스 화면 아래쪽(설명·버튼)과 오른쪽(좋아요·댓글 버튼)도 가려진다. 정확한 여백은 브랜드 시트의 안전 영역을 따른다.

## 쉬는 구간과 테이크

컷 편집 전에 쉬는 구간을 파형으로 본다. 음성 대역만 남겨 재면 숨소리·잡음에 덜 속는다.

```bash
ffmpeg -v error -i public/recordings/take.mp4 -af "highpass=f=120,lowpass=f=6000,silencedetect=n=-35dB:d=0.25" -f null - 2>&1 | grep silence_
```

같은 문장을 여러 번 말한 곳(반복 테이크)은 전사에서 찾고, 쉬는 구간과 맞춰 테이크 경계를 정한다.

## 검토 프레임 보기

정지 화면을 하나씩 여러 번 뽑지 않는다(뽑을 때마다 프로젝트를 다시 묶어서 느리다). 구간 하나를 이미지로 렌더해서 모아 본다.

```bash
rm -rf tmp/check/seq && npx remotion render src/index.ts <Comp> tmp/check/seq --sequence --frames=300-420 --log=error
```

`--frames`는 범위 하나만 받는다(쉼표 목록 안 됨). 파일 이름의 숫자 자릿수가 범위에 따라 달라지니 폴더를 먼저 보고 모은다.
