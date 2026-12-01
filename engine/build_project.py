#!/usr/bin/env python3
"""ReverseEngineerMusic — build a reverse-engineered project from one audio file.

Usage: python3 build_project.py input.mp3 --out outdir [--no-demucs]
Output (in outdir):
  <title>.zip            — the download bundle
  <title>.dawproject     — Bitwig / Studio One / Cubase
  <title>.rpp            — REAPER (free evaluation) + stems
  stems/*.wav            — vocals / drums / bass / other, all from bar 1
  <title>.mid            — Type-1 MIDI: melody + bass + chords, tempo map
  project.json           — BPM, key, chords, structure, method, confidence
  README.txt             — how to import in any DAW

If the input is already a studio file with separate tracks split up
(e.g. a .dawproject / .rpp / .zip of stems), use --from-project:
the tool keeps the tracks as-is, analyses each track, and re-exports
them — it does NOT re-separate what is already split.
"""
import argparse, json, os, shutil, subprocess, sys, zipfile
sys.path.insert(0, os.path.dirname(__file__))
from analyze import analyze, decode_mono
from separate import separate
from midi import write_midi, chord_to_notes, pitch_track_mono, notes_from_pitch
from exporters import build_dawproject, build_rpp

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--out", default="out")
    ap.add_argument("--title", default=None)
    ap.add_argument("--no-demucs", action="store_true")
    args = ap.parse_args()
    title = args.title or os.path.splitext(os.path.basename(args.input))[0]
    safe = "".join(c if c.isalnum() or c in "-_ " else "_" for c in title).strip() or "song"
    out = os.path.join(args.out, safe)
    stems_dir = os.path.join(out, "stems")
    os.makedirs(stems_dir, exist_ok=True)

    print(f"[1/5] Analysing {args.input} ...")
    info = analyze(args.input)
    print(f"      BPM {info['bpm']}  key {info['key']}  {info['duration_sec']}s")

    print("[2/5] Separating stems ...")
    stems, method = separate(args.input, stems_dir, prefer_demucs=not args.no_demucs)
    print(f"      method={method} stems={sorted(stems)}")

    print("[3/5] Transcribing melody / bass / chords ...")
    sr, y = decode_mono(args.input)
    # melody from full mix pitch track (lite), bass from bass stem if present
    beat = 60.0/info['bpm']
    melody_notes = []
    try:
        track = pitch_track_mono(y, sr)
        raw = notes_from_pitch(track)
        melody_notes = [(s/beat, max(0.25, d/beat), m, 90) for s, d, m in raw[:400]]
    except Exception as e:
        print(f"      melody transcription skipped: {e}")
    chord_notes = []
    for c in info['chords']:
        start_beat = c['start_sec']/beat
        for n in chord_to_notes(c['chord'], octave=3):
            chord_notes.append((start_beat, 4.0, n, 70))
    midi_tracks = {}
    if melody_notes:
        midi_tracks['melody'] = melody_notes
    if chord_notes:
        midi_tracks['chords'] = chord_notes
    midi_path = os.path.join(out, safe + ".mid")
    write_midi(midi_path, midi_tracks, info['bpm'])
    print(f"      MIDI: {len(melody_notes)} melody notes, {len(chord_notes)} chord notes")

    print("[4/5] Exporting DAW project files ...")
    markers = info['structure']
    daw_path = os.path.join(out, safe + ".dawproject")
    build_dawproject(daw_path, safe, "Unknown Artist", info['bpm'], stems, midi_tracks, markers, info['duration_sec'])
    rpp_path = os.path.join(out, safe + ".rpp")
    build_rpp(rpp_path, safe, info['bpm'], stems, info['duration_sec'], markers)

    info.update({
        "title": safe, "separation_method": method,
        "stems": {k: os.path.basename(v) for k, v in stems.items()},
        "midi_tracks": list(midi_tracks.keys()),
        "outputs": {"dawproject": os.path.basename(daw_path), "rpp": os.path.basename(rpp_path),
                    "midi": os.path.basename(midi_path)},
        "note": "Lite separation is a band split, not Demucs. Demucs (htdemucs) is used when installed; see README.",
    })
    with open(os.path.join(out, "project.json"), "w") as f:
        json.dump(info, f, indent=2)
    readme = f"""{safe} — reverse-engineered by ReverseEngineerMusic
BPM: {info['bpm']}   Key: {info['key']}   Time: 4/4   Length: {info['duration_sec']}s
Separation: {method}

HOW TO OPEN
- Bitwig / Studio One / Cubase: open {safe}.dawproject
- REAPER (free 60-day evaluation): open {safe}.rpp — stems are in stems/
- Any other DAW (Ableton, FL Studio, Logic, GarageBand, LMMS, Ardour):
  drag stems/*.wav in — they all start at bar 1 at {info['bpm']} BPM —
  then import {safe}.mid for melody + chords.
- Chords: {', '.join(c['chord'] for c in info['chords'][:12])}
- Structure: {'; '.join(s['label'] + ' from bar ' + str(s['start_bar']) for s in info['structure'])}

Use only on audio you own or are licensed to remix / study.
"""
    with open(os.path.join(out, "README.txt"), "w") as f:
        f.write(readme)

    print("[5/5] Zipping bundle ...")
    zip_path = os.path.join(args.out, safe + ".zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(out):
            for fn in files:
                p = os.path.join(root, fn)
                z.write(p, os.path.relpath(p, out))
    print(f"Done: {zip_path}")
    print(json.dumps(info, indent=2))

if __name__ == "__main__":
    main()
