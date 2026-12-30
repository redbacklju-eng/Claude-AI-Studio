# 토마토 세로 영상

## videos

- `3-bob-final.mp4`: 최종 버전. 단발 그림 진행자, AI 음성, 31초
- `2-long-hair.mp4`: 긴 머리 그림 진행자, AI 음성, 31초
- `1-no-voice.mp4`: 진행자와 목소리 없음, 40.6초

목소리가 있는 영상은 화면의 "AI 음성 · 가상 인물" 표시를 지우지 마세요. 음성 모델(Supertonic 2, OpenRAIL-M)의 이용 조건에 기계 생성임을 알리라는 항목이 있습니다.

## source (최종 버전)

- `scene.js`: 장면, 토마토, 냉장고, 자막
- `host.js`: 진행자 그림과 움직임
- `env.js`: 목소리에 맞춘 입 크기 (`mix.py`가 만듦)
- `mix.py`: 대사를 음성으로 만들고 배경음과 섞기
- `music.py`: 배경음 합성
- `voice.wav`: 최종 버전에 쓴 목소리만
- `font`: 주아 글꼴 (SIL OFL 1.1)

다시 만들 때마다 AI 목소리의 길이와 억양이 조금씩 달라집니다. 다시 만들려면 Node.js와 Playwright, ffmpeg, Python 패키지 `supertonic`이 필요하고, 음성 모델은 https://huggingface.co/Supertone/supertonic-2 에서 받습니다.

    cd source
    SUPERTONIC_DIR=모델폴더 python mix.py
    node render.js all
    ffmpeg -framerate 30 -i frames/%05d.jpg -i mix.wav -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac -shortest -movflags +faststart out.mp4
