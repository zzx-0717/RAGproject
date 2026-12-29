"""从 data/raw 重建文本块、FAISS 索引和 chunks.json。

课件或分块规则变化后运行：
    .venv\\Scripts\\python scripts\\build_index.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from core import Index, chunks, iter_material_files


def main():
    files = list(iter_material_files())
    if not files:
        raise SystemExit('data/raw 下没有可解析课件。')
    rows = [row for path in files for row in chunks(path)]
    if not rows:
        raise SystemExit('课件存在，但没有解析出文本块。')
    index = Index(rows, save=True)
    print(f'资料 {len(files)} 份，文本块 {len(rows)} 个，索引维度 {index.index.d}。')


if __name__ == '__main__':
    main()
