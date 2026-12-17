// rea-music — instant in-browser analysis + real upload to Supabase.
// Instant analysis: decode -> time-domain onset envelope -> BPM
// (autocorrelation comb, 60-180 BPM, double 60-80 for 4/4 EDM/phonk)
// -> Goertzel chroma -> key (Krumhansl-Schmuckler) -> per-bar chords.
// No dependencies. The earlier version hung here: chroma() had a loop
// whose condition never became false, and BPM used a full DFT per frame.
// Upload: the Queue button creates a row in rea_jobs and uploads the file
// to the rea_uploads bucket, then polls the job status.
const $ = s => document.querySelector(s);
const NOTES = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B'];
const MAJOR = [6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88];
const MINOR = [6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17];
let audioBuf = null, fileName = '', fileObj = null;

$('#file').addEventListener('change', async e => {
  const f = e.target.files[0]; if (!f) return;
  fileObj = f; fileName = f.name;
  $('#fileinfo').textContent = `${f.name} — ${(f.size/1048576).toFixed(1)} MB — decoding…`;
  try {
    const ctx = new (window.AudioContext||window.webkitAudioContext)();
    audioBuf = await ctx.decodeAudioData(await f.arrayBuffer());
    $('#fileinfo').textContent = `${f.name} — ${(f.size/1048576).toFixed(1)} MB — ready`;
    $('#analyseBtn').disabled = false;
    $('#queueBtn').disabled = false;
  } catch (err) {
    $('#fileinfo').textContent = `Could not decode ${f.name}. Try MP3, WAV or FLAC.`;
    audioBuf = null;
  }
});
$('#analyseBtn').addEventListener('click', () => {
  if (!audioBuf) { $('#results').innerHTML = '<p>Pick an audio file first.</p>'; return; }
  const ch = audioBuf.getChannelData(0), sr = audioBuf.sampleRate;
  const bpm = estimateBPM(ch, sr), key = estimateKey(ch, sr);
  const chords = chordsPerBar(ch, sr, bpm);
  const out = {file: fileName, duration_sec: +audioBuf.duration.toFixed(1), bpm, key: key.best, key_top3: key.top3,
    time_signature: '4/4', chords: chords.slice(0, 12),
    note: 'Instant browser analysis. Full stems + MIDI + .dawproject need the queued job.'};
  $('#results').innerHTML = `<p><strong>${fileName}</strong></p><p>BPM <strong>${bpm}</strong> · Key <strong>${key.best}</strong> <span class="muted">(also possible: ${key.top3.slice(1).join(', ')})</span> · ${audioBuf.duration.toFixed(0)}s · 4/4</p><p>Chords: ${chords.slice(0,8).map(c=>c.chord).join(' — ')}</p>`;
  const pre = $('#analysis'); pre.hidden = false; pre.textContent = JSON.stringify(out, null, 2);
});

function estimateBPM(y, sr){
  // Time-domain onset envelope: RMS per 512-sample hop, positive diff.
  const hop = 512, env = [];
  for (let i = 0; i + hop < y.length; i += hop) {
    let s = 0; for (let j = 0; j < hop; j += 4) { const v = y[i+j] || 0; s += v*v; }
    env.push(Math.sqrt(s / (hop/4)));
  }
  const flux = [0];
  for (let i = 1; i < env.length; i++) flux.push(Math.max(0, env[i] - env[i-1]));
  const fps = sr / hop, ac = new Array(Math.floor(fps*1.1)).fill(0);
  for (let lag = 0; lag < ac.length; lag++) { let s = 0; for (let i = 0; i + lag < flux.length; i++) s += flux[i]*flux[i+lag]; ac[lag] = s; }
  let best = 120, bs = -1;
  for (let bpm = 60; bpm <= 180; bpm += 0.5) {
    const lag = Math.round(60/bpm*fps); let s = 0;
    for (let k = 1; k <= 4; k++) s += (ac[Math.min(lag*k, ac.length-1)] || 0)/k;
    if (s > bs) { bs = s; best = bpm; }
  }
  return best < 80 ? best*2 : Math.round(best*10)/10;
}
function goertzelMag(samples, freq, sr){
  // Single-frequency magnitude (Goertzel), no FFT needed.
  const n = samples.length, k = 2*Math.PI*freq/sr, cw = Math.cos(k), coeff = 2*cw;
  let s1 = 0, s2 = 0;
  for (let i = 0; i < n; i++) { const s = samples[i] + coeff*s1 - s2; s2 = s1; s1 = s; }
  return Math.hypot(s1 - s2*cw, s2*Math.sin(k));
}
function chroma(y, sr, off = 0, len = y.length){
  // Goertzel over MIDI 36..84, summed into 12 pitch classes.
  const c = new Array(12).fill(0), win = 2048, end = Math.min(len, off + sr*30);
  for (let i = off; i + win < end; i += 1024) {
    const frame = y.slice(i, i + win);
    for (let m = 36; m <= 84; m++) {
      const f = 440 * Math.pow(2, (m - 69)/12);
      c[((m % 12) + 12) % 12] += goertzelMag(frame, f, sr);
    }
  }
  const s = c.reduce((a,b) => a+b, 0) || 1; return c.map(v => v/s);
}
function estimateKey(y, sr){
  // Returns {best, top3} — key detection is ambiguous (relative major/minor
  // scores are often within 0.05), so show the top 3 instead of one answer.
  const ch = chroma(y, sr);
  const corr = (a,b) => { const ma = a.reduce((x,y)=>x+y,0)/12, mb = b.reduce((x,y)=>x+y,0)/12; let n=0,da=0,db=0; for (let i=0;i<12;i++){ n+=(a[i]-ma)*(b[i]-mb); da+=(a[i]-ma)**2; db+=(b[i]-mb)**2; } return n/Math.sqrt(da*db||1); };
  const scores = [];
  for (let s = 0; s < 12; s++) {
    const maj = MAJOR.map((_,i)=>MAJOR[(i-s+12)%12]), min = MINOR.map((_,i)=>MINOR[(i-s+12)%12]);
    scores.push([NOTES[s]+' major', corr(ch, maj)], [NOTES[s]+' minor', corr(ch, min)]);
  }
  scores.sort((a,b) => b[1] - a[1]);
  return {best: scores[0][0], top3: scores.slice(0, 3).map(x => x[0])};
}
function chordsPerBar(y, sr, bpm){
  const bar = 60/bpm*4, out = [], T = {'maj':[1,0,0,0,1,0,0,1,0,0,0,0],'min':[1,0,0,1,0,0,0,1,0,0,0,0]};
  for (let b = 0; b < Math.floor(y.length/sr/bar); b++) {
    const ch = chroma(y, sr, Math.floor(b*bar*sr), Math.floor((b+1)*bar*sr));
    let best = 'N.C.', bs = -1;
    for (let r = 0; r < 12; r++) for (const [k,t] of Object.entries(T)) {
      const tt = t.map((_,i)=>t[(i-r+12)%12]); const s = ch.reduce((a,v,i)=>a+v*tt[i],0);
      if (s > bs) { bs = s; best = NOTES[r]+(k==='min'?'m':''); }
    }
    out.push({bar:b+1, chord:best});
  }
  return out.filter((c,i,a)=>i===0||c.chord!==a[i-1].chord);
}

