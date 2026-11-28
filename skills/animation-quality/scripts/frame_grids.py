"""FRAME GRIDS: every frame of a film, in grids, for looking at characters frame by frame.

Usage (about 1-2 minutes for a 60 s film):
    python frame_grids.py FILM.mp4 [--integrity integrity.json] [--shots SHOTS.json]
           [--only-characters] [--name N] [--out DIR] [--cols 8 --rows 6 --cell 180]

  FILM.mp4         the rendered film (times in the flag grid assume 30 fps). Frame n = decoded frame n.
  --integrity      a per-frame check's JSON (your own character or clip checker), so its hits are framed in red:
                   {"shots": [{"shot": id, "fa": first, "fb": last, "cards": number of characters}],
                    "runs":  [{"first": f, "last": f, "atF": worst frame, "kind": "squeezed", "card": "name", "sev": "low|medium|high"}]}
                   Gives one grid set per shot, red borders on flagged frames, and a FLAG GRID (each medium/high run's worst frame at
                   full size, 4 per image).
  --shots          a JSON with shots [{"id", "from", "end"}] (or {"shots": [...]}) when there is no integrity JSON; without either,
                   shots are found by cuts (8x8x8 RGB histogram distance > 0.30)
  --only-characters  only shots with at least one character (needs --integrity)
Output (default; use --out on a roomy disk, a 60 s film makes about 40 images): out/frame_grids/<name>/
  shot_<NN>_<id>_<k>.jpg   8 x 6 = 48 frames per image, 180 px wide cells, the frame number and shot id burned in; flagged frames
                           framed in red with their kinds
  flags_<k>.jpg            the flagged frames at full size, 2 x 2 per image, with the frame number and the flags
  index.md                 the list of images per shot
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", path], capture_output=True, text=True)
    w, h = [int(x) for x in r.stdout.strip().split(",")[:2]]
    return w, h


def frames(path, w, h):
    p = subprocess.Popen(["ffmpeg", "-v", "quiet", "-i", path, "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    n = w * h * 3
    try:
        while True:
            b = p.stdout.read(n)
            if len(b) < n:
                break
            yield np.frombuffer(b, np.uint8).reshape(h, w, 3).copy()
    finally:
        p.kill(); p.wait()


def label(im, text, sub=None, col=(255, 255, 255)):
    cv2.rectangle(im, (0, 0), (im.shape[1], 30 if sub else 17), (0, 0, 0), -1)
    cv2.putText(im, text, (3, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.42, col, 1, cv2.LINE_AA)
    if sub:
        cv2.putText(im, sub[:30], (3, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (120, 170, 255), 1, cv2.LINE_AA)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("film"); ap.add_argument("--integrity"); ap.add_argument("--shots"); ap.add_argument("--only-characters", action="store_true")
    ap.add_argument("--name"); ap.add_argument("--out"); ap.add_argument("--cols", type=int, default=8); ap.add_argument("--rows", type=int, default=6)
    ap.add_argument("--cell", type=int, default=180)
    a = ap.parse_args()
    name = a.name or Path(a.film).stem
    out = Path(a.out) if a.out else Path("out/frame_grids") / name
    out.mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("shot_*.jpg")) + list(out.glob("flags_*.jpg")):
        old.unlink()
    W0, H0 = probe(a.film)
    cw, ch = a.cell, int(round(a.cell * H0 / W0))
    shots, flags, withcards = None, {}, None
    if a.integrity:
        d = json.loads(Path(a.integrity).read_text(encoding="utf-8"))
        shots = [{"id": s["shot"], "from": s["fa"], "end": s["fb"] + 1} for s in d["shots"]]
        withcards = {s["shot"] for s in d["shots"] if (s.get("cards") or 0) > 0}
        for r in d["runs"]:
            for f in range(r["first"], r["last"] + 1):
                flags.setdefault(f, set()).add(r["kind"])
    elif a.shots:
        d = json.loads(Path(a.shots).read_text(encoding="utf-8"))
        shots = [{"id": s["id"], "from": s["from"], "end": s["end"]} for s in (d["shots"] if isinstance(d, dict) else d)]
    if a.only_characters and withcards is None:
        ap.error("--only-characters needs --integrity")
    per = a.cols * a.rows
    index = [f"# Frame grids: {name}", "", f"{a.film}; {a.cols} x {a.rows} frames per image, cells {cw} x {ch} px; flagged frames framed in red (--integrity)", ""]
    cur, tiles, k, prev_h, nshot, auto_id = None, [], 0, None, 0, 0

    def flush(sid):
        nonlocal tiles, k
        if not tiles:
            return
        while len(tiles) % a.cols:
            tiles.append(np.zeros((ch, cw, 3), np.uint8))
        rows = [np.hstack(tiles[i:i + a.cols]) for i in range(0, len(tiles), a.cols)]
        fn = out / f"shot_{nshot:02d}_{sid}_{k}.jpg"
        cv2.imwrite(str(fn), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
        index.append(f"- shot {sid}: `{fn.name}`")
        tiles, k = [], k + 1

    def shot_of(f):
        if shots:
            for s in shots:
                if s["from"] <= f < s["end"]:
                    return s["id"]
            return None
        return None

    for f, im in enumerate(frames(a.film, cw, ch)):
        if shots:
            sid = shot_of(f)
        else:
            hh = cv2.calcHist([im], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3).ravel(); hh /= max(1.0, hh.sum())
            if prev_h is not None and 0.5 * np.abs(hh - prev_h).sum() > 0.30:
                auto_id += 1
            prev_h = hh
            sid = f"S{auto_id:02d}"
        if sid is None or (a.only_characters and sid not in withcards):
            if cur is not None and sid != cur:
                flush(cur); cur = None
            continue
        if sid != cur:
            flush(cur) if cur is not None else None
            cur, k = sid, 0
            nshot += 1
        tile = im.copy()
        fl = flags.get(f)
        if fl:
            cv2.rectangle(tile, (0, 0), (cw - 1, ch - 1), (0, 0, 255), 4)
        label(tile, f"f{f}  {sid}", ",".join(sorted(fl)) if fl else None, (80, 80, 255) if fl else (255, 255, 255))
        tiles.append(tile)
        if len(tiles) == per:
            flush(cur)
    flush(cur)
    # the flag grid: flagged frames at full size, 2 x 2 per image (the worst frame of each run first, then the rest up to 200)
    if flags and a.integrity:
        d = json.loads(Path(a.integrity).read_text(encoding="utf-8"))
        worst = sorted({r["atF"] for r in d["runs"] if r.get("sev") != "low"})
        want = worst[:200]
        if want:
            got = {}
            for f, im in enumerate(frames(a.film, W0, H0)):
                if f in want:
                    got[f] = im
                if len(got) == len(want) or f > max(want):
                    break
            fl_tiles = []
            for f in want:
                if f not in got:
                    continue
                t = got[f].copy()
                kinds = sorted({f"{r['kind']} {r['card'].split('/')[-1]}" for r in d["runs"] if r["first"] <= f <= r["last"] and r.get("sev") != "low"})
                cv2.rectangle(t, (0, 0), (W0, 70 + 34 * min(4, len(kinds))), (0, 0, 0), -1)
                cv2.putText(t, f"f{f}  {f / 30:.2f} s  {shot_of(f) or ''}", (14, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (255, 255, 255), 3, cv2.LINE_AA)
                for i, kd in enumerate(kinds[:4]):
                    cv2.putText(t, kd[:40], (14, 96 + 34 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.95, (80, 80, 255), 2, cv2.LINE_AA)
                fl_tiles.append(t)
            for i in range(0, len(fl_tiles), 4):
                grp = fl_tiles[i:i + 4]
                while len(grp) < 4:
                    grp.append(np.zeros((H0, W0, 3), np.uint8))
                img = np.vstack([np.hstack(grp[0:2]), np.hstack(grp[2:4])])
                fn = out / f"flags_{i // 4}.jpg"
                cv2.imwrite(str(fn), img, [cv2.IMWRITE_JPEG_QUALITY, 85])
            index += ["", f"Flag grids: {len(fl_tiles)} flagged frames (the worst frame of each medium/high run), 4 per image: flags_0.jpg ..."]
    (out / "index.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    print(f"{name}: {len([l for l in index if l.startswith('- shot')])} grid images, flags {len(flags)} frames -> {out}")


if __name__ == "__main__":
    main()
