"""VOICE OVER BED: how loud everything that is not the narrator sits under the voice, measured from a FINISHED mix (no stems
needed), so you can measure a reference film and yours the same way.

usage:  python voice_over_bed.py FILE [FILE ...]
needs:  pip install -r requirements-audio.txt   (demucs, torch, librosa, pyloudnorm; a GPU helps but is not required)

Method: demucs (htdemucs) splits the mix into a vocal estimate and a non-vocal estimate (drums + bass + other). Per file:
  mix LUFS             integrated loudness of the whole mix
  nonvocal LUFS        integrated loudness of the non-vocal estimate
  nonvocal - voc       that minus the vocal estimate's integrated loudness (LU)
  voice over bed       median 10 ms level of the vocal estimate minus that of the non-vocal estimate, during speech (dB)
  loudest 10 % of bed  the 10th percentile of (voice - bed) during speech: how close the loudest effects come to the voice
Speech = 10 ms frames where the vocal estimate is within 20 dB of its own 95th percentile (no transcript needed).

Reading it: on ten Shorts of the best-performing channel in our niche the median voice over bed was about 21 dB, non-vocal about
-33 LUFS. We aim at 19-21 dB. Below about 17 dB effects and music start to compete with the words; above about 24 dB the film
sounds empty. Separation is an estimate: compare files measured with this same script, never with numbers from another method.
"""
from __future__ import annotations

import subprocess
import sys

import numpy as np

SR = 48000


def load(path: str) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    import librosa
    import pyloudnorm as pyln
    import torch
    from demucs.apply import apply_model
    from demucs.pretrained import get_model

    model = get_model("htdemucs")
    model.eval()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    meter = pyln.Meter(SR)
    for path in sys.argv[1:]:
        x = load(path)
        x44 = librosa.resample(x.T, orig_sr=SR, target_sr=model.samplerate)
        ref = torch.from_numpy(x44)[None]
        m, s = ref.mean(), ref.std()
        with torch.no_grad():
            out = apply_model(model, ((ref - m) / s).to(dev), device=dev, shifts=1, split=True, overlap=0.25)[0]
        out = (out * s + m).cpu().numpy()
        names = model.sources
        voc = librosa.resample(out[names.index("vocals")], orig_sr=model.samplerate, target_sr=SR).T
        oth = librosa.resample(sum(out[i] for i, nm in enumerate(names) if nm != "vocals"), orig_sr=model.samplerate, target_sr=SR).T
        hop = SR // 100

        def fr(a):
            a = a.mean(1)
            n = len(a) // hop
            return 20 * np.log10(np.sqrt((a[: n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9)

        rv, ro = fr(voc), fr(oth)
        n = min(len(rv), len(ro))
        sp = rv[:n] > np.percentile(rv[:n], 95) - 20
        Lv, Lo, Lm = meter.integrated_loudness(voc), meter.integrated_loudness(oth), meter.integrated_loudness(x)
        print(f"{path[-60:]:60s} mix {Lm:6.1f} | nonvocal {Lo:6.1f} LUFS | nonvocal-voc {Lo - Lv:6.1f} LU | voice over bed in speech "
              f"{np.median(rv[:n][sp]) - np.median(ro[:n][sp]):5.1f} dB | loudest 10% of bed in speech "
              f"{np.percentile(rv[:n][sp] - ro[:n][sp], 10):5.1f} dB under voice")
    return 0


if __name__ == "__main__":
    sys.exit(main())
