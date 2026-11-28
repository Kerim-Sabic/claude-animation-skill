"""LOOK REPORT: where a finished film falls short of a reference look, automatically, before a person reviews it.

usage (1-3 minutes for a 60 s film):
  python look_report.py FILM.mp4 [--reference ref.json] [--name N] [--hit SECONDS] [--timeline timeline.json] [--out DIR]
  python look_report.py --frames DIR [--fps 3] ...       a folder of frames instead of a film (a time in the file name like
                                                          *_t012.33.jpg is used; otherwise frame i is at i / fps)
  python look_report.py --build-reference ref.json --ref-films A.mp4 B.mp4 ...   (or --ref-frames DIR1 DIR2 ...)
                                                          measure your reference films the same way and store their medians

Writes <out>/look_<name>.md (one page: PASS / WARN / FAIL per line, the reference median, our value, the gap, and the frames that
cause each WARN or FAIL) and look_<name>_sheet.png (those frames, labelled). Default <out> is out/look_report/<name>.
Exit code 0 = no FAIL, 1 = at least one FAIL.

Everything is measured the SAME way on the reference and on ours: sampled at --fps (default 3), analysed at 360x640 (9:16).
The targets in judge() are starting values measured on ten Shorts of the best-performing channel in our niche (cartoon story
Shorts): darks 8-12 %, 8+ places, no static set-up over 4 s, a hit frame that changes 35 %+ of the picture, three depth layers,
captions about 66 px tall at y ~0.71, a colour script, a readable frame 0. Change them in judge() for another look. With
--reference, each line also shows that reference's median and our gap to it.

LINES (each is a proxy, measured automatically; a WARN is a lead to look at the frames, not a verdict)
  saturation   median HSV saturation of all samples; target 0.45-0.52 (reference median ~0.48)
  darks        share of pixels with luma < 0.15, median over samples; target 8-12 %
  pool         lit pool on the subject: centre box (middle 40 % x 40 %) luma / border band (outer 15 %) luma, median; target >= reference p25 (default 1.05)
  vignette     corner patches luma / centre luma, median; target 0.65-0.80 (reference ~0.72)
  places       distinct sets: shots clustered by a coarse HSV histogram (a new place = distance >= 0.55 to every place so far; reference 9-17);
               target 8+
  cuts         cuts per 10 s (8x8x8 RGB histogram distance > 0.30 between samples); target 5-10
  hold         longest STATIC shot (no camera move, s); target < 4 s (a moving shot is not a held set-up; the longest shot is shown too)
  moves        share of shots with a camera move (median phase-correlation shift >= 0.8 px at 180x320, caption band masked); target 45 %+
               (reference 38-71 %)
  hit          the hit frame (the sample pair with the largest changed area in 55-92 % of the film, inside one shot; or --hit / a
               timeline event named hit / spectacle / payoff / proof / boom): share of pixels that change by > 0.08; target 35 %+
  layers       depth per shot: spread of local sharpness (log |Laplacian| over 24 tiles) p10-p90 on the shot's middle frame; < 1.6 =
               1 layer, 1.6-2.15 = 2, >= 2.15 = 3 (calibrated: reference films 2.2-2.9, flat-looking films 1.6-2.1); median over shots; target 3 / spread >= 2.15
  captions     white-with-dark-stroke glyph rows in y 0.55-0.88: block height in px at 1920 and centre y; target 60-72 px at y 0.676-0.736
  colour       warm minus cool share of coloured pixels per act (thirds): palette changes = act-to-act shifts > 0.12 (target 2);
               (0-1 changes = WARN: two of the reference's best films have none); neon (S >= 0.80, V >= 0.45) and white (V >= 0.96, S <= 0.12) per sample, flagged by colour_check.py's rule
               (above its floor AND 3 robust z-scores above the film's own median); INFO only (WARN with the frames, never FAIL): at
               3 fps it does not separate good films from weak ones; colour_check.py on the mp4 is the real check
  frame0       at 160 px wide: the subject = largest region differing from the border colour (Lab distance > 18); size share
               (target >= 12 %) and its luma contrast against the background (target >= 0.12)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
OUT = Path("out") / "look_report"
W, H = 360, 640
CAP = (0.62, 0.80)   # caption band (frame fractions), masked for motion

# colour_check.py's thresholds are reused, so a neon / white flag here means the same as there
def _colour_floors():
    try:
        spec = importlib.util.spec_from_file_location("colour_check", HERE / "colour_check.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)   # type: ignore
        return dict(m.FLOORS)
    except Exception:
        return {"neon": 0.02, "rare": 0.03, "white": 0.06}
FLOORS = _colour_floors()


# ------------------------------------------------------------------------------------------------------------------- input
def load_video(path: str, fps: float):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={fps},scale={W}:{H}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (W * H * 3)
    fr = np.frombuffer(raw[: n * W * H * 3], np.uint8).reshape(n, H, W, 3)
    return [f.copy() for f in fr], [i / fps for i in range(n)]


def load_frames(folder: str, fps: float):
    files = sorted([p for p in Path(folder).iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png")])
    frames, times = [], []
    for i, p in enumerate(files):
        im = cv2.imread(str(p), cv2.IMREAD_COLOR)
        if im is None:
            continue
        frames.append(cv2.cvtColor(cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB))
        m = re.search(r"_t(\d+(?:\.\d+)?)", p.stem)
        times.append(float(m.group(1)) if m else i / fps)
    return frames, times


# ------------------------------------------------------------------------------------------------------------------- measures
def per_frame(f: np.ndarray):
    x = f.astype(np.float32) / 255
    luma = x[..., 0] * 0.2126 + x[..., 1] * 0.7152 + x[..., 2] * 0.0722
    hsv = cv2.cvtColor(f, cv2.COLOR_RGB2HSV)
    S, V, Hh = hsv[..., 1] / 255.0, hsv[..., 2] / 255.0, hsv[..., 0].astype(np.float32) * 2
    cb = (slice(int(H * 0.3), int(H * 0.7)), slice(int(W * 0.3), int(W * 0.7)))
    bw, bh = int(W * 0.15), int(H * 0.15)
    border = np.concatenate([luma[:bh].ravel(), luma[-bh:].ravel(), luma[:, :bw].ravel(), luma[:, -bw:].ravel()])
    cs = int(W * 0.15)
    corners = np.concatenate([luma[:cs, :cs].ravel(), luma[:cs, -cs:].ravel(), luma[-cs:, :cs].ravel(), luma[-cs:, -cs:].ravel()])
    centre = luma[int(H * 0.35):int(H * 0.65), int(W * 0.35):int(W * 0.65)]
    col = S >= 0.25
    warm = ((Hh < 60) | (Hh >= 330)) & col
    cool = ((Hh >= 160) & (Hh < 280)) & col
    nc = max(1, int(col.sum()))
    return {
        "luma": float(luma.mean()), "sat": float(S.mean()), "dark": float((luma < 0.15).mean()), "bright": float((luma > 0.9).mean()),
        "pool": float(luma[cb].mean() / max(1e-3, border.mean())), "vig": float(corners.mean() / max(1e-3, centre.mean())),
        "warm": float((warm.sum() - cool.sum()) / nc), "neon": float(((S >= 0.80) & (V >= 0.45)).mean()), "white": float(((V >= 0.96) & (S <= 0.12)).mean()),
    }


def rgb_hist(f):
    h = cv2.calcHist([f], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3).ravel()
    return h / max(1.0, h.sum())


def hsv_hist(fs):
    acc = None
    for f in fs:
        hsv = cv2.cvtColor(f, cv2.COLOR_RGB2HSV)
        h = cv2.calcHist([hsv], [0, 1, 2], None, [12, 3, 3], [0, 180, 0, 256, 0, 256]).ravel()
        acc = h if acc is None else acc + h
    return acc / max(1.0, acc.sum())


def gray_masked(f, size=(180, 320)):
    g = cv2.cvtColor(cv2.resize(f, size, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY).astype(np.float32)
    y0, y1 = int(size[1] * CAP[0]), int(size[1] * CAP[1])
    g[y0:y1] = g.mean()
    return g


def shift(a, b):
    win = cv2.createHanningWindow(a.shape[::-1], cv2.CV_32F)
    (dx, dy), _ = cv2.phaseCorrelate(a, b, win)
    return float(np.hypot(dx, dy))


def changed_share(a, b, mask_caption=True):
    d = np.abs(a.astype(np.float32) - b.astype(np.float32)).mean(-1) / 255
    if mask_caption:
        d[int(H * CAP[0]):int(H * CAP[1])] = 0
        return float((d > 0.08).sum() / (d.size - (int(H * CAP[1]) - int(H * CAP[0])) * W))
    return float((d > 0.08).mean())


def layers_of(f):
    """depth estimate for one frame: the spread of local sharpness (log mean |Laplacian| over 6 x 4 tiles, caption band blurred out)
    from p10 to p90. A sharp subject against a blurred middle and far plane (or a blurred foreground) spreads it. Calibrated on 4 reference
    films (median spread 2.19-2.88) and 3 flat-looking ones (1.55-2.08): spread < 1.6 = 1 layer, 1.6-2.15 = 2, >= 2.15 = 3. Returns (layers, spread)."""
    g = cv2.cvtColor(f, cv2.COLOR_RGB2GRAY).astype(np.float32)
    g[int(H * CAP[0]):int(H * CAP[1])] = cv2.GaussianBlur(g, (0, 0), 6)[int(H * CAP[0]):int(H * CAP[1])]
    lap = np.abs(cv2.Laplacian(g, cv2.CV_32F, ksize=3))
    th, tw = H // 6, W // 4
    vals = [np.log(1e-3 + lap[r * th:(r + 1) * th, c * tw:(c + 1) * tw].mean()) for r in range(6) for c in range(4)]
    p10, p90 = np.percentile(vals, [10, 90])
    sp = float(p90 - p10)
    return (1 if sp < 1.6 else 2 if sp < 2.15 else 3), sp


def caption_of(f):
    hsv = cv2.cvtColor(f, cv2.COLOR_RGB2HSV)
    S, V = hsv[..., 1] / 255.0, hsv[..., 2] / 255.0
    white = ((V > 0.88) & (S < 0.25)).astype(np.uint8)
    dark = cv2.dilate(((V < 0.32)).astype(np.uint8), np.ones((5, 5), np.uint8))
    glyph = (white & dark).astype(np.float32)
    y0, y1 = int(H * 0.55), int(H * 0.88)
    rows = glyph[y0:y1].sum(1) / W
    on = rows > 0.012
    if on.sum() < 3:
        return None
    # the largest run of caption rows (allow 2-row gaps)
    best, cur, start, bstart = 0, 0, 0, 0
    gap = 0
    for i, v in enumerate(on):
        if v:
            if cur == 0: start = i
            cur += 1 + gap; gap = 0
        elif cur:
            gap += 1
            if gap > 2:
                if cur > best: best, bstart = cur, start
                cur, gap = 0, 0
    if cur > best: best, bstart = cur, start
    if best < 3:
        return None
    hpx = best * (1920 / H)
    yc = (y0 + bstart + best / 2) / H
    if hpx > 200:   # a two-line card: report the line height
        hpx /= 2
    return {"px": hpx, "y": yc}


def frame0_subject(f):
    small = cv2.resize(f, (160, int(160 * H / W)), interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(small, cv2.COLOR_RGB2LAB).astype(np.float32)
    h, w = lab.shape[:2]
    b = 8
    border = np.concatenate([lab[:b].reshape(-1, 3), lab[-b:].reshape(-1, 3), lab[:, :b].reshape(-1, 3), lab[:, -b:].reshape(-1, 3)])
    ref = np.median(border, 0)
    dist = np.linalg.norm(lab - ref, axis=-1)
    m = (dist > 18).astype(np.uint8)
    m[int(h * CAP[0]):int(h * CAP[1])] = 0
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lbl, stats, _ = cv2.connectedComponentsWithStats(m)
    if n <= 1:
        return 0.0, 0.0
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    sub = lbl == k
    size = float(sub.mean())
    L = lab[..., 0] / 255.0
    contrast = float(abs(L[sub].mean() - L[~sub].mean())) if (~sub).any() else 0.0
    return size, contrast


def outliers(x, floor, z=3.0):
    """colour_check.py's rule: a sample is flagged when it is above the absolute floor AND more than z robust z-scores (MAD) above
    the film's own median"""
    a = np.asarray(x, dtype=np.float64)
    med = np.median(a); mad = 1.4826 * np.median(np.abs(a - med)) + 1e-4
    return [int(i) for i in np.nonzero((a > floor) & ((a - med) / mad > z))[0]]


