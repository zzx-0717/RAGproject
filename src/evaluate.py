"""使用课件语料和人工构造测试集进行检索、归因与拒答评测。"""

import json
from pathlib import Path
from importlib.util import find_spec

from core import DATA, ROOT, REFUSE, Chunk, Index, chunks, iter_material_files, review, rules

DOCS = ROOT / "docs"
MODES = ("关键词", "向量", "混合")


def ratio(values):
    """保留分子分母，空集合或不适用样本不计算百分比。"""
    valid = [value for value in values if value is not None]
    return dict(
        correct=sum(valid), total=len(valid), rate=sum(valid) / len(valid) if valid else None
    )


def evaluate(idx, cases, mode):
    """逐题记录检索来源、标签与规则归因。"""
    details = []
    labels = []
    source_top1_values = []
    source_top4_values = []
    keyword_values = []
    for i, x in enumerate(cases, 1):
        r = review(idx, x["q"], mode)
        hits = r["hits"][:4]
        expected_sources = x.get("expected_sources") or [x.get("source", "")]
        expected_names = {Path(source).name for source in expected_sources if source}
        found = {h["title"] for h in hits if Path(h["source"]).name in expected_names}
        labels.extend(t in found for t in x.get("tags", []))

        source_top1 = (
            bool(hits and Path(hits[0]["source"]).name in expected_names)
            if expected_names
            else None
        )
        source_top4 = (
            bool(any(Path(h["source"]).name in expected_names for h in hits))
            if expected_names
            else None
        )
        source_top1_values.append(source_top1)
        source_top4_values.append(source_top4)

        expected_keywords = x.get("expected_keywords") or []
        keyword_hits = {
            keyword
            for keyword in expected_keywords
            if any(keyword in h.get("text", "") for h in hits)
        }
        keyword_values.extend(keyword in keyword_hits for keyword in expected_keywords)

        top = None
        refused = None
        if x.get("tags"):
            top = bool(
                hits
                and Path(hits[0]["source"]).name in expected_names
                and (
                    hits[0]["title"] in x["tags"]
                    or any(keyword in hits[0].get("text", "") for keyword in expected_keywords)
                )
            )
        elif x.get("question_type") == "refusal":
            refused = not hits and r["answer"] == REFUSE
        else:
            refused = not hits and r["answer"] == REFUSE

        details.append(
            dict(
                id=i,
                mode=mode,
                expected=x,
                result=r,
                top1=top,
                source_top1=source_top1,
                source_top4=source_top4,
                covered_tags=sorted(found.intersection(x.get("tags", []))),
                covered_keywords=sorted(keyword_hits),
                correct=r["kind"] == x["kind"],
                refusal=refused,
            )
        )
    stats = dict(
        top1=ratio([d["top1"] for d in details if d["top1"] is not None]),
        source_top1=ratio(source_top1_values),
        source_top4=ratio(source_top4_values),
        top4=ratio(labels),
        keyword_coverage=ratio(keyword_values),
        attribution=ratio([d["correct"] for d in details]),
        refusal=ratio([d["refusal"] for d in details if d["refusal"] is not None]),
        avg_hits=sum(len(d["result"]["hits"]) for d in details) / len(details),
        by_kind={
            k: ratio([d["correct"] for d in details if d["expected"]["kind"] == k])
            for k, *_ in rules
        },
        details=details,
    )
    return stats


def fmt(metric):
    """展示原始计数和百分比。"""
    if not metric["total"]:
        return "无样例"
    return f"{metric['correct']}/{metric['total']}（{metric['rate']:.1%}）"


