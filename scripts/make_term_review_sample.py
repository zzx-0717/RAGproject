"""从术语候选表生成可人工校对的分层抽样表。

默认生成 120 条：80 条高置信、40 条中/低置信。
已存在人工评分文件时不覆盖。
"""
import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/term_candidates.csv'
OUTPUT = ROOT / 'data/term_review_sample.csv'

FIELDS = [
    'term', 'english', 'aliases', 'definition', 'frequency',
    'confidence', 'status', 'sources', 'reviewer', 'review_date',
    'decision', 'corrected_term', 'reason',
]


def main():
    if OUTPUT.exists():
        print(f'已存在：{OUTPUT}，不覆盖。')
        return 0

    with SOURCE.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    high = [r for r in rows if r.get('confidence') == 'high']
    other = [r for r in rows if r.get('confidence') != 'high']
    random.Random(20261227).shuffle(high)
    random.Random(20261227).shuffle(other)
    sample = high[:80] + other[:40]

    with OUTPUT.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for row in sample:
            item = {k: row.get(k, '') for k in FIELDS}
            item.update(reviewer='', review_date='', decision='', corrected_term='', reason='')
            writer.writerow(item)
    print(f'已生成 {len(sample)} 条术语校对样本：{OUTPUT}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
