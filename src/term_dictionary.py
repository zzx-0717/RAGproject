"""从课件文本块中抽取候选术语、别名、定义和来源。

输出：
- data/term_dictionary.json
- data/term_candidates.csv

所有结果均为自动抽取候选，报告和界面应标注“待人工校对”。
"""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime

from core import DATA, Chunk, aliases, TERM_STOPWORDS

TERM_JSON = DATA / "term_dictionary.json"
TERM_CSV = DATA / "term_candidates.csv"

GENERIC = set(TERM_STOPWORDS) | {
    "一个过程",
    "这个过程",
    "如下",
    "所示",
    "意味着",
    "也就是说",
}

BAD_PREFIXES = (
    "使用",
    "说明",
    "创建",
    "查询",
    "工作",
    "首先",
    "一般",
    "传统",
    "例如",
    "比如",
    "对于",
    "关于",
    "所谓",
    "需要",
    "可以",
    "通过",
    "进行",
    "表示",
    "称为",
    "这个",
    "那个",
    "这里",
    "那里",
    "其中",
    "因此",
    "所以",
    "但是",
    "如图",
    "例如",
    "本例",
    "如下",
    "同时",
    "另外",
    "给定",
    "根据",
    "按照",
    "为了",
    "由于",
    "如果",
    "经常",
    "往往",
    "大多",
    "很多",
    "许多",
    "一些",
    "某个",
    "某种",
    "这种",
    "那种",
    "统计",
    "输出",
    "输入",
    "计算",
    "实现",
    "提供",
    "支持",
    "允许",
    "要求",
    "保证",
    "显示",
    "展示",
    "介绍",
    "描述",
    "解释",
    "采用",
    "还有",
    "也",
    "还",
    "就",
    "请",
)
BAD_SUFFIX = (
    "的",
    "了",
    "在",
    "是",
    "为",
    "有",
    "和",
    "与",
    "及",
    "或",
    "而",
    "把",
    "被",
    "让",
    "使",
    "给",
    "对",
    "从",
    "向",
    "到",
    "以",
    "于",
    "就",
    "也",
    "都",
    "还",
)
BAD_INNER = ("的", "了", "在", "是", "我", "你", "他", "它", "这", "那", "如何", "怎么", "为什么")

DEFINITION_RE = re.compile(
    r"([\u4e00-\u9fffA-Za-z0-9_+\-（）()]{2,32}?)"
    r"(?:是指|定义为|是一种|是一个|是一类|指的是|[：:]\s*(?:指|是|为))"
    r"([^。！？\n]{8,220})"
)
PAREN_RE = re.compile(
    r"([\u4e00-\u9fffA-Za-z0-9_+\-]{2,24})\s*[（(]\s*"
    r"([A-Za-z][A-Za-z0-9 _\-/]{1,48}|[\u4e00-\u9fffA-Za-z0-9_+\-]{2,32})"
    r"\s*[）)]"
)
ACRONYM_RE = re.compile(r"\b([A-Z]{2,8})\b")
CAMEL_RE = re.compile(r"\b[A-Z][a-z]+(?:[A-Z][a-z]+){1,}\b")
SEED_EN_TERMS = {
    "MapReduce": r"map\s*reduce",
    "Shuffle": r"shuffle",
}
EN_STOPWORDS = {
    "THE",
    "AND",
    "FOR",
    "WITH",
    "THIS",
    "THAT",
    "FROM",
    "WHERE",
    "SELECT",
    "CREATE",
    "TABLE",
    "GROUP",
    "ORDER",
    "JOIN",
    "INSERT",
    "VALUES",
    "NULL",
    "TRUE",
    "FALSE",
    "HTTP",
    "HTTPS",
    "URL",
    "JSON",
    "CSV",
    "HTML",
    "PDF",
}
SENT_SPLIT_RE = re.compile(r"(?<=[。！？])")


def load_chunks():
    cache = DATA / "chunks.json"
    if cache.exists():
        raw = json.loads(cache.read_text("utf-8-sig"))
        if raw and isinstance(raw[0], dict):
            fields = set(Chunk._fields)
            return [Chunk(**{k: v for k, v in item.items() if k in fields}) for item in raw]
    from core import iter_material_files, chunks

    return [row for p in iter_material_files() for row in chunks(p)]


def clean_term(value: str) -> str:
    value = re.sub(r"\s+", "", value or "")
    value = value.strip("，,。：:；;的了在和与及或（）()[]【】")
    value = re.sub(r"^(?:所谓|这里的|通常|一般)", "", value)
    return value