def report(summary):
    """从实测统计生成对比表和待复核题号。"""
    modes = summary["modes"]
    lines = [
        "# 智学错题本：基于 RAG 的知识点复盘与错题归因系统",
        "",
        f"使用 `data/raw` 下 75 份可解析课件与 {summary['count']} 道评测题。编码方式为 {summary['encoder']}，回答采用本地原文摘录。",
        "",
        "评测题由两部分组成：50 道围绕 RAG、BM25、向量检索、MapReduce、Shuffle 等知识点构造的回归测试题，以及 8 道从 Hive、HDFS、操作系统、数据结构和人工智能课件中定位原文后整理的跨课程题。自动规则生成但未完成人工核对的题目仅保留为候选草稿，不计入正式指标。",
        "",
        "|模式|首条来源命中率|前四条来源命中率|关键词覆盖率|标签覆盖率|归因准确率|正确拒答率|平均片段数|",
        "|---|---|---|---|---|---|---|---|",
    ]
    for mode, s in modes.items():
        cells = [
            fmt(s[key])
            for key in (
                "source_top1",
                "source_top4",
                "keyword_coverage",
                "top4",
                "attribution",
                "refusal",
            )
        ]
        lines.append(f"|{mode}|" + "|".join(cells) + f"|{s['avg_hits']:.2f}|")
    lines += [
        "",
        "来源命中按期望课件文件名判断；关键词覆盖检查期望关键词是否出现在前四条原文片段中；标签覆盖按标准章节标签统计。无期望来源的资料外题不进入来源命中率分母。正确拒答要求没有命中片段并返回规定拒答语。平均片段数与归因准确率以全部题目为分母，混合错因按主因评分。",
        "",
        "## 按标准错因统计",
        "",
        "|类别|题数|关键词|向量|混合|",
        "|---|---|---|---|---|",
    ]
    for k, *_ in rules:
        metrics = [s["by_kind"][k] for s in modes.values()]
        lines.append(f"|{k}|{metrics[0]['total']}|" + "|".join(map(fmt, metrics)) + "|")
    lines += ["", "## 结果解读", ""]
    for key, title in [
        ("source_top1", "首条来源命中"),
        ("source_top4", "前四条来源命中"),
        ("keyword_coverage", "关键词覆盖"),
        ("refusal", "正确拒答"),
    ]:
        best = max(s[key]["correct"] for s in modes.values())
        winners = [m for m, s in modes.items() if s[key]["correct"] == best]
        lines.append(
            f"- {title}最高的模式为{'、'.join(winners)}，达到{fmt(modes[winners[0]][key])}。"
        )
    for m, s in modes.items():
        missed = [str(d["id"]) for d in s["details"] if d["refusal"] is False]
        wrong = [str(d["id"]) for d in s["details"] if d["source_top1"] is False]
        lines.append(
            f"- [{m}逐题记录]({m}.json) · 首条来源未命中题号 {'、'.join(wrong) or '无'}，应拒未拒题号 {'、'.join(missed) or '无'}。"
        )

    curated = [
        d for d in modes["混合"]["details"] if d["expected"].get("question_type") == "course_qa"
    ]
    if curated:
        lines += [
            "",
            "### 跨课程来源题复核",
            "",
            "|题号|问题|首条来源|前四条来源|关键词覆盖|",
            "|---|---|---|---|---|",
        ]
        for d in curated:
            x = d["expected"]
            keywords = "、".join(d.get("covered_keywords", [])) or "无"
            lines.append(
                f"|{d['id']}|{x['q']}|{'是' if d['source_top1'] else '否'}|"
                f"{'是' if d['source_top4'] else '否'}|{keywords}|"
            )

    term_path = DATA / "term_dictionary.json"
    if term_path.exists():
        term_data = json.loads(term_path.read_text("utf-8-sig"))
        terms = term_data.get("terms", [])
        high = sum(x.get("confidence") == "high" for x in terms)
        lines += [
            "",
            "## 术语证据链",
            "",
            f"系统从课件中自动抽取 {len(terms)} 个术语/别名候选，其中 {high} 个命中定义句或“中文术语（英文/缩写）”强模式。查询时，中文术语可扩展英文缩写，英文缩写按词边界匹配；回答页面会展示术语定义、别名和首个课件来源。",
            "",
            "术语表仍属于自动抽取结果，正式提交前需要人工校对，不能把所有候选都表述为已确认学术术语。",
        ]

    lines += ["", "### 混合模式归因错误复核", ""]
    for d in modes["混合"]["details"]:
        if not d["correct"]:
            x, r = d["expected"], d["result"]
            evidence = (
                "；".join(
                    f"{Path(h.get('source', '')).name}/{h.get('title', '')}"
                    for h in r.get("hits", [])[:2]
                )
                or "无命中片段"
            )
            lines.append(
                f"- 第 {d['id']} 题「{x['q']}」 标准为{x['kind']}，预测为{r['kind']}，实际证据为{evidence}。"
            )
    lines += [
        "",
        "扩展到多门课程后，关键词模式的前四条来源命中率和关键词覆盖率较高，但首条排序仍会受到相似术语、课件目录和长文档分块影响。资料外问题容易被其他课程中的通用词触发，说明当前拒答规则还需要结合课程范围、相似度阈值和证据充分性判断。无命中时自动归入资料缺失，可能把检索遗漏判成资料不足；命中同一章节也不保证摘录能回答具体问题。上述结果仅适用于本次小样本，回答质量仍需人工复核。",
        "",
        "## 图表",
        "",
    ]
    for name in ("检索对比", "归因准确率", "拒答表现"):
        lines.append(f"![{name}](figures/{name}.png)\n")
    # 实验报告由人工整理，不再自动生成 docs/报告.md。
    print("\n".join(lines[:9]))


def load_material_rows():
    """优先复用与 FAISS 索引配套的文本块缓存。"""
    cache = DATA / "chunks.json"
    if cache.exists():
        cached = json.loads(cache.read_text("utf-8-sig"))
        if cached and isinstance(cached[0], dict):
            fields = set(Chunk._fields)
            return [Chunk(**{k: v for k, v in item.items() if k in fields}) for item in cached]
        if cached and isinstance(cached[0], (list, tuple)):
            return [Chunk(*item[:5]) for item in cached]
    return [r for p in iter_material_files() for r in chunks(p)]


def main():
    """运行三种模式并保存汇总和逐题结果。"""
    DOCS.mkdir(exist_ok=True)
    idx = Index(load_material_rows())
    case_files = [DATA / "test_questions.json"]
    case_files += sorted((DATA / "evaluation").glob("*.json"))
    cases = []
    for path in case_files:
        if not path.exists():
            continue
        for item in json.loads(path.read_text("utf-8-sig")):
            if "q" not in item and "question" in item:
                item["q"] = item["question"]
            if "kind" not in item and item.get("error_type"):
                item["kind"] = item["error_type"]
            cases.append(item)
    modes = {m: evaluate(idx, cases, m) for m in MODES}
    summary = dict(
        count=len(cases),
        case_files=[str(p.relative_to(ROOT)) for p in case_files if p.exists()],
        encoder="BGE 中文量化模型" if idx.net else "词项哈希",
        modes=modes,
    )
    for m, s in modes.items():
        (DOCS / f"{m}.json").write_text(
            json.dumps(s["details"], ensure_ascii=False, indent=2), encoding="utf8"
        )
    (DOCS / "evaluation_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8"
    )
    if find_spec("matplotlib"):
        from plot_evaluation import plot

        plot(modes)
    else:
        print("此环境无 matplotlib，可用已有绘图环境运行 src/plot_evaluation.py。")
    report(summary)


if __name__ == "__main__":
    main()
