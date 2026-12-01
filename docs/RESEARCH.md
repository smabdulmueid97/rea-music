# Research notes — 1 Dec 2026

## Your tracks (from the attached zip)

6 MP3s, 90–178 s each: Princess, Fall Love, STRANGER, Øneheart - next to you, Amor de Mentira, XVERLXAD. Drift phonk / dark EDM / electronic — heavy 808 low end, cowbell-style leads, minor keys, 4/4. Measured with the lite engine (onset autocorrelation + chroma, so BPM/key are approximate and carry double/half ambiguity):

| Track | Dur | BPM~ | Key~ |
|---|---|---|---|
| Amor de Mentira | 90 s | 167 | D major |
| Fall Love | 141 s | 157 | D minor |
| Princess | 146 s | 115 | G# minor |
| STRANGER | 178 s | 60 (likely 120) | A minor |
| XVERLXAD | 144 s | 178 (likely 89 / 140-ish) | A# major |
| Øneheart - next to you | 124 s | 126 | D minor |

Take the BPMs as a starting point, not ground truth — verify against the DAW tempo when you import. Phonk sits 130–150 BPM in practice; the 60/167/178 readings are the classic octave errors of autocorrelation tempo.

## Stem separation

- **Demucs 4.1.0 (Jul 2026, `adefossez/demucs`; `facebookresearch/demucs` archived Jan 2025)** — `htdemucs` 4 stems (vocals/drums/bass/other, ~9.00 dB avg SDR on MUSDB18-HQ), `htdemucs_ft` bagged ~9.20 dB, `htdemucs_6s` adds guitar/piano (piano weak). Code MIT, **weights research-use caveat**. CPU 8-core: ~1.5× track length base, ~4× that for `_ft`; GPU ~30–45 s for 3 min.
- **RoFormer / MDX-Net** — Mel-Band RoFormer is best public vocals (~11–12 dB on MVSep, different benchmark — do not compare directly to MUSDB); MDX `mdx_extra_q` best for drums/bass. Use **`audio-separator` v0.47.0 (MIT)** as the maintained wrapper for MDX / RoFormer / Demucs together.
- **Spleeter (Deezer)** — legacy, 5.9 dB, ~100× realtime on GPU. Fast preview only.
- Pipeline that works: separate first, then transcribe *per stem*, then quantise to the beat grid. Drums are the weakest link in the whole pipeline — onset + band heuristic to a GM map is the honest MVP.

## Analysis / transcription

- BPM: **Beat This! (MIT, Acc1 0.86 / Acc2 0.94 on GiantSteps)** is the recommended primary — librosa `beat_track` is only ~37–42% exact and Essentia `RhythmExtractor2013` ~42%. Always report BPM + confidence + half/double alternative. In-browser: `web-audio-beat-detector` (MIT, best for 4/4 EDM).
- Key: Essentia `KeyExtractor` with `bgate` profile for EDM (~85% MIREX-weighted on GiantSteps+ vs ~55% for librosa/Krumhansl); report top-3 keys + strength + Camelot, not a single answer. Krumhansl-Schmuckler chroma is used in this repo's lite engine.
- Chords: **chordotomy** (beat-aligned, ~0.95 majmin) recommended; run on the `other` stem + mix, not the vocal stem. Chroma per bar + template matching is the lite fallback used here.
- Melody: Spotify **Basic Pitch** (Apache-2.0, ~79% note-F on guitar, ~52% on vocals, ~38% on dense piano) is the practical default; PESTO / SwiftF0 for monophonic F0. Bass: Basic Pitch + octave clamp. Piano: ByteDance piano transcription for dense material.
- Structure: **allin1** (reuses Demucs stems, labels intro/verse/chorus/bridge/break) recommended; per-bar RMS smoothed to 4+ bar sections is the lite fallback in this repo.
- Loudness: pyloudnorm (ITU-R BS.1770-4) + ffmpeg ebur128 for true peak — report integrated LUFS, true peak dBTP, LRA, per-stem LUFS. Do not normalise stems.

## DAWproject / RPP

- `.dawproject` v1.0 (Bitwig + PreSonus, 2023): ZIP with `project.xml` + `metadata.xml` + `audio/*.wav`. Native in Bitwig 5+, Studio One 6.5+ / Fender Studio Pro 8, Cubase/Nuendo 14. **Not** Logic, Ableton, FL Studio, Pro Tools, or any free DAW (Fender Studio free is export-only). Validate against `Project.xsd` / `MetaData.xsd`. Notes tracks must be `contentType="notes"` instrument tracks — Cubase drops plain MIDI-only tracks.
- `.RPP` (REAPER): plain text, easy to generate, REAPER is $60 after a full 60-day evaluation. Best free-access project file.
- LMMS `.mmp/.mmpz`: truly free, but pattern-based and weak for stem audio. Ardour session XML is too complex to hand-write. `.als` / `.flp` are proprietary — do not generate directly.
- Conclusion: ship `.dawproject` + `.rpp` + stems + MIDI, label each honestly.

## Cloudflare + Supabase limits (Dec 2026)

- Pages: free static hosting, unlimited bandwidth; Pages Functions = Workers (10 ms CPU free).
- Supabase free: 500 MB DB, 1 GB storage, 50 MB/file, pauses after 7 days idle, 50k MAU auth, Edge Functions 256 MB / 2 s CPU / 150 s wall.
- Worker hosts for Demucs: Modal ($30/mo credit, scale-to-zero, best for bursty GPU), HF Spaces ZeroGPU (free ~5 GPU-min/day), Replicate (pay-per-run), Fly.io/Railway (no free tier for new orgs in 2026).
- Licences: Demucs MIT, Essentia.js AGPL-3.0 + weights CC BY-NC-SA (non-commercial).
