"""BLANK SCAN: find stretches of a rendered film where the picture is nearly empty (a camera aimed at a bare wall, a missing
subject, a set that failed to load). Contact sheets every few seconds and black/frozen checks both miss a one-second empty shot.

usage:  python blank_scan.py FILE [FILE ...] [--step 5] [--rel 0.3] [--ignore 0.76,0.96]

Every --step-th frame is read small and grey (aspect kept, 320 px on the long side). Detail = mean absolute gradient over the
frame WITHOUT the --ignore band (a horizontal band in frame fractions, top,bottom: the caption block, so burned-in captions over
an empty shot do not hide it; "none" to keep the whole frame). A sample is listed when its detail is below --rel times the
file's own median. Prints ranges in frames and seconds. Exit code 1 when any stretch is found.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys

import numpy as np


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                          "-of", "json", path], capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    num, den = (int(x) for x in s["r_frame_rate"].split("/"))
    return int(s["width"]), int(s["height"]), num / max(1, den)


def scan(path, step, rel, band):
    w0, h0, fps = probe(path)
    if w0 >= h0:
        W, H = 320, max(2, int(round(320 * h0 / w0 / 2)) * 2)
    else:
        H, W = 320, max(2, int(round(320 * w0 / h0 / 2)) * 2)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-vf", f"select='not(mod(n,{step}))',scale={W}:{H},format=gray",
                          "-vsync", "0", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    det = []
    keep_x = np.ones((H, W - 1), bool)
    keep_y = np.ones((H - 1, W), bool)
    if band:
        y0, y1 = int(band[0] * H), int(band[1] * H)
        keep_x[y0:y1] = False
        keep_y[y0:y1] = False
    while True:
        b = p.stdout.read(W * H)
        if len(b) < W * H:
            break
        f = np.frombuffer(b, np.uint8).reshape(H, W).astype(np.float32)
        gx = np.abs(np.diff(f, axis=1))
        gy = np.abs(np.diff(f, axis=0))
        det.append(float(gx[keep_x].mean() + gy[keep_y].mean()))
    p.wait()
    det = np.array(det)
    if not len(det):
        print(f"{path}: nothing decoded")
        return 2
    med = float(np.median(det))
    low = det < rel * med
    found, i = [], 0
    while i < len(low):
        if low[i]:
            j = i
            while j + 1 < len(low) and low[j + 1]:
                j += 1
            found.append((i * step, j * step, float(det[i:j + 1].min())))
            i = j + 1
        else:
            i += 1
    print(f"{path}: {len(det)} samples at {fps:.2f} fps, median detail {med:.2f}; {len(found)} low-detail stretch(es) below {rel} x median")
    for a, b, v in found:
        print(f"    f{a}-f{b}  ({a / fps:.1f}-{b / fps:.1f} s)  detail {v:.2f}")
    return 1 if found else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--step", type=int, default=5, help="read every Nth frame (default 5)")
    ap.add_argument("--rel", type=float, default=0.3, help="flag samples below this share of the median detail (default 0.3)")
    ap.add_argument("--ignore", default="0.76,0.96", help='band to leave out, top,bottom as frame fractions, or "none"')
    a = ap.parse_args()
    band = None if a.ignore.lower() == "none" else tuple(float(x) for x in a.ignore.split(","))
    return max(scan(f, a.step, a.rel, band) for f in a.files)


if __name__ == "__main__":
    sys.exit(main())
