"""Output QA for rendered MP4s: decodes EVERY frame, checks audio, writes flags (not verdicts) + contact sheets.

usage:
  python qa_video.py VIDEO.mp4 --out OUT_DIR
        [--frames N] [--width W] [--height H] [--fps 30] [--intended intended.json]
        [--freeze-min 30] [--sheet-every 15] [--no-sheets] [--silent-ok]

  --silent-ok  a file with no audio stream is expected (e.g. a *_silent.mp4 render); otherwise "no audio stream" is a mismatch.

Writes OUT_DIR/qa.json, OUT_DIR/qa.md and OUT_DIR/sheets/contact_NN.png (every --sheet-every-th frame, frame number on each
tile). Exit code 0 when nothing is flagged outside intended intervals, 1 when there are flags, 2 on a hard failure
(file missing, nothing decodable). A flag is NOT proof of a defect; somebody has to look at it.

What is measured (all on a 1/4-size greyscale copy of each decoded frame, luma in 0..1):
  mean, std, d_prev = mean |frame - previous frame|.
  black   mean < 0.06 and std < 0.03              white   mean > 0.94 and std < 0.03
  frozen  run of >= --freeze-min frames (default 30 = 1 s @30) with d_prev < 0.002 (a still picture; holds can be intended)
  pop     frame i with d(i-1,i) > 0.08 and d(i,i+1) > 0.08 while d(i-1,i+1) < 0.35 * min of the two
          (one frame differs from both neighbours far more than they differ from each other); frames inside a
          flicker run are reported once as flicker, not as pops
  flicker >= 4 consecutive sign alternations of the frame-to-frame change in mean luma, each step > 0.02
  corrupt any frame OpenCV fails to decode before the container's frame count, plus every message of `ffmpeg -v error`
          during a full decode pass
Audio (ffmpeg): streams present, duration vs video, start offset, ebur128 integrated loudness / LRA / true peak,
  silencedetect (-50 dBFS, >= 1.5 s), clipped samples (|x| >= 0.999 in a float decode), first / last sound above -50 dBFS.

--intended JSON (frames unless the key ends in _sec), all optional:
  {"holds": [[s, e], ...], "flashes": [[s, e]], "dissolves": [[s, e]], "black": [[s, e]], "white": [[s, e]],
   "silences_sec": [[s, e]]}
  A flag overlapping an intended interval of a matching kind is kept in the report with "intended": <kind> and does not
  count toward the exit code. Matching: frozen->holds, black->black|dissolves, white->white|flashes, pop->flashes|dissolves,
  flicker->flashes, silence->silences_sec.

"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

FF = shutil.which("ffmpeg") or "ffmpeg"
FP = shutil.which("ffprobe") or "ffprobe"

TH = dict(black_mean=0.06, white_mean=0.94, flat_std=0.03, freeze_d=0.002, pop_d=0.08, pop_ratio=0.35,
          flicker_step=0.02, flicker_alts=4, silence_db=-50, silence_sec=1.5, clip=0.999)
MATCH = {"frozen": ("holds",), "black": ("black", "dissolves"), "white": ("white", "flashes"),
         "pop": ("flashes", "dissolves"), "flicker": ("flashes",), "silence": ("silences_sec",)}


def tc(frame: float, fps: float) -> str:
    s = frame / fps
    return f"{int(s // 60):02d}:{s % 60:06.3f}"


def probe(path: Path) -> dict:
    r = subprocess.run([FP, "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(path)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip())
    return json.loads(r.stdout)


def ratio(s: str | None) -> float | None:
    if not s or s in ("0/0",):
        return None
    if "/" in s:
        a, b = s.split("/")
        return float(a) / float(b) if float(b) else None
    return float(s)


def runs(mask: np.ndarray, min_len: int = 1) -> list[tuple[int, int]]:
    """Inclusive [start, end] index runs where mask is True and length >= min_len."""
    out, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j + 1 < n and mask[j + 1]:
                j += 1
            if j - i + 1 >= min_len:
                out.append((i, j))
            i = j + 1
        else:
            i += 1
    return out


def decode_all(path: Path, sheet_every: int, sheet_dir: Path | None):
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError("OpenCV cannot open the file")
    means, stds, dprev, d2 = [], [], [], []
    prev = prev2 = None
    thumbs = []
    idx = 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        g = cv2.resize(g, (max(1, g.shape[1] // 4), max(1, g.shape[0] // 4)), interpolation=cv2.INTER_AREA)
        g = g.astype(np.float32) / 255.0
        means.append(float(g.mean()))
        stds.append(float(g.std()))
        dprev.append(float(np.abs(g - prev).mean()) if prev is not None else float("nan"))
        d2.append(float(np.abs(g - prev2).mean()) if prev2 is not None else float("nan"))
        prev2, prev = prev, g
        if sheet_dir is not None and idx % sheet_every == 0:
            h = 320
            w = max(1, int(round(fr.shape[1] * h / fr.shape[0])))
            t = cv2.resize(fr, (w, h), interpolation=cv2.INTER_AREA)
            cv2.rectangle(t, (0, 0), (w, 22), (0, 0, 0), -1)
            cv2.putText(t, f"f{idx}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
            thumbs.append(t)
        idx += 1
    cap.release()
    return np.array(means), np.array(stds), np.array(dprev), np.array(d2), thumbs


def write_sheets(thumbs, sheet_dir: Path, cols: int = 8, rows: int = 6) -> list[str]:
    sheet_dir.mkdir(parents=True, exist_ok=True)
    files = []
    per = cols * rows
    for p in range(0, len(thumbs), per):
        page = thumbs[p:p + per]
        h, w = page[0].shape[:2]
        canvas = np.full((rows * h, cols * w, 3), 40, np.uint8)
        for k, t in enumerate(page):
            r, c = divmod(k, cols)
            canvas[r * h:r * h + t.shape[0], c * w:c * w + t.shape[1]] = t
        used_rows = int(math.ceil(len(page) / cols))
        f = sheet_dir / f"contact_{p // per:02d}.png"
        cv2.imwrite(str(f), canvas[: used_rows * h])
        files.append(str(f))
    return files


def ffmpeg_errors(path: Path) -> list[str]:
    r = subprocess.run([FF, "-v", "error", "-i", str(path), "-f", "null", "-"], capture_output=True, text=True)
    return [l for l in r.stderr.splitlines() if l.strip()]


def audio_checks(path: Path, a_stream: dict, v_dur: float) -> dict:
    out = {"present": True, "codec": a_stream.get("codec_name"), "sample_rate": int(a_stream.get("sample_rate", 0)),
           "channels": a_stream.get("channels"), "duration": float(a_stream.get("duration") or 0),
           "start_time": float(a_stream.get("start_time") or 0)}
    out["duration_minus_video"] = round(out["duration"] - v_dur, 4)
    r = subprocess.run([FF, "-hide_banner", "-nostats", "-i", str(path), "-map", "0:a:0",
                        "-af", f"ebur128=peak=true,silencedetect=n={TH['silence_db']}dB:d={TH['silence_sec']}",
                        "-f", "null", "-"], capture_output=True, text=True)
    err = r.stderr
    summ = err[err.rfind("Summary:"):] if "Summary:" in err else ""
    m = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", summ)
    out["integrated_lufs"] = float(m.group(1)) if m and m.group(1) != "-inf" else None
    m = re.search(r"LRA:\s+(-?[\d.]+) LU", summ)
    out["lra_lu"] = float(m.group(1)) if m else None
    m = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summ)
    out["true_peak_dbtp"] = float(m.group(1)) if m and m.group(1) != "-inf" else None
    sil = []
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    ends = [(float(a), float(b)) for a, b in re.findall(r"silence_end: (-?[\d.]+) \| silence_duration: ([\d.]+)", err)]
    for i, s in enumerate(starts):
        e = ends[i][0] if i < len(ends) else out["duration"]
        sil.append([round(max(s, 0.0), 3), round(e, 3)])
    out["silences_sec"] = sil
    # clipping + first/last sound from a float decode
    sr = out["sample_rate"] or 48000
    raw = subprocess.run([FF, "-v", "error", "-i", str(path), "-map", "0:a:0", "-f", "f32le", "-acodec", "pcm_f32le", "-"],
                         capture_output=True).stdout
    ch = int(out["channels"] or 2)
    x = np.frombuffer(raw, np.float32)
    x = x[: x.size // ch * ch].reshape(-1, ch)
    a = np.abs(x).max(axis=1) if x.size else np.zeros(0)
    out["decoded_samples"] = int(a.size)
    out["clipped_samples"] = int(np.sum(a >= TH["clip"]))
    out["sample_peak_dbfs"] = round(20 * math.log10(float(a.max())), 2) if a.size and a.max() > 0 else None
    loud = np.flatnonzero(a > 10 ** (TH["silence_db"] / 20))
    out["first_sound_sec"] = round(loud[0] / sr, 4) if loud.size else None
    out["last_sound_sec"] = round(loud[-1] / sr, 4) if loud.size else None
    return out


def overlaps(a0, a1, ivs) -> bool:
    return any(not (a1 < s or a0 > e) for s, e in ivs)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", type=int)
    ap.add_argument("--width", type=int)
    ap.add_argument("--height", type=int)
    ap.add_argument("--fps", type=float)
    ap.add_argument("--intended")
    ap.add_argument("--freeze-min", type=int, default=30)
    ap.add_argument("--sheet-every", type=int, default=15)
    ap.add_argument("--no-sheets", action="store_true")
    ap.add_argument("--silent-ok", action="store_true")
    a = ap.parse_args(argv)

    path = Path(a.video)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        print(f"QA FAILED: {path} not found", file=sys.stderr)
        return 2
    intended = json.loads(Path(a.intended).read_text(encoding="utf-8")) if a.intended else {}

    pr = probe(path)
    vs = [s for s in pr["streams"] if s.get("codec_type") == "video"]
    ass = [s for s in pr["streams"] if s.get("codec_type") == "audio"]
    if not vs:
        print("QA FAILED: no video stream", file=sys.stderr)
        return 2
    v = vs[0]
    fps = ratio(v.get("avg_frame_rate")) or ratio(v.get("r_frame_rate")) or 30.0
    n_read = int(v.get("nb_read_frames") or 0)
    v_dur = float(v.get("duration") or pr["format"].get("duration") or 0)
    meta = {"file": str(path), "size_bytes": int(pr["format"].get("size", 0)), "container_duration": float(pr["format"].get("duration", 0)),
            "video": {"codec": v.get("codec_name"), "width": v.get("width"), "height": v.get("height"), "pix_fmt": v.get("pix_fmt"),
                      "fps": round(fps, 4), "frames_ffprobe": n_read, "duration": v_dur, "start_time": float(v.get("start_time") or 0)},
            "audio_streams": len(ass)}
    mism = []
    if a.frames is not None and n_read != a.frames:
        mism.append(f"frames {n_read} != expected {a.frames}")
    if a.width is not None and v.get("width") != a.width:
        mism.append(f"width {v.get('width')} != expected {a.width}")
    if a.height is not None and v.get("height") != a.height:
        mism.append(f"height {v.get('height')} != expected {a.height}")
    if a.fps is not None and abs(fps - a.fps) > 1e-3:
        mism.append(f"fps {fps:.4f} != expected {a.fps}")

    sheet_dir = None if a.no_sheets else out / "sheets"
    means, stds, dprev, d2, thumbs = decode_all(path, a.sheet_every, sheet_dir)
    n = len(means)
    if n == 0:
        print("QA FAILED: no frame decoded", file=sys.stderr)
        return 2
    sheets = write_sheets(thumbs, sheet_dir) if sheet_dir is not None else []

    flags = []

    def add(kind, s, e, detail):
        flags.append({"kind": kind, "start_frame": int(s), "end_frame": int(e), "start_tc": tc(s, fps), "end_tc": tc(e + 1, fps),
                      "frames": int(e - s + 1), "detail": detail})

    if n != n_read:
        add("corrupt", min(n, n_read), max(n, n_read) - 1, f"OpenCV decoded {n} frames, ffprobe counted {n_read}")
    errs = ffmpeg_errors(path)
    if errs:
        add("corrupt", 0, n - 1, f"ffmpeg decode errors ({len(errs)}): " + " | ".join(errs[:5]))
    for s, e in runs((means < TH["black_mean"]) & (stds < TH["flat_std"])):
        add("black", s, e, f"mean luma {means[s:e + 1].mean():.3f}")
    for s, e in runs((means > TH["white_mean"]) & (stds < TH["flat_std"])):
        add("white", s, e, f"mean luma {means[s:e + 1].mean():.3f}")
    still = np.nan_to_num(dprev, nan=1.0) < TH["freeze_d"]
    for s, e in runs(still, a.freeze_min - 1):
        add("frozen", s - 1, e, f"{e - s + 2} near-identical frames ({(e - s + 2) / fps:.2f} s), max d {dprev[s:e + 1].max():.4f}")
    dm = np.diff(means)
    alt = np.zeros(len(dm), bool)
    for i in range(1, len(dm)):
        alt[i] = abs(dm[i]) > TH["flicker_step"] and abs(dm[i - 1]) > TH["flicker_step"] and np.sign(dm[i]) != np.sign(dm[i - 1])
    flick = []
    for s, e in runs(alt, TH["flicker_alts"] - 1):
        flick.append((s - 1, e + 1))
        add("flicker", s - 1, e + 1, f"{e - s + 2} alternating luma steps, max {np.abs(dm[s - 1:e + 1]).max():.3f}")
    for i in range(1, n - 1):
        if any(s <= i <= e for s, e in flick):  # alternating frames inside a flicker run are reported as flicker
            continue
        da, db, dac = dprev[i], dprev[i + 1], d2[i + 1]
        if da > TH["pop_d"] and db > TH["pop_d"] and dac < TH["pop_ratio"] * min(da, db):
            add("pop", i, i, f"d(prev)={da:.3f} d(next)={db:.3f} d(prev,next)={dac:.3f}")

    audio = {"present": False}
    if ass:
        audio = audio_checks(path, ass[0], v_dur)
        if abs(audio["duration_minus_video"]) > 1.0 / fps:
            add("audio_duration", 0, n - 1, f"audio {audio['duration']:.3f}s vs video {v_dur:.3f}s")
        if abs(audio["start_time"] - meta["video"]["start_time"]) > 1e-3:
            add("audio_offset", 0, 0, f"audio start {audio['start_time']} vs video start {meta['video']['start_time']}")
        if audio["clipped_samples"]:
            add("clipping", 0, n - 1, f"{audio['clipped_samples']} samples at |x| >= {TH['clip']}")
        for s, e in audio["silences_sec"]:
            add("silence", int(s * fps), max(int(s * fps), int(math.ceil(e * fps)) - 1), f"silence {s:.2f}-{e:.2f} s (< {TH['silence_db']} dBFS)")
    elif not a.silent_ok:
        mism.append("no audio stream")

    for f in flags:
        kinds = MATCH.get(f["kind"], ())
        for k in kinds:
            ivs = intended.get(k, [])
            if k.endswith("_sec"):
                ivs = [[s * fps, e * fps] for s, e in ivs]
            if overlaps(f["start_frame"], f["end_frame"], ivs):
                f["intended"] = k
                break
    open_flags = [f for f in flags if "intended" not in f]

    report = {"meta": meta, "expect_mismatches": mism, "frames_decoded": n, "thresholds": TH, "freeze_min": a.freeze_min,
              "audio": audio, "flags": flags, "open_flags": len(open_flags), "contact_sheets": sheets,
              "per_frame": {"mean": [round(x, 4) for x in means], "std": [round(x, 4) for x in stds],
                            "d_prev": [None if math.isnan(x) else round(x, 5) for x in dprev]},
              "note": "flags are things to look at, not proven defects"}
    (out / "qa.json").write_text(json.dumps(report, indent=1), encoding="utf-8")

    md = [f"# QA: {path.name}", "",
          f"- video: {v.get('codec_name')} {v.get('width')}x{v.get('height')} {fps:.3f} fps, {n_read} frames (ffprobe), "
          f"{n} decoded (OpenCV), {v_dur:.3f} s",
          f"- expectations: {'OK' if not mism else '; '.join(mism)}"]
    if audio.get("present"):
        md.append(f"- audio: {audio['codec']} {audio['sample_rate']} Hz x{audio['channels']}, {audio['duration']:.3f} s "
                  f"({audio['duration_minus_video']:+.3f} vs video), I {audio['integrated_lufs']} LUFS, LRA {audio['lra_lu']} LU, "
                  f"TP {audio['true_peak_dbtp']} dBTP, clipped {audio['clipped_samples']}, first/last sound "
                  f"{audio['first_sound_sec']}/{audio['last_sound_sec']} s")
    else:
        md.append("- audio: none")
    md += ["", f"## Flags ({len(open_flags)} open, {len(flags) - len(open_flags)} intended)", ""]
    if not flags:
        md.append("none")
    for f in flags:
        md.append(f"- {'(intended: ' + f['intended'] + ') ' if 'intended' in f else ''}**{f['kind']}** "
                  f"f{f['start_frame']}-{f['end_frame']} ({f['start_tc']}-{f['end_tc']}): {f['detail']}")
    md += ["", f"Contact sheets (every {a.sheet_every}th frame): " + (", ".join(Path(s).name for s in sheets) or "not written"),
           "", "A flag is not a defect: look at the frames before acting."]
    (out / "qa.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 1 if (open_flags or mism) else 0


if __name__ == "__main__":
    sys.exit(main())
