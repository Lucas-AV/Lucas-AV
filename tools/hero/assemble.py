"""Frames -> looping animated WebP.

python tools/hero/assemble.py <framesDir> <out.webp> [--crossfade K] [--quality Q] [--fps F]

Seamless loop: the last K frames are blended into the first K (linear alpha) and dropped, so the clip ends on the
frame just before the one it restarts with.
"""
import argparse
from pathlib import Path
from PIL import Image


def loop_frames(frames, k):
    n = len(frames) - k
    out = frames[:n]
    for i in range(k):
        # i = 0 is all tail (continues the last frame), i -> k all head.
        out[i] = Image.blend(frames[n + i], frames[i], i / k)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("frames")
    ap.add_argument("out")
    ap.add_argument("--crossfade", type=int, default=15)
    ap.add_argument("--quality", type=int, default=80)
    ap.add_argument("--fps", type=float, default=15)
    a = ap.parse_args()
    frames = [Image.open(p).convert("RGB") for p in sorted(Path(a.frames).glob("frame-*.png"))]
    out = loop_frames(frames, a.crossfade)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    out[0].save(a.out, save_all=True, append_images=out[1:], loop=0, duration=round(1000 / a.fps),
                quality=a.quality, method=6)
    print(f"{a.out}: {len(out)} frames, {Path(a.out).stat().st_size / 1024 / 1024:.2f} MB")


if __name__ == "__main__":
    main()
