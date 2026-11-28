"""SPEECH CLEARANCE: how clearly the narrator stands above everything else, moment by moment. A measured stand-in for a
listening check of intelligibility (say so in any report: a number is not a listen).

usage:  python speech_clearance.py --voice voice.wav --bed sfx.wav music.wav [ambience.wav ...] [--fps 30] [--under 8]

Needs the stems: the narration alone (--voice) and everything else (--bed, one or more files that are summed). Both sides are
band-limited to 300-4000 Hz, the band that carries speech. In 200 ms steps, wherever the narrator is speaking (voice within
10 dB of its own median level in the band, so faint word edges and gaps between words do not count):
    clearance = voice level - bed level, in dB.
Prints the distribution and every stretch where clearance is under --under dB (default 8), in seconds and frames.
Exit code 1 when the total time under --under is more than --max-under seconds (default 4.0).

Reading it: under about 6 dB a noise-like sound starts to cover consonants; 10 dB and more is comfortable. Our gate: no more
than 4 s of speech under 8 dB in a 60 s Short. Fix by ducking or moving the effect that sits there, not by turning the voice up.
"""
from __future__ import annotations

import argparse
import subprocess
import sys

import numpy as np
from scipy.signal import butter, sosfiltfilt

SR = 48000


def load(path: str) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def band(x: np.ndarray) -> np.ndarray:
    sos = butter(4, [300, 4000], btype="band", fs=SR, output="sos")
    return sosfiltfilt(sos, x)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--voice", required=True)
    ap.add_argument("--bed", nargs="+", required=True)
    ap.add_argument("--fps", type=float, default=30.0, help="only for printing frame numbers")
    ap.add_argument("--under", type=float, default=8.0)
    ap.add_argument("--max-under", type=float, default=4.0)
    a = ap.parse_args()
    v = band(load(a.voice))
    beds = [load(b) for b in a.bed]
    n_bed = max(len(b) for b in beds)
    o = np.zeros(n_bed)
    for b in beds:
        o[: len(b)] += b
    o = band(o)
    w = int(0.2 * SR)
    n = min(len(v), len(o)) // w
    lv = 10 * np.log10((v[: n * w].reshape(n, w) ** 2).mean(axis=1) + 1e-12)
    lo = 10 * np.log10((o[: n * w].reshape(n, w) ** 2).mean(axis=1) + 1e-12)
    loud = lv[lv > lv.max() - 60]
    body = float(np.median(loud)) if len(loud) else float(lv.max())
    speaking = lv > body - 10          # the body of the words, not their faint edges or the gaps between them
    cl = lv - lo
    c = cl[speaking]
    if not len(c):
        print("no speech found in --voice")
        return 2
    under_s = (c < a.under).sum() * 0.2
    print(f"narrator speaking in {speaking.sum() * 0.2:.1f} s; clearance median {np.median(c):.1f} dB, 10th percentile "
          f"{np.percentile(c, 10):.1f}, worst {c.min():.1f}; under {a.under:g} dB for {under_s:.1f} s, under 5 dB for {(c < 5).sum() * 0.2:.1f} s")
    i = 0
    while i < n:
        if speaking[i] and cl[i] < a.under:
            j = i
            while j + 1 < n and speaking[j + 1] and cl[j + 1] < a.under:
                j += 1
            t0, t1 = i * 0.2, (j + 1) * 0.2
            print(f"   {t0:6.1f}-{t1:5.1f} s (f{int(t0 * a.fps)}-{int(t1 * a.fps)})  clearance min {cl[i:j + 1].min():5.1f} dB")
            i = j + 1
        else:
            i += 1
    return 1 if under_s > a.max_under else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
