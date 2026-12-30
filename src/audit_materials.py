"""扫描课件目录并生成资料解析审计表。

用法：
    .venv/Scripts/python src/audit_materials.py

输出：
    data/material_audit.csv
    docs/material_audit_summary.json
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from core import RAW, chunks, pages

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DOCS = ROOT / "docs"
AUDIT_CSV = DATA / "material_audit.csv"
SUMMARY_JSON = DOCS / "material_audit_summary.json"

SUPPORTED = {".pdf", ".pptx", ".docx", ".txt", ".md"}


def course_of(path: Path) -> str:
    try:
        rel = path.relative_to(RAW)
        return rel.parts[0] if len(rel.parts) > 1 else "根目录"
    except ValueError:
        return "未分类"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def count_pages(path: Path) -> tuple[int, str]:
    try:
        count = 0
        for _title, body in pages(path):
            if body and body.strip():
                count += 1
        return count, ""
    except Exception as exc:
        return 0, f"{type(exc).__name__}: {exc}"


def count_chunks(path: Path) -> tuple[int, int, str]:
    try:
        rows = list(chunks(path))
        chars = sum(len(text) for _source, _title, text in rows)
        return len(rows), chars, ""
    except Exception as exc:
        return 0, 0, f"{type(exc).__name__}: {exc}"


def main() -> None:
    DATA.mkdir(exist_ok=True)
    DOCS.mkdir(exist_ok=True)

    files = sorted(
        p
        for p in RAW.rglob("*")
        if p.is_file() and p.suffix.lower() in SUPPORTED and not p.name.startswith("~$")
    )

    records = []
    hash_groups: dict[str, list[str]] = defaultdict(list)

    for idx, path in enumerate(files, 1):
        size = path.stat().st_size
        digest = sha256_file(path) if size <= 100 * 1024 * 1024 else ""
        if digest:
            hash_groups[digest].append(str(path.relative_to(RAW)))

        page_count, page_error = count_pages(path)
        chunk_count, char_count, chunk_error = count_chunks(path)
        error = page_error or chunk_error

        records.append(
            {
                "file_id": f"M{idx:03d}",
                "course": course_of(path),
                "relative_path": str(path.relative_to(RAW)),
                "file_name": path.name,
                "extension": path.suffix.lower().lstrip("."),
                "size_mb": round(size / 1024 / 1024, 3),
                "text_pages": page_count,
                "text_chunks": chunk_count,
                "text_chars": char_count,
                "status": "解析失败" if error else ("无文本" if chunk_count == 0 else "可解析"),
                "error": error,
                "sha256": digest,
            }
        )

    duplicate_paths = {p for paths in hash_groups.values() if len(paths) > 1 for p in paths}
    for row in records:
        row["duplicate"] = "是" if row["relative_path"] in duplicate_paths else "否"

    fields = [
        "file_id",
        "course",
        "relative_path",
        "file_name",
        "extension",
        "size_mb",
        "text_pages",
        "text_chunks",
        "text_chars",
        "status",
        "duplicate",
        "error",
        "sha256",
    ]
    with AUDIT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)

    by_course = defaultdict(
        lambda: {
            "files": 0,
            "parsed": 0,
            "failed": 0,
            "empty": 0,
            "chunks": 0,
            "chars": 0,
            "size_mb": 0.0,
        }
    )
    for row in records:
        c = by_course[row["course"]]
        c["files"] += 1
        c["size_mb"] += row["size_mb"]
        c["chunks"] += row["text_chunks"]
        c["chars"] += row["text_chars"]
        if row["status"] == "可解析":
            c["parsed"] += 1
        elif row["status"] == "无文本":
            c["empty"] += 1
        else:
            c["failed"] += 1
    for value in by_course.values():
        value["size_mb"] = round(value["size_mb"], 2)

    status_counter = Counter(r["status"] for r in records)
    duplicate_groups = [paths for paths in hash_groups.values() if len(paths) > 1]

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "raw_directory": str(RAW),
        "total_files": len(records),
        "total_size_mb": round(sum(r["size_mb"] for r in records), 2),
        "total_chunks": sum(r["text_chunks"] for r in records),
        "total_text_chars": sum(r["text_chars"] for r in records),
        "status": dict(status_counter),
        "duplicate_file_groups": len(duplicate_groups),
        "duplicate_files": len(duplicate_paths),
        "by_course": dict(sorted(by_course.items())),
        "duplicates": duplicate_groups,
        "failed_or_empty": [
            {k: r[k] for k in ("relative_path", "status", "error")}
            for r in records
            if r["status"] != "可解析"
        ],
    }

    SUMMARY_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\n审计表已写入：{AUDIT_CSV}")


if __name__ == "__main__":
    main()
