"""Reuse a complete Aiden track after validating its current script and decoded audio."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

from aiden_profile import IDENTITY, PAUSE_POLICY, RejectedSource, audio_asset, confirm
from aiden_recovery_index import DIAGNOSIS, recording_source, recovery_runs
from lesson import LESSON, PID, PROJECT, ROOT
from release_assets import fetch, inventory


def input_signature(passage, reader, config):
    fields = [IDENTITY, PAUSE_POLICY, passage['sents'], reader.lexicon, reader.text, config]
    return hashlib.sha256(json.dumps(fields, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def reviewed_track(stage):
    if stage == 'ielts-academic-aiden-cache-13-6':
        track = PROJECT / '审校/Aiden/13-6/复验整篇录音' / (PID + '.zip')
        if track.is_file():
            return track
    return None


def eligible_legacy_names():
    # Earlier certified archives lack the runtime input signature. Rebuild their
    # exact artifact names from the authorized recovery runs and today's text.
    settings = json.loads((ROOT / '.github/ielts-aiden-batch.json').read_text())
    names = set()
    for run in recovery_runs(settings):
        if type(run) is not int or run < 1:
            continue
        info, _ = recording_source(os.environ['GITHUB_REPOSITORY'], run)
        if info['path'] == DIAGNOSIS:
            continue
        revision = info['head_sha']
        if subprocess.run(['git','cat-file','-e',revision+'^{commit}'],cwd=ROOT,capture_output=True).returncode:
            subprocess.run(['git','fetch','--quiet','--no-tags','--depth=1','--filter=blob:none','origin',revision],cwd=ROOT,check=True)
        # Preserve global pronunciation overrides and the exact mastering settings.
        for rel in ('tools/tts/pronunciations.json','六级/tools/读音修正.json','tools/tts/voices.json'):
            old=subprocess.check_output(['git','show',revision+':'+rel],cwd=ROOT)
            if old!=(ROOT/rel).read_bytes():
                break
        else:
            names.add(audio_asset(LESSON,source_revision=revision))
    return names


def read_archive(archive, destination, signature, legacy, passage, reader, config):
    import make_audio as cet
    from gaokao_tts import certificate_problems
    from aiden_boundaries import check_media
    with zipfile.ZipFile(archive) as z:
        records=json.loads(z.read('audio/timings.json'))
        if set(records)!={cet.VOICE} or set(records[cet.VOICE])!={PID}:
            raise ValueError('Different lesson or additional voices')
        timing=records[cet.VOICE][PID]
        confirm(timing)
        if timing.get('spoken_inputs_sha256')!=signature and not (
                not timing.get('spoken_inputs_sha256') and legacy):
            raise ValueError('Different source pronunciation settings')
        source=[(para,text) for para,rows in enumerate(passage['sents'],1) for text in rows]
        if timing.get('lesson')!=PID or [(s['para'],s['text']) for s in timing['sentences']]!=source:
            raise ValueError('Different printed sentences or paragraph sequence')
        for n,entry in enumerate(timing['sentences'],1):
            key=f'{PID}:{n}'
            read=reader.read_text(entry['text'],key)
            groups=cet.narration_phrases(read,key,config['clause_pause'])
            saved=[p['text'] for p in timing['narration_review'][key]['phrases']]
            if n!=entry['k'] or read!=entry['read'] or groups!=saved:
                raise ValueError(f'Current spoken text or phrase boundaries differ in sentence {n}')
        media=Path(timing['file'])
        if (media.parent.as_posix()!=cet.VOICE or media.suffix!='.mp3' or
                not media.name.startswith(PID+'_') or '\\' in media.name):
            raise ValueError('Unexpected track path')
        payload=[media.with_suffix(s) for s in ('.mp3','.loudness.json','.srt','.vtt')]
        for rel in payload:
            target=destination/rel
            target.parent.mkdir(parents=True,exist_ok=True)
            with z.open('audio/'+rel.as_posix()) as src,target.open('wb') as out:
                shutil.copyfileobj(src,out)
    errors=certificate_problems(timing,destination/media)
    if errors:
        raise ValueError(str(errors))
    timing['phrase_audio_check']=check_media(destination/media,timing)
    confirm(timing)
    return timing,payload


def recover_master(stage, passage, reader, config, target):
    batch=os.environ.get('IELTS_AIDEN_BATCH')
    if batch not in ('13-6','5-1') or stage!='ielts-academic-aiden-cache-'+batch:
        return None
    try:
        available=inventory(stage)
    except (OSError,subprocess.SubprocessError) as exc:
        print(f'{PID}: unable to read complete-audio inventory ({type(exc).__name__})',flush=True)
        available={}
    assets=[a for n,a in available.items()
            if re.fullmatch(re.escape(PID)+r'-aiden-[a-f0-9]{16}\.zip',n) and a.get('digest')]
    candidates=sorted(assets,key=lambda a:a['id'],reverse=True)
    local=reviewed_track(stage)
    if local is not None:
        # The reviewed whole track can contain replacements for returned sources
        # in older release assets. It goes through the same full audio checks.
        candidates.insert(0, {'name':local.name, 'path':local,
                              'digest':'sha256:'+hashlib.sha256(local.read_bytes()).hexdigest()})
    if not candidates:
        return None
    legacy=None
    signature=input_signature(passage,reader,config)
    for item in candidates:
        try:
            with tempfile.TemporaryDirectory(dir=os.environ['IELTS_WORK']) as temp:
                folder=Path(temp)
                archive=item['path'] if 'path' in item else fetch(item,folder)
                with zipfile.ZipFile(archive) as z:
                    prior=json.loads(z.read('audio/timings.json'))['cet4_male'][PID]
                if not prior.get('spoken_inputs_sha256') and 'path' not in item and legacy is None:
                    legacy=eligible_legacy_names()
                ready=folder/'checked'
                timing,payload=read_archive(archive,ready,signature,item['name'] in (legacy or ()),passage,reader,config)
                for rel in payload:
                    (target/rel).parent.mkdir(parents=True,exist_ok=True)
                    shutil.copyfile(ready/rel,target/rel)
                timing['spoken_inputs_sha256']=signature
                timing['recovered_master']={'asset':item['name'],'digest':item['digest']}
                print(f"{PID}: reused complete certified audio {item['name']} after checking every phrase",flush=True)
                return timing
        except (ValueError,KeyError,OSError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile) as exc:
            print(f"{PID}: prior audio {item['name']} unable to pass current checks: {str(exc)[:260]}",flush=True)
    return None


def stage_recording(stage, destination):
    """Classify available recordings so a picture edit only loads weights if it needs new speech."""
    if not (LESSON / '双语精读.tsv').is_file() or not (LESSON / '篇目信息.json').is_file():
        return 'missing'
    name = audio_asset(LESSON)
    if stage_reviewed(stage, name, destination):
        return 'current'
    assets = inventory(stage)
    item = assets.get(name)
    if not item or not item.get('digest'):
        previous = any(re.fullmatch(re.escape(PID) + r'-aiden-[a-f0-9]{16}\.zip', n) and a.get('digest')
                       for n, a in assets.items())
        return 'previous' if previous or reviewed_track(stage) else 'missing'
    return archive_status(fetch(item, destination))


def stage_reviewed(stage, name, destination):
    archive = reviewed_track(stage)
    if archive is None or not archive.with_suffix('.json').is_file():
        return False
    receipt = json.loads(archive.with_suffix('.json').read_bytes())
    if receipt.get('lesson') != PID or receipt.get('cache_asset') != name:
        return False
    with archive.open('rb') as source:
        if (archive.stat().st_size != receipt['bytes']
                or hashlib.file_digest(source, 'sha256').hexdigest() != receipt['archive_sha256']):
            raise ValueError(f'{PID}: the archived recording differs from its download receipt')
    with zipfile.ZipFile(archive) as z:
        timing = json.loads(z.read('audio/timings.json'))['cet4_male'][PID]
        try:
            confirm(timing)
        except RejectedSource:
            return False
        with z.open('audio/' + timing['file']) as source:
            actual = hashlib.file_digest(source, 'sha256').hexdigest()
        if (timing['lesson'] != PID or actual != timing['certificate']['mp3_sha256']
                or actual != timing['phrase_audio_check']['sha256'] or actual != receipt['mp3_sha256']
                or receipt['spoken_inputs_sha256'] != timing['spoken_inputs_sha256']
                or receipt['verified_aac_phrases'] != timing['phrase_audio_check']['phrases']
                or not receipt['verified_aac_phrases']):
            raise ValueError(f'{PID}: reviewed MP3 or AAC evidence differs from this lesson')
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination, delete=False) as copy:
        tmp = Path(copy.name)
    try:
        shutil.copyfile(archive, tmp)
        tmp.replace(destination / name)
    finally:
        tmp.unlink(missing_ok=True)
    return True


def archive_status(archive):
    with zipfile.ZipFile(archive) as saved:
        timing = json.loads(saved.read('audio/timings.json'))['cet4_male'][PID]
    try:
        confirm(timing)
    except RejectedSource:
        return 'previous'
    return 'current'


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('source', help='release tag to inspect or a downloaded recording archive')
    parser.add_argument('destination', type=Path, nargs='?', help='download directory when inspecting a release')
    parser.add_argument('--reviewed-only', action='store_true')
    args = parser.parse_args()
    if args.reviewed_only:
        if not args.destination:
            parser.error('--reviewed-only requires a destination')
        print('current' if stage_reviewed(args.source, audio_asset(LESSON), args.destination) else 'previous')
    else:
        print(stage_recording(args.source, args.destination) if args.destination else archive_status(args.source))
