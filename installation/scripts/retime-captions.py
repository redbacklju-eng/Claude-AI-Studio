#!/usr/bin/env python3
"""자막 단어 시각 다시 맞추기.

긴 말을 한 번에 전사하면 Whisper의 단어 시각이 뒤로 갈수록 늦어지고, 문장 끝 단어가 다음 문장까지 늘어난다.
이 스크립트는 영상을 짧게 겹쳐 자른 여러 구간을 각각 다시 전사해서(DTW 토큰 시각), 같은 단어에 대한 시각을
여러 번 얻고 그 중앙값을 쓴다. 글자는 바꾸지 않고 startMs/endMs만 바꾼다.

사용:
    installation/python/.venv/bin/python installation/scripts/retime-captions.py <영상.mp4> <words.json> <결과.json>
        [--lang ko] [--step 2.5] [--window 6]

- 단어는 한글·숫자 글자 단위로 맞춘다. 띄어쓰기가 달라도("편집해 보겠습니다" / "편집해보겠습니다") 맞는 글자끼리 이어진다.
- 각 구간은 그 시각 근처의 단어하고만 맞춘다. 같은 말이 다른 곳에서 반복돼도 엉뚱한 단어에 표가 가지 않는다.
- 표를 못 받은 단어는 앞뒤 단어 사이에 고르게 나눠 놓는다(예전 시각에 그대로 두지 않는다).
- 결과의 단어 목록과 순서는 입력과 같다. 단어 고치기 목록은 시각이 아니라 순번으로 관리한다.
"""
import argparse
import difflib
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
INSTALL = os.path.dirname(HERE)
LEAD_MS = 1100      # 구간 시작 직후는 문맥이 없어 부정확하다
TRUST_MS = 3600     # 구간 뒤쪽은 다음 구간이 더 정확하다
NEAR_MS = 2500      # 전사 시각이 어긋나도 이 정도 안에는 있다
MIN_WORD_MS = 40


def letters(text):
    """비교용: 글자와 숫자만, 소문자, 유니코드 정규화."""
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFC", text).lower())


def load_paths():
    with open(os.path.join(INSTALL, "paths.json"), encoding="utf-8") as fh:
        p = json.load(fh)
    model = p["model"] if os.path.isabs(p["model"]) else os.path.join(INSTALL, p["model"])
    return p["whisper"], model, p["ffmpeg"], p["ffprobe"]


