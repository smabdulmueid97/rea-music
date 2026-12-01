# Architecture — ReverseEngineerMusic

Research date: 1 Dec 2026. Sources in `docs/RESEARCH.md`.

## Why hybrid

Heavy audio separation cannot run in a Worker or Edge Function:

- Cloudflare Workers free: 10 ms CPU/request, 128 MB RAM. Demucs `htdemucs_ft` on a 3-min song needs 5–10 min CPU (8-core) / ~45 s GPU. 100–1000× over the limit.
- Supabase Edge Functions: 256 MB RAM, 2 s CPU/worker, 150 s wall clock. Same problem, plus no PyTorch / ffmpeg.

So the launch is hybrid:

```
Browser (Cloudflare Pages, ReverseEngineerMusic.nemonit.com)
 ├─ Instant: Web Audio API — BPM / key / chords / waveform, <5 s, no upload
 └─ Queued:  Supabase Auth -> upload to Storage/uploads/<uid>/<job>/
             -> INSERT jobs(queued) -> poll / Realtime jobs.status

Python worker (Modal $30/mo credit / HF ZeroGPU free, Docker:
torch + demucs + ffmpeg + basic-pitch + this engine)
  poll jobs FOR UPDATE SKIP LOCKED -> download signed URL
  -> Demucs stems -> Basic Pitch MIDI -> build_project.py
  -> upload bundle to Storage/outputs/<uid>/<job>/ -> UPDATE jobs(done)
  -> user downloads via signed URL (1 h)
```

## Supabase

- `jobs(id, user_id, status queued|processing|done|failed, input_path, output_path, bpm, musical_key, chords jsonb, stems jsonb, error, timestamps)` — RLS: own rows only; worker uses service role.
- Buckets `uploads` / `outputs`, both private. Path `<uid>/<job_id>/...` so RLS is trivial. Signed URLs only, never stored in DB.
- Retention: auto-delete after 7 days. Free tier is 1 GB storage / 50 MB per file — a full WAV bundle exceeds that, so offer separate downloads.

## Output

Primary bundle per song: `.dawproject` (Bitwig / Studio One / Cubase) + `.rpp` (REAPER) + WAV stems + Type-1 MIDI + `project.json` + `README.txt`. See README for the free-DAW honesty note: no free DAW natively imports `.dawproject` in 2026; stems + MIDI is the universal route.

## If tracks are already split

Do not re-separate. Keep tracks as-is, analyse each, re-export. Re-separating already-split tracks only degrades them.
