"""从最新评测明细生成人工复核分配表。

默认不覆盖已填写的评分表；确认要重建时加 --force。
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = ROOT / 'docs/evaluation_summary.json'
OUTPUT = ROOT / 'data/human_review_assignments.csv'

FIELDS = [
    '题号', '问题', '期望类型', '期望来源', '期望关键词',
    '实际类型', '命中片段数', '首条来源', '评审人', '复核日期',
    '检索相关性1-5', '回答正确性1-5', '引用支撑1-5', '归因合理性1-5',
    '建议可用性1-5', '拒答合理性1-5', '总分1-5', '问题记录', '是否需要修改',
]


def source_name(hit):
    return Path(str(hit.get('source', ''))).name or '无'


def main():
    if OUTPUT.exists() and '--force' not in sys.argv:
        print(f'已存在：{OUTPUT}。如确认重建，请运行：python scripts/make_review_assignment.py --force')
        return 0

    summary = json.loads(SUMMARY.read_text('utf-8-sig'))
    details = summary['modes']['混合']['details']
    with OUTPUT.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for item in details:
            expected = item.get('expected', {})
            result = item.get('result', {})
            hits = result.get('hits', [])
            writer.writerow({
                '题号': item.get('id'),
                '问题': expected.get('q', ''),
                '期望类型': expected.get('kind', ''),
                '期望来源': '；'.join(
                    str(x) for x in (expected.get('expected_sources') or [expected.get('source', '')]) if x
                ),
                '期望关键词': '；'.join(str(x) for x in (expected.get('expected_keywords') or []) if x),
                '实际类型': result.get('kind', ''),
                '命中片段数': len(hits),
                '首条来源': source_name(hits[0]) if hits else '',
                '评审人': '',
                '复核日期': '',
                '检索相关性1-5': '',
                '回答正确性1-5': '',
                '引用支撑1-5': '',
                '归因合理性1-5': '',
                '建议可用性1-5': '',
                '拒答合理性1-5': '',
                '总分1-5': '',
                '问题记录': '',
                '是否需要修改': '',
            })
    print(f'已生成 {len(details)} 条复核分配：{OUTPUT}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
