-- ReverseEngineerMusic — Supabase schema (free tier)
-- Buckets: rem_uploads (private), rem_outputs (private) — created 2026-12-01 via Composio.
-- Storage buckets: rem_uploads (audio/*, 50 MB), rem_outputs (zip/wav, 50 MB) — both private.
-- Then run this SQL in SQL Editor. RLS: users see only their own jobs/files.

create table if not exists public.rem_jobs -- ReverseEngineerMusic jobs (rem_ prefix avoids collisions in the shared govtexam project) (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id),
  status text not null default 'queued' check (status in ('queued','processing','done','failed')),
  input_path text, output_path text,
  title text, bpm numeric, musical_key text,
  chords jsonb default '[]'::jsonb, stems jsonb default '[]'::jsonb,
  separation_method text, error text,
  created_at timestamptz default now(), updated_at timestamptz default now()
);
alter table public.rem_jobs enable row level security;
drop policy if exists "own rem jobs select" on public.rem_jobs;
create policy "own rem jobs select" on public.rem_jobs for select using (auth.uid() = user_id);
drop policy if exists "own rem jobs insert" on public.rem_jobs;
create policy "own rem jobs insert" on public.rem_jobs for insert with check (auth.uid() = user_id);
-- Worker uses the service-role key and bypasses RLS to update status/outputs.

-- Storage RLS (run after buckets exist):
-- create policy "own uploads" on storage.objects for all
--   using (bucket_id in ('rem_uploads','rem_outputs') and (storage.foldername(name))[1] = auth.uid()::text);
-- Signed URLs only: never store signed URLs in jobs; mint with
--   createSignedUrl(path, 3600) at download time. Auto-delete after 7 days
--   via a scheduled Edge Function / worker cleanup (1 GB free fills fast).
