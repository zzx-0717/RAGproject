from datetime import datetime
import json
import os
from pathlib import Path

import streamlit as st

from core import DATA, RAW, Index, chunks, iter_material_files, review
from learning import LEVELS, enrich
from learning_ui import planner
from styles import CSS, HERO, escape, result, section
from ui_pages import checklist, history_page
from ui_records import normalize_history_record

st.set_page_config(page_title="智学错题本", page_icon="📚", layout="wide")
st.html(CSS)

st.html(HERO)


@st.cache_resource(show_spinner="正在整理课件与索引…")
def build(version):
    rows = [row for path in iter_material_files() for row in chunks(path)]
    return Index(rows, True) if rows else None


with st.sidebar:
    with st.container(key="cardLibrary"):
        section("📂  课程资料")
        st.caption("支持课件、文档和纯文本，每个文件最多 200 MB。")
        files = st.file_uploader(
            "选择课件、笔记或错题文件",
            type=["pdf", "docx", "pptx", "md", "txt"],
            accept_multiple_files=True,
        )
        if st.button("加入资料库", width="stretch"):
            for f in files:
                p = RAW / Path(f.name).name
                if p.exists():
                    st.warning(escape(f.name) + " 已存在，请改名")
                    continue
                try:
                    with p.open("xb") as dest:
                        dest.write(f.getvalue())
                    if not list(chunks(p)):
                        raise ValueError()
                except Exception:
                    if p.is_file():
                        p.unlink()
                    st.error(escape(f.name) + " 无法解析，请使用含文本的文件")
        material_files = iter_material_files()
        version = tuple(
            (str(p.relative_to(RAW)), p.stat().st_mtime_ns, p.stat().st_size)
            for p in material_files
        )
        idx = build(version)
        encoder = ("中文语义向量" if idx.net else "词项哈希降级") if idx else "暂无"
        st.html(
            f'<div class="stats"><div class="blue"><strong>{len(version)}</strong>份资料</div><div class="purple"><strong>{len(idx.rows) if idx else 0}</strong>个文本块</div><div class="green">{encoder}</div></div>'
        )
    with st.container(key="cardMode"):
        course_keys = sorted({h.source.split("/", 1)[0] for h in idx.rows}) if idx else []
        course = st.selectbox(
            "课程范围",
            ["全部课程"] + course_keys,
            format_func=lambda value: (
                "全部课程" if value == "全部课程" else value.split("_", 1)[-1]
            ),
        )
    with st.container(key="cardModel"):
        section("⚙️  模型设置")
        api_ready = all(os.getenv(k) for k in ["LLM_MODEL", "LLM_BASE_URL", "LLM_API_KEY"])
        ai = st.checkbox("使用大模型生成回答", value=False, disabled=not api_ready)
        st.caption(
            "启用后将问题与证据发送给配置的模型服务。"
            if api_ready
            else "模型接口未配置完整，使用本地摘录。"
        )

history = DATA / "history.jsonl"
records = []
if history.exists():
    for line in history.read_text(encoding="utf8").splitlines():
        if line.strip():
            try:
                records.append(normalize_history_record(json.loads(line)))
            except (ValueError, TypeError, AttributeError):
                st.warning("一条历史记录格式不完整，已跳过显示，原文件保留。")


def fill_question(value):
    for field in ("student", "reference", "topic", "difficulty"):
        st.session_state.pop(field, None)
    st.session_state.question = value
    st.session_state.pop("last", None)


a, b, c, plan = st.tabs(
    ["开始复盘", "复习清单", "历史记录", "复习计划"], on_change="rerun", key="navigation"
)
if a.open:
    with a, st.container(key="cardReview"):
        if "last" not in st.session_state:
            st.caption("输入问题，或点击示例。")
            examples = [
                "CNN 和卷积神经网络是什么关系？",
                "精确率和召回率有什么区别？",
                "HDFS 和 Hive 分别负责什么？",
                "我把 Shuffle 当成 Map 结束前的清洗步骤，哪里错了？",
            ]
            for i in (0, 2):
                for col, example in zip(st.columns(2), examples[i : i + 2]):
                    col.button(example, width="stretch", on_click=fill_question, args=(example,))
        with st.expander("高级检索设置"):
            section("🔎  检索方式")
            mode = st.radio(
                "检索方式",
                ["智能混合（推荐）", "关键词匹配", "语义相似"],
                horizontal=True,
                label_visibility="collapsed",
            )
        st.session_state.setdefault("question", st.session_state.get("draft", ""))
        q = st.text_area(
            "写下问题、原题或你的错误答案",
            key="question",
            placeholder="点击示例后可修改，再生成复盘",
        )
        st.session_state.draft = q
        with st.expander("错题诊断 · 补充作答、参考答案与难度（可选）"):
            left, right = st.columns(2)
            student = left.text_area("我的作答与解题过程", key="student")
            reference = right.text_area("正确答案或教师解析", key="reference")
            topic = left.text_input("主要知识点（可选）", key="topic", max_chars=40)
            level = right.selectbox("题目难度", list(LEVELS), index=1, key="difficulty")
            st.caption(
                "诊断和复习建议优先依据本地规则与课件证据；启用大模型回答时会发送问题、作答和引用片段。"
            )
        with st.container(horizontal=True):
            submit = st.button("生成复盘", type="primary")
            st.button("清空", on_click=fill_question, args=("",))
        if submit and not q.strip():
            st.info("请先输入问题或选择示例。")
        if submit and q.strip():
            generated = ai
            core_mode = {"智能混合（推荐）": "混合", "关键词匹配": "关键词", "语义相似": "向量"}[
                mode
            ]
            try:
                r = review(idx, q, core_mode, ai, course)
            except Exception:
                generated = False
                st.session_state.fallback = True
                r = review(idx, q, core_mode, False, course)
            r.update(
                created_at=datetime.now().isoformat(timespec="seconds"),
                course=course,
                answer_mode="拒答" if not r["hits"] else ("模型生成" if generated else "本地摘录"),
            )
            r.update(student=student.strip(), reference=reference.strip(), difficulty=level)
            enrich(idx, r, records, student.strip(), reference.strip(), topic.strip(), level, False)
            records.append(normalize_history_record(r.copy()))
            with history.open("a", encoding="utf8") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
            st.session_state.last = r
            st.rerun()
        if "last" in st.session_state:
            if st.session_state.pop("fallback", False):
                st.warning("生成接口未返回有效结果，已切换原文摘录。")
            r = st.session_state.last
            result(normalize_history_record(r.copy()), records)
if b.open:
    with b:
        checklist(records)
if c.open:
    with c:
        history_page(records)
if plan.open:
    with plan:
        planner(records)
