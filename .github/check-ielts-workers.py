"""Regression checks for model provisioning and simultaneous Aiden recovery plans."""
import json
import os
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / '雅思/学术阅读'
sys.path.insert(0, str(PROJECT / 'tools'))

import aiden_profile
import aiden_worker_capacity as capacity
from editions import lesson_ids


class RecordingWorkers(unittest.TestCase):
    def test_each_passage_with_a_phoneme_checker_installs_its_model(self):
        profile = Path(aiden_profile.__file__).read_bytes()
        terms = [term for term, files in aiden_profile.historical_checkers(profile).items()
                 if 'aiden_indus_names.py' in files]
        selector = ROOT / '.github/actions/ielts-phrase-listening/needs-phonemes.py'
        needs_phonemes = runpy.run_path(str(selector))['needs_phonemes']
        matched = set()
        for lesson in lesson_ids(range(13, 5, -1)):
            source = json.loads((PROJECT / '原稿' / (lesson + '.json')).read_bytes())
            text = '\n'.join(line for paragraph in source['paragraphs'] for line in paragraph).casefold()
            if any(term in text for term in terms):
                matched.add(lesson)
                self.assertTrue(needs_phonemes(lesson, ''), lesson)
                self.assertTrue(needs_phonemes('', str(source['book'])), lesson)
        self.assertTrue({'C7T4P1', 'C12T3P1'} <= matched)

    def test_an_earlier_single_lesson_plan_reserves_one_slot(self):
        earlier = dict(id=1, workflow=capacity.RECOVERY, status='in_progress', head_sha='earlier')
        jobs = [dict(name='select', status='in_progress', conclusion=None)]
        single = dict(lessons=['C7T4P1'])
        with (patch.dict(os.environ, GITHUB_RUN_ID='2', IELTS_REFILL='true'),
              patch.object(capacity, 'unfinished', return_value=[earlier]),
              patch.object(capacity, 'jobs_for', return_value=jobs),
              patch.object(capacity, 'recovery_request', return_value=single) as request):
            self.assertEqual(capacity.available_for_recovery(), (19, {'C7T4P1'}))
            request.return_value = dict(single, continue_edition=True)
            self.assertEqual(capacity.available_for_recovery(), (0, set()))


if __name__ == '__main__':
    unittest.main()
