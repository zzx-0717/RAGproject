import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from core import exact_answer_supported, review, term_key_in_query
from ui_records import normalize_history_record


class FakeIndex:
    def __init__(self, hits=None):
        self.hits = hits or []

    def search(self, query, mode='混合', course=None):
        return self.hits


class CoreBehaviorTests(unittest.TestCase):
    def test_english_abbreviation_uses_word_boundary(self):
        self.assertTrue(term_key_in_query('bm25', 'bm25 是一种检索算法'))
        self.assertFalse(term_key_in_query('m2', 'bm25 是一种检索算法'))

    def test_exact_time_answer_requires_value(self):
        self.assertTrue(exact_answer_supported(
            '考试时间是几点？',
            [{'text': '考试时间为周三 10:00。'}],
        ))
        self.assertFalse(exact_answer_supported(
            '考试时间是几点？',
            [{'text': '考试安排以通知为准。'}],
        ))

    def test_missing_material_has_no_review_actions(self):
        result = review(FakeIndex(), '光合作用的原理是什么？', '混合')
        self.assertEqual(result['kind'], '资料缺失')
        self.assertEqual(result['hits'], [])
        self.assertEqual(result['tip'], '')
        self.assertEqual(result['test'], '')

    def test_old_history_tuple_and_bad_tags_are_normalized(self):
        record = {
            'q': 'BM25 是什么？',
            'kind': '概念不清',
            'tags': ['幻灯片3', 'BM25'],
            'hits': [('课件.pptx', 'BM25', 'BM25 是关键词检索算法。')],
        }
        normalized = normalize_history_record(record)
        self.assertIn('BM25', normalized['tags'])
        self.assertNotIn('幻灯片3', normalized['tags'])
        self.assertEqual(normalized['hits'][0]['source'], '课件.pptx')


if __name__ == '__main__':
    unittest.main()
