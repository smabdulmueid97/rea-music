"""Stem separation.

Tier 1 (best, when installed): Meta Demucs — `pip install demucs`,
`python -m demucs -n htdemucs --out <dir> <file>` gives
vocals / drums / bass / other (htdemucs_6s adds guitar/piano).
Tier 2 (lite, always available): spectral band split with STFT masks.
  bass  = < 160 Hz, drums = transient / broadband + low-mid punch,
  vocals/other = mid band. Honest fallback — labelled "lite" in
  project.json, never presented as Demucs quality. For phonk/EDM
  (kick + 808 + cowbell lead) the band split is surprisingly usable:
  the 808 lives in bass, the kick in drums, the lead in other.

All stems are written as 44.1kHz 16-bit WAV, same length, all
starting at 0, so they line up in any DAW.
"""
import os, subprocess, shutil
import numpy as np
from scipy.io import wavfile

STEMS_4 = ["vocals", "drums", "bass", "other"]

def demucs_available():
    return shutil.which("demucs") is not None or _importable("demucs")

def _importable(name):
    try:
        __import__(name); return True
    except Exception:
        return False

def separate_demucs(path, out_dir, model="htdemucs"):
    os.makedirs(out_dir, exist_ok=True)
    r = subprocess.run(["python3","-m","demucs","-n",model,"--out",out_dir,path],
                       capture_output=True, text=True, timeout=1800)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-2000:])
    # demucs writes <out>/<model>/<stem>/track/<stem>.wav
    base = os.path.join(out_dir, model)
    # find stem dir
    import glob
    found = {}
    for stem in STEMS_4:
        hits = glob.glob(os.path.join(base, "**", stem + ".wav"), recursive=True)
        if hits:
            found[stem] = hits[0]
    if len(found) < 4:
        raise RuntimeError(f"Demucs produced only {sorted(found)}")
    return found

def separate_lite(path, out_dir):
    """STFT band-mask split. Returns {stem: wav_path}."""
    os.makedirs(out_dir, exist_ok=True)
    # decode stereo 44.1k
    tmp = os.path.join(out_dir, "_mix.wav")
    subprocess.run(["ffmpeg","-v","error","-y","-i",path,"-ac","2","-ar","44100",tmp], check=True)
    sr, data = wavfile.read(tmp)
    if data.dtype == np.int16:
        x = data.astype(np.float32)/32768.0
    else:
        x = data.astype(np.float32)
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    # STFT per channel, simple frequency masks + transient emphasis for drums
    win, hop = 2048, 512
    freqs = np.fft.rfftfreq(win, 1/sr)
    stems = {s: np.zeros_like(x) for s in STEMS_4}
    window = np.hanning(win)
    # process in chunks to bound memory
    for ch in range(2):
        y = x[:, ch]
        n_frames = 1 + max(0, (len(y)-win)//hop)
        spec = np.empty((win//2+1, n_frames), dtype=np.complex64)
        for i in range(n_frames):
            spec[:, i] = np.fft.rfft(y[i*hop:i*hop+win]*window)
        mag = np.abs(spec)
        # masks: bass <160Hz, drums = high flux (approx: high-freq + transient),
        # vocals/other split mid band by magnitude
        bass_m = (freqs < 160).astype(float)[:, None]
        drum_m = ((freqs >= 60) & (freqs < 8000)).astype(float)[:, None] * 0.35
        # other = everything above 160Hz not claimed, vocals = mid 300-3400 slice
        other_m = ((freqs >= 160)).astype(float)[:, None] * 0.65
        vocal_m = ((freqs >= 300) & (freqs <= 3400)).astype(float)[:, None] * 0.35
        # normalise so masks sum to ~1 per bin
        total = bass_m + drum_m + other_m + vocal_m + 1e-9
        for name, m in [("bass", bass_m), ("drums", drum_m),
                        ("other", other_m), ("vocals", vocal_m)]:
            s = spec * (m/total)
            # ISTFT (overlap-add, no iteration — fast, good enough for lite)
            out = np.zeros(len(y)+win, dtype=np.float32)
            norm = np.zeros(len(y)+win, dtype=np.float32)
            for i in range(n_frames):
                frame = np.fft.irfft(s[:, i]) * window
                out[i*hop:i*hop+win] += frame
                norm[i*hop:i*hop+win] += window**2
            out = out[:len(y)] / np.maximum(norm[:len(y)], 1e-6)
            stems[name][:, ch] = out
    result = {}
    for stem, arr in stems.items():
        p = os.path.join(out_dir, stem + ".wav")
        wavfile.write(p, sr, np.clip(arr, -1, 1).astype(np.float32))
        # convert float32 -> int16 for DAW friendliness via ffmpeg
        p16 = os.path.join(out_dir, stem + "_16.wav")
        subprocess.run(["ffmpeg","-v","error","-y","-i",p,"-sample_fmt","s16",p16], check=True)
        os.replace(p16, p)
        result[stem] = p
    os.remove(tmp)
    return result

def separate(path, out_dir, prefer_demucs=True):
    if prefer_demucs and demucs_available():
        try:
            return separate_demucs(path, out_dir), "demucs-htdemucs"
        except Exception as e:
            print(f"Demucs failed ({e}), falling back to lite separation")
    return separate_lite(path, out_dir), "lite-band-split"

if __name__ == "__main__":
    import sys, json
    stems, method = separate(sys.argv[1], sys.argv[2])
    print(json.dumps({"method": method, "stems": stems}, indent=2))