def analyse(frames, times, hit_s=None):
    n = len(frames)
    dur = (times[-1] - times[0]) + (times[1] - times[0] if n > 1 else 0)
    pf = [per_frame(f) for f in frames]
    hists = [rgb_hist(f) for f in frames]
    cuts = [i for i in range(1, n) if 0.5 * np.abs(hists[i] - hists[i - 1]).sum() > 0.30]
    bounds = [0] + cuts + [n]
    shots = [(bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1) if bounds[i + 1] > bounds[i]]
    step = dur / n
    grays = [gray_masked(f) for f in frames]
    shot_info = []
    for a, b in shots:
        sh = [shift(grays[i - 1], grays[i]) for i in range(a + 1, b)]
        moving = bool(sh) and float(np.median(sh)) >= 0.8
        mid = frames[(a + b) // 2]
        ly, sp = layers_of(mid)
        shot_info.append({"a": a, "b": b, "len_s": (b - a) * step, "moving": moving, "layers": ly, "spread": sp})
    # places
    places = []
    for s in shot_info:
        hh = hsv_hist(frames[s["a"]:s["b"]])
        dists = [0.5 * np.abs(hh - p).sum() for p in places]
        if not dists or min(dists) >= 0.55:
            places.append(hh)
    # hit
    hit_i, hit_cov, hit_on_cut = None, 0.0, False
    if hit_s is not None:
        hit_i = int(np.argmin([abs(t - times[0] - hit_s) for t in times]))
        best = 0.0
        for j in range(max(1, hit_i - 1), min(n, hit_i + 4)):
            if j in cuts:
                hit_on_cut = True
                continue
            best = max(best, changed_share(frames[j - 1], frames[j]))
        hit_cov = best
    else:
        lo, hi = int(n * 0.55), int(n * 0.92)
        for j in range(max(1, lo), min(n, hi)):
            if j in cuts:
                continue
            c = changed_share(frames[j - 1], frames[j])
            if c > hit_cov:
                hit_cov, hit_i = c, j
    caps = [c for c in (caption_of(frames[i]) for i in range(0, n, max(1, n // 40))) if c]
    third = max(1, n // 3)
    acts = [float(np.mean([p["warm"] for p in pf[i * third:(i + 1) * third or n]])) for i in range(3)]
    changes = sum(1 for i in range(1, 3) if abs(acts[i] - acts[i - 1]) > 0.12)
    size0, con0 = frame0_subject(frames[0])
    static = [s for s in shot_info if not s["moving"]]
    longest_static = max(static, key=lambda s: s["len_s"]) if static else None
    longest = max(shot_info, key=lambda s: s["len_s"])
    return {
        "samples": n, "dur_s": round(dur, 1),
        "sat": float(np.median([p["sat"] for p in pf])), "dark_pct": 100 * float(np.median([p["dark"] for p in pf])),
        "pool": float(np.median([p["pool"] for p in pf])), "vig": float(np.median([p["vig"] for p in pf])),
        "places": len(places), "cuts_per_10s": 10 * len(cuts) / max(1e-6, dur),
        "longest_static_s": longest_static["len_s"] if longest_static else 0.0, "longest_static_at": longest_static["a"] if longest_static else None,
        "longest_shot_s": longest["len_s"], "longest_shot_at": longest["a"],
        "moves_pct": 100 * float(np.mean([s["moving"] for s in shot_info])),
        "hit_idx": hit_i, "hit_cov_pct": 100 * hit_cov, "hit_on_cut": hit_on_cut,
        "layers": float(np.median([s["layers"] for s in shot_info])), "depth_spread": float(np.median([s["spread"] for s in shot_info])),
        "shallow_shots": [s["a"] for s in shot_info if s["layers"] <= 1][:6],
        "cap_px": float(np.median([c["px"] for c in caps])) if caps else None, "cap_y": float(np.median([c["y"] for c in caps])) if caps else None,
        "acts_warm": acts, "palette_changes": changes,
        "neon_frames": outliers([p["neon"] for p in pf], FLOORS["neon"]), "white_frames": outliers([p["white"] for p in pf], FLOORS["white"]),
        "f0_size": size0, "f0_contrast": con0,
        "darkest": int(np.argmax([p["dark"] for p in pf])), "palest": int(np.argmin([p["sat"] for p in pf])),
        "times": times,
    }


# ------------------------------------------------------------------------------------------------------------------- judging
def judge(r, ref):
    """lines: (name, value text, reference median text, gap text, verdict, frames, target)"""
    med = ref.get("median", {}) if ref else {}
    p25 = ref.get("p25", {}) if ref else {}
    L = []

    def band(v, ok, warn):
        if v is None: return "WARN"
        return "PASS" if ok[0] <= v <= ok[1] else "WARN" if warn[0] <= v <= warn[1] else "FAIL"

    def add(name, v, fmt, key, verdict, frames, target):
        hm = med.get(key)
        fm = "d" if fmt == "d" else fmt
        if fm == "d":
            vt = "n/a" if v is None else str(int(round(v))); ht = "" if hm is None else f"{hm:.1f}"; gap = "" if v is None or hm is None else f"{v - hm:+.1f}"
        else:
            vt = "n/a" if v is None else format(v, fm); ht = "" if hm is None else format(hm, fm); gap = "" if v is None or hm is None else format(v - hm, "+" + fm)
        L.append((name, vt, ht, gap, verdict, frames, target))

    add("saturation", r["sat"], ".3f", "sat", band(r["sat"], (0.45, 0.52), (0.40, 0.58)), [r["palest"]], "0.45-0.52")
    add("darks %", r["dark_pct"], ".1f", "dark_pct", band(r["dark_pct"], (8, 12), (5, 20)), [r["darkest"]], "8-12 %")
    pool_ok = p25.get("pool", 1.05)
    add("lit pool (centre/edge)", r["pool"], ".2f", "pool", "PASS" if r["pool"] >= pool_ok else "WARN" if r["pool"] >= pool_ok * 0.92 else "FAIL", [], f">= {pool_ok:.2f}")
    add("vignette (corner/centre)", r["vig"], ".2f", "vig", band(r["vig"], (0.65, 0.80), (0.55, 0.88)), [], "0.65-0.80")
    add("places", r["places"], "d", "places", "PASS" if r["places"] >= 8 else "WARN" if r["places"] >= 6 else "FAIL", [], "8+")
    add("cuts / 10 s", r["cuts_per_10s"], ".1f", "cuts_per_10s", band(r["cuts_per_10s"], (5, 10), (3.5, 12)), [], "5-10")
    hs = r["longest_static_s"]
    add("longest static set-up s", hs, ".1f", "longest_static_s", "PASS" if hs < 4 else "WARN" if hs <= 6 else "FAIL", [r["longest_static_at"]] if r["longest_static_at"] is not None else [], "< 4 s")
    add("camera moves % of shots", r["moves_pct"], ".0f", "moves_pct", "PASS" if r["moves_pct"] >= 45 else "WARN" if r["moves_pct"] >= 35 else "FAIL", [], "45 %+ (ref 38-71)")
    hc = r["hit_cov_pct"]
    add("hit frame coverage %", hc, ".0f", "hit_cov_pct", "PASS" if hc >= 35 else "WARN" if hc >= 20 else "FAIL", [r["hit_idx"]] if r["hit_idx"] is not None else [], "35 %+")
    add("depth layers (median/shot)", r["layers"], ".1f", "layers", "PASS" if r["layers"] >= 2.5 else "WARN" if r["layers"] >= 2 else "FAIL", r["shallow_shots"][:3], "3")
    add("depth spread (sharpness p10-p90)", r["depth_spread"], ".2f", "depth_spread", "PASS" if r["depth_spread"] >= 2.15 else "WARN" if r["depth_spread"] >= 1.6 else "FAIL", r["shallow_shots"][:3], ">= 2.15")
    cp, cy = r["cap_px"], r["cap_y"]
    cv = None if cp is None else ("PASS" if 60 <= cp <= 72 and abs(cy - 0.706) <= 0.03 else "WARN")
    L.append(("captions px / y", "none found" if cp is None else f"{cp:.0f} / {cy:.3f}", "" if med.get("cap_px") is None else f"{med['cap_px']:.0f} / {med.get('cap_y', 0):.3f}",
              "" if cp is None or med.get("cap_px") is None else f"{cp - med['cap_px']:+.0f} px", cv or "WARN", [], "60-72 px at y 0.676-0.736"))
    add("colour script: palette changes", r["palette_changes"], "d", "palette_changes", "PASS" if r["palette_changes"] >= 2 else "WARN", [], "2 (0-1 = WARN)")
    nn, nw = len(r["neon_frames"]), len(r["white_frames"])
    share = (nn + nw) / max(1, r["samples"])
    # informational: at 3 fps it does not separate the reference films (13-33 % of samples flagged) from weaker films (7-46 %); colour_check.py on the
    # mp4 is the authoritative COLOUR check. Listed so the flagged frames can be looked at; never a FAIL.
    L.append(("neon / white samples (info)", f"{nn} / {nw} ({100 * share:.0f} %)", "", "", "PASS" if nn + nw == 0 else "WARN", (r["neon_frames"] + r["white_frames"])[:3], "look; run colour_check.py"))
    s0, c0 = r["f0_size"], r["f0_contrast"]
    add("frame 0 subject size % (160 px)", 100 * s0, ".0f", "f0_size_pct", "PASS" if s0 >= 0.12 and c0 >= 0.12 else "WARN" if s0 >= 0.06 else "FAIL", [0], ">= 12 %, contrast >= 0.12")
    return L


def score(lines):
    pts = {"PASS": 2, "WARN": 1, "FAIL": 0}
    return sum(pts[l[4]] for l in lines) / (2 * len(lines))


# ------------------------------------------------------------------------------------------------------------------- output
def sheet(frames, times, items, path):
    tiles = []
    for lab, i in items[:18]:
        if i is None or i >= len(frames):
            continue
        im = cv2.cvtColor(cv2.resize(frames[i], (180, 320)), cv2.COLOR_RGB2BGR).copy()
        cv2.rectangle(im, (0, 0), (180, 34), (0, 0, 0), -1)
        cv2.putText(im, lab[:24], (4, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(im, f"{times[i]:.2f} s", (4, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (200, 220, 255), 1, cv2.LINE_AA)
        tiles.append(im)
    if not tiles:
        return
    while len(tiles) % 6: tiles.append(np.zeros((320, 180, 3), np.uint8))
    rows = [np.hstack(tiles[k:k + 6]) for k in range(0, len(tiles), 6)]
    cv2.imwrite(str(path), np.vstack(rows))


def write(name, r, lines, frames, times, outdir, ref_name=None):
    outdir.mkdir(parents=True, exist_ok=True)
    md = [f"# Look report: {name}", "",
          f"{r['samples']} samples over {r['dur_s']} s; " + (f"reference medians from `{ref_name}` (the same measures)." if ref_name else "no --reference given: targets only."),
          f"Look score {score(lines):.2f} (PASS 2, WARN 1, FAIL 0, over {len(lines)} lines). A WARN or FAIL is a lead: look at the frames.", "",
          "| Line | Ours | Reference median | Gap | Target | Verdict | Frames (s) |", "|---|---|---|---|---|---|---|"]
    items = [("frame 0", 0)]
    for (nm, v, hm, gap, verdict, fr, target) in lines:
        fs = ", ".join(f"{times[i]:.2f}" for i in fr if i is not None and i < len(times))
        md.append(f"| {nm} | {v} | {hm} | {gap} | {target} | **{verdict}** | {fs} |")
        if verdict != "PASS":
            items += [(f"{verdict} {nm}", i) for i in fr]
    if r["hit_idx"] is not None:
        items.append(("hit frame", r["hit_idx"]))
    md += ["", f"Colour script (warm minus cool by act): {', '.join(f'{a:+.2f}' for a in r['acts_warm'])}.",
           f"Longest shot {r['longest_shot_s']:.1f} s at {times[r['longest_shot_at']]:.2f} s (moving shots are not held set-ups)." if r["longest_shot_at"] is not None else "",
           "Hit frame landed next to a cut: measured on the frames after it." if r["hit_on_cut"] else ""]
    md += ["", f"Sheet: `look_{name}_sheet.png` (frame 0, the hit frame and the frames behind each WARN / FAIL).",
           "Also run colour_check.py, murk_check.py, blank_scan.py and qa_video.py on the film; look at frame_grids.py for characters."]
    (outdir / f"look_{name}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    sheet(frames, times, items, outdir / f"look_{name}_sheet.png")


def save_samples(d, frames):
    d = Path(d)
    try:
        d.mkdir(parents=True, exist_ok=True)
        for i, f in enumerate(frames):
            cv2.imwrite(str(d / f"s{i:04d}.jpg"), cv2.cvtColor(f, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])
    except Exception as e:   # the report still runs
        print("note: samples not saved:", e)


def summary(r):
    keep = ["sat", "dark_pct", "pool", "vig", "places", "cuts_per_10s", "longest_static_s", "moves_pct", "hit_cov_pct", "layers", "depth_spread", "cap_px", "cap_y", "palette_changes"]
    out = {k: r[k] for k in keep}
    out["f0_size_pct"] = 100 * r["f0_size"]
    return out


def build_reference(out_path, films, frame_dirs, fps):
    rows = {}
    for v in films:
        frames, times = load_video(v, fps)
        rows[Path(v).stem] = summary(analyse(frames, times))
    for d in frame_dirs:
        frames, times = load_frames(d, fps)
        rows[Path(d).name or Path(d).parent.name] = summary(analyse(frames, times))
    if not rows:
        raise SystemExit("--build-reference needs --ref-films or --ref-frames")
    for k, r in rows.items():
        print(k, {kk: (round(x, 3) if isinstance(x, float) else x) for kk, x in r.items()})
    keys = list(next(iter(rows.values())).keys())
    vals = lambda k: [r[k] for r in rows.values() if r[k] is not None]
    ref = {"films": rows, "median": {k: float(np.median(vals(k))) for k in keys if vals(k)},
           "p25": {k: float(np.percentile(vals(k), 25)) for k in keys if vals(k)}}
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(ref, indent=1), encoding="utf-8")
    print("reference:", out_path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film", nargs="?")
    ap.add_argument("--frames", help="a folder of frames instead of a film")
    ap.add_argument("--fps", type=float, default=3.0, help="sampling rate (default 3)")
    ap.add_argument("--name")
    ap.add_argument("--hit", type=float, help="the hit / payoff moment in seconds")
    ap.add_argument("--timeline", help='JSON {"fps": 30, "events": {"hit": frame, ...}}: an event named hit / spectacle / payoff / proof / boom')
    ap.add_argument("--reference", help="a reference JSON made with --build-reference")
    ap.add_argument("--out")
    ap.add_argument("--samples", help="also save the sampled frames as JPGs in this folder")
    ap.add_argument("--build-reference", metavar="OUT.json")
    ap.add_argument("--ref-films", nargs="*", default=[])
    ap.add_argument("--ref-frames", nargs="*", default=[])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.build_reference:
        build_reference(a.build_reference, a.ref_films, a.ref_frames, a.fps)
        return 0
    if not a.film and not a.frames:
        ap.error("give a film or --frames DIR")
    name = a.name or Path(a.film or a.frames).stem
    frames, times = load_frames(a.frames, a.fps) if a.frames else load_video(a.film, a.fps)
    hit = a.hit
    if hit is None and a.timeline:
        tl = json.loads(Path(a.timeline).read_text(encoding="utf-8"))
        tfps = float(tl.get("fps", 30))
        for k, v in tl.get("events", {}).items():
            if any(w in k.lower() for w in ("hit", "spectacle", "payoff", "proof", "boom")):
                f = v if isinstance(v, (int, float)) else v.get("frame") if isinstance(v, dict) else None
                if f is not None:
                    hit = float(f) / tfps
                    break
    ref = json.loads(Path(a.reference).read_text(encoding="utf-8")) if a.reference else None
    r = analyse(frames, times, hit)
    lines = judge(r, ref)
    outdir = Path(a.out) if a.out else OUT / name
    write(name, r, lines, frames, times, outdir, Path(a.reference).name if a.reference else None)
    if a.samples:
        save_samples(a.samples, frames)
    print(f"{name}: look score {score(lines):.2f}  ->  {outdir / ('look_' + name + '.md')}")
    for l in lines:
        print(f"  {l[4]:4s}  {l[0]:34s} ours {l[1]:>12s}   ref {l[2]:>12s}   gap {l[3]:>8s}")
    if a.json:
        print(json.dumps({"name": name, "score": score(lines), "summary": summary(r), "verdicts": {l[0]: l[4] for l in lines}}))
    return 1 if any(l[4] == "FAIL" for l in lines) else 0


if __name__ == "__main__":
    sys.exit(main())
