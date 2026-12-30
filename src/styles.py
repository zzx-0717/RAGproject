from html import escape
from learning_ui import diagnosis, evidence
import re
from ui_records import citation, grouped_sources, short, plain_label
import streamlit as st

CSS = """
<style>
.stApp {background:linear-gradient(130deg,#f6f6ff,#edf5ff)}
.stApp, .stApp :is(p,textarea,input,h1,h2,h3,label,button,summary) {font-family:"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif}
[data-testid=stHeader]{background:transparent}
[data-testid=stMainBlockContainer]{width:100%;max-width:1280px;margin:0 auto;padding:3.5rem clamp(12px,2vw,48px) 2rem}
[data-testid=stSidebar]{background:#f2f5ff;border-right:1px solid #dfe6fa}
[data-testid=stSidebarUserContent]{padding:0 14px 24px}
[data-testid=stVerticalBlock]{gap:.78rem}
[class*="st-key-card"],[data-testid=stExpander] details{
 background:white;border:1px solid #e3e8f8;border-radius:16px;padding:18px;
 box-shadow:0 6px 22px #35489909}
[data-testid=stSidebar] [class*="st-key-card"]{padding:14px}
[data-testid=stExpander] details{padding:3px 8px}
[class*="st-key-card"] details{background:#f6f8fc;box-shadow:none}
[data-testid=stTabs] [role=tablist]{gap:8px;border:none}
[data-testid=stTabs] [role=tab]{background:#ffffffad;border-radius:12px;padding:0 20px;height:42px;color:#445272}
[data-testid=stTabs] [role=tab][aria-selected=true]{background:#4945ce;color:white}
[data-testid=stTabs] [role=tab] p{font-weight:700}
[data-baseweb=tab-highlight],[data-baseweb=tab-border]{display:none}
[data-testid=stButton] button{border-radius:12px;font-weight:700;min-height:40px;color:#4338ca;background:#eef0ff;border:1px solid #dbdfff}
[data-testid=stButton] button[kind=primary]{background:linear-gradient(105deg,#5145dd,#2864cc);color:white;border:none;padding:0 26px}
[data-testid=stButton] button:hover{filter:brightness(.95)}
[data-baseweb=input],[data-baseweb=textarea],[data-baseweb=select]>div,[data-testid=stFileUploaderDropzone]{border-radius:12px}
[data-testid=stFileUploaderDropzone]{border:1px dashed #b5c2ee;flex-wrap:wrap}
[data-testid=stRadio] [role=radiogroup]{gap:7px;flex-wrap:wrap}
[data-testid=stRadio] label{margin:0}
.hero{display:flex;align-items:center;gap:18px;padding:24px 28px;border-radius:21px;color:white;
background:radial-gradient(circle at 92% 130%,#ffffff22 0 16%,transparent 16.3% 21%,#ffffff17 21.3% 26%,transparent 26.3%),linear-gradient(110deg,#4648b3,#4057bb 60%,#386aad);box-shadow:none}
.hero h1{color:white;font-size:30px;padding:0 0 5px;letter-spacing:1px}
.hero small{font-size:15px;color:#f2f6ff}
.logo{background:white;padding:10px;border-radius:16px;font-size:32px;line-height:1.2}
.section{font-size:17px;font-weight:700;color:#243257}
.stats,.tips{display:grid;gap:8px;grid-template-columns:1fr 1fr}
.stats div,.note,.question{border-radius:12px;padding:12px 15px;line-height:1.7}
.stats div{text-align:center;padding:7px;font-size:13px}
.stats strong{display:block;font-size:20px}
.stats div:last-child{grid-column:1/-1}
.blue,.question{background:#eaf2ff;color:#214eae}
.purple{background:#f1ecff;color:#6338b5}
.green{background:#e2f8f0;color:#096754}
.orange{background:#fff2dd;color:#994505}
.red{background:#ffebee;color:#b12143}
.chip,.ref{display:inline-block;border-radius:9px;padding:4px 10px;margin:2px 5px 2px 0;font-size:14px;font-weight:600}
.ref{background:#e8edff;color:#3948bd;padding:0 6px}
.term-grid{display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));margin:10px 0 4px}
.term-card{background:linear-gradient(135deg,#f7fbff,#f7f2ff);border:1px solid #dfe7ff;border-radius:14px;padding:13px 14px}
.term-head{display:flex;gap:7px;align-items:center;flex-wrap:wrap;margin-bottom:7px}
.term-name{font-size:15px;font-weight:800;color:#26346e}
.term-en{font-size:12px;color:#52618c;background:#fff;border:1px solid #e0e7fb;padding:2px 8px;border-radius:999px}
.term-alias{font-size:12px;color:#6b46c1;background:#efe9ff;padding:2px 7px;border-radius:999px}
.term-def{font-size:13px;line-height:1.68;color:#3d496b;white-space:normal}
.term-src{font-size:12px;color:#7783a3;margin-top:8px;line-height:1.5}
.term-note{font-size:12px;color:#8a93ad;margin:2px 0 8px}
.question{background:linear-gradient(110deg,#e2ecff,#ece8ff);color:#303f83}
.note b,.question b{display:block;margin-bottom:3px;font-size:14px}
.copy,.note,.question{white-space:pre-wrap;line-height:1.75}
.stApp :is(.copy,.note,.question,.chip,.section,summary,p){overflow-wrap:anywhere;word-break:break-word;max-width:100%}
@media(max-width:680px){
.hero{padding:16px;gap:10px}.hero h1{font-size:23px}.hero small{font-size:13px}.logo{font-size:22px;padding:7px}
.tips{grid-template-columns:1fr}
[data-testid=stTabs] [role=tab]{padding:0 7px}
[data-testid=stTabs] [role=tablist]{gap:4px}
[class*="st-key-card"]{padding:12px}
}

[data-testid=stSidebarUserContent] {padding-inline:12px!important}
[data-testid=stSidebar] [data-testid=stSidebarUserContent] > div{padding-inline:0!important}
[data-testid=stFileUploaderDropzone] :not(button):not(button *){white-space:normal!important;min-width:0;overflow-wrap:anywhere;max-width:100%}
[data-testid=stFileUploaderDropzone] small{font-size:12px}
[data-testid=stFileUploaderDropzone] p,
[data-testid=stFileUploaderDropzone] button {
    font-family:"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif !important;
}
[data-testid=stFileUploaderDropzone] button,
[data-testid=stFileUploaderDropzone] button span {
    font-size:15px !important;
    border-radius:10px !important;
    white-space:nowrap !important;
}
[data-testid=stFileUploaderDropzone] small {
    color:#7a849e !important;
}
[data-testid=stRadio] [role=radiogroup]{gap:4px!important}
[data-testid=stRadio] label p{font-size:14px}
.hero h1{margin:0!important;padding:0 0 5px!important}
[data-baseweb="tab-highlight"]{background:transparent!important}

@media(min-width:681px){
.stApp{--reading:clamp(18px,1.04vw,22px)}
.hero h1{font-size:clamp(36px,2vw,44px)}
.hero small,.copy,.question,.note,.stApp [data-testid=stMain] :is(p,input,textarea,[data-baseweb=select] div){font-size:var(--reading)}
.stApp [data-testid=stMain] textarea{min-height:clamp(140px,17vh,230px);line-height:1.6}
.stApp [data-testid=stTabs] [role=tab]{height:50px;padding-inline:24px}
.stApp [data-testid=stButton] button{min-height:46px}
.section{font-size:21px}
.chip,.ref,.note b,.question b,.stats div{font-size:16px}
.stats strong{font-size:25px}
.stApp [data-testid=stSidebar] :is(p,button){font-size:16px}
[data-testid=stFileUploaderDropzone] small{font-size:14px}
[data-testid=stSidebar] [data-testid=stSidebarUserContent]{padding-inline:0!important}
}
@media(min-width:1300px){
[data-testid=stSidebar][aria-expanded=true]{min-width:345px!important}
}

[data-testid=stFileUploaderDropzone] button [data-testid=stIconMaterial]{display:none}
[data-testid=stFileUploaderDropzone] button::before{content:"⤒";font-size:19px;line-height:1}

.term-card{overflow-wrap:anywhere}
.term-def,.term-src,.term-en,.term-alias{font-size:15px;color:#405173}
.term-name{font-size:18px}
.stApp [data-testid=stMain] textarea{min-height:112px}
.stApp [data-testid=stButton] button{height:auto;padding-block:8px}
[data-testid=stToolbarActions], [data-testid=stMainMenu],[data-testid=InputInstructions]{display:none}
[data-testid=stFileUploaderDropzone] button{font-size:0!important}
[data-testid=stFileUploaderDropzone] button span,[data-testid=stFileUploaderDropzone] button p,
[data-testid=stFileUploaderDropzone] small,[data-testid=stFileUploaderDropzoneInstructions]{display:none}
[data-testid=stFileUploaderDropzone] button::after{content:"选择文件";font-size:16px}
@media(max-width:680px){
 [data-testid=stTabs] [role=tab] p{font-size:13px}
 [data-testid=stTabs] [role=tab]{padding-inline:3px}
 .hero{padding:14px}
}
@media(max-width:540px){
 [data-testid=stTabs] [role=tablist]{flex-wrap:wrap;height:auto}
 [data-testid=stTabs] [role=tab] p{font-size:12px}
}
</style>
"""
HERO = """<div class="hero"><div class="logo">📚</div><div><h1>智学错题本</h1>
<small>基于检索增强生成的知识点复盘、错题归因与复习建议系统</small></div></div>"""
COLORS = dict(
    zip(
        ["概念不清", "流程混淆", "计算或操作失误", "记忆不牢", "资料缺失"],
        ["blue", "purple", "orange", "green", "red"],
    )
)


