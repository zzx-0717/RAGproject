"""仅用于界面展示，不改变检索结果。"""

from difflib import SequenceMatcher
from pathlib import PurePosixPath
import re
from core import is_location_title, term_key_in_query, norm, match_terms, is_technical_term


def course_label(value):
    return re.sub(r"^\d+_", "", str(value or "未分类"))


LEGACY_CAUSE_MAP = {
    "概念不清": "概念理解错误",
    "流程混淆": "步骤缺失/逻辑跳步",
    "计算或操作失误": "计算失误",
    "记忆不牢": "知识遗忘",
}


def cause_label(record):
    """优先显示结构化诊断；旧记录把题面类型映射到新分类。"""
    cause = record.get("cause")
    if cause and cause != "待确认":
        return str(cause)
    kind = record.get("kind") or ""
    return LEGACY_CAUSE_MAP.get(kind, str(cause or kind or "待确认"))


def course_of(h):
    parts = str(h.get("source") or "").replace("\\", "/").split("/")
    return course_label(
        h.get("course") or (parts[0] if len(parts) > 1 and not parts[0].endswith(":") else "未分类")
    )


def filename(h):
    return PurePosixPath(str(h.get("source") or "").replace("\\", "/")).name or "文件待补充"


def position(h):
    loc = h.get("location") or ""
    return (
        loc
        if is_location_title(loc) or re.search(r"页|幻灯片", loc)
        else h.get("title")
        or (loc if loc != PurePosixPath(filename(h)).stem else "")
        or "位置待补充"
    )


def citation(h):
    return " / ".join([course_of(h), filename(h), position(h)])


def source_for_tag(record, tag):
    """先在正文中定位，未匹配时退到首条。"""
    hits = record.get("hits") or []
    for field in ("text", "title"):
        for h in hits:
            if tag and term_key_in_query(norm(tag), norm(h.get(field) or "")):
                return citation(h)
    return (
        "参考来源信息不完整 · " + citation(hits[0])
        if hits
        else "暂无直接来源，请补充课件或核对原文"
    )


def normalize_history_record(record):
    """将旧列表转成只读展示副本，不回写历史。"""
    r = dict(record)
    r["hits"] = [
        dict(h) if isinstance(h, dict) else dict(zip(("source", "title", "text"), h))
        for h in record.get("hits") or []
        if isinstance(h, dict) or isinstance(h, (tuple, list)) and len(h) >= 3
    ]
    for k in ("q", "answer", "tip", "test", "reason", "kind"):
        r[k] = str(r.get(k) or "暂无记录")
    if r.get("rate") is None and r.get("mastery") == 0.5:
        r["mastery"] = None
    r["term_cards"] = r.get("term_cards") or []
    tags = []
    for t in r.get("tags") or []:
        t = str(t).strip()
        if not t or is_location_title(t):
            continue
        if re.fullmatch(r"(第\s*)?[\d一二三四五六七八九十.]+[章节页]?|幻灯片\s*\d+", t):
            continue
        if not is_technical_term(t, None, min_frequency=0):
            continue
        tags.append(t)
    if not tags:
        tags = [m.get("canonical") or m.get("term") for m in match_terms(r["q"])]
        tags = [t for t in tags if is_technical_term(t, None, min_frequency=0)]
    r["tags"] = list(dict.fromkeys(filter(None, tags)))
    return r


def grouped_sources(hits):
    """同一位置只合并高度重叠的片段，保留编号与全文。"""
    groups = []
    for i, h in enumerate(hits, 1):
        text = "".join((h.get("text") or "").split())
        for group in groups:
            first = group[0][1]
            if first.get("source") != h.get("source") or position(first) != position(h):
                continue
            other = "".join((first.get("text") or "").split())
            if (
                text
                and other
                and (
                    text in other
                    or other in text
                    or SequenceMatcher(None, text, other, autojunk=False).ratio() >= 0.8
                )
            ):
                group.append((i, h))
                break
        else:
            groups.append([(i, h)])
    return groups


def short(text, limit=64):
    text = " ".join(str(text).split())
    return text[:limit] + "…" if len(text) > limit else text


def courses(r):
    values = {course_of(h) for h in r["hits"]}
    if r.get("course") and r["course"] != "全部课程":
        values.add(course_label(r["course"]))
    return values or {"未分类"}


def stamp(r, i):
    return str(r.get("created_at") or r.get("timestamp") or f"记录第 {i} 条").replace("T", " ")


def plain_label(text):
    """屏蔽控件标签中的 Markdown 语法。"""
    return re.sub(r"([\\\[\]*_!<>|$~#])", r"\\\1", str(text))
