"""MURK CHECK: find murky seconds in a film: dark AND flat at the same time, the kind of second a phone viewer reads as mud.

usage:  python murk_check.py FILE [FILE ...] [--fps 2] [--mean 70] [--std 40]

Samples the film at --fps, small and grey. Per sample: mean luma and contrast (standard deviation), both on 0-255. A second is
murky when any sample in it has mean < --mean AND std < --std. A dark shot with strong contrast (a lit subject on black) is
not murky; a bright flat shot is not murky either. Prints the film's mean luma, frame 0's luma and contrast, and the murky
seconds. Exit code 1 when any murky second is found.

Why: on our films a dark, flat second in the payoff was the most common reason a reviewer called a shot "unreadable". The
thresholds came from looking at flagged and unflagged seconds side by side; change them only with the frames in front of you.
"""
from __future__ import annotations

import argparse
import subprocess
import sys

import numpy as np


def check(path, fps, t_mean, t_std):
    W, H = 108, 192
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-an", "-vf", f"fps={fps},scale={W}:{H},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.uint8)
    n = len(v) // (W * H)
    if n == 0:
        print(f"{path}: nothing decoded")
        return 2
    v = v[: n * W * H].reshape(n, H, W).astype(np.float32)
    m = v.mean((1, 2))
    s = v.std((1, 2))
    murky = sorted({int(i / fps) for i in range(n) if m[i] < t_mean and s[i] < t_std})
    print(f"{path}: mean luma {m.mean():.0f}, frame 0 luma {m[0]:.0f} contrast {s[0]:.0f} | murky seconds {murky}")
    return 1 if murky else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--fps", type=float, default=2.0)
    ap.add_argument("--mean", type=float, default=70.0, help="murky when mean luma is below this (0-255, default 70)")
    ap.add_argument("--std", type=float, default=40.0, help="... and contrast is below this (0-255, default 40)")
    a = ap.parse_args()
    return max(check(f, a.fps, a.mean, a.std) for f in a.files)


if __name__ == "__main__":
    sys.exit(main())
