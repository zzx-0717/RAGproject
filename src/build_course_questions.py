"""从可解析课件中抽取课件范围 QA 候选。

生成结果是“待人工核验的评测候选集”，不是真实学生错题，也不声称已经人工校对。
运行：
    .venv/Scripts/python src/build_course_questions.py
"""

from __future__ import annotations

import json
import re
from collections import defaultdict

from core import DATA, chunks, course_name, iter_material_files

OUT = DATA / "evaluation" / "course_qa.json"
TARGET_PER_COURSE = 10
MAX_ANSWER_CHARS = 260

GENERIC_TITLES = {
    "目录",
    "引言",
    "概述",
    "总结",
    "小结",
    "思考题",
    "习题",
    "作业",
    "第一章",
    "第二章",
    "第三章",
    "第四章",
    "第五章",
    "第六章",
    "第七章",
}

DEFINITION_RE = re.compile(
    r"([\u4e00-\u9fffA-Za-z0-9_+（）()\- ]{2,24}?)"
    r"(?:是指|是一种|是一个|是)([^。！？；]{4,140})"
)
FUNCTION_RE = re.compile(r"([\u4e00-\u9fffA-Za-z0-9_+（）()\- ]{2,24}?)(?:主要)?用于")
CLASSIFY_RE = re.compile(r"([\u4e00-\u9fffA-Za-z0-9_+（）()\- ]{2,24}?)(?:可以)?分为")


def first_sentence(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?<=[。！？])", text)
    return parts[0].strip() if parts else text


def clean_concept(value: str) -> str:
    value = value.strip(" ，,。：:；;的了在和与及或")
    value = re.sub(r"^(?:在|对于|关于|通过|利用|使用)", "", value)
    value = re.split(r"[，,；;]", value)[-1].strip()
    return value.strip(" ，,。：:；;")


def valid_concept(concept: str, title: str) -> bool:
    if not concept or len(concept) < 2 or len(concept) > 20:
        return False
    if concept in GENERIC_TITLES or title in GENERIC_TITLES:
        return False
    if re.fullmatch(r"[\d\.\s\-_]+", concept):
        return False
    if any(
        bad in concept
        for bad in (
            "我们",
            "他们",
            "这个",
            "那个",
            "这里",
            "因此",
            "所以",
            "以下",
            "哪个",
            "什么",
            "____",
            "邮箱",
            "电话",
            "QQ",
            "http",
            "该",
            "分别",
            "可以",
            "用于",
            "解决",
            "包括",
            "通过",
            "利用",
            "使得",
            "具有",
            "表示",
            "进行",
            "实现",
            "获得",
            "得到",
        )
    ):
        return False
    if re.search(r"第[一二三四五六七八九十\d]+[页章节]", concept):
        return False
    return True


def valid_answer(answer: str) -> bool:
    if len(answer) < 18 or len(answer) > 260:
        return False
    if any(bad in answer for bad in ("？", "?", "____", "邮箱", "电话", "QQ：", "http")):
        return False
    if re.search(r"1[3-9]\d{9}", answer):
        return False
    return True


def normalize_concept(concept: str) -> str:
    concept = clean_concept(concept)
    # “KITTI数据集 该数据集是用于……”只保留真正的主语。
    concept = re.split(r"(?:该|这|其)(?:数据集|模型|算法|方法|系统|过程|操作|参数|指标)?", concept)[
        0
    ]
    concept = re.sub(
        r"(?:的)?(?:经典定义|基本定义|定义|含义|作用|功能|用途|分别|主要|通常|一般)$",
        "",
        concept,
    )
    return concept.strip(" ，,。：:；;的")


def make_question(chunk) -> tuple[str, str, str, str] | None:
    sentence = first_sentence(chunk.text)
    if not valid_answer(sentence):
        return None

    clause = re.split(r"[，,；;]", sentence)[-1]
    match = DEFINITION_RE.search(clause)
    if match:
        concept = normalize_concept(match.group(1))
        if valid_concept(concept, chunk.title):
            return f"什么是{concept}？", "概念不清", sentence, concept

    match = CLASSIFY_RE.search(sentence)
    if match:
        concept = normalize_concept(match.group(1))
        if valid_concept(concept, chunk.title):
            return f"{concept}可以分为哪些类型？", "概念不清", sentence, concept

    match = FUNCTION_RE.search(sentence)
    if match:
        concept = normalize_concept(match.group(1))
        if valid_concept(concept, chunk.title):
            return f"{concept}主要用于解决什么问题？", "概念不清", sentence, concept

    return None


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    by_course: dict[str, list[dict]] = defaultdict(list)
    seen_questions: set[str] = set()
    seen_concepts: dict[str, set[str]] = defaultdict(set)

    for path in iter_material_files():
        course = course_name(path)
        for chunk in chunks(path):
            generated = make_question(chunk)
            if not generated:
                continue
            question, error_type, answer, concept = generated
            if question in seen_questions:
                continue
            if concept in seen_concepts[course]:
                continue
            seen_concepts[course].add(concept)
            seen_questions.add(question)

            by_course[course].append(
                {
                    "question": question,
                    "kind": error_type,
                    "question_type": "course_qa",
                    "tags": [concept],
                    "expected_sources": [chunk.source],
                    "expected_locations": [chunk.location],
                    "expected_titles": [chunk.title],
                    "expected_keywords": [concept],
                    "expected_answer": answer[:MAX_ANSWER_CHARS],
                    "difficulty": "基础",
                    "source_type": "课件原文规则抽取",
                    "generation_method": "deterministic_definition_or_function_template",
                    "verified": False,
                    "verification_note": "自动生成的候选评测题，提交报告前需人工核对答案、来源和问题表述。",
                }
            )

    selected = []
    for course in sorted(by_course):
        selected.extend(by_course[course][:TARGET_PER_COURSE])

    # 为了让题号稳定，按课程和来源排序。
    selected.sort(key=lambda x: (x["expected_sources"][0], x["question"]))
    for i, item in enumerate(selected, 1):
        item["id"] = f"COURSE-{i:03d}"
        item["course"] = item["expected_sources"][0].split("/", 1)[0]

    OUT.write_text(json.dumps(selected, ensure_ascii=False, indent=2), encoding="utf-8")

    counts = {course: len(items) for course, items in sorted(by_course.items())}
    print(f"生成候选 {len(selected)} 题：{counts}")
    print(f"输出文件：{OUT}")


if __name__ == "__main__":
    main()
