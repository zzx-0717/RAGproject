import sys
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from learning import diagnose, evidence_exercises, schedule
from ui_records import cause_label


class FakeIndex:
    def search(self, query, mode='混合', course=None):
        return [{
            'chunk_id': 'other-1',
            'source': 'AI/课件.pptx',
            'title': 'BM25',
            'location': '幻灯片3',
            'text': 'BM25 根据词频、逆文档频率和文档长度进行打分。',
            'score': 0.9,
            'vector_score': 0.8,
        }]


class LearningBehaviorTests(unittest.TestCase):
    def test_diagnosis_waits_for_student_answer(self):
        cause, clues = diagnose({'q': 'BM25 是什么？'}, '', '')
        self.assertEqual(cause, '待确认')
        self.assertTrue(clues)

    def test_diagnosis_uses_explicit_clue(self):
        cause, _ = diagnose(
            {'q': '我把 Shuffle 当成 Map 结束前的清洗步骤。'},
            '我以为 Shuffle 只是清洗。',
            '',
        )
        self.assertEqual(cause, '概念理解错误')

    def test_legacy_cause_is_mapped(self):
        self.assertEqual(cause_label({'kind': '概念不清'}), '概念理解错误')
        self.assertEqual(cause_label({'cause': '计算失误'}), '计算失误')

    def test_evidence_exercise_uses_other_chunk(self):
        current = [{
            'chunk_id': 'hit-1',
            'source': 'AI/课件.pptx',
            'title': 'BM25',
            'location': '幻灯片2',
            'text': 'BM25 是关键词检索算法。',
        }]
        exercises = evidence_exercises(FakeIndex(), {
            'tags': ['BM25'],
            'hits': current,
        })
        self.assertEqual(len(exercises), 1)
        self.assertIn('____', exercises[0]['question'])
        self.assertIn('BM25', exercises[0]['solution'])
        self.assertTrue(exercises[0]['source'])

    def test_schedule_returns_priority_for_topic(self):
        record = {
            'q': 'BM25 是什么？',
            'tags': ['BM25'],
            'hits': [{'source': 'a.pptx'}],
            'difficulty': '中等',
            'created_at': datetime.now().isoformat(timespec='seconds'),
        }
        rows = schedule([record], [], set(), datetime.now())
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['topic'], 'BM25')
        self.assertGreaterEqual(rows[0]['priority'], 0)
        self.assertLessEqual(rows[0]['priority'], 1)


if __name__ == '__main__':
    unittest.main()