def valid_term(term: str) -> bool:
    if not term or term in GENERIC:
        return False
    if len(term) < 2 or len(term) > 16:
        return False
    if re.fullmatch(r"[\d\.\s\-_]+", term):
        return False
    if any(bad in term for bad in ("？", "?", "以下", "哪个", "什么", "怎么", "我们", "他们")):
        return False
    if any(term.startswith(prefix) for prefix in BAD_PREFIXES) and len(term) > 2:
        return False
    if term.endswith(BAD_SUFFIX):
        return False
    if any(bad in term for bad in BAD_INNER):
        return False
    if re.search(r"[，。；：！？、,\.;:!?（）()\[\]【】]", term):
        return False
    if len(term) <= 3 and re.search(r"[\u4e00-\u9fff][A-Za-z0-9]$", term):
        return False
    return True


def valid_definition(definition: str) -> bool:
    if not definition or len(definition) < 10 or len(definition) > 180:
        return False
    if "..." in definition or "……" in definition:
        return False
    if re.match(r"\s*\d{4}\s*[/-]\s*\d{1,2}", definition):
        return False
    if re.search(r"第[一二三四五六七八九十\d]+[章节]|\d+\.\d+(?:\.\d+)?\s+\S", definition):
        return False
    if definition.count("。") > 2 or definition.count("；") > 2:
        return False
    if "$" in definition or re.search(
        r"\b(?:SELECT|FROM|WHERE|CREATE|TABLE|GROUP|ORDER)\b", definition, re.I
    ):
        return False
    if re.search(
        r"https?://|root@|#\s*\w+|^\s*(?:def|class|import|from|return|for|if|while)\b",
        definition,
        re.I | re.M,
    ):
        return False
    if re.search(r"[{};=<>]", definition) and not re.search(r"[\u4e00-\u9fff]{4,}", definition):
        return False
    return True


def csv_safe(value):
    if not isinstance(value, str):
        return value
    return re.sub(r"[\x00-\x1f]", " ", value).replace('"', '""')


def first_sentence(text: str, marker_pos: int | None = None) -> str:
    sentences = [s.strip() for s in SENT_SPLIT_RE.split(re.sub(r"\s+", " ", text)) if s.strip()]
    if marker_pos is None:
        return sentences[0] if sentences else text[:220]
    pos = 0
    for sentence in sentences:
        if marker_pos <= pos + len(sentence):
            return sentence
        pos += len(sentence)
    return sentences[0] if sentences else text[:220]


def add_occurrence(store, canonical, alias, definition, chunk, confidence):
    canonical = clean_term(canonical)
    alias = clean_term(alias or "")
    if not valid_term(canonical):
        return
    item = store.setdefault(
        canonical,
        {
            "canonical": canonical,
            "aliases": set(),
            "definitions": [],
            "sources": [],
            "frequency": 0,
            "confidence": confidence,
        },
    )
    if alias and valid_term(alias) and alias != canonical:
        item["aliases"].add(alias)
    if definition:
        definition = re.sub(r"\s+", " ", definition).strip()
        if definition and definition not in item["definitions"]:
            item["definitions"].append(definition[:300])
    if chunk is not None:
        source = f"{chunk.source}#{chunk.location}"
        if source not in item["sources"]:
            item["sources"].append(source)
    item["frequency"] += 1
    rank = {"high": 3, "medium": 2, "low": 1}
    if rank[confidence] > rank[item["confidence"]]:
        item["confidence"] = confidence


