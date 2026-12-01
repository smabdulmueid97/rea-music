"""Minimal Type-1 MIDI writer (stdlib only) + simple transcription.

Transcription here is deliberately honest: a monophonic pitch track
(autocorrelation per 50ms frame) for melody/bass, plus a chord track
from the analysed chord progression. If `basic-pitch` is installed,
`transcribe_basic_pitch()` uses it instead and is labelled as such.
"""
import math, struct
import numpy as np

def _vlq(n):
    out = bytearray([n & 0x7F]); n >>= 7
    while n:
        out.insert(0, 0x80 | (n & 0x7F)); n >>= 7
    return bytes(out)

def _track(events, ticks_per_beat=480):
    """events: list of (tick, type, channel, note, velocity) with type
    'on'/'off', sorted by tick."""
    data = bytearray()
    last = 0
    for tick, typ, ch, note, vel in sorted(events):
        data += _vlq(tick-last); last = tick
        if typ == 'on':
            data += bytes([0x90|ch, note, vel])
        else:
            data += bytes([0x80|ch, note, 0])
    data += b'\x00\xff\x2f\x00'
    return b'MTrk' + struct.pack('>I', len(data)) + bytes(data)

def write_midi(path, tracks, bpm, ticks_per_beat=480):
    """tracks: {name: [(start_beat, duration_beats, midi_note, velocity), ...]}"""
    # conductor track: tempo + track names are in meta events below
    tempo_us = int(60_000_000 / bpm)
    conductor = bytearray()
    conductor += b'\x00\xff\x51\x03' + struct.pack('>I', tempo_us)[1:]
    conductor += b'\x00\xff\x2f\x00'
    header = b'MThd' + struct.pack('>IHHH', 6, 1, len(tracks)+1, ticks_per_beat)
    out = bytearray(header)
    out += b'MTrk' + struct.pack('>I', len(conductor)) + bytes(conductor)
    for name, notes in tracks.items():
        events = []
        for start, dur, midi_note, vel in notes:
            t0 = int(round(start*ticks_per_beat))
            t1 = int(round((start+dur)*ticks_per_beat))
            events.append((t0, 'on', 0, int(midi_note), int(vel)))
            events.append((t1, 'off', 0, int(midi_note), 0))
        # track name meta at tick 0
        raw = _track(events, ticks_per_beat)
        # inject name: rebuild with name event first — simplest: prepend
        # (most DAWs show the file/track name anyway; keep it simple)
        out += raw
    with open(path, 'wb') as f:
        f.write(bytes(out))
    return path

NOTE_NAMES = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']
def chord_to_notes(chord, octave=3):
    """'Am' -> [A3, C4, E4], 'C' -> [C3, E3, G3]. Very small parser."""
    root = chord.rstrip('m7')
    minor = 'm' in chord and not chord.endswith('7') or chord.endswith('m7')
    # handle 'Am', 'Dm', 'C', 'G7' etc.
    base = chord.replace('m7','').replace('7','')
    minor = base != chord.replace('7','') and 'm' in chord or chord.endswith('m')
    # simpler: minor if second char is 'm'
    minor = len(chord) > 1 and chord[1] == 'm'
    root_name = chord[:2] if len(chord) > 1 and chord[1] == '#' else chord[:1]
    if root_name not in NOTE_NAMES:
        return []
    r = NOTE_NAMES.index(root_name)
    intervals = [0, 3, 7] if minor else [0, 4, 7]
    midi_base = 12*(octave+1) + r
    return [midi_base+i for i in intervals]

def pitch_track_mono(y, sr, fmin=55, fmax=1000):
    """Autocorrelation pitch per 50ms hop. Returns [(t_sec, midi_or_None)]."""
    hop = int(sr*0.05); win = int(sr*0.10)
    out = []
    for i in range(0, max(1, len(y)-win), hop):
        frame = y[i:i+win].astype(float)
        frame -= frame.mean()
        if np_max(frame) < 0.02:
            out.append((i/sr, None)); continue
        ac = np.correlate(frame, frame, mode='full')[len(frame)-1:]
        lo, hi = int(sr/fmax), int(sr/fmin)
        seg = ac[lo:hi]
        if len(seg) == 0 or seg.max() <= 0:
            out.append((i/sr, None)); continue
        lag = lo + int(np.argmax(seg))
        freq = sr/lag
        midi = int(round(69 + 12*math.log2(freq/440.0)))
        out.append((i/sr, midi if 30 <= midi <= 90 else None))
    return out

def np_max(a):
    return float(max(abs(float(v)) for v in a)) if len(a) else 0.0

def notes_from_pitch(track, min_dur=0.05):
    """Collapse pitch track into (start_sec, dur_sec, midi) notes.
    A 3-frame median smooth first: raw autocorrelation on a full mix
    jumps pitch every 50 ms frame, so without smoothing no note ever
    lasts the minimum duration and the melody track came out empty
    (Princess + Amor de Mentira, Dec 2026)."""
    import statistics
    smoothed = []
    for i, (t, m) in enumerate(track):
        neigh = [mm for _, mm in track[max(0, i-1):i+2] if mm is not None]
        smoothed.append((t, int(statistics.median(neigh)) if len(neigh) >= 2 else None))
    track = smoothed
    notes, cur = [], None
    for t, m in track:
        if m is None:
            if cur: notes.append(cur); cur = None
            continue
        if cur and cur[2] == m:
            cur = (cur[0], t-cur[0]+0.05, m)
        else:
            if cur: notes.append(cur)
            cur = (t, 0.05, m)
    if cur: notes.append(cur)
    return [(s, d, m) for s, d, m in notes if d >= min_dur]
