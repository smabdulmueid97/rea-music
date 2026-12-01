"""Exporters: .dawproject (flagship) + .RPP (free-access) + bundle ZIP.

.dawproject: ZIP with project.xml + metadata.xml + audio/*.wav
  — validated shape per bitwig/dawproject v1.0 example. Audio clips are
  nested (arrangement clip -> inner clip -> Warps/Audio/File), times in
  beats, Audio duration in seconds. Notes tracks use contentType="notes"
  with empty <Devices/> so the user picks their own synth.
.RPP: plain-text REAPER project, stems referenced by relative path,
  tempo + markers. REAPER opens it natively; 60-day full evaluation.
"""
import os, zipfile, json
import xml.etree.ElementTree as ET
from xml.dom import minidom

def _pretty(elem):
    return minidom.parseString(ET.tostring(elem, encoding='utf-8')).toprettyxml(indent='  ')

def build_dawproject(out_path, title, artist, bpm, stems, midi_notes, markers, duration_sec):
    """stems: {name: wav_path}, midi_notes: {track: [(start_beat, dur_beat, midi, vel)]}"""
    import itertools
    ids = itertools.count()
    def nid():
        return f"id{next(ids)}"
    proj = ET.Element('Project', {'version': '1.0'})
    ET.SubElement(proj, 'Application', {'name': 'ReverseEngineerMusic', 'version': '1.0'})
    transport = ET.SubElement(proj, 'Transport')
    ET.SubElement(transport, 'Tempo', {'max': '666.0', 'min': '20.0', 'unit': 'bpm',
                                       'value': str(bpm), 'id': nid(), 'name': 'Tempo'})
    ET.SubElement(transport, 'TimeSignature', {'denominator': '4', 'numerator': '4', 'id': nid()})
    # markers
    if markers:
        mk = ET.SubElement(transport, 'Markers', {'id': nid()})
        for m in markers:
            ET.SubElement(mk, 'Marker', {'time': str(m.get('start_sec', 0)), 'name': m.get('label', '')})
    struct = ET.SubElement(proj, 'Structure')
    master_id = nid()
    track_ids = {}
    # audio stem tracks
    colours = {'vocals': '#eab543', 'drums': '#b53bba', 'bass': '#3ba7ff', 'other': '#a2eabf'}
    for name in stems:
        tid = nid(); track_ids[name] = tid
        tr = ET.SubElement(struct, 'Track', {'contentType': 'audio', 'loaded': 'true', 'id': tid,
                                             'name': name.capitalize(), 'color': colours.get(name, '#cccccc')})
        ch = ET.SubElement(tr, 'Channel', {'audioChannels': '2', 'destination': master_id,
                                           'role': 'regular', 'solo': 'false', 'id': nid()})
        ET.SubElement(ch, 'Devices')
        ET.SubElement(ch, 'Volume', {'max': '2.0', 'min': '0.0', 'unit': 'linear', 'value': '0.8', 'id': nid(), 'name': 'Volume'})
        ET.SubElement(ch, 'Pan', {'max': '1.0', 'min': '0.0', 'unit': 'normalized', 'value': '0.5', 'id': nid(), 'name': 'Pan'})
        ET.SubElement(ch, 'Mute', {'value': 'false', 'id': nid(), 'name': 'Mute'})
    # notes tracks
    for name in midi_notes:
        tid = nid(); track_ids['midi:'+name] = tid
        tr = ET.SubElement(struct, 'Track', {'contentType': 'notes', 'loaded': 'true', 'id': tid,
                                             'name': name.capitalize() + ' (MIDI)', 'color': '#ff7a59'})
        ch = ET.SubElement(tr, 'Channel', {'audioChannels': '2', 'destination': master_id,
                                           'role': 'regular', 'solo': 'false', 'id': nid()})
        ET.SubElement(ch, 'Devices')
        ET.SubElement(ch, 'Volume', {'max': '2.0', 'min': '0.0', 'unit': 'linear', 'value': '0.8', 'id': nid(), 'name': 'Volume'})
        ET.SubElement(ch, 'Pan', {'max': '1.0', 'min': '0.0', 'unit': 'normalized', 'value': '0.5', 'id': nid(), 'name': 'Pan'})
        ET.SubElement(ch, 'Mute', {'value': 'false', 'id': nid(), 'name': 'Mute'})
    # master
    tr = ET.SubElement(struct, 'Track', {'contentType': 'audio notes', 'loaded': 'true', 'id': nid(), 'name': 'Master'})
    ch = ET.SubElement(tr, 'Channel', {'audioChannels': '2', 'role': 'master', 'solo': 'false', 'id': master_id})
    ET.SubElement(ch, 'Volume', {'max': '2.0', 'min': '0.0', 'unit': 'linear', 'value': '1.0', 'id': nid(), 'name': 'Volume'})
    ET.SubElement(ch, 'Pan', {'max': '1.0', 'min': '0.0', 'unit': 'normalized', 'value': '0.5', 'id': nid(), 'name': 'Pan'})
    ET.SubElement(ch, 'Mute', {'value': 'false', 'id': nid(), 'name': 'Mute'})
    # arrangement
    arr = ET.SubElement(proj, 'Arrangement', {'id': nid()})
    lanes = ET.SubElement(arr, 'Lanes', {'timeUnit': 'beats', 'id': nid()})
    beats_total = max(4.0, duration_sec * bpm / 60.0)
    for name, wav in stems.items():
        lane = ET.SubElement(lanes, 'Lanes', {'track': track_ids[name], 'id': nid()})
        clips = ET.SubElement(lane, 'Clips', {'id': nid()})
        clip = ET.SubElement(clips, 'Clip', {'time': '0.0', 'duration': str(round(beats_total, 3)),
                                             'playStart': '0.0', 'name': os.path.basename(wav)})
        inner = ET.SubElement(clip, 'Clips', {'id': nid()})
        ic = ET.SubElement(inner, 'Clip', {'time': '0.0', 'duration': str(round(beats_total, 3)),
                                           'contentTimeUnit': 'beats', 'playStart': '0.0'})
        warps = ET.SubElement(ic, 'Warps', {'contentTimeUnit': 'seconds', 'timeUnit': 'beats', 'id': nid()})
        audio = ET.SubElement(warps, 'Audio', {'algorithm': 'stretch', 'channels': '2',
                                               'duration': str(round(duration_sec, 3)), 'sampleRate': '44100', 'id': nid()})
        ET.SubElement(audio, 'File', {'path': f"audio/{os.path.basename(wav)}"})
        ET.SubElement(warps, 'Warp', {'time': '0.0', 'contentTime': '0.0'})
        ET.SubElement(warps, 'Warp', {'time': str(round(beats_total, 3)), 'contentTime': str(round(duration_sec, 3))})
    for name, notes in midi_notes.items():
        lane = ET.SubElement(lanes, 'Lanes', {'track': track_ids['midi:'+name], 'id': nid()})
        clips = ET.SubElement(lane, 'Clips', {'id': nid()})
        clip = ET.SubElement(clips, 'Clip', {'time': '0.0', 'duration': str(round(beats_total, 3)), 'playStart': '0.0'})
        n_el = ET.SubElement(clip, 'Notes', {'id': nid()})
        for start, dur, midi_note, vel in notes:
            ET.SubElement(n_el, 'Note', {'time': str(round(start, 3)), 'duration': str(round(dur, 3)),
                                         'channel': '0', 'key': str(int(midi_note)),
                                         'vel': str(round(vel/127.0, 3)), 'rel': '0.8'})
    ET.SubElement(proj, 'Scenes')
    meta = ET.Element('MetaData')
    for tag, val in [('Title', title), ('Artist', artist), ('Genre', 'EDM / Phonk'),
                     ('Comment', 'Reverse-engineered by ReverseEngineerMusic — stems + transcribed MIDI')]:
        e = ET.SubElement(meta, tag); e.text = val
    with zipfile.ZipFile(out_path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('project.xml', _pretty(proj))
        z.writestr('metadata.xml', _pretty(meta))
        for wav in stems.values():
            z.write(wav, f"audio/{os.path.basename(wav)}")
    return out_path

def build_rpp(out_path, title, bpm, stems, duration_sec, markers):
    lines = ['<REAPER_PROJECT 0.1 "7.0" 1234567890', '  <NOTES', '    ReverseEngineerMusic — reverse-engineered project', '  >']
    lines.append(f'  TEMPO {bpm} 4 4')
    lines.append('  PLAYRATE 1 0 0.25 4')
    for m in markers or []:
        lines.append(f'  MARKER {m.get("start_sec",0)} "{m.get("label","")}" 0')
    for name, wav in stems.items():
        lines.append('  <TRACK')
        lines.append(f'    NAME {name}')
        lines.append('    <ITEM')
        lines.append('      POSITION 0')
        lines.append(f'      LENGTH {duration_sec}')
        lines.append(f'      NAME {os.path.basename(wav)}')
        lines.append('      <SOURCE WAVE')
        lines.append(f'        FILE "audio/{os.path.basename(wav)}"')
        lines.append('      >')
        lines.append('    >')
        lines.append('  >')
    lines.append('>')
    with open(out_path, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    return out_path
