"""Verify that a quick successful repair archives its selected FLAC before publishing the master."""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch
import zipfile


ROOT = Path(__file__).resolve().parents[3]
PROJECT = ROOT / '雅思/学术阅读'
sys.path.insert(0, str(PROJECT / 'tools'))
import aiden_checkpoint as checkpoint


def main():
    stage = 'ielts-academic-aiden-cache-13-6'
    workflow = 'AlienCodes/university-entrance-examination/' + checkpoint.REFILL + '@refs/heads/codex/ielts-academic-reading'
    fixtures = PROJECT / '审校/Aiden词内断音'
    slot = hashlib.sha256(b'one complete phrase').hexdigest()
    with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ, IELTS_AIDEN_BATCH='13-6', STAGING=stage, GITHUB_WORKFLOW_REF=workflow), patch.object(checkpoint, 'PID', 'C12T2P2'):
        work = Path(temporary)
        folder = work / 'aiden-takes'
        project = work / 'project'
        (project / 'audio').mkdir(parents=True)
        first, second = checkpoint.snapshot_names()
        remote = {}

        def write_timing(digest):
            entry = {'narration_review': {'sentence': {'phrases': [{'sha256': digest}]}}}
            (project / 'audio/timings.json').write_text(json.dumps({'cet4_male': {checkpoint.PID: entry}}))

        @lru_cache(maxsize=None)
        def inventory(tag):
            assert tag == stage
            return dict(remote)

        def upload(command, **kwargs):
            archive = Path(command[4])
            contents = archive.read_bytes()
            remote[archive.name] = {'id': len(remote) + 1, 'size': len(contents), 'digest': 'sha256:' + hashlib.sha256(contents).hexdigest()}
            (work / archive.name).write_bytes(contents)

        def metadata(raw):
            return {'sha256': hashlib.sha256(raw).hexdigest(), 'policy': checkpoint.PAUSE_POLICY, 'transcript': 'fixture', 'timed': [['fixture', 0]]}

        old = (fixtures / '旧版第3句停顿.flac').read_bytes()
        new = (fixtures / '修订版第3句停顿.flac').read_bytes()
        with zipfile.ZipFile(work / first, 'w') as original:
            original.writestr(f'aiden-takes/{slot}.json', json.dumps(metadata(old)))
            original.writestr(f'aiden-takes/{slot}.flac', old)
        archived = set()
        checkpoint.restore_archive(work / first, folder, archived_sources=archived)
        assert archived == {metadata(old)['sha256']}
        checkpoint.remember_archived(folder, archived)
        remote[first] = {'id': 1}
        with patch.object(checkpoint, 'PROJECT', project), patch.object(checkpoint, 'inventory', inventory), patch.object(subprocess, 'run', side_effect=upload) as transfer:
            write_timing(metadata(old)['sha256'])
            checkpoint.save_completed(folder)
            (folder / (slot + '.flac')).write_bytes(new)
            (folder / (slot + '.json')).write_text(json.dumps(metadata(new)))
            write_timing(metadata(new)['sha256'])
            checkpoint.PeriodicSnapshot(folder).after_sentence()
            transfer.assert_not_called()
            with patch.object(subprocess, 'run', side_effect=OSError('interrupted upload')):
                try:
                    checkpoint.save_completed(folder)
                except OSError:
                    pass
                else:
                    raise AssertionError('The finished master hid a failed source transfer')
            checkpoint.save_completed(folder)
            checkpoint.save_completed(folder)
            assert transfer.call_count == 1
            with zipfile.ZipFile(work / first) as previous, zipfile.ZipFile(work / second) as saved:
                assert previous.read(f'aiden-takes/{slot}.flac') == old
                assert saved.read(f'aiden-takes/{slot}.flac') == new
                assert json.loads(saved.read('snapshot.json'))['takes'][slot] == metadata(new)['sha256']
    print('Verified sub-ten-minute completion, interrupted upload, retry, deduplication and preservation of the previous FLAC.')


if __name__ == '__main__':
    main()
