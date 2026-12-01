// ReverseEngineerMusic — instant in-browser analysis (no upload).
// Web Audio API: decode -> onset envelope -> BPM (autocorrelation comb,
// 60-180 BPM, double 60-80 for 4/4 EDM/phonk) -> chroma -> key
// (Krumhansl-Schmuckler) -> per-bar chords. No dependencies.
const $ = s => document.querySelector(s);
const NOTES = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B'];
const MAJOR = [6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88];
const MINOR = [6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17];
let audioBuf = null, fileName = '';
$('#file').addEventListener('change', async e => {
  const f = e.target.files[0]; if (!f) return;
  fileName = f.name;
  $('#fileinfo').textContent = `${f.name} — ${(f.size/1048576).toFixed(1)} MB`;
  const ctx = new (window.AudioContext||window.webkitAudioContext)();
  audioBuf = await ctx.decodeAudioData(await f.arrayBuffer());
  $('#analyseBtn').disabled = false;
  $('#queueBtn').disabled = false;
});
$('#analyseBtn').addEventListener('click', () => {
  if (!audioBuf) return;
  const ch = audioBuf.getChannelData(0), sr = audioBuf.sampleRate;
  const bpm = estimateBPM(ch, sr), key = estimateKey(ch, sr);
  const chords = chordsPerBar(ch, sr, bpm);
  const out = {file: fileName, duration_sec: +audioBuf.duration.toFixed(1), bpm, key,
    time_signature: '4/4', chords: chords.slice(0, 12),
    note: 'Instant browser analysis. Full stems + MIDI + .dawproject need the queued job.'};
  $('#results').innerHTML = `<p><strong>${fileName}</strong></p><p>BPM <strong>${bpm}</strong> · Key <strong>${key}</strong> · ${audioBuf.duration.toFixed(0)}s · 4/4</p><p>Chords: ${chords.slice(0,8).map(c=>c.chord).join(' — ')}</p>`;
  const pre = $('#analysis'); pre.hidden = false; pre.textContent = JSON.stringify(out, null, 2);
});
function estimateBPM(y, sr){
  // downsample to ~11025 for speed, spectral-flux onset, autocorr comb
  const hop=512, win=2048, ds=2, n=Math.floor(y.length/ds);
  const flux=[]; let prev=new Float32Array(win/2+1);
  for(let i=0;i+win<n;i+=hop){
    const mag=new Float32Array(win/2+1);
    for(let k=0;k<win/2+1;k++){let re=0,im=0;for(let j=0;j<win;j+=4){const s=y[(i+j)*ds]||0;re+=s*Math.cos(2*Math.PI*k*j/win);im-=s*Math.sin(2*Math.PI*k*j/win);}mag[k]=Math.hypot(re,im);}
    let f=0; for(let k=0;k<mag.length;k++) f+=Math.max(0,mag[k]-prev[k]); prev=mag; flux.push(f);
  }
  const fps=sr/ds/hop, ac=new Array(Math.floor(fps*1.1)).fill(0);
  for(let lag=0;lag<ac.length;lag++){let s=0;for(let i=0;i<flux.length-lag;i++)s+=flux[i]*flux[i+lag];ac[lag]=s;}
  let best=120,bs=-1;
  for(let bpm=60;bpm<=180;bpm+=0.5){const lag=Math.round(60/bpm*fps);let s=0;for(let k=1;k<=4;k++)s+=(ac[Math.min(lag*k,ac.length-1)]||0)/k;if(s>bs){bs=s;best=bpm;}}
  return best<80?best*2:Math.round(best*10)/10;
}
function chroma(y,sr,off=0,len=y.length){
  const c=new Array(12).fill(0), win=4096;
  for(let i=off;i+win<Math.min(len,off+sr*30);i+=2048){
    for(let k=0;k<win;k++){/* FFT-free chroma via Goertzel on 12 pitch classes is too slow here;
      use a coarse DFT over 55-1000Hz bins */ }
    break;
  }
  // Coarse chroma: FFT per frame using Analyser-like DFT (kept simple for launch)
  const N=4096, re=new Float32Array(N/2), im=new Float32Array(N/2);
  for(let i=0;i+Math.min(N,len-off);i+=2048){
    for(let b=0;b<N/2;b++){let r=0,im2=0;for(let j=0;j<N;j+=8){const s=y[off+i+j]||0;r+=s*Math.cos(2*Math.PI*b*j/N);im2-=s*Math.sin(2*Math.PI*b*j/N);}const f=b*sr/N;if(f>=55&&f<=1000){const m=Math.hypot(r,im2);const pc=Math.round(69+12*Math.log2(f/440))%12;c[(pc+12)%12]+=m;}}
  }
  const s=c.reduce((a,b)=>a+b,0)||1; return c.map(v=>v/s);
}
function estimateKey(y,sr){
  const ch=chroma(y,sr); let best='C major',bs=-1;
  const corr=(a,b)=>{const ma=a.reduce((x,y)=>x+y,0)/12,mb=b.reduce((x,y)=>x+y,0)/12;let n=0,da=0,db=0;for(let i=0;i<12;i++){n+=(a[i]-ma)*(b[i]-mb);da+=(a[i]-ma)**2;db+=(b[i]-mb)**2;}return n/Math.sqrt(da*db||1);};
  for(let s=0;s<12;s++){
    const maj=MAJOR.map((_,i)=>MAJOR[(i-s+12)%12]), min=MINOR.map((_,i)=>MINOR[(i-s+12)%12]);
    const cm=corr(ch,maj), cn=corr(ch,min);
    if(cm>bs){bs=cm;best=NOTES[s]+' major';} if(cn>bs){bs=cn;best=NOTES[s]+' minor';}
  }
  return best;
}
function chordsPerBar(y,sr,bpm){
  const bar=60/bpm*4, out=[], T={'maj':[1,0,0,0,1,0,0,1,0,0,0,0],'min':[1,0,0,1,0,0,0,1,0,0,0,0]};
  for(let b=0;b<Math.floor(y.length/sr/bar);b++){
    const ch=chroma(y,sr,Math.floor(b*bar*sr),Math.floor((b+1)*bar*sr));
    let best='N.C.',bs=-1;
    for(let r=0;r<12;r++)for(const [k,t] of Object.entries(T)){const tt=t.map((_,i)=>t[(i-r+12)%12]);const s=ch.reduce((a,v,i)=>a+v*tt[i],0);if(s>bs){bs=s;best=NOTES[r]+(k==='min'?'m':'');}}
    out.push({bar:b+1,chord:best});
  }
  return out.filter((c,i,a)=>i===0||c.chord!==a[i-1].chord);
}
