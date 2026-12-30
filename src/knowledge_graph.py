"""生成候选知识依赖/共现关系。

重要口径：
- 显式依赖边来自“X 依赖 Y / X 基于 Y / Y 是 X 的基础”等课件原句；
- 共现边只表示同一文本块中经常一起出现，不自动等同于前置关系；
- 所有边均为自动抽取候选，需人工确认后才能在报告中写成“已验证知识图谱”。
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import datetime

from core import (
    DATA,
    ROOT,
    Chunk,
    iter_material_files,
    chunks,
    norm,
    term_dictionary,
    is_technical_term,
)

RELATION_JSON = DATA / "knowledge_graph.json"
RELATION_CSV = DATA / "knowledge_relations.csv"
GRAPH_HTML = ROOT / "docs" / "knowledge_graph.html"

SENT_SPLIT_RE = re.compile(r"(?<=[。！？；])")
CUE_RE = re.compile(
    r"(依赖于?|需要先掌握|需要掌握|必须先(?:学习|掌握)|前置知识|"
    r"的基础是|是.{0,16}的基础|基础是)"
)
DEPEND_CUES = {"依赖", "依赖于", "需要先掌握", "需要掌握", "必须先学习", "必须先掌握", "前置知识"}
BASIS_CUES = {"的基础是", "基础是"}

GENERIC_TERMS = {
    "使用",
    "输入",
    "输出",
    "状态",
    "模型",
    "函数",
    "算法",
    "时间",
    "目标",
    "学习",
    "下面",
    "上面",
    "注意",
    "说明",
    "参考答案",
    "安装",
    "文件",
    "程序",
    "变量",
    "类型",
    "空间",
    "主要",
    "计算",
    "方法",
    "数据",
    "系统",
    "问题",
    "步骤",
    "操作",
    "命令",
    "参数",
    "结果",
    "训练",
    "测试",
    "预测",
    "特征",
    "标签",
    "损失",
    "梯度",
    "节点",
    "边",
    "表",
    "字段",
    "记录",
    "功能",
    "作用",
    "原理",
    "过程",
    "方式",
    "内容",
    "代码",
    "代码块",
    "示例",
    "例子",
    "部分",
    "章节",
    "题目",
    "答案",
    "错误",
    "原因",
    "然后",
    "不要",
    "一定",
    "此时",
    "可以",
    "我们",
    "他们",
    "这个",
    "那个",
    "其中",
    "因此",
    "所以",
    "但是",
    "如果",
    "由于",
    "通过",
    "进行",
    "需要",
    "必须",
    "能够",
    "可能",
    "例如",
    "比如",
    "首先",
    "其次",
    "最后",
    "一般",
    "通常",
    "当前",
    "不同",
    "相同",
    "相关",
    "相应",
    "重要",
    "主要",
    "基本",
    "核心",
    "思想",
    "策略",
    "设置",
    "创建",
    "配置",
    "目录",
    "内容",
    "能力",
    "任务",
    "方式",
    "情况",
    "关系",
    "条件",
}


def load_rows():
    cache = DATA / "chunks.json"
    if cache.exists():
        raw = json.loads(cache.read_text("utf-8-sig"))
        fields = set(Chunk._fields)
        return [Chunk(**{k: v for k, v in item.items() if k in fields}) for item in raw]
    return [row for p in iter_material_files() for row in chunks(p)]


def build_term_pattern():
    by_key = {
        key: item
        for key, item in term_dictionary()["by_key"].items()
        if is_technical_term(key, item, min_frequency=2)
    }
    keys = sorted(by_key, key=len, reverse=True)
    pattern = re.compile(
        r"(?<![a-z0-9])(?:" + "|".join(re.escape(k) for k in keys) + r")(?![a-z0-9])"
    )
    return by_key, pattern


def occurrences(sentence, pattern, by_key):
    result = []
    for match in pattern.finditer(sentence):
        key = match.group(0)
        item = by_key.get(key)
        if not item:
            continue
        canonical = item.get("canonical") or item.get("term")
        result.append((match.start(), match.end(), canonical, key))
    # 同一位置可能因别名重复，按规范名去重并保留最长匹配。
    unique = {}
    for start, end, canonical, key in result:
        old = unique.get(canonical)
        if old is None or end - start > old[1] - old[0]:
            unique[canonical] = (start, end, canonical, key)
    return sorted(unique.values())


def extract_explicit(sentence, terms, chunk, relations):
    if len(sentence) > 240:
        return
    for cue in CUE_RE.finditer(sentence):
        before = [t for t in terms if t[1] <= cue.start()]
        after = [t for t in terms if t[0] >= cue.end()]
        advanced = prerequisite = None

        if cue.group(1) in DEPEND_CUES and before and after:
            advanced = before[-1][2]
            prerequisite = after[0][2]
        elif "基础" in cue.group(1):
            # “B 是 A 的基础”：A 紧邻“的基础”，B 是更早的术语。
            if after:
                advanced = before[-1][2] if before else None
                prerequisite = after[0][2]
            elif len(before) >= 2:
                advanced = before[-1][2]
                prerequisite = before[-2][2]
        elif cue.group(1) == "基础是" and before and after:
            advanced = before[-1][2]
            prerequisite = after[0][2]

        if not advanced or not prerequisite or advanced == prerequisite:
            continue
        if len(advanced) < 2 or len(prerequisite) < 2:
            continue
        if advanced in GENERIC_TERMS or prerequisite in GENERIC_TERMS:
            continue
        if not is_technical_term(advanced, None, min_frequency=0):
            continue
        if not is_technical_term(prerequisite, None, min_frequency=0):
            continue
        is_basis = cue.group(1) in BASIS_CUES or "基础" in cue.group(1)
        confidence = (
            "high"
            if is_basis or cue.group(1) in {"需要先掌握", "必须先学习", "必须先掌握", "前置知识"}
            else "medium"
        )
        key = (advanced, prerequisite)
        item = relations.setdefault(
            key,
            {
                "source": advanced,
                "target": prerequisite,
                "relation": "depends_on",
                "evidence": [],
                "sources": [],
                "weight": 0,
                "confidence": confidence,
                "status": "auto_candidate",
            },
        )
        if confidence == "high":
            item["confidence"] = "high"
        evidence = re.sub(r"\s+", " ", sentence).strip()[:240]
        if evidence not in item["evidence"]:
            item["evidence"].append(evidence)
        source = f"{chunk.source}#{chunk.location}"
        if source not in item["sources"]:
            item["sources"].append(source)
        item["weight"] += 1


def build():
    rows = load_rows()
    by_key, pattern = build_term_pattern()

    explicit = {}
    cooccur = Counter()
    first_seen = {}
    term_course = {}
    term_freq = Counter()

    for chunk_index, chunk in enumerate(rows):
        course = chunk.source.split("/", 1)[0]
        text = chunk.text or ""
        chunk_terms = set()
        for sentence in SENT_SPLIT_RE.split(text):
            sentence = re.sub(r"\s+", " ", sentence).strip()
            if len(sentence) < 8:
                continue
            terms = occurrences(norm(sentence), pattern, by_key)
            if len(terms) >= 2:
                extract_explicit(sentence, terms, chunk, explicit)
            for _, _, canonical, _ in terms:
                chunk_terms.add(canonical)

        for canonical in chunk_terms:
            term_freq[canonical] += 1
            term_course[canonical] = course
            if canonical not in first_seen:
                first_seen[canonical] = (chunk_index, chunk.source, chunk.location)

        if 2 <= len(chunk_terms) <= 10:
            ordered = sorted(chunk_terms)
            for i, left in enumerate(ordered):
                for right in ordered[i + 1 :]:
                    cooccur[(left, right)] += 1

    # 二次过滤：通用词、代码片段、过短证据和低频术语不进入显式依赖候选。
    filtered_explicit = {}
    for key, item in explicit.items():
        source, target = key
        evidence = item["evidence"][0] if item["evidence"] else ""
        if term_freq[source] < 2 or term_freq[target] < 2:
            continue
        if any(
            bad in evidence
            for bad in ("import ", "def ", "class ", "SELECT", "CREATE", "http", "```")
        ):
            continue
        if len(evidence) > 180:
            continue
        if item["confidence"] != "high" and item["weight"] < 2:
            continue
        filtered_explicit[key] = item
    explicit = filtered_explicit

    edges = list(explicit.values())
    # 共现只保留至少在三个文本块出现的关系，并限制数量，降低偶然同句噪声。
    cooccurrence_edges = []
    for (left, right), weight in cooccur.items():
        if weight < 3:
            continue
        cooccurrence_edges.append(
            {
                "source": left,
                "target": right,
                "relation": "cooccurrence",
                "evidence": [],
                "sources": [],
                "weight": weight,
                "confidence": "low",
                "status": "cooccurrence_not_prerequisite",
            }
        )
    cooccurrence_edges.sort(key=lambda x: -x["weight"])
    edges = list(explicit.values()) + cooccurrence_edges[:300]

    degree = Counter()
    for edge in edges:
        degree[edge["source"]] += edge["weight"]
        degree[edge["target"]] += edge["weight"]

    # 可视化优先保留显式依赖，再用高频共现边补充；完整 CSV/JSON 保留全部候选。
    explicit_edges = sorted(
        [e for e in edges if e["relation"] == "depends_on"],
        key=lambda x: (x["confidence"] != "high", -x["weight"]),
    )[:60]
    cooccurrence_edges_sorted = sorted(
        [e for e in edges if e["relation"] == "cooccurrence"], key=lambda x: -x["weight"]
    )
    selected_edges = explicit_edges[:]
    for edge in cooccurrence_edges_sorted:
        if len(selected_edges) >= 140:
            break
        selected_edges.append(edge)
    selected_nodes = {n for e in selected_edges for n in (e["source"], e["target"])}

    nodes = []
    for term in sorted(selected_nodes):
        first = first_seen.get(term, (None, "", ""))
        course = re.sub(r"^\d+_", "", term_course.get(term, "")).replace("_", " ")
        nodes.append(
            {
                "name": term,
                "course": course,
                "frequency": term_freq[term],
                "first_source": first[1],
                "first_location": first[2],
            }
        )

    graph = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source_chunks": len(rows),
        "node_count_all": len(degree),
        "edge_count_all": len(edges),
        "explicit_edge_count": len(explicit),
        "cooccurrence_edge_count": sum(1 for e in edges if e["relation"] == "cooccurrence"),
        "visualization_note": "显式依赖为规则抽取候选；共现边不是前置关系，需人工确认。",
        "nodes": nodes,
        "edges": selected_edges,
    }
    RELATION_JSON.write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8")

    with RELATION_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "source",
                "target",
                "relation",
                "confidence",
                "status",
                "weight",
                "evidence",
                "sources",
            ],
            quoting=csv.QUOTE_ALL,
        )
        writer.writeheader()
        for edge in sorted(edges, key=lambda x: (x["relation"] != "depends_on", -x["weight"])):
            row = dict(edge)
            row["evidence"] = " | ".join(edge["evidence"][:3])
            row["sources"] = " | ".join(edge["sources"][:5])
            writer.writerow(row)

    write_html(graph)
    print(
        f"节点 {len(nodes)}，边 {len(selected_edges)}；显式依赖 {len(explicit)}，共现候选 {graph['cooccurrence_edge_count']}"
    )
    print(f"JSON: {RELATION_JSON}")
    print(f"CSV: {RELATION_CSV}")
    print(f"HTML: {GRAPH_HTML}")


def write_html(graph):
    GRAPH_HTML.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(graph, ensure_ascii=False)
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>智学错题本 · 候选知识关系图</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5.5.1/dist/echarts.min.js"></script>
<style>
body{{margin:0;font-family:"Microsoft YaHei",sans-serif;background:#f6f8ff;color:#26346e}}
header{{padding:24px 32px;background:linear-gradient(110deg,#5138cf,#2864cc);color:white}}
header h1{{margin:0 0 8px;font-size:24px}} header p{{margin:0;opacity:.9;font-size:14px}}
#chart{{width:100vw;height:calc(100vh - 92px)}}
.legend{{position:fixed;right:24px;bottom:20px;background:white;border:1px solid #dfe7ff;border-radius:12px;padding:12px 16px;font-size:13px;box-shadow:0 8px 24px #35489918}}
.dot{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px}}
</style></head>
<body>
<header><h1>候选知识依赖与术语共现图</h1><p>箭头表示规则抽取的“依赖/基础”候选关系；无箭头连线仅表示术语在同一文本块中共现。所有边均需人工校对。</p></header>
<div id="chart"></div>
<div class="legend"><div><span class="dot" style="background:#5145dd"></span>显式依赖候选</div><div><span class="dot" style="background:#9aa7d6"></span>共现候选（非前置）</div></div>
<script>
const data={payload};
const chart=echarts.init(document.getElementById('chart'));
const categories=[...new Set(data.nodes.map(n=>n.course))].map((name,i)=>({{name,itemStyle:{{color:['#5145dd','#2864cc','#069dbc','#7c3aed','#059669','#d97706','#dc2626'][i%7]}}}}));
chart.setOption({{
 tooltip:{{formatter:p=>p.dataType==='node'?`<b>${{p.name}}</b><br/>课程：${{p.data.course||'未知'}}<br/>出现文本块：${{p.data.frequency}}<br/>首次来源：${{p.data.first_source||''}} ${{p.data.first_location||''}}`:p.data.relation+'<br/>'+(p.data.evidence||[]).slice(0,2).join('<br>')}},
 legend:[{{data:categories.map(x=>x.name),top:12,type:'scroll'}}],
 series:[{{type:'graph',layout:'force',roam:true,draggable:true,categories,
  force:{{repulsion:420,edgeLength:[70,170],gravity:.08}},
  label:{{show:true,fontSize:11,color:'#26346e'}},
  edgeSymbol:['none','arrow'],edgeSymbolSize:8,
  lineStyle:{{width:1.4,curveness:.12}},
  data:data.nodes.map(n=>({{...n,symbolSize:Math.min(42,12+Math.sqrt(n.frequency)*2)}})),
  links:data.edges.map(e=>({{source:e.source,target:e.target,value:e.weight,relation:e.relation,evidence:e.evidence,sources:e.sources,
   lineStyle:e.relation==='depends_on'?{{color:'#5145dd',width:2}}:{{color:'#aeb8dd',type:'dashed',width:1}}}}))
 }}]
}});
window.addEventListener('resize',()=>chart.resize());
</script></body></html>"""
    GRAPH_HTML.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    build()
