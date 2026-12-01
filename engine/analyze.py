"""ReverseEngineerMusic — analysis engine (stdlib + numpy/scipy only).

No librosa / torch required for the lite path, so it runs anywhere ffmpeg
is present. Demucs / Basic Pitch are used when installed, otherwise the
lite fallbacks below are used and labelled as such in project.json.

Pipeline: decode -> mono 22050Hz -> onset envelope -> BPM (comb)
-> chroma -> key (Krumhansl-Schmuckler) -> per-bar chords
-> energy structure (intro / verse / drop / outro by RMS per 4 bars)
"""
import math, os, subprocess
import numpy as np
from scipy.io import wavfile

MAJOR = np.array([6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88])
MINOR = np.array([6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17])
NOTES = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']
CHORD_TEMPLATES = {
    'maj': np.array([1,0,0,0,1,0,0,1,0,0,0,0], dtype=float),
    'min': np.array([1,0,0,1,0,0,0,1,0,0,0,0], dtype=float),
    '7':   np.array([1,0,0,0,1,0,0,1,0,0,1,0], dtype=float),
    'min7':np.array([1,0,0,1,0,0,0,1,0,0,1,0], dtype=float),
}

def decode_mono(path, sr=22050):
    wav = path + f".{sr}.wav"
    if not os.path.exists(wav):
        subprocess.run(["ffmpeg","-v","error","-y","-i",path,"-ac","1","-ar",str(sr),wav], check=True)
    rate, data = wavfile.read(wav)
    y = data.astype(np.float32)
    if y.dtype == np.int16:
        y = y / 32768.0
    else:
        m = np.max(np.abs(y)) or 1.0
        y = y / m if m > 1.5 else y
    return rate, y

def _stft_mag(y, win=2048, hop=512):
    n = 1 + max(0, (len(y)-win)//hop)
    window = np.hanning(win)
    out = np.empty((win//2+1, n), dtype=np.float32)
    for i in range(n):
        out[:, i] = np.abs(np.fft.rfft(y[i*hop:i*hop+win]*window))
    return out

def estimate_bpm(y, sr):
    mag = _stft_mag(y)
    flux = np.maximum(0, np.diff(mag, axis=1)).sum(axis=0).astype(float)
    flux -= flux.mean()
    fps = sr/512
    ac = np.correlate(flux, flux, mode='full')[len(flux)-1:]
    ac[:int(fps*0.30)] = 0
    ac[int(fps*1.05):] = 0
    best, best_score = 120.0, -1
    for bpm in np.arange(60, 181, 0.5):
        lag = int(round((60/bpm)*fps))
        score = sum(ac[min(lag*k, len(ac)-1)]/k for k in range(1,5) if lag*k < len(ac))
        if score > best_score:
            best, best_score = bpm, score
    # Prefer the 120-150 phonk/EDM range when the double is close:
    # if best is ~60-75, the true tempo is usually 2x for 4/4 EDM/phonk.
    if best < 80:
        best *= 2
    return float(best)

def _chroma(y, sr, win=4096, hop=2048):
    chroma = np.zeros(12)
    window = np.hanning(win)
    for i in range(0, max(1, len(y)-win), hop):
        mag = np.abs(np.fft.rfft(y[i:i+win]*window))
        freqs = np.fft.rfftfreq(win, 1/sr)
        for idx, f in enumerate(freqs):
            if 55 <= f <= 1000 and mag[idx] > 0:
                pc = int(round(69 + 12*math.log2(f/440.0))) % 12
                chroma[pc] += mag[idx]
    return chroma / (chroma.sum() or 1)

def estimate_key(y, sr):
    chroma = _chroma(y, sr)
    best = ("C major", 0.0)
    for shift in range(12):
        maj = np.roll(MAJOR, shift); mino = np.roll(MINOR, shift)
        cmaj = float(np.corrcoef(chroma, maj/maj.sum())[0,1])
        cmin = float(np.corrcoef(chroma, mino/mino.sum())[0,1])
        if cmaj > best[1]:
            best = (f"{NOTES[shift]} major", cmaj)
        if cmin > best[1]:
            best = (f"{NOTES[shift]} minor", cmin)
    return best[0], round(float(best[1]), 3)

def chords_per_bar(y, sr, bpm):
    """One chord per bar (4 beats), chroma template matching."""
    beat = 60.0/bpm
    bar = beat*4
    out = []
    n_bars = int(len(y)/sr/bar)
    for b in range(n_bars):
        seg = y[int(b*bar*sr):int((b+1)*bar*sr)]
        if len(seg) < sr//2:
            continue
        ch = _chroma(seg, sr)
        best, score = "N.C.", -1
        for root in range(12):
            for kind, tpl in CHORD_TEMPLATES.items():
                t = np.roll(tpl, root)
                s = float(np.dot(ch, t)/(np.linalg.norm(t)+1e-9))
                if s > score:
                    score, best = s, f"{NOTES[root]}{'m' if kind.startswith('min') else ''}{'7' if '7' in kind else ''}"
        out.append({"bar": b+1, "start_sec": round(b*bar,2), "chord": best})
    # collapse repeats
    collapsed = []
    for c in out:
        if not collapsed or collapsed[-1]["chord"] != c["chord"]:
            collapsed.append(c)
    return collapsed

def structure(y, sr, bpm):
    beat = 60.0/bpm; bar = beat*4
    n_bars = int(len(y)/sr/bar)
    rms = []
    for b in range(n_bars):
        seg = y[int(b*bar*sr):int((b+1)*bar*sr)]
        rms.append(float(np.sqrt(np.mean(seg**2))) if len(seg) else 0)
    if not rms:
        return []
    med = float(np.median(rms))
    sections, cur = [], None
    for b, v in enumerate(rms):
        label = "Drop / High energy" if v > med*1.15 else ("Intro / Low energy" if v < med*0.75 else "Verse / Build")
        if cur is None or cur["label"] != label:
            cur = {"label": label, "start_bar": b+1, "start_sec": round(b*bar,2)}
            sections.append(cur)
        cur["end_bar"] = b+1
    # Smooth: merge sections shorter than 4 bars into the previous section.
    # Without this, per-bar RMS noise makes a section change every bar.
    merged = []
    for s in sections:
        length = s["end_bar"] - s["start_bar"] + 1
        if merged and length < 4:
            merged[-1]["end_bar"] = s["end_bar"]
        else:
            merged.append(dict(s))
    # Merge adjacent sections with the same label (left over after smoothing).
    final = []
    for s in merged:
        if final and final[-1]["label"] == s["label"]:
            final[-1]["end_bar"] = s["end_bar"]
        else:
            final.append(s)
    return final

def analyze(path):
    sr, y = decode_mono(path)
    dur = len(y)/sr
    bpm = estimate_bpm(y, sr)
    key, conf = estimate_key(y, sr)
    return {
        "file": os.path.basename(path),
        "duration_sec": round(float(dur), 2),
        "bpm": round(bpm, 1),
        "key": key,
        "key_confidence": conf,
        "time_signature": "4/4",
        "loudness_rms": round(float(np.sqrt(np.mean(y**2))), 3),
        "peak": round(float(np.max(np.abs(y))), 3),
        "chords": chords_per_bar(y, sr, bpm),
        "structure": structure(y, sr, bpm),
    }

if __name__ == "__main__":
    import json, sys
    print(json.dumps(analyze(sys.argv[1]), indent=2))
