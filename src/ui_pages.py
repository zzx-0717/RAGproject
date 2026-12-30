"""复习清单、历史和候选图谱的交互。"""

import json
from datetime import date
from html import escape
import pandas as pd
import streamlit as st
from core import DATA
from styles import badge, tips, result
from ui_records import (
    source_for_tag,
    courses,
    short,
    stamp,
    plain_label,
    grouped_sources,
    filename,
    cause_label,
)

CAUSE_FILTERS = [
    "概念理解错误",
    "公式/定理记忆错误",
    "审题偏差",
    "计算失误",
    "步骤缺失/逻辑跳步",
    "方法选择错误",
    "知识遗忘",
    "迁移能力不足",
    "资料缺失",
    "待确认",
]
KINDS = ["全部", *CAUSE_FILTERS]


def detail(title, r, records, key):
    """按需渲染，避免长历史一次生成全部组件。"""
    panel = st.expander(title, key="detail" + key, on_change="rerun")
    if panel.open:
        with panel:
            result(r, records, key)


def checklist(records):
    path = DATA / "review_progress.json"
    try:
        done = set(json.loads(path.read_text("utf8"))) if path.exists() else set()
    except (ValueError, OSError, TypeError):
        st.warning("掌握状态无法读取，请检查进度文件。")
        return
    kind = st.selectbox("错因类型", KINDS)
    pending = st.checkbox("只看未掌握")
    topics = {}
    for r in records:
        for tag in r["tags"]:
            topics.setdefault(tag, []).append(r)
    shown = 0
    ordered = sorted(
        topics.items(),
        key=lambda pair: (max(x.get("priority") or 0 for x in pair[1]), len(pair[1])),
        reverse=True,
    )
    for i, (t, rows) in enumerate(ordered):
        r = rows[-1]
        if (kind != "全部" and cause_label(r) != kind) or (pending and t in done):
            continue
        shown += 1
        with st.container(key=f"cardTopic{i}"):
            st.html(
                f'<div class="section">{escape(t)}　{badge(str(len(rows)) + " 次", "purple")}</div>'
            )
            st.html(
                "<div>最近错误　"
                + badge(cause_label(r))
                + " "
                + escape(short(r["q"], 100))
                + "</div>"
            )
            if r.get("priority") is not None:
                st.caption(f"复习优先级 {r['priority']:.0%} · 建议 {r.get('review_count', 1)} 题")
            st.text("复习资料 · " + source_for_tag(r, t))
            tips(r)
            if st.button("标为未掌握" if t in done else "标为已掌握", key=f"progress{i}"):
                done.symmetric_difference_update({t})
                try:
                    path.write_text(json.dumps(sorted(done), ensure_ascii=False), "utf8")
                    st.rerun()
                except OSError:
                    st.warning("进度暂未保存，请检查目录写入权限。")
            detail("查看完整复盘", r, records, f"topic{i}")
    if not shown:
        st.info("暂无符合条件的知识点。可先生成复盘或调整筛选。")


def export_rows(rows):
    """只导出当前筛选项，防止表格将用户文本解析为公式。"""
    data = []
    for i, r in rows:
        rate = r.get("rate")
        mastery = r.get("mastery")
        data.append(
            {
                "时间或序号": stamp(r, i),
                "问题": r["q"],
                "题面复习类型": r.get("review_kind") or r["kind"],
                "结构化错因": r.get("cause") or r["kind"],
                "判断依据": "；".join(r.get("clues") or []),
                "候选知识点": "、".join(r["tags"]),
                "历史正确率": "" if rate is None else f"{rate:.0%}",
                "掌握度": "" if mastery is None else f"{mastery:.0%}",
                "回答": r["answer"],
                "复习建议": r["tip"],
                "自测题": r["test"],
                "来源文件": "、".join(dict.fromkeys(filename(h) for h in r["hits"])),
            }
        )
    frame = pd.DataFrame(
        [
            {
                k: ("'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v)
                for k, v in row.items()
            }
            for row in data
        ]
    )
    md = "\n\n".join(
        "## "
        + escape(row["时间或序号"])
        + "\n\n"
        + "\n\n".join(
            "**" + k + "**\n\n    " + escape(v).replace("\n", "\n    ") for k, v in row.items()
        )
        for row in data
    )
    today = date.today().isoformat()
    with st.container(horizontal=True):
        st.download_button(
            "导出当前筛选结果为 CSV",
            frame.to_csv(index=False).encode("utf-8-sig"),
            f"复盘记录_{today}.csv",
            "text/csv",
        )
        st.download_button("导出错题本为 Markdown", md, f"错题本_{today}.md", "text/markdown")


def history_page(records):
    keyword = st.text_input("按问题或知识点查找").strip().casefold()
    a, b, c = st.columns(3)
    kind = a.selectbox("错误类型", KINDS)
    scope = b.selectbox("筛选课程", ["全部课程"] + sorted({t for r in records for t in courses(r)}))
    order = c.radio("时间顺序", ["最新在前", "最早在前"], horizontal=True)
    days = sorted(
        {
            stamp(r, i)[:10]
            for i, r in enumerate(records, 1)
            if r.get("created_at") or r.get("timestamp")
        }
    )
    st.caption(
        "知识点由课程资料自动提取，仅供复习参考。旧记录按追加序号排列，限定日期后排除无时间记录。"
    )
    left, right = st.columns(2)
    start = left.selectbox("开始日期", ["不限"] + days)
    end = right.selectbox("结束日期", ["不限"] + days)
    dates = (
        (start if start != "不限" else "0000", end if end != "不限" else "9999")
        if (start, end) != ("不限", "不限")
        else None
    )
    rows = []
    for i, r in enumerate(records, 1):
        if keyword not in (r["q"] + " ".join(r["tags"])).casefold():
            continue
        if (
            kind != "全部"
            and cause_label(r) != kind
            or scope != "全部课程"
            and scope not in courses(r)
        ):
            continue
        if dates and not dates[0] <= stamp(r, i)[:10] <= dates[-1]:
            continue
        rows.append((i, r))
    if not rows:
        st.info("没有符合条件的复盘记录。")
        return
    if order == "最新在前":
        rows.reverse()
    export_rows(rows)
    for i, r in rows:
        with st.container(border=True):
            st.text(
                f"{stamp(r, i)} · {len(grouped_sources(r['hits']))} 条来源 · "
                + ("、".join(r["tags"]) or "暂无知识点")
            )
            detail(plain_label(cause_label(r) + " · " + short(r["q"])), r, records, f"history{i}")