def section(title):
    st.html(f'<div class="section">{escape(title)}</div>')


def badge(text, color=None):
    return f'<span class="chip {color or COLORS.get(text, "blue")}">{escape(text)}</span>'


def tips(r):
    if r.get("kind") == "资料缺失":
        return
    tip = r.get("tip") or ""
    test = r.get("test") or ""
    if not tip and not test:
        return
    st.html(f"""<div class="tips">
      {f'<div class="note green"><b>复习建议</b>{escape(tip)}</div>' if tip else ""}
      {f'<div class="note orange"><b>自测题</b>{escape(test)}</div>' if test else ""}
    </div>""")


def term_cards(r):
    cards = r.get("term_cards") or []
    if not cards:
        return ""
    html = ['<div class="term-grid">']
    for card in cards:
        aliases = [a for a in card.get("aliases", []) if a and a != card.get("term")]
        source = card.get("source", "")
        source_text = escape(citation(card)) if source else "来源信息待补全"
        definition = short(card.get("definition") or "定义待补充，请对照原文。", 180)
        html.append(f"""
        <div class="term-card">
          <div class="term-head">
            <span class="term-name">{escape(card.get("term", ""))}</span>
            {f'<span class="term-en">{escape(card.get("english", ""))}</span>' if card.get("english") else ""}
            {"".join(f'<span class="term-alias">{escape(a)}</span>' for a in aliases[:3])}
          </div>
          {f'<div class="term-def">{escape(definition)}</div>' if definition else ""}
          <div class="term-src">课程资料自动提取 · 仅供参考<br>{source_text}</div>
        </div>""")
    html.append("</div>")
    return "".join(html)


