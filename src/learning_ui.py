"""复盘诊断与间隔练习页面。"""

from datetime import datetime
import json
import pandas as pd
import streamlit as st
from learning import DATA, attempts, schedule, audit, diagnose, CAUSES


def diagnosis(r):
    if "cause" not in r:
        cause, clues = diagnose(r, r.get("student", ""), r.get("reference", ""))
        r["cause"] = cause
        r["clues"] = clues
    with st.container(border=True):
        st.subheader("结构化诊断")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("错因", r.get("cause") or "待确认")
        c2.metric("知识点", r.get("topic") or "待确认")
        c3.metric("历史正确率", "暂无自评" if r.get("rate") is None else f"{r['rate']:.0%}")
        c4.metric("掌握度", "暂无数据" if r.get("mastery") is None else f"{r['mastery']:.0%}")
        if r.get("difficulty"):
            st.caption("难度：" + str(r["difficulty"]))
        if r.get("clues"):
            st.text("判断依据：" + "；".join(str(x) for x in r["clues"]))
        if r.get("priority") is not None:
            st.caption(
                f"复习优先级 {r['priority']:.0%} · 建议 {r.get('review_count', 1)} 题 · "
                f"约 {r.get('review_minutes', 0)} 分钟 · 下次 {r.get('next_review', '待安排')}"
            )
        if r.get("variant_failed"):
            st.info("模型未返回可核验结果，已使用本地规则。")
        with st.expander("标准错因分类"):
            st.text("、".join(CAUSES))


def evidence(r):
    if not r["hits"]:
        return
    checks = audit(r)
    rows = []
    for n, source, sim, coverage, state in checks:
        if coverage >= 0.7 and (sim is None or sim >= 0.65):
            confidence = "较高"
        elif coverage >= 0.45 and (sim is None or sim >= 0.50):
            confidence = "中等"
        else:
            confidence = "较低"
        rows.append(
            {
                "编号": n,
                "来源": source,
                "相似度": "未记录" if sim is None else f"{sim:.2f}",
                "词项重合": f"{coverage:.0%}",
                "可信度": confidence,
                "核对结果": state,
            }
        )
    if any(x["可信度"] == "较低" for x in rows):
        st.warning("部分引用与答案的词项重合较低，建议结合下方原文确认。")
    with st.expander("引用一致性检查"):
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def planner(records):
    st.subheader("今日复习计划")
    path = DATA / "review_progress.json"
    done = set(json.loads(path.read_text("utf8"))) if path.exists() else set()
    now = datetime.now()
    plan = schedule(records, attempts(), done, now)
    if not plan:
        st.info("先完成一次有课件依据的复盘，再查看复习计划。")
        return
    today = [x for x in plan if x["due"].date() <= now.date()]
    a, b, c = st.columns(3)
    a.metric("今日知识点", len(today))
    b.metric("建议练习", str(sum(x["count"] for x in today)) + " 题")
    c.metric("预计用时", str(sum(x["minutes"] for x in today)) + " 分钟")
    st.caption(
        "知识点由课程资料自动提取，仅供复习参考。没有自评记录时不展示掌握度，也不把默认值当作学生真实水平。"
    )
    with st.expander("优先级与遗忘曲线如何计算"):
        st.write(
            "有自评记录时，优先级 = 45% × (1 − 掌握度) + 35% × 遗忘紧迫度 + 20% × 重要性；没有自评记录时，掌握度项按中性估计参与排序，但界面显示“暂无自评”。"
        )
        st.write(
            "掌握度由自评答对数与练习次数估计，手动标记已掌握时作为已掌握状态。重要性由题目难度与出现次数等权估算。按指数曲线估计保持率，紧迫度为 1 减保持率。无时间的旧题默认安排今天。权重和间隔均为启发式设置。"
        )
        focus = st.selectbox("查看预计保持率", [x["topic"] for x in plan])
        row = next(x for x in plan if x["topic"] == focus)
        import math

        st.line_chart(
            pd.DataFrame(
                {
                    "间隔天数": range(15),
                    "预计保持率（%）": [100 * math.exp(-i / row["interval"]) for i in range(15)],
                }
            ),
            x="间隔天数",
            y="预计保持率（%）",
        )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "知识点": x["topic"],
                    "优先级": round(x["priority"] * 100),
                    "掌握度": f"{x['mastery']:.0%}" if x["mastery"] is not None else "暂无自评",
                    "自评答对/总数": x["rate"],
                    "复习日期": max(now.date(), x["due"].date()).isoformat(),
                    "题数": x["count"],
                    "分钟": x["minutes"],
                }
                for x in plan
            ]
        ),
        hide_index=True,
        width="stretch",
    )
    if not today:
        st.success("今天没有到期项目，可提前复习。")
