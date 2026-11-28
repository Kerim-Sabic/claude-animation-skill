"""COLOUR detector for a finished film: neon patches, colours outside the palette, glow washes, colour casts, grade jumps.

Samples the film at --fps (default 3) and measures, per sampled frame, against the film's OWN palette (no fixed brand colours):
  neon     share of pixels that are strongly saturated and bright (S>=0.80, V>=0.45): a neon or oversaturated patch
  rare     share of coloured pixels (S>=0.35) whose hue bin is rare in the whole film (<0.4 % of coloured pixels): a colour outside the palette
  white    share of pixels that are near white (V>=0.96, S<=0.12): a glow wash or a blown patch
  cast     mean hue of the coloured pixels against the film's median hue (degrees): a colour cast on the whole frame
  jump     mean RGB change from the previous sample when the frame is NOT a cut (a grade jump inside a shot), and across a cut
           the mean RGB change of the two frames either side (a grade mismatch between neighbouring shots)
Flags a frame when a measure is more than --z (default 3) robust z-scores above the film's median (MAD), or above the absolute
floor given below. Writes <out>/colour_<name>.csv, <out>/colour_<name>.md (flagged frames, grouped into ranges) and prints a summary.

usage:  python colour_check.py FILE.mp4 --out DIR [--fps 3] [--z 3]
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import cv2
import numpy as np

FLOORS = {"neon": 0.02, "rare": 0.03, "white": 0.06}   # absolute floors: below these a frame is never flagged for that measure


def sample_frames(path: str, fps: float):
    cap = cv2.VideoCapture(path)
    src = cap.get(cv2.CAP_PROP_FPS) or 30.0
    step = max(1, round(src / fps))
    idx, frames = 0, []
    while True:
        ok = cap.grab()
        if not ok:
            break
        if idx % step == 0:
            ok, f = cap.retrieve()
            if ok:
                frames.append((idx, cv2.resize(f, (360, 640), interpolation=cv2.INTER_AREA)))
        idx += 1
    cap.release()
    return frames, src, step


def hsv_stats(bgr: np.ndarray):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
    h = hsv[..., 0] * 2.0                       # degrees 0-360
    s = hsv[..., 1] / 255.0
    v = hsv[..., 2] / 255.0
    return h, s, v


def robust_z(x: np.ndarray):
    med = np.median(x)
    mad = np.median(np.abs(x - med)) * 1.4826 + 1e-9
    return (x - med) / mad, med


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=float, default=3.0)
    ap.add_argument("--z", type=float, default=3.0)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    name = Path(a.video).stem
    frames, src, step = sample_frames(a.video, a.fps)
    if len(frames) < 3:
        print("too few frames"); return 2

    # the film's own palette: the hue histogram of all coloured pixels (30 bins), built from the sampled frames
    hist = np.zeros(30)
    per = []
    for idx, bgr in frames:
        h, s, v = hsv_stats(bgr)
        col = s >= 0.35
        hb = (h[col] // 12).astype(int).clip(0, 29)
        hist += np.bincount(hb, minlength=30)
    rare_bins = hist / max(1, hist.sum()) < 0.004

    rows = []
    prev = None
    prev_idx = None
    small = []
    for idx, bgr in frames:
        h, s, v = hsv_stats(bgr)
        col = s >= 0.35
        ncol = max(1, col.sum())
        neon = float(((s >= 0.80) & (v >= 0.45)).mean())
        hb = (h[col] // 12).astype(int).clip(0, 29)
        rare = float(rare_bins[hb].mean()) if col.any() else 0.0
        white = float(((v >= 0.96) & (s <= 0.12)).mean())
        hue_mean = float(np.degrees(np.arctan2(np.sin(np.radians(h[col])).mean(), np.cos(np.radians(h[col])).mean())) % 360) if col.any() else float("nan")
        rgb = bgr.reshape(-1, 3).mean(axis=0)[::-1]
        small.append(cv2.resize(bgr, (36, 64)).astype(np.float32))
        rows.append({"frame": idx, "t_s": round(idx / src, 2), "neon": round(neon, 4), "rare": round(rare, 4), "white": round(white, 4),
                     "hue_mean": round(hue_mean, 1) if hue_mean == hue_mean else "", "r": round(rgb[0], 1), "g": round(rgb[1], 1), "b": round(rgb[2], 1),
                     "cut": 0, "jump": 0.0})
        prev = rgb
    # cuts: histogram distance between neighbouring samples on the small frames
    for i in range(1, len(small)):
        a1 = cv2.cvtColor(small[i - 1].astype(np.uint8), cv2.COLOR_BGR2GRAY)
        a2 = cv2.cvtColor(small[i].astype(np.uint8), cv2.COLOR_BGR2GRAY)
        h1 = cv2.calcHist([a1], [0], None, [32], [0, 256]).ravel(); h1 /= h1.sum()
        h2 = cv2.calcHist([a2], [0], None, [32], [0, 256]).ravel(); h2 /= h2.sum()
        d = 0.5 * np.abs(h1 - h2).sum()
        cut = d > 0.30
        rows[i]["cut"] = int(cut)
        rgb0 = np.array([rows[i - 1]["r"], rows[i - 1]["g"], rows[i - 1]["b"]])
        rgb1 = np.array([rows[i]["r"], rows[i]["g"], rows[i]["b"]])
        rows[i]["jump"] = round(float(np.abs(rgb1 - rgb0).mean()), 2)
    # robust z per measure, over the whole film
    flags = {}
    for key in ("neon", "rare", "white"):
        vals = np.array([r[key] for r in rows])
        z, med = robust_z(vals)
        for i, r in enumerate(rows):
            r[f"z_{key}"] = round(float(z[i]), 2)
            if z[i] > a.z and vals[i] >= FLOORS[key]:
                flags.setdefault(i, []).append(f"{key} {vals[i]:.3f} (film median {med:.3f})")
    hues = np.array([r["hue_mean"] for r in rows if r["hue_mean"] != ""], dtype=float)
    if len(hues):
        med_hue = float(np.median(hues))
        for i, r in enumerate(rows):
            if r["hue_mean"] == "":
                continue
            d = abs((float(r["hue_mean"]) - med_hue + 180) % 360 - 180)
            if d > 35:
                flags.setdefault(i, []).append(f"cast: mean hue {r['hue_mean']} vs film {med_hue:.0f} deg")
    jumps = np.array([r["jump"] for r in rows[1:]])
    if len(jumps):
        zj, medj = robust_z(jumps)
        for i in range(1, len(rows)):
            r = rows[i]
            if r["cut"] == 0 and zj[i - 1] > a.z and r["jump"] > 12:
                flags.setdefault(i, []).append(f"grade jump inside a shot {r['jump']} (film median {medj:.1f})")
            if r["cut"] == 1 and r["jump"] > 25:
                flags.setdefault(i, []).append(f"grade change across a cut {r['jump']}")

    with open(out / f"colour_{name}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

    # group flagged samples into ranges (seconds)
    ranges = []
    for i in sorted(flags):
        t = rows[i]["t_s"]
        if ranges and t - ranges[-1][1] <= 0.7:
            ranges[-1][1] = t
            ranges[-1][2].extend(flags[i])
        else:
            ranges.append([t, t, list(flags[i])])
    md = [f"# COLOUR check: {name}", "", f"- frames sampled: {len(rows)} at {a.fps} fps (source {src:.2f} fps, every {step} frame)",
          f"- cuts found (histogram distance > 0.30): {sum(r['cut'] for r in rows)}",
          f"- flagged samples: {len(flags)}; ranges: {len(ranges)}", "", "| seconds | frames (approx) | what the detector measured |", "|---|---|---|"]
    for t0, t1, why in ranges:
        uniq = list(dict.fromkeys(why))[:4]
        md.append(f"| {t0:.1f}-{t1:.1f} | {int(t0 * src)}-{int(t1 * src)} | {'; '.join(uniq)} |")
    md += ["", "A flag is a lead, not a verdict: look at the frames (`colour_<name>.csv` has every measure per sample)."]
    (out / f"colour_{name}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"{name}: {len(rows)} samples, {len(flags)} flagged, {len(ranges)} ranges -> {out / f'colour_{name}.md'}")
    for t0, t1, why in ranges[:40]:
        print(f"  {t0:6.1f}-{t1:5.1f} s  {list(dict.fromkeys(why))[0][:110]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
