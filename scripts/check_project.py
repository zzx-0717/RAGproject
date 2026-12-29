"""提交前自动检查：文件、评测结果、报告数字、密钥特征和语法。

运行：
    .venv\\Scripts\\python scripts\\check_project.py
"""
import compileall
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ERRORS = []
WARNINGS = []


def require(path, message=None):
    if not path.exists():
        ERRORS.append(message or f'缺少文件：{path.relative_to(ROOT)}')


def main():
    required = [
        ROOT / 'src/app.py',
        ROOT / 'src/core.py',
        ROOT / 'src/learning.py',
        ROOT / 'src/evaluate.py',
        ROOT / 'data/raw',
        ROOT / 'data/term_dictionary.json',
        ROOT / 'docs/evaluation_summary.json',
        ROOT / 'README.md',
    ]
    for path in required:
        require(path)

    summary_path = ROOT / 'docs/evaluation_summary.json'
    if summary_path.exists():
        summary = json.loads(summary_path.read_text('utf-8-sig'))
        if summary.get('count') != 58:
            ERRORS.append(f"评测题数不是 58：{summary.get('count')}")
        mixed = summary.get('modes', {}).get('混合', {})
        refusal = mixed.get('refusal', {})
        if refusal.get('correct') != 7 or refusal.get('total') != 7:
            ERRORS.append('混合模式资料缺失拒答不是 7/7，需人工确认是否改了评测口径。')
        top4 = mixed.get('source_top4', {})
        if top4.get('rate') is not None and top4['rate'] < 0.85:
            WARNINGS.append(f"混合模式前四条来源命中率低于 85%：{top4.get('rate'):.1%}")

    secret_pattern = re.compile(r'sk-[A-Za-z0-9]{20,}')
    for folder in ('src', 'docs', 'scripts', 'tests'):
        base = ROOT / folder
        if not base.exists():
            continue
        for path in base.rglob('*'):
            if not path.is_file() or path.suffix not in {'.py', '.md', '.json', '.txt', '.csv'}:
                continue
            try:
                content = path.read_text('utf-8', errors='ignore')
            except OSError:
                continue
            if secret_pattern.search(content):
                ERRORS.append(f'发现疑似 API Key：{path.relative_to(ROOT)}，请立即轮换并删除。')

    if not compileall.compile_dir(str(ROOT / 'src'), quiet=1, maxlevels=10):
        ERRORS.append('src 语法编译失败。')
    if not compileall.compile_dir(str(ROOT / 'tests'), quiet=1, maxlevels=10):
        ERRORS.append('tests 语法编译失败。')

    for warning in WARNINGS:
        print('WARNING:', warning)
    for error in ERRORS:
        print('ERROR:', error)
    if ERRORS:
        print(f'检查未通过：{len(ERRORS)} 个错误，{len(WARNINGS)} 个警告。')
        return 1
    print(f'自动检查通过：{len(WARNINGS)} 个警告。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