// ---- Real upload: Supabase Storage + rea_jobs row, then poll status ----
async function sb(path, opts = {}) {
  const cfg = window.REA_SUPABASE;
  const res = await fetch(cfg.URL + path, {
    ...opts,
    headers: {
      'apikey': cfg.ANON_KEY,
      'Authorization': 'Bearer ' + cfg.ANON_KEY,
      ...(opts.headers || {})
    }
  });
  return res;
}
$('#queueBtn').addEventListener('click', async () => {
  const statusEl = $('#jobstatus');
  if (!fileObj) { if (statusEl) statusEl.textContent = 'Pick an audio file first.'; return; }
  if (fileObj.size > 50*1024*1024) { if (statusEl) statusEl.textContent = 'File is over the 50 MB limit.'; return; }
  const cfg = window.REA_SUPABASE;
  const btn = $('#queueBtn'); btn.disabled = true;
  if (statusEl) statusEl.textContent = 'Uploading…';
  try {
    // 1. Create the job row, get its id.
    const create = await sb('/rest/v1/' + cfg.JOBS_TABLE, {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'Prefer': 'return=representation'},
      body: JSON.stringify({status: 'queued', title: fileName})
    });
    if (!create.ok) throw new Error('Could not create job (HTTP ' + create.status + ')');
    const job = (await create.json())[0];
    const path = job.id + '/' + encodeURIComponent(fileName);
    // 2. Upload the file into the job's folder.
    const up = await sb('/storage/v1/object/' + cfg.UPLOADS_BUCKET + '/' + path, {
      method: 'POST', headers: {'Content-Type': fileObj.type || 'application/octet-stream'}, body: fileObj
    });
    if (!up.ok) throw new Error('Upload failed (HTTP ' + up.status + ')');
    // 3. Point the job at its file.
    await sb('/rest/v1/' + cfg.JOBS_TABLE + '?id=eq.' + job.id, {
      method: 'PATCH', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({input_path: cfg.UPLOADS_BUCKET + '/' + path})
    });
    if (statusEl) statusEl.innerHTML = `Uploaded. Job <strong>${job.id.slice(0,8)}</strong> is queued — stems + DAW project are processed by the worker. This page will update when it is done.`;
    // 4. Poll the job status (worker sets done/failed; stop after 10 min).
    const t0 = Date.now();
    const timer = setInterval(async () => {
      if (Date.now() - t0 > 10*60*1000) { clearInterval(timer); return; }
      const r = await sb('/rest/v1/' + cfg.JOBS_TABLE + '?id=eq.' + job.id + '&select=status,output_path,error');
      if (!r.ok) return;
      const rows = await r.json(); if (!rows.length) return;
      const j = rows[0];
      if (j.status === 'done' && statusEl) { clearInterval(timer); statusEl.innerHTML = `Done! Download: <strong>${j.output_path || 'see your job'}</strong>`; }
      else if (j.status === 'failed' && statusEl) { clearInterval(timer); statusEl.textContent = 'Job failed: ' + (j.error || 'unknown error'); }
      else if (statusEl) statusEl.textContent = 'Job ' + job.id.slice(0,8) + ' — ' + j.status + '…';
    }, 10000);
  } catch (err) {
    if (statusEl) statusEl.textContent = 'Upload failed: ' + err.message + ' — try again, or use instant analysis above.';
    btn.disabled = false;
  }
});
