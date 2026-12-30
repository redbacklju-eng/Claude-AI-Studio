#!/usr/bin/env python3
"""Pick this video's sound effects, role by role, from the whole shared library (BRAND.md 효과음).

For each role in brand/sfx-roles.json:
  - library roles: rank every sound in SFX/catalog.json (listened to by sfx-index.py) against the role's wanted
    descriptions with earshot's calibrated CLAP scores; drop what is too long, too slow to start, the wrong kind
    (jingle / voice / sfx) or sounds like the 'avoid' list; prefer real recordings; skip what the user disliked and
    anything that sounds nearly the same (SFX/taste.json); lean towards what they liked. Then draw `n` sounds at random
    from the best `pool`, so videos do not all get the same top sound.
    Too few good matches -> the role's earshot fallback fills in.
  - make roles (length / direction / rhythm must fit the picture, or a plain sound): render from the earshot bank with
    a preset and seed drawn for this video.
Each pick is written to <02_Work>/public/sfx/<role>-<i>.wav (48 kHz stereo, peak -1 dBFS) and listed in
<02_Work>/data/sfx-picks.json (source, tags, score) and src/brand/sfx-picks.ts (read by SfxKit.tsx).

Picks are kept once made, so re-running is safe. To change them:
    --reroll                 pick every role again
    --reroll point tap       pick only these roles again
Search the library for a one-off sound (prints the best matches, copies nothing):
    --find "a cash register ching" [--kind sfx|jingle|voice|any] [--top 15]

Usage: installation/scripts/sfx-pick.sh <video>/02_Work [--reroll [role ...]]
"""
import json, os, random, subprocess, sys, time
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIB = os.path.join(ROOT, "SFX")
ROLES = os.path.join(ROOT, "brand", "sfx-roles.json")
TASTE = os.path.join(LIB, "taste.json")
SAME = 0.92  # embedding cosine above which two sounds count as "the same sound"


def load_lib():
    cat = json.load(open(os.path.join(LIB, "catalog.json")))
    if cat.get("schemaVersion") != 2:
        sys.exit("SFX/catalog.json is not indexed yet: run installation/scripts/sfx-index.sh")
    return cat["items"], np.load(os.path.join(LIB, "catalog-emb.npy"))


def load_taste():
    if os.path.exists(TASTE):
        return json.load(open(TASTE))
    return {"liked": [], "disliked": []}


def query_z(v, E, texts):
    """(n_files,) best calibrated z over the descriptions"""
    if not texts:
        return np.zeros(len(E))
    r = v.calibrate(E, v.embed_text(list(texts)))
    return r["z_q"].max(axis=1)


def env_apex(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "22050", "-f", "f32le", "-"],
                         capture_output=True).stdout
    x = np.frombuffer(raw, np.float32)
    hop = 110
    n = len(x) // hop
    if n < 1:
        return 0.0
    env = np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1))
    return round(int(np.argmax(env)) * hop / 22050, 3)


