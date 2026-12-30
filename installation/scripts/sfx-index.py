#!/usr/bin/env python3
"""Listen to every sound in the shared SFX library once and write what it sounds like to SFX/catalog.json.

Claude cannot hear, so earshot (offline CLAP model, installation/earshot) listens instead: for each file it stores
calibrated tags, measurements (length, peak, attack, decay, brightness), where the sound starts and peaks, and how
likely it is a real recording rather than code-synthesized. The 512-d CLAP embedding of each file goes to
SFX/catalog-emb.npy (row order = catalog "items" order) so sfx-pick.py can rank the whole library for a scene, and
find sounds similar to ones the user liked or disliked (SFX/taste.json), without listening again.

Incremental: files already indexed with the same size and mtime are kept; new or changed files are listened to,
removed files are dropped. Run it after adding sounds (openverse-sfx.py does it for you).

Usage:
    installation/scripts/sfx-index.sh            (wrapper: earshot venv, offline)
    installation/scripts/sfx-index.sh --rebuild  (listen to everything again)
"""
import json, os, sys, time
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIB = os.path.join(ROOT, "SFX")
CAT = os.path.join(LIB, "catalog.json")
EMB = os.path.join(LIB, "catalog-emb.npy")
EXT = (".ogg", ".wav", ".mp3", ".aac", ".m4a", ".flac", ".aif", ".aiff")
SKIP_NAMES = ("preview",)  # pack previews are montages of the whole pack


def kind_of(rel):
    """sfx | jingle | voice: jingles and spoken words are tagged like everything else but kept out of the
    default effect roles (sfx-pick.py only uses them for roles that ask for them)"""
    r = rel.lower()
    if "/music-jingles/" in r:
        return "jingle"
    if "/voiceover-pack" in r:
        return "voice"
    return "sfx"


def source_of(rel):
    parts = rel.split("/")
    if parts[0] in ("kenney", "openverse"):
        return parts[0], (parts[1] if len(parts) > 2 else "")
    return "user", ""  # files the user put in SFX/ themselves


def files():
    out = []
    for d, _, fs in os.walk(LIB):
        for f in fs:
            if f.lower().endswith(EXT) and not f.lower().startswith(SKIP_NAMES):
                p = os.path.join(d, f)
                out.append(os.path.relpath(p, LIB))
    return sorted(out)


def envelope_times(path):
    """onset (first 5 ms frame within 20 dB of the peak frame) and apex (loudest frame), in seconds"""
    import subprocess
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "22050", "-f", "f32le", "-"],
                         capture_output=True).stdout
    x, sr = np.frombuffer(raw, np.float32), 22050
    if not len(x):
        return 0.0, 0.0
    hop = int(sr * 0.005)
    n = max(1, len(x) // hop)
    env = np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12) if len(x) >= hop else np.array([np.abs(x).max()])
    pk = int(np.argmax(env))
    onset = int(np.argmax(env > env[pk] * 0.1))
    return round(onset * 0.005, 3), round(pk * 0.005, 3)


def main():
    rebuild = "--rebuild" in sys.argv
    from earshot import api, vocab

    old, old_E = {}, None
    if not rebuild and os.path.exists(CAT) and os.path.exists(EMB):
        c = json.load(open(CAT))
        if c.get("schemaVersion") == 2:
            old_E = np.load(EMB)
            old = {it["file"]: (it, old_E[i]) for i, it in enumerate(c["items"])}

    items, rows, todo = [], [], []
    for rel in files():
        p = os.path.join(LIB, rel)
        st = os.stat(p)
        sig = [st.st_size, int(st.st_mtime)]
        if rel in old and old[rel][0].get("sig") == sig:
            items.append(old[rel][0]); rows.append(old[rel][1])
        else:
            items.append(None); rows.append(None); todo.append((len(items) - 1, rel, sig))

    print(f"{len(items)} files, {len(items) - len(todo)} already indexed, listening to {len(todo)}", flush=True)
    t0 = time.time()
    for k, (i, rel, sig) in enumerate(todo):
        p = os.path.join(LIB, rel)
        try:
            d = api.describe(p, top=6)
            r = api.realness(p)
            e = vocab.embed_file(p)
        except Exception as ex:  # unreadable file: keep it out of the catalog, say so
            print(f"  skip {rel}: {ex}", file=sys.stderr)
            items[i] = rows[i] = None
            continue
        m = d.get("measurements", {})
        onset, apex = envelope_times(p)
        src, pack = source_of(rel)
        items[i] = {
            "file": rel, "sig": sig, "source": src, "pack": pack, "kind": kind_of(rel),
            "dur": round(float(m.get("duration", d.get("duration") or 0)), 3),
            "peakDb": m.get("peak_dbfs"), "rmsDb": m.get("rms_dbfs"), "attackMs": m.get("attack_ms"),
            "decayMs": m.get("decay_ms"), "brightHz": m.get("brightness_hz"), "harmonic": m.get("harmonic_ratio"),
            "onsets": m.get("onset_count"), "stereo": m.get("width") != "mono",
            "onset": onset, "apex": apex,
            "real": (round(float(r["p_real"]), 3) if r.get("p_real") is not None else None),  # None: too short to judge
            "tags": [[t["term"], t["z"]] for t in d.get("top_tags", [])[:6]],
            "music": [[t["term"], t["z"]] for t in d.get("music_hints", [])[:3]],
            "shape": d.get("shape"),
        }
        rows[i] = np.asarray(e, np.float32)
        if (k + 1) % 50 == 0:
            el = time.time() - t0
            print(f"  {k + 1}/{len(todo)}  {el:.0f}s elapsed, ~{el / (k + 1) * (len(todo) - k - 1):.0f}s left", flush=True)

    keep = [j for j, it in enumerate(items) if it is not None]
    items = [items[j] for j in keep]
    E = np.stack([rows[j] for j in keep]).astype(np.float32) if keep else np.zeros((0, 512), np.float32)
    cat = {
        "schemaVersion": 2,
        "notes": "Made by installation/scripts/sfx-index.py: earshot listened to every file (tags = calibrated CLAP z, "
                 "real = probability it is a real recording, onset/apex = seconds to the first audible frame and the "
                 "loudest frame). kind: sfx | jingle | voice. Embeddings: catalog-emb.npy, same row order. Do not edit by hand.",
        "updated": time.strftime("%Y-%m-%d"),
        "items": items,
    }
    tmp = CAT + ".tmp"
    json.dump(cat, open(tmp, "w"), ensure_ascii=False, indent=1)
    os.replace(tmp, CAT)
    np.save(EMB + ".tmp.npy", E)
    os.replace(EMB + ".tmp.npy", EMB)
    by = {}
    for it in items:
        by[(it["source"], it["kind"])] = by.get((it["source"], it["kind"]), 0) + 1
    print("catalog:", len(items), "sounds", {f"{a}/{b}": n for (a, b), n in sorted(by.items())})


if __name__ == "__main__":
    main()