def show_sources(hits):
    """保留答案编号，按位置展示原文。"""
    groups = grouped_sources(hits)
    for offset in range(0, len(groups), 3):
        label = "查看引用来源（最多 3 条）" if offset == 0 else "查看其余历史引用"
        with st.expander(label):
            for group in groups[offset : offset + 3]:
                h = group[0][1]
                nums = " ".join(f"[{i}]" for i, _ in group)
                title = h.get("title") or ""
                st.html(
                    f'<div class="copy"><b class="ref">{nums}</b> <b>{escape(citation(h))}</b></div>'
                )
                if title and title != h.get("location"):
                    st.text("章节 · " + title)
                st.text(short(h.get("text", ""), 260))
                if len(group) > 1 or len(h.get("text", "")) > 260:
                    with st.expander("展开完整原文 " + nums):
                        for n, part in group:
                            st.text(f"[{n}] " + str(part.get("text") or ""))


def result(r, records=(), key="current"):
    st.html(f'<div class="question"><b>我的问题</b>{escape(r.get("q", ""))}</div>')
    section("直接回答")
    if not r.get("hits"):
        st.warning("资料不足，未找到可引用的课件证据。")
    else:
        st.caption(
            {
                "本地摘录": "以下为课件原文摘录，不是模型生成的完整答案",
                "模型生成": "以下由大模型根据检索证据生成，引用编号对应下方来源",
            }.get(r.get("answer_mode"), "旧记录未注明生成方式，请核对课件原文。")
        )
        if not r.get("term_cards"):
            subject = re.split(r"和|与|的|是|怎么|如何|什么", r["q"].strip())[0]
            if not subject or not any(
                subject.casefold() in (h.get("text") or "").casefold() for h in r["hits"]
            ):
                st.warning("资料可能不足，以下片段未必能回答问题，请先核对原文。")
    answer = re.sub(r"(\[\d+\])", r'<span class="ref">\1</span>', escape(r.get("answer", "")))
    st.html(f'<div class="copy">{answer}</div>')

    diagnosis(r)
    tags = r.get("tags") or []
    if tags:
        section("知识点")
        selected = st.pills(
            "知识点",
            range(len(tags)),
            format_func=lambda i: plain_label(tags[i]),
            key="tag_" + key,
            label_visibility="collapsed",
        )
        if selected is not None and selected < len(tags):
            tag = tags[selected]
            for item in [x for x in records if tag in x.get("tags", [])][-5:][::-1]:
                st.text(short(item.get("q", ""), 100))
            for i, h in enumerate(r.get("hits", []), 1):
                if tag.lower() in str(h.get("text", "")).lower():
                    st.text(f"[{i}] " + short(h.get("text", ""), 240))

    cards = r.get("term_cards") or []
    if cards:
        section("术语证据链")
        st.html(term_cards({"term_cards": cards[:2]}))
        if len(cards) > 2:
            with st.expander("展开更多术语"):
                st.html(term_cards({"term_cards": cards[2:]}))

    if r.get("hits"):
        evidence(r)
        show_sources(r["hits"])

    section("复习行动")
    if r.get("kind") == "资料缺失":
        st.info("请补充相关课件或切换课程范围，再核对哪些原句能支持你的答案。")
    else:
        tips(r)
