"""按关键词在课件文本块中定位原文，供人工构建评测题。

用法：
    .venv/Scripts/python src/find_chunks.py 关键词1 关键词2
"""
from __future__ import annotations

import sys
from core import chunks, iter_material_files


def main() -> None:
    terms = sys.argv[1:] or ["死锁", "进程同步", "二分查找", "哈希表", "HDFS", "MapReduce"]
    hits = {term: 0 for term in terms}
    for path in iter_material_files():
        for chunk in chunks(path):
            matched = [term for term in terms if term in chunk.text]
            if not matched or any(hits[term] >= 1 for term in matched):
                continue
            for term in matched:
                hits[term] += 1
            print("\n" + "=" * 100)
            print(f"匹配: {','.join(matched)}")
            print(f"来源: {chunk.source} | {chunk.location} | {chunk.title}")
            print(chunk.text[:700].replace("\n", " "))
            if all(count >= 1 for count in hits.values()):
                return


if __name__ == "__main__":
    main()
