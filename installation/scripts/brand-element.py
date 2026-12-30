#!/usr/bin/env python3
"""브랜드 요소 등록: 3단계에서 사용자가 확정한 화면·모션 요소를 한 번에 브랜드에 넣는다.

    /usr/bin/python3 installation/scripts/brand-element.py add <번호> "<이름>" <예시.mp4> [--slug 영문-이름] [--at 초] [--kind screen|zoom] [--key 키] [--force]
    /usr/bin/python3 installation/scripts/brand-element.py thumbs <스토리보드 폴더>
    /usr/bin/python3 installation/scripts/brand-element.py list

add가 하는 일 (예시.mp4 = 그 요소를 사용자 영상에 입혀 확정한 클립)
  1. brand/references/<번호>-<slug>.mp4  예시 영상(H.264, 가로 1080 이하)
  2. brand/references/<번호>-<slug>.jpg  예시 정지 이미지(--at 초, 없으면 클립의 40% 지점)
  3. brand/storyboard/review-kit.html    ELEMENTS에 한 줄 → 스토리보드 "브랜드 요소로 고르기"에 썸네일 카드로 나온다
  4. brand/BRAND.md                      "## 화면·모션 요소"에 "### <번호> <이름>" 틀 (이미 있으면 그대로 둔다)
  규칙 내용(언제 쓰는지, 배치, 모션, 효과음)과 코드(brand/theme/)는 Claude가 이어서 채운다.
  같은 번호의 예시가 이미 있으면 멈춘다. 바꾸려면 --force (이전 파일은 휴지통으로).

thumbs: 스토리보드를 올리기 전에 brand/references/NN-*.jpg 를 가로 180px 썸네일 <스토리보드 폴더>/brand-refs/NN.jpg 로 만든다.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REFS = os.path.join(ROOT, "brand", "references")
KIT = os.path.join(ROOT, "brand", "storyboard", "review-kit.html")
SHEET = os.path.join(ROOT, "brand", "BRAND.md")
TAG = "// brand-element"


def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def to_trash(path):
    trash = os.path.expanduser("~/.Trash")
    os.makedirs(trash, exist_ok=True)  # 리눅스에는 없다
    base, ext = os.path.splitext(os.path.basename(path))
    dest = os.path.join(trash, f"{base}-{time.strftime('%H%M%S')}{ext}")
    shutil.move(path, dest)


def slugify(name):
    s = re.sub(r"[^0-9A-Za-z가-힣]+", "-", name).strip("-").lower()
    return s or "element"


def js(s):
    return json.dumps(s, ensure_ascii=False)


def add_to_kit(kind, key, name, num):
    with open(KIT, encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    mark = f"{TAG} {key}"
    lines = [l for l in lines if not l.rstrip().endswith(mark)]
    at = next((i for i, l in enumerate(lines) if "const ELEMENTS = [" in l), None)
    if at is None:
        sys.exit("review-kit.html에서 'const ELEMENTS = ['를 찾지 못했습니다")
    img = f', img: "brand-refs/{num}.jpg"' if kind == "screen" else ""
    entry = f'    {{ kind: "{kind}", key: {js(key)}, name: {js(name)}{img} }},  {mark}'
    # keep registered elements in key order, right after the opening line
    i = at + 1
    while i < len(lines) and TAG in lines[i] and lines[i].split(TAG)[-1].strip() < key:
        i += 1
    lines.insert(i, entry)
    with open(KIT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def add_to_sheet(num, name, slug, kind):
    with open(SHEET, encoding="utf-8") as fh:
        text = fh.read()
    if re.search(rf"^### {re.escape(num)} ", text, re.M):
        return False
    block = (f"### {num} {name}\n\n"
             f"- 종류: {'화면·모션' if kind == 'screen' else '줌'}\n"
             f"- 언제 쓰는지: (말이 하는 일)\n"
             f"- 화면 배치: (위치·크기 px)\n"
             f"- 모션: (등장·퇴장 프레임 수, 움직임)\n"
             f"- 효과음 역할: \n"
             f"- 예시: `references/{num}-{slug}.mp4`, `references/{num}-{slug}.jpg`\n"
             f"- 코드: `theme/`\n\n")
    head = "## 화면·모션 요소"
    nxt = "## 모션 고르는 규칙"
    if head not in text:
        text = text.rstrip() + f"\n\n{head}\n\n"
    start = text.index(head)
    end = text.index(nxt) if nxt in text and text.index(nxt) > start else len(text)
    # keep elements in number order: before the first registered element with a larger number
    later = [m.start() for m in re.finditer(r"^### (\d{2,3}) ", text[start:end], re.M) if int(m.group(1)) > int(num)]
    cut = start + later[0] if later else end
    if cut == len(text):
        text = text.rstrip() + "\n\n" + block
    else:
        text = text[:cut] + block + text[cut:]
    with open(SHEET, "w", encoding="utf-8") as fh:
        fh.write(text)
    return True


def cmd_add(a):
    num = a.num.zfill(2)
    if not re.fullmatch(r"\d{2,3}", num):
        sys.exit("번호는 숫자 두 자리(01, 02 …)로 주세요")
    if not os.path.isfile(a.clip):
        sys.exit(f"예시 클립이 없습니다: {a.clip}")
    slug = a.slug or slugify(a.name)
    key = a.key or (num if a.kind == "screen" else f"z{num}")
    os.makedirs(REFS, exist_ok=True)
    mp4 = os.path.join(REFS, f"{num}-{slug}.mp4")
    jpg = os.path.join(REFS, f"{num}-{slug}.jpg")
    old = [os.path.join(REFS, f) for f in os.listdir(REFS) if f.startswith(f"{num}-") and f.endswith((".mp4", ".jpg"))]
    if old and not a.force:
        sys.exit(f"{num}번 예시가 이미 있습니다: {', '.join(os.path.basename(o) for o in old)}. 바꾸려면 --force")
    for o in old:
        to_trash(o)
    ff("-i", a.clip, "-vf", "scale='min(1080,iw)':-2", "-c:v", "libx264", "-crf", "20", "-preset", "medium",
       "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", mp4)
    at = a.at if a.at is not None else duration(mp4) * 0.4
    ff("-ss", f"{at:.3f}", "-i", mp4, "-frames:v", "1", "-q:v", "3", jpg)
    add_to_kit(a.kind, key, a.name, num)
    made = add_to_sheet(num, a.name, slug, a.kind)
    print(f"예시 영상: brand/references/{os.path.basename(mp4)}")
    print(f"예시 이미지: brand/references/{os.path.basename(jpg)} ({at:.2f}초 지점)")
    print(f"스토리보드 선택지: {key} {a.name}" + (" (썸네일 카드)" if a.kind == "screen" else " (버튼)"))
    print(f"BRAND.md: ### {num} {a.name} " + ("틀 추가, 내용을 채우세요" if made else "이미 있음, 그대로 둠"))


def cmd_thumbs(a):
    out = os.path.join(a.storyboard, "brand-refs")
    os.makedirs(out, exist_ok=True)
    n = 0
    for f in sorted(os.listdir(REFS)) if os.path.isdir(REFS) else []:
        m = re.match(r"(\d{2,3})-.*\.jpg$", f)
        if m:
            ff("-i", os.path.join(REFS, f), "-vf", "scale=180:-2", "-q:v", "5", os.path.join(out, f"{m.group(1)}.jpg"))
            n += 1
    print(f"썸네일 {n}개 → {out}")


def cmd_list(_):
    with open(KIT, encoding="utf-8") as fh:
        rows = [l.strip() for l in fh if TAG in l]
    if not rows:
        print("등록된 브랜드 요소가 없습니다(3단계에서 확정하면 생깁니다).")
    for r in rows:
        k = re.search(r'key: ("[^"]*")', r).group(1)
        n = re.search(r'name: ("(?:[^"\\]|\\.)*")', r).group(1)
        print(f"  {json.loads(k):5s} {json.loads(n)}")


def main():
    ap = argparse.ArgumentParser(description="브랜드 요소 등록")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("num"), p.add_argument("name"), p.add_argument("clip")
    p.add_argument("--slug"), p.add_argument("--at", type=float), p.add_argument("--key")
    p.add_argument("--kind", choices=["screen", "zoom"], default="screen")
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_add)
    p = sub.add_parser("thumbs")
    p.add_argument("storyboard")
    p.set_defaults(fn=cmd_thumbs)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