def transcribe_window(whisper, model, lang, wav, prefix):
    """한 구간의 단어 [(글자, 시작ms, 끝ms)]. 시작은 첫 토큰의 DTW 시각(t_dtw, 10ms 단위)."""
    subprocess.run([whisper, "-m", model, "-f", wav, "-l", lang, "-ml", "1", "-sow",
                    "-dtw", "large.v3", "-nfa", "-ojf", "-of", prefix, "--no-prints"],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with open(prefix + ".json", encoding="utf-8") as fh:
        segments = json.load(fh)["transcription"]
    found = []
    for seg in segments:
        key = letters(seg["text"])
        if not key:
            continue
        dtw = [tok["t_dtw"] * 10 for tok in seg.get("tokens", [])
               if tok.get("t_dtw", -1) >= 0 and not tok["text"].startswith("[_")]
        begin = dtw[0] if dtw else seg["offsets"]["from"]
        found.append([key, begin, max(seg["offsets"]["to"], begin + MIN_WORD_MS)])
    for a, b in zip(found, found[1:]):          # 끝은 다음 단어 시작을 넘지 않는다
        a[2] = max(a[1] + MIN_WORD_MS, min(a[2], b[1]))
    return found


def spell(words):
    """단어 목록을 글자 하나씩 펼친다: (글자, 단어 번호, 단어 첫 글자인가, 단어 끝 글자인가)."""
    return [(ch, n, i == 0, i == len(w) - 1) for n, w in enumerate(words) for i, ch in enumerate(w)]


def collect_votes(ref_keys, ref, found, offset, lo, hi, window_ms, starts, ends):
    near = [i for i, w in enumerate(ref) if offset - NEAR_MS <= w["startMs"] <= offset + window_ms + NEAR_MS]
    if not near or not found:
        return
    mine = spell([ref_keys[i] for i in near])
    theirs = spell([f[0] for f in found])
    match = difflib.SequenceMatcher(None, [c[0] for c in mine], [c[0] for c in theirs], autojunk=False)
    for block in match.get_matching_blocks():
        for k in range(block.size):
            _, rn, r_first, r_last = mine[block.a + k]
            _, fn, f_first, f_last = theirs[block.b + k]
            begin, end = found[fn][1] + offset, found[fn][2] + offset
            if not lo <= begin < hi:
                continue
            if r_first and f_first:
                starts[near[rn]].append(begin)
            if r_last and f_last:
                ends[near[rn]].append(end)


def fill_gaps(out, voted):
    """표를 못 받은 단어 묶음을 앞뒤 단어 사이에 고르게 놓는다."""
    i = 0
    while i < len(out):
        if voted[i]:
            i += 1
            continue
        j = i
        while j < len(out) and not voted[j]:
            j += 1
        left = out[i - 1]["endMs"] if i > 0 else 0
        right = out[j]["startMs"] if j < len(out) else left + 400 * (j - i)
        span = max(right - left, 60 * (j - i))
        n = j - i
        for k in range(n):
            out[i + k]["startMs"] = round(left + span * k / n)
            out[i + k]["endMs"] = round(left + span * (k + 1) / n)
        i = j


def main():
    whisper, model, ffmpeg, ffprobe = load_paths()
    ap = argparse.ArgumentParser(description="자막 단어 시각 다시 맞추기")
    ap.add_argument("media"), ap.add_argument("words"), ap.add_argument("out")
    ap.add_argument("--lang", default="ko")
    ap.add_argument("--step", type=float, default=2.5, help="구간 시작 간격(초)")
    ap.add_argument("--window", type=float, default=6.0, help="구간 길이(초)")
    args = ap.parse_args()

    with open(args.words, encoding="utf-8") as fh:
        ref = json.load(fh)
    keys = [letters(w["text"]) for w in ref]
    starts = [[] for _ in ref]
    ends = [[] for _ in ref]

    with tempfile.TemporaryDirectory() as tmp:
        full = os.path.join(tmp, "full.wav")
        subprocess.run([ffmpeg, "-v", "error", "-y", "-i", args.media, "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", full], check=True)
        dur = float(subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", full],
                                   capture_output=True, text=True).stdout.strip())
        offsets = [round(k * args.step, 3) for k in range(int(dur // args.step) + 1) if k * args.step < dur]
        for n, sec in enumerate(offsets):
            wav = os.path.join(tmp, f"w{n}.wav")
            subprocess.run([ffmpeg, "-v", "error", "-y", "-ss", str(sec), "-t", str(args.window), "-i", full,
                            "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", wav], check=True)
            try:
                found = transcribe_window(whisper, model, args.lang, wav, os.path.join(tmp, f"w{n}"))
            except subprocess.CalledProcessError:
                continue
            off = sec * 1000
            lo = 0 if n == 0 else off + LEAD_MS
            hi = float("inf") if sec + args.window >= dur else off + TRUST_MS
            collect_votes(keys, ref, found, off, lo, hi, args.window * 1000, starts, ends)
            print(f"  구간 {n + 1}/{len(offsets)} @ {sec:.2f}s", file=sys.stderr)

    out = [dict(w) for w in ref]
    voted = [bool(s) for s in starts]
    for i, w in enumerate(out):
        if not voted[i]:
            continue
        begin = round(statistics.median(starts[i]))
        end = round(statistics.median(ends[i])) if ends[i] else begin + (w["endMs"] - w["startMs"])
        w["startMs"], w["endMs"] = begin, max(end, begin + MIN_WORD_MS)
    fill_gaps(out, voted)
    for prev, cur in zip(out, out[1:]):          # 순서가 뒤집히지 않게
        cur["startMs"] = max(cur["startMs"], prev["startMs"])
        cur["endMs"] = max(cur["endMs"], cur["startMs"] + MIN_WORD_MS)

    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=0, ensure_ascii=False)
    print(f"표를 받은 단어 {sum(voted)}/{len(ref)}, 나머지 {len(ref) - sum(voted)}개는 사이에 배치")
    moved = [(ref[i]["text"], out[i]["startMs"] - ref[i]["startMs"]) for i in range(len(ref))
             if abs(out[i]["startMs"] - ref[i]["startMs"]) > 250]
    print(f"0.25초 넘게 옮긴 단어 {len(moved)}개")
    for text, d in moved[:20]:
        print(f"   {text!r:20s} {d:+6d} ms ({round(d * 30 / 1000):+3d} 프레임)")
    print(f"저장: {args.out}")


if __name__ == "__main__":
    main()
