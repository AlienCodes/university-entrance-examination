"""Listen to the production AAC before spending a runner on 4K frames."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from aiden_boundaries import MasteredAudioErrors
from aiden_encoded_audio import check, sha
from aiden_profile import IDENTITY
from lesson import PID, PROJECT, presentation_frames, save


def encode_audio(mp3, timing, output):
    duration = f'{presentation_frames(timing) / 30:.3f}'
    subprocess.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-xerror', '-i', str(mp3),
                    '-map', '0:a:0', '-af', f'apad=whole_dur={duration}', '-t', duration,
                    '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', str(output)], check=True)


def record_failures(report, timing, failures):
    prior = json.loads(report.read_bytes()) if report.is_file() else dict(lesson=PID, narrator=IDENTITY, takes=[])
    if (prior['lesson'], prior['narrator']) != (PID, IDENTITY):
        raise ValueError('AAC recovery record belongs to a different lesson')
    sources = {row['flac_sha256']: row for row in prior['takes']}
    for failure in failures:
        phrases = timing['narration_review'][f'{PID}:{failure.sentence}']['phrases']
        positions = [failure.phrase]
        if failure.includes_previous and failure.phrase > 1:
            positions.append(failure.phrase - 1)
        for position in positions:
            phrase = phrases[position - 1]
            sources[phrase['sha256']] = dict(sentence=failure.sentence, phrase=position, text=phrase['text'],
                flac_sha256=phrase['sha256'], master_mp3_sha256=timing['phrase_audio_check']['sha256'],
                kind='pre-render-aac', issue=str(failure))
    tmp = report.with_suffix('.tmp')
    save(tmp, dict(lesson=PID, narrator=IDENTITY, takes=list(sources.values())))
    tmp.replace(report)


def main():
    work = Path(os.environ['IELTS_WORK'])
    preview = work/'native-aac-preview.json'
    if len(sys.argv) == 3 and sys.argv[1] == '--verify-mux':
        proof = json.loads(preview.read_bytes())
        saved = work/'native-prechecked.m4a'
        if proof['lesson'] != PID or sha(saved) != proof['sha256']:
            raise ValueError('The prechecked AAC has changed')
        def packets(file):
            return subprocess.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_packets',
                '-show_entries','packet=size,data_hash','-show_data_hash','sha256','-of','json',str(file)])
        def payload_list(file):
            return [(r['size'],r['data_hash']) for r in json.loads(packets(file))['packets']]
        checked = payload_list(saved)
        if not checked or payload_list(Path(sys.argv[2])) != checked:
            raise ValueError('The final film does not contain every prechecked AAC packet in order')
        proof['verified_mux_packets'] = len(checked)
        save(preview, proof)
        return 0
    timing = json.loads((PROJECT/'audio/timings.json').read_bytes())['cet4_male'][PID]
    mp3 = PROJECT/'audio'/timing['file']
    with tempfile.TemporaryDirectory(dir=work) as temp:
        aac = Path(temp)/'production.m4a'
        encode_audio(mp3, timing, aac)
        try:
            evidence = check(aac, timing, mp3, collect_failures=True)
        except MasteredAudioErrors as error:
            record_failures(work/'native-aac-retakes.json', timing, error.failures)
            print(error, flush=True)
            return 42
        aac.replace(work/'native-prechecked.m4a')
    save(preview, dict(lesson=PID, presentation_frames=presentation_frames(timing), **evidence))
    print(f"{PID}: {evidence['phrases']} AAC phrases checked before video encoding", flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
