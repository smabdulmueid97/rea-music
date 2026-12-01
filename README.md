# ReverseEngineerMusic

**Live:** https://ReverseEngineerMusic.nemonit.com (also https://reverse-engineer-music.pages.dev)
**Status 2026-12-01:** finished v1 — site live with About / Contact / Privacy, ads slots built in but OFF (AdSense deferred, see below), Supabase `rem_jobs` + private buckets `rem_uploads` / `rem_outputs` live, engine verified on Princess (BPM 115, G# minor, 4 sections, melody + chords MIDI) and Amor de Mentira. GitHub publish is blocked until the repo is created + ticked in the Muse GitHub App — see "GitHub" below. LinkedIn post drafted for Wed 2 Dec 8am NY, do not post before the GitHub link works.

Turn any song into editable tracks. Upload a finished mix — get BPM, key, chords, separated stems, transcribed MIDI, and a DAW project you can open and edit.

Built for EDM, drift phonk, electronic and punk. 4/4, 120–150 BPM is the sweet spot.

Live: https://ReverseEngineerMusic.nemonit.com

## What it outputs

One bundle per song:

```
song.zip
├── song.dawproject   # Bitwig / Studio One / Cubase — flagship project file
├── song.rpp          # REAPER — free 60-day evaluation, separate tracks
├── stems/vocals.wav, drums.wav, bass.wav, other.wav
│                     # 44.1 kHz WAV, all start at bar 1, same BPM
├── song.mid          # Type-1 MIDI: melody + chords, with tempo map
├── project.json      # BPM, key, chords, structure, method, confidence
└── README.txt        # how to import in any DAW
```

**If you supply a studio file that already has separate tracks split up** (a `.dawproject`, `.rpp`, or a ZIP of stems), the tool does **not** re-separate it. It keeps your tracks as-is, analyses each one, and re-exports them as `.dawproject` + `.rpp` + stems + MIDI. That is the honest answer to "what if the tracks are already split" — re-separating them would only degrade them.

**Free-DAW note, honestly:** there is no single free studio file every DAW opens. `.dawproject` has no free native importer in 2026 (Bitwig / Studio One / Cubase are paid). REAPER's `.rpp` is the closest free-access project file, and stems + MIDI open in *every* DAW — Ableton, FL Studio, Logic, GarageBand, LMMS, Ardour, Cakewalk. So we ship all three: `.dawproject` + `.rpp` + stems/MIDI.

## How it works

```
mix -> tempo/beat -> stem separation -> per-track analysis
     -> chords / structure / transcription -> .dawproject + .rpp + MIDI + ZIP
```

| Step | Best (queued job) | Lite / instant (browser + local engine) |
|---|---|---|
| Stems | Demucs `htdemucs` — vocals / drums / bass / other | Spectral band split (bass <160 Hz, drums, vocals, other) |
| BPM / key | Beat This! (MIT, ~86% exact tempo) / Essentia KeyExtractor `bgate` for EDM | Onset autocorrelation + Krumhansl-Schmuckler chroma (this repo, no heavy deps) — librosa-style tempo is only ~37–42% exact, so always report BPM + half/double alternative |
| Melody / bass | Basic Pitch per stem (Apache-2.0) | Autocorrelation pitch track (this repo) |
| Chords | chordotomy (beat-aligned, ~0.95 majmin) | Chroma per bar (this repo) |
| Structure | allin1 (reuses Demucs stems) | Per-bar RMS, smoothed to 4+ bar sections (this repo) |
| Loudness | pyloudnorm + ffmpeg ebur128 (LUFS / true peak) | RMS / peak only (this repo) |

The lite engine in `engine/` runs with only numpy/scipy + ffmpeg, so it works anywhere. Demucs and Basic Pitch are used automatically when installed, and `project.json` always says which method was used.

## Run the engine locally

```bash
pip install numpy scipy
# optional, for best stems:
pip install demucs basic-pitch
python3 engine/build_project.py "your-song.mp3" --out out
# -> out/your-song.zip, .dawproject, .rpp, stems/, .mid, project.json
```

Tested 1 Dec 2026 on "Amor de Mentira" (90 s, phonk/EDM): BPM ~167 (double/half ambiguity noted — check 83.5 too), key D major, 4 stems, valid `.dawproject` (6 tracks), valid `.rpp`, valid MIDI. Stems are non-silent and distinct (bass RMS loudest, as expected for 808-driven phonk).

## Architecture — Cloudflare + Supabase

See `docs/ARCHITECTURE.md`. Short version, the honest one:

- **Cloudflare Pages** hosts the static frontend at `ReverseEngineerMusic.nemonit.com`. It cannot run Demucs — Workers give 10 ms CPU free, Demucs needs minutes.
- **Instant analysis runs in your browser** (Web Audio API, `web/app.js`) — BPM/key/chords in seconds, no upload.
- **Full jobs are queued in Supabase** (`supabase/schema.sql`: `rem_jobs` table, private `rem_uploads`/`rem_outputs` buckets, RLS, signed URLs, auto-delete after 7 days) and processed by a Python worker (Modal / Hugging Face free credit — see docs). The worker polls `jobs`, runs Demucs + Basic Pitch + this engine, uploads the bundle, marks the job done.
- **Supabase free limits that bite first:** 1 GB storage, 50 MB/file, project pauses after 7 days idle. A 3-min WAV stem bundle is ~60–100 MB, so the site offers separate downloads, not only one huge ZIP.

## Google Ads (AdSense) — inside the site

3 ad slots are built in: top leaderboard (under header), in-results (after analysis), bottom rectangle (before footer). They are **off by default** — the page shows quiet "Advertisement" placeholders until you activate them, so the site never breaks.

To activate:
1. In AdSense, add `ReverseEngineerMusic.nemonit.com` and get approved (the site must be live with real content + a privacy policy — both are now in `web/`).
2. Put your publisher ID in `web/ads-config.js` (`CLIENT_ID: "ca-pub-..."`), set `ENABLED: true`, and paste the 3 ad-unit slot IDs.
3. Replace `pub-XXXXXXXXXXXXXXXX` in `web/ads.txt` with your real ID.
4. Redeploy with `python3 deploy_pages.py` (fresh upload token first, see `docs/ARCHITECTURE.md`).

`web/privacy.html` already discloses Google AdSense cookies / personalised ads and opt-out links — AdSense requires that page.

## GitHub

Repo `smabdulmueid97/ReverseEngineerMusic` does not exist yet and the Muse GitHub App cannot create repos (403 "Resource not accessible by integration", same as Ghosty). Nevo must create an empty public repo with that name on github.com, tick it at https://github.com/apps/meta-muse-ai/installations/new, then say push again. Local git is ready (master, see log). A push-ready zip is at `~/workspace/your_files/reverse-engineer-music-source.zip`.

## Supabase setup

1. Create a Supabase project, run `supabase/schema.sql` in SQL Editor.
2. Private buckets `rem_uploads` and `rem_outputs` created 2026-12-01 (50 MB limit).
3. Add the Storage RLS policy in the schema comments.
4. Set the worker's service-role key only on the worker — never in the browser.

## Licence / copyright

MIT for this code. Demucs **code** is MIT, but Demucs **weights are research-use** (author caveat — confirm before commercial use); Demucs 4.1.0 lives at `adefossez/demucs`, `facebookresearch/demucs` is archived since Jan 2025. Essentia is AGPL-3.0 and its models are CC BY-NC — check before monetising. For a commercial-safe stack prefer Beat This! (MIT) + Basic Pitch (Apache-2.0) + librosa (ISC). `audio-separator` (v0.47.0, MIT) is the maintained wrapper if you want RoFormer/MDX as well as Demucs. Use only on audio you own or are licensed to study/remix. Uploads auto-delete after 7 days; originals are never shared.
