#!/usr/bin/env python3
"""Pre-composited person cutout frames for text behind the head (BRAND.md 머리 뒤 글자).

Runs the Apple Vision matte (installation/bin/segment-person) on the working video, smooths it over time
(median of 3 frames: removes one-frame dropouts and edge chatter), feathers it slightly, and writes RGBA PNGs of
the speaker (video frame + matte alpha). Draw them with Remotion <Img> over the text: Remotion waits for <Img>,
whereas a CSS mask image is not waited on and lets text pop in front of the head on some frames.

Usage:
    installation/python/.venv/bin/python installation/scripts/person-cutout.py <02_Work> <media.mp4> <start-sec> <frames> [--name end]

Writes <02_Work>/public/matte/<name>/cut-000000.png ... (1080x1920, 30 fps from <start-sec>).
In the composition, frame k of the cutout = source second start + k/30.
"""
import argparse, glob, os, shutil, subprocess, tempfile
import numpy as np
from PIL import Image, ImageFilter

INSTALL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work"); ap.add_argument("media"); ap.add_argument("start", type=float); ap.add_argument("frames", type=int)
    ap.add_argument("--name", default="end")
    a = ap.parse_args()
    tmp = tempfile.mkdtemp()
    masks_dir = os.path.join(tmp, "masks")  # segment-person needs a directory that does not exist yet
    subprocess.run([os.path.join(INSTALL, "bin", "segment-person"), a.media, masks_dir, str(a.start), "30", "1", str(a.frames), "1080"], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-ss", str(a.start), "-i", a.media, "-frames:v", str(a.frames), "-vf", "scale=1080:1920:flags=lanczos",
                    "-start_number", "0", "-y", os.path.join(tmp, "f-%06d.png")], check=True)
    masks = [np.asarray(Image.open(p).convert("L")).astype(float) for p in sorted(glob.glob(os.path.join(masks_dir, "mask-*.png")))]
    out = os.path.join(a.work, "public", "matte", a.name)
    os.makedirs(out, exist_ok=True)
    for k in range(len(masks)):
        m = np.median(np.stack(masks[max(0, k - 1):k + 2]), axis=0)
        alpha = Image.fromarray(m.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
        rgba = Image.open(os.path.join(tmp, f"f-{k:06d}.png")).convert("RGB")
        rgba.putalpha(alpha)
        rgba.save(os.path.join(out, f"cut-{k:06d}.png"))
    shutil.rmtree(tmp)
    print(f"{len(masks)} cutout frames -> {out}")


if __name__ == "__main__":
    main()