def extract():
    rows = load_chunks()
    store: dict[str, dict] = {}
    seed_canonicals: set[str] = set()

    for chunk in rows:
        text = chunk.text or ""
        if len(text) < 12:
            continue

        for match in DEFINITION_RE.finditer(text):
            term = clean_term(match.group(1))
            definition = first_sentence(text, match.start())
            if valid_term(term) and valid_definition(definition):
                add_occurrence(store, term, "", definition, chunk, "high")

        for match in PAREN_RE.finditer(text):
            left = clean_term(match.group(1))
            right = clean_term(match.group(2))
            if not valid_term(left) or not valid_term(right):
                continue
            # 中文术语后接英文/缩写，或英文缩写后接中文解释。
            definition = first_sentence(text, match.start())
            if re.search(r"[\u4e00-\u9fff]", left) and re.search(r"[A-Za-z]", right):
                add_occurrence(
                    store,
                    left,
                    right,
                    definition if valid_definition(definition) else "",
                    chunk,
                    "high",
                )
            elif re.fullmatch(r"[A-Z0-9_\- ]{2,12}", left) and re.search(r"[\u4e00-\u9fff]", right):
                add_occurrence(
                    store,
                    right,
                    left,
                    definition if valid_definition(definition) else "",
                    chunk,
                    "high",
                )

        # 只保留在多个课件块中出现的英文缩写；不根据“缩写附近有中文”臆造定义。
        for match in ACRONYM_RE.finditer(text):
            raw_token = match.group(1)
            if not any(ch.isupper() for ch in raw_token):
                continue
            token = raw_token.upper()
            if token in EN_STOPWORDS or token in GENERIC:
                continue
            add_occurrence(store, token, "", "", chunk, "medium")

        for match in CAMEL_RE.finditer(text):
            token = match.group(0)
            if token in EN_STOPWORDS or token in GENERIC:
                continue
            add_occurrence(store, token, "", "", chunk, "medium")

        # 不做“缩写附近任意中文”的弱匹配，避免把目录、代码和正文碎片误判成术语。

    # 课件中常见的英文术语可能被 PDF 空格拆开，或只以首字母大写形式出现；
    # 这里只做候选补充，定义仍来自原文，状态保留为待校对。
    for canonical, pattern in SEED_EN_TERMS.items():
        seed_re = re.compile(pattern, re.I)
        best_definition = ""
        for chunk in rows:
            match = seed_re.search(chunk.text or "")
            if not match:
                continue
            add_occurrence(store, canonical, "", "", chunk, "medium")
            definition = first_sentence(chunk.text, match.start())
            if not valid_definition(definition):
                continue
            if re.search(
                r"\b(?:def|class|return|import|for|while|if|self|batch_size|num_workers|shuffle)\b|[();]|=\s*[A-Za-z0-9_]",
                definition,
                re.I,
            ):
                continue
            if re.search(
                r"(?:是指|定义为|是一种|是一个|是一类|指的是|[:：]\s*(?:指|是|为))", definition
            ):
                best_definition = definition
                break
            if not best_definition and re.search(r"[\u4e00-\u9fff]{8,}", definition):
                best_definition = definition
        if canonical in store:
            if best_definition:
                store[canonical]["definitions"] = [best_definition[:300]]
            seed_canonicals.add(canonical)

    # 合并项目中已有人工别名。
    for chinese, english in aliases.items():
        add_occurrence(store, chinese, english, "", None, "medium")

    terms = []
    for canonical, item in store.items():
        aliases_list = sorted(item["aliases"])
        english = next((a for a in aliases_list if re.fullmatch(r"[A-Za-z0-9_+\- ]{2,40}", a)), "")
        terms.append(
            {
                "term": canonical,
                "canonical": canonical,
                "english": english,
                "aliases": aliases_list,
                "definition": item["definitions"][0] if item["definitions"] else "",
                "definitions": item["definitions"][:3],
                "sources": item["sources"][:5],
                "frequency": item["frequency"],
                "confidence": item["confidence"],
                "status": "seed_candidate_pending_review"
                if canonical in seed_canonicals
                else "auto_candidate",
            }
        )

    terms.sort(key=lambda x: (x["confidence"] != "high", -x["frequency"], x["term"]))
    result = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source_chunks": len(rows),
        "term_count": len(terms),
        "note": "自动抽取结果，需结合课件原文人工校对；confidence=high 表示命中定义或术语括号模式。",
        "terms": terms,
    }
    TERM_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    with TERM_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "term",
                "english",
                "aliases",
                "definition",
                "frequency",
                "confidence",
                "status",
                "sources",
            ],
            quoting=csv.QUOTE_ALL,
        )
        writer.writeheader()
        for item in terms:
            row = {
                key: item.get(key, "")
                for key in [
                    "term",
                    "english",
                    "aliases",
                    "definition",
                    "frequency",
                    "confidence",
                    "status",
                    "sources",
                ]
            }
            row["aliases"] = "|".join(item["aliases"])
            row["sources"] = "|".join(item["sources"])
            row = {key: csv_safe(value) for key, value in row.items()}
            writer.writerow(row)

    print(f"抽取术语 {len(terms)} 个：{TERM_JSON}")
    print(f"候选 CSV：{TERM_CSV}")
    high = sum(x["confidence"] == "high" for x in terms)
    print(f"高置信 {high} 个，中置信 {len(terms) - high} 个")


if __name__ == "__main__":
    extract()