def to_wav(src, dst, pan=None):
    """48 kHz stereo, peak at -1 dBFS, 50 ms tail pad; pan 'L'/'R' leans it to that side like the motion on screen"""
    m = subprocess.run(["ffmpeg", "-i", src, "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    mx = next((float(l.split()[-2]) for l in m.splitlines() if "max_volume" in l), 0.0)
    af = f"aresample=48000,aformat=channel_layouts=stereo,volume={-1 - mx:.2f}dB,apad=pad_dur=0.05"
    if pan == "L":
        af += ",pan=stereo|c0=0.74*c0+0.26*c1|c1=0.33*c1"
    elif pan == "R":
        af += ",pan=stereo|c0=0.33*c0|c1=0.26*c0+0.74*c1"
    subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-af", af, "-y", dst], check=True)


def rank_role(role, cfg, d, items, E, v, taste):
    kinds = cfg.get("kinds", d["kinds"])
    lo, hi = cfg.get("dur", [0, 99])
    want = query_z(v, E, cfg["want"])
    avoid = query_z(v, E, cfg.get("avoid", d["avoid"]))
    real = np.array([0.5 if it.get("real") is None else it["real"] for it in items])
    score = want - 0.5 * np.clip(avoid - 1.5, 0, None) + d["preferReal"] * (real - 0.5)

    names = [it["file"] for it in items]
    idx = {f: i for i, f in enumerate(names)}
    bad = [idx[t["file"]] for t in taste.get("disliked", []) if t["file"] in idx]
    good = [idx[t["file"]] for t in taste.get("liked", []) if t["file"] in idx and t.get("role") in (None, role)]
    near_bad = (E @ E[bad].T).max(axis=1) if bad else np.zeros(len(E))
    if good:
        score = score + 5 * np.clip((E @ E[good].T).max(axis=1) - 0.8, 0, None)

    import re
    hint = re.compile("|".join(cfg["names"]), re.I) if cfg.get("names") else None
    block = re.compile("|".join(cfg["exclude"]), re.I) if cfg.get("exclude") else None
    named = np.array([bool(hint and hint.search(it["file"])) for it in items])
    score = score + 1.5 * named  # Kenney / Openverse file names are descriptive: trust them alongside the ear
    ok = []
    for i, it in enumerate(items):
        if block and block.search(it["file"]):
            continue
        if cfg.get("requireNames") and not named[i]:
            continue
        if it["kind"] not in kinds and "any" not in kinds:
            continue
        if not (lo <= it["dur"] <= hi) or (it.get("peakDb") or -99) < -40:
            continue
        if "maxAttackMs" in cfg and (it.get("attackMs") or 0) > cfg["maxAttackMs"]:
            continue
        if near_bad[i] >= SAME:
            continue
        if want[i] < cfg.get("minZ", d["minZ"]):
            continue
        ok.append(i)
    ok.sort(key=lambda i: -score[i])
    return ok, score, want


def make_bank(api, sound, out, rng, mk):
    kw = {"seed": rng.randrange(1, 1_000_000)}
    if "dur" in mk:
        kw["dur"] = mk["dur"]
    if "apex" in mk:
        kw["apex"] = mk["apex"]
    api.sfx_render(sound, out, **kw)
    return kw["seed"]


def make_marker(out, rng):
    """the 04 slash: filtered pink noise scribble, swept right -> left like the stroke"""
    tmp = out + ".mono.wav"
    seed = rng.randrange(1, 100000)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"anoisesrc=d=0.34:c=pink:a=0.7:seed={seed}", "-af",
                    "highpass=f=1800,lowpass=f=6500,tremolo=f=26:d=0.85,afade=t=in:d=0.015,afade=t=out:st=0.22:d=0.12",
                    "-ar", "48000", "-y", tmp], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-i", tmp, "-af",
                    "aformat=channel_layouts=stereo,apulsator=mode=sine:hz=1.4:amount=0.9:offset_l=0.25:offset_r=0.75",
                    "-y", out], check=True)
    os.remove(tmp)
    return seed


def find(args):
    from earshot import vocab
    q = args[args.index("--find") + 1]
    kind = args[args.index("--kind") + 1] if "--kind" in args else "any"
    top = int(args[args.index("--top") + 1]) if "--top" in args else 15
    items, E = load_lib()
    z = query_z(vocab.get(), E, [q])
    order = [i for i in np.argsort(-z) if kind == "any" or items[i]["kind"] == kind][:top]
    for i in order:
        it = items[i]
        print(f"{z[i]:5.2f}  real {(it['real'] if it['real'] is not None else -1):.2f}  {it['dur']:5.2f}s  {it['file']}   ~ {it['tags'][0][0] if it['tags'] else ''}")


