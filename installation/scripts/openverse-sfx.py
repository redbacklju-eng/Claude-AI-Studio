#!/usr/bin/env python3
"""Fetch CC0 sound effects from the Openverse API (free, no key), let earshot listen, and keep only the good ones.

1. Search Openverse (Freesound, CC0 only, length window) with one or more queries ("a | b") and download up to
   --candidates files into a scratch folder.
2. earshot listens to each: how well it matches the wanted sound (--want, default the query; calibrated CLAP z),
   whether it is a real recording, and whether it is clipped or near-silent.
3. Only the best --keep files with a match of at least --min-z are moved into SFX/openverse/<category>/ and recorded
   in SFX/openverse/credits.json (title, creator, licence, source page); the rest are deleted.
4. sfx-index.py then adds them to SFX/catalog.json, so sfx-pick.sh can use them like any library sound.

Usage:
    installation/scripts/openverse-sfx.sh <category> "<query>[ | <query2>]" [--want "<description>"] \
        [--candidates 12] [--keep 2] [--min-z 2.0] [--max-sec 2.0] [--min-sec 0.1]

    e.g. openverse-sfx.sh money "cash register | register cha ching" --want "a bright cash register ching"

Anonymous API use is rate-limited (about 20 searches a minute, 200 a day) and capped at 20 results per page.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request

INSTALL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(os.path.dirname(INSTALL), "SFX", "openverse")
API = "https://api.openverse.org/v1/audio/"
UA = {"User-Agent": "ai-video-editor-sfx/1.0"}


def get(url, tries=5):
    # back off on rate limits (429) and slow mirrors instead of failing the whole run
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=45) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or i == tries - 1:
                raise
            wait = int(e.headers.get("Retry-After") or 20 * (i + 1))
        except (TimeoutError, urllib.error.URLError):
            if i == tries - 1:
                raise
            wait = 5 * (i + 1)
        print(f"  waiting {wait}s and retrying…", file=sys.stderr)
        time.sleep(wait)


def judge(paths, want):
    """earshot scores per file: match z for `want`, p_real, peak dBFS"""
    from earshot import api
    r = api.rank(paths, want)
    z = {x["path"]: (x["z"], x["near_silent"]) for x in r["results"]}
    out = {}
    for p in paths:
        try:
            m = api.realness(p)
            d = api.describe(p, top=3)
        except Exception as e:
            print(f"  cannot judge {os.path.basename(p)}: {e}", file=sys.stderr)
            continue
        out[p] = {"z": z.get(p, (-9, True))[0], "silent": z.get(p, (0, True))[1], "real": m.get("p_real") if m.get("p_real") is not None else 0.5,
                  "peak": d.get("measurements", {}).get("peak_dbfs", 0),
                  "tag": (d.get("top_tags") or [{"term": ""}])[0]["term"]}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("category")
    ap.add_argument("query", help='one query, or several separated by " | "')
    ap.add_argument("--want", help="what the sound should sound like, in English (default: the first query)")
    ap.add_argument("--candidates", type=int, default=12)
    ap.add_argument("--keep", type=int, default=2)
    ap.add_argument("--min-z", type=float, default=2.0)
    ap.add_argument("--max-sec", type=float, default=2.0)
    ap.add_argument("--min-sec", type=float, default=0.1)
    ap.add_argument("--source", default="freesound")
    a = ap.parse_args()
    queries = [q.strip() for q in a.query.split("|") if q.strip()]
    want = a.want or queries[0]

    credits_path = os.path.join(LIB, "credits.json")
    credits = json.load(open(credits_path)) if os.path.exists(credits_path) else []
    have = {c["id"] for c in credits}
    scratch = tempfile.mkdtemp(prefix="openverse-")
    meta = {}

    # Freesound only: it is a sound-effects library; other sources (e.g. Wikimedia) mix in spoken-word recordings
    for qtext in queries:
        q = urllib.parse.urlencode({"q": qtext, "license": "cc0", "source": a.source, "page_size": 20})
        for r in json.loads(get(f"{API}?{q}"))["results"]:
            if len(meta) >= a.candidates:
                break
            dur = (r.get("duration") or 0) / 1000
            if r["license"] != "cc0" or r["id"] in have or any(m["id"] == r["id"] for m in meta.values()) \
                    or not (a.min_sec <= dur <= a.max_sec):
                continue
            ext = (r.get("filetype") or os.path.splitext(urllib.parse.urlparse(r["url"]).path)[1].lstrip(".") or "mp3").lower()
            slug = re.sub(r"[^a-z0-9]+", "-", r["title"].lower()).strip("-")[:40] or "sound"
            name = f"{a.category}-{slug}-{r['id'][:8]}.{ext}"
            path = os.path.join(scratch, name)
            try:
                open(path, "wb").write(get(r["url"]))
            except Exception as e:  # dead links happen on aggregated sources
                print(f"  skip {r['title']!r}: {e}", file=sys.stderr)
                continue
            if subprocess.run(["ffprobe", "-v", "error", path], capture_output=True).returncode != 0:
                os.remove(path)
                continue
            meta[path] = {
                "id": r["id"], "file": f"{a.category}/{name}", "title": r["title"], "creator": r.get("creator"),
                "license": f"{r['license']} {r.get('license_version') or ''}".strip(), "source": r.get("source"),
                "page": r.get("foreign_landing_url"), "durationSec": round(dur, 3), "query": qtext,
            }
    print(f"downloaded {len(meta)} candidate(s); earshot is listening for '{want}'")
    if not meta:
        shutil.rmtree(scratch, ignore_errors=True)
        return

    j = judge(list(meta), want)
    ranked = sorted(j, key=lambda p: -(j[p]["z"] + 0.6 * (j[p]["real"] - 0.5)))
    out_dir = os.path.join(LIB, a.category)
    kept = 0
    for p in ranked:
        s = j[p]
        ok = kept < a.keep and s["z"] >= a.min_z and not s["silent"] and s["peak"] < -0.05
        print(f"  {'KEEP' if ok else '    '} z {s['z']:5.2f}  real {s['real']:.2f}  peak {s['peak']:5.1f}  "
              f"{os.path.basename(p)}  ~ {s['tag']}")
        if ok:
            os.makedirs(out_dir, exist_ok=True)
            shutil.move(p, os.path.join(out_dir, os.path.basename(p)))
            credits.append(dict(meta[p], earshot={"want": want, "z": s["z"], "real": round(s["real"], 3)}))
            kept += 1
    shutil.rmtree(scratch, ignore_errors=True)
    json.dump(credits, open(credits_path, "w"), ensure_ascii=False, indent=1)
    print(f"{a.category}: kept {kept} of {len(meta)} -> {out_dir}")
    if kept:
        subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "sfx-index.py")])
    else:
        print("nothing matched well enough: try other queries, or let the role fall back to an earshot-made sound")


if __name__ == "__main__":
    main()
