from copy import deepcopy
import unittest
from unittest.mock import patch

import 定稿核对 as review


class ReassessmentTests(unittest.TestCase):
    def setUp(self):
        self.row, self.peer, self.words = review.review('9-1-1')

    def test_eight_is_a_publishable_judgement(self):
        paper = deepcopy(self.peer)
        paper['criteria'][0]['band'] = 8
        paper['reassessment']['after'][0] = 8
        with patch.object(review, 'review', return_value=(self.row, paper, self.words)):
            published = review.inventory(['9-1-1'])[0]
        self.assertEqual(published['current_bands'][0], 8)

    def test_unreported_edit_cannot_pass_as_the_published_previous_edition(self):
        paper = deepcopy(self.peer)
        paper['reassessment']['changes'][0]['before_en'] += ' Another sentence.'
        with self.assertRaisesRegex(ValueError, 'from the previous edition'):
            review.verify_reassessment(self.row, paper)

    def test_quote_from_another_essay_is_rejected(self):
        paper = deepcopy(self.peer)
        paper['reassessment']['excerpts'] = ['The city built two new stations.']
        with self.assertRaisesRegex(ValueError, 'outside its English passage'):
            review.verify_reassessment(self.row, paper)

    def test_stale_translation_in_change_record_is_rejected(self):
        paper = deepcopy(self.peer)
        paper['reassessment']['changes'][0]['after_zh'] = ['海滩本身被标为游泳区。']
        with self.assertRaisesRegex(ValueError, 'revised translation differs'):
            review.verify_reassessment(self.row, paper)


if __name__ == '__main__':
    unittest.main()