def main():
    args = sys.argv[1:]
    if "--find" in args:
        return find(args)
    if not args or args[0].startswith("-"):
        sys.exit(__doc__)
    work = os.path.abspath(args[0])
    reroll = "--reroll" in args
    only = set(args[args.index("--reroll") + 1:]) if reroll else set()

    from earshot import api, vocab
    roles = json.load(open(ROLES))
    d, R = roles["defaults"], roles["roles"]
    items, E = load_lib()
    taste = load_taste()
    v = vocab.get()

    out_dir = os.path.join(work, "public", "sfx")
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(os.path.join(work, "data"), exist_ok=True)
    picks_path = os.path.join(work, "data", "sfx-picks.json")
    prev = json.load(open(picks_path)) if os.path.exists(picks_path) else {"roles": {}}
    seed = int(time.time())
    rng = random.Random(seed)

    picks = {}
    for role, cfg in R.items():
        if role in prev["roles"] and not (reroll and (not only or role in only)):
            picks[role] = prev["roles"][role]
            continue
        for f in os.listdir(out_dir):  # clear this role's old files
            if f.startswith(role + "-") and f.endswith(".wav"):
                os.remove(os.path.join(out_dir, f))
        n, got = cfg.get("n", 2), []
        sides = ["L", "R"] if cfg.get("pan") else [None]

        if "make" in cfg:
            mk = cfg["make"]
            for k in range(n):
                base = os.path.join(out_dir, f"{role}-{k + 1}")
                if mk.get("marker"):
                    s = make_marker(base + ".wav", rng)
                    got.append({"file": f"{role}-{k + 1}.wav", "vol": cfg["vol"], "apex": env_apex(base + ".wav"),
                                "from": "ffmpeg marker scribble", "seed": s})
                    continue
                sound = rng.choice(mk["bank"])
                raw = base + ".raw.wav"
                s = make_bank(api, sound, raw, rng, mk)
                for side in sides:
                    name = f"{role}-{k + 1}" + (f"-{side}" if side else "") + ".wav"
                    to_wav(raw, os.path.join(out_dir, name), side)
                    got.append({"file": name, "vol": cfg["vol"], "apex": env_apex(os.path.join(out_dir, name)),
                                "from": f"earshot bank {sound}", "seed": s})
                os.remove(raw)
        else:
            ok, score, want = rank_role(role, cfg, d, items, E, v, taste)
            pool = ok[: cfg.get("pool", d["pool"])]
            chosen = rng.sample(pool, min(n, len(pool)))
            chosen.sort(key=lambda i: -score[i])
            for k, i in enumerate(chosen):
                it = items[i]
                for side in sides:
                    name = f"{role}-{k + 1}" + (f"-{side}" if side else "") + ".wav"
                    to_wav(os.path.join(LIB, it["file"]), os.path.join(out_dir, name), side)
                    got.append({"file": name, "vol": cfg["vol"], "apex": it.get("apex", 0.0), "from": it["file"],
                                "score": round(float(score[i]), 2), "match": round(float(want[i]), 2),
                                "real": it.get("real"), "tags": [t[0] for t in it.get("tags", [])[:3]]})
            short = n - len(chosen)
            if short > 0 and "fallback" in cfg:
                fb = cfg["fallback"]
                for k in range(len(chosen), n):
                    base = os.path.join(out_dir, f"{role}-{k + 1}")
                    sound = rng.choice(fb["bank"])
                    s = make_bank(api, sound, base + ".raw.wav", rng, fb)
                    to_wav(base + ".raw.wav", base + ".wav")
                    os.remove(base + ".raw.wav")
                    got.append({"file": f"{role}-{k + 1}.wav", "vol": cfg["vol"], "apex": env_apex(base + ".wav"),
                                "from": f"earshot bank {sound} (library had only {len(chosen)} good match(es))", "seed": s})
            elif short > 0:
                print(f"  {role}: only {len(chosen)} good match(es) in the library; consider openverse-sfx.py", file=sys.stderr)
        picks[role] = got
        print(f"{role:7s} " + " | ".join(f"{g['file']} <- {g['from']}" for g in got))

    json.dump({"picked": time.strftime("%Y-%m-%d %H:%M"), "seed": seed, "roles": picks},
              open(picks_path, "w"), ensure_ascii=False, indent=1)
    ts = {r: [{"file": g["file"], "vol": g["vol"], "apex": g.get("apex", 0)} for g in gs] for r, gs in picks.items() if gs}
    with open(os.path.join(work, "src", "brand", "sfx-picks.ts") if os.path.isdir(os.path.join(work, "src", "brand"))
              else os.path.join(work, "data", "sfx-picks.ts"), "w") as f:
        f.write("// Generated by installation/scripts/sfx-pick.py for this video. Do not edit: re-run it with --reroll.\n")
        f.write("export const SFX_PICKS = " + json.dumps(ts, indent=1) + " as const;\n")


if __name__ == "__main__":
    main()
