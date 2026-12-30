#!/usr/bin/env python3
"""Cut a take to the brand tempo and build a sample-accurate voice track.

Speech is found on voice-band energy (120-8000 Hz, 5 ms frames), not on transcript times:
  - voiced cores above HI dB, quieter edges (consonants, endings) above LO dB at most REACH frames from a core
  - gaps under CLOSURE frames stay inside the utterance (closures inside words)
  - a burst above BURST dB within BURST_WIN s before an onset is kept (aspirated/plosive onsets)
Each utterance is then trimmed to its HEARD edges (above EDGE dB), and every join leaves GAP s from heard end to
heard onset (less when the recording itself has a shorter pause there); the next onset keeps at most ONSET_KEEP s of quieter burst/breath, the last piece keeps RING s.

The values are the brand's cut tempo and live in brand/cut.json (made in the cut calibration step, see
시작하기.md / CLAUDE.md "2단계"). There are no built-in defaults: without brand/cut.json this script stops.
Any value can be overridden for one run, e.g. to make calibration variants:
    --set GAP=0.05 --set EDGE=-32

Usage:
    installation/python/.venv/bin/python installation/scripts/cut-speech.py <02_Work> <media.mp4> --takes 14.5-20.5,24.6-32.4,... [--set KEY=VAL ...] [--out-name voice-cut]

    takes: source-second ranges of the chosen takes (pick takes from the transcript; retakes -> the natural or last one)
Writes <02_Work>/data/<out-name>.json (cut.json by default) and <02_Work>/public/recordings/<out-name>.wav, and prints each join's silence.
"""
import argparse, json, os, subprocess
import numpy as np

SR, HOP = 16000, 80  # 5 ms frames
KEYS = ["HI", "LO", "REACH", "CLOSURE", "BURST", "BURST_WIN", "LEAD", "TAIL", "RING", "EDGE", "GAP", "ONSET_KEEP", "FADE_IN", "FADE_OUT"]
CUT_JSON = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "brand", "cut.json")


def load_tempo(overrides):
    """brand/cut.json values (+ --set overrides) become this module's constants"""
    vals = {}
    if os.path.exists(CUT_JSON):
        vals.update({k: v for k, v in json.load(open(CUT_JSON)).get("values", {}).items() if k in KEYS})
    for o in overrides:
        k, v = o.split("=", 1)
        if k not in KEYS:
            raise SystemExit(f"unknown key {k}; keys: {', '.join(KEYS)}")
        vals[k] = float(v)
    missing = [k for k in KEYS if k not in vals]
    if missing:
        raise SystemExit("컷 템포가 아직 정해지지 않았습니다(brand/cut.json). 2단계 '컷 편집 맞추기'를 먼저 하세요. "
                         f"빠진 값: {', '.join(missing)}")
    for k in ("REACH", "CLOSURE"):
        vals[k] = int(vals[k])
    globals().update(vals)
    return vals


def band_db(media):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", media, "-vn", "-af", "highpass=f=120,lowpass=f=8000", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.int16).astype(float) / 32768
    return np.array([20 * np.log10(np.sqrt(np.mean(a[i:i + HOP] ** 2)) + 1e-9) for i in range(0, len(a) - HOP, HOP)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work"); ap.add_argument("media")
    ap.add_argument("--takes", required=True)
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VAL")
    ap.add_argument("--out-name", default="voice-cut")
    a = ap.parse_args()
    load_tempo(a.set)
    takes = [tuple(map(float, r.split("-"))) for r in a.takes.split(",")]
    db = band_db(a.media)
    step = HOP / SR
    D = lambda t: db[min(len(db) - 1, int(round(t / step)))]

    regs = []
    end_t = len(db) * step  # media length as analysed: takes and cut edges never run past it
    for t0, t1 in takes:
        k0, k1 = max(0, int(t0 / step)), min(len(db), int(t1 / step))
        i = k0
        while i < k1:
            if db[i] > HI:
                s, n = i, 0
                while s > k0 and db[s - 1] > LO and n < REACH: s -= 1; n += 1
                e = i
                while e < k1 - 1 and db[e + 1] > HI: e += 1
                n = 0
                while e < k1 - 1 and db[e + 1] > LO and n < REACH: e += 1; n += 1
                regs.append([s, e + 1]); i = e + 1
            else:
                i += 1
    utt = []
    for s, e in regs:
        if utt and s - utt[-1][1] < CLOSURE: utt[-1][1] = e
        else: utt.append([s, e])
    utt = [[s * step, e * step] for s, e in utt if e - s >= 10]

    cut = []
    for k, (s, e) in enumerate(utt):
        pre = [t for t in np.arange(s - BURST_WIN, s, step) if D(t) > BURST]
        onset = min(pre) if pre else next((t for t in np.arange(s, s + 0.2, step) if D(t) > BURST), s)
        post = [t for t in np.arange(e - 0.4, e + BURST_WIN, step) if D(t) > LO]
        end = (max(post) + step) if post else e
        cut.append([round(float(max(0.0, onset - LEAD)), 3), round(float(min(end + (RING if k == len(utt) - 1 else TAIL), end_t)), 3)])

    # trim to the heard edges: cut endings mid-decay, start the next one right at its heard onset
    for k, (s, e) in enumerate(cut):
        i0, i1 = int(s / step), int(e / step)
        loud = np.where(db[i0:i1] > EDGE)[0]
        if not len(loud): continue
        on, off = (i0 + loud[0]) * step, (i0 + loud[-1] + 1) * step
        j = int(round(on / step))
        while j > i0 and db[j - 1] > BURST and on - (j - 1) * step <= ONSET_KEEP: j -= 1
        lead = on - j * step
        tail = RING if k == len(cut) - 1 else max(0.008, GAP - lead)
        # the pause is room sound from the recording: it stops before the next sound there, or that sound is heard twice
        i_off = int(round(off / step))
        nxt = np.where(db[i_off:int((off + tail + ONSET_KEEP) / step) + 1] > EDGE)[0]
        if len(nxt): tail = min(tail, max(0.008, nxt[0] * step - ONSET_KEEP))
        cut[k] = [round(float(on - lead), 3), round(float(min(off + tail, end_t)), 3)]
    for a_, b_ in zip(cut, cut[1:]):
        if a_[0] < b_[0] < a_[1]: a_[1] = b_[0]

    os.makedirs(os.path.join(a.work, "data"), exist_ok=True)
    json.dump(cut, open(os.path.join(a.work, "data", ("cut" if a.out_name == "voice-cut" else a.out_name) + ".json"), "w"))
    fc = ";".join(f"[0:a]atrim={s}:{e},asetpts=PTS-STARTPTS,afade=t=in:d={FADE_IN},afade=t=out:st={max(0, e - s - FADE_OUT):.3f}:d={FADE_OUT}[a{i}]" for i, (s, e) in enumerate(cut))
    fc += ";" + "".join(f"[a{i}]" for i in range(len(cut))) + f"concat=n={len(cut)}:v=0:a=1[out]"
    out = os.path.join(a.work, "public", "recordings", a.out_name + ".wav")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-i", a.media, "-filter_complex", fc, "-map", "[out]", "-c:a", "pcm_s16le", "-ar", "48000", "-y", out], check=True)

    total = sum(e - s for s, e in cut)
    print(f"{len(cut)} pieces, {total:.2f} s -> data/{'cut' if a.out_name == 'voice-cut' else a.out_name}.json, public/recordings/{a.out_name}.wav")
    for s, e in cut: print(f"  {s:8.3f} - {e:8.3f}")


if __name__ == "__main__":
    main()
