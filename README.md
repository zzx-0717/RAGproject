# 智学错题本

基于 Streamlit 和本地 RAG 的课程错题复盘系统，支持课件检索、来源定位、错因诊断、复习计划与历史记录。系统默认使用本地检索和规则诊断，也可接入 OpenAI 兼容的大模型接口。

![系统架构图](docs/figures/架构图.png)

## 🎯 项目简介

智学错题本面向课程课件范围内的复习场景。学生输入题目、错误答案或解题过程后，系统从课件中召回相关证据，生成带出处的回答、错因判断、复习建议和自测题，并将复习记录保存在本地。

### 核心功能

- **课件管理与来源追溯**：读取 PDF、DOCX、PPTX、TXT 和 Markdown，按课程目录递归解析，保留章节、页码或幻灯片号。
- **混合检索**：融合 BM25、BGE 语义向量和 FAISS 检索结果，支持英文缩写、别名、术语和词边界匹配。
- **错题归因与复习建议**：结合题面、学生作答、参考答案和知识点线索判断错因，并生成复习动作、建议题量和间隔安排。
- **复习清单与历史记录**：支持筛选、状态更新、CSV/Markdown 导出和本地进度保存。
- **术语与知识关系**：自动提取术语、别名和候选关系，页面标注为“课程资料自动提取，仅供复习参考”。
- **资料不足拒答**：课件证据不足时优先提示资料缺失，不生成缺少来源支撑的确定性答案。

## 📁 项目结构

```text
RAGproject/
├─ src/
│  ├─ app.py                   # Streamlit 入口、资料上传和模型开关
│  ├─ core.py                  # 解析、分块、混合检索、证据过滤和拒答
│  ├─ learning*.py             # 错因诊断、复习计划和页面组件
│  ├─ ui_*.py、styles.py       # 复习清单、历史记录和页面样式
│  ├─ term_*.py、knowledge_graph.py
│  └─ evaluate*.py、plot_*.py  # 评测、汇总和图表生成
├─ scripts/                    # 建索引、生成复核表等辅助脚本
├─ tests/                      # 检索、拒答、历史兼容和诊断测试
├─ data/
│  ├─ raw/                     # 课程原始课件，默认不入库
│  ├─ evaluation/              # 附加评测题
│  ├─ test_questions.json      # 58 道课程回归题
│  ├─ human_review_assignments.csv
│  └─ 术语、错题、历史和索引缓存等运行数据
├─ docs/
│  ├─ figures/                 # 架构图、用例图和评测图
│  ├─ screenshots/             # 当前页面截图
│  └─ evaluation_summary.json  # 评测汇总
├─ model/                      # 本地 BGE 模型，默认不入库
├─ requirements.txt
└─ README.md
```

## 🚀 快速开始

推荐 Windows 10/11 64 位和 Python 3.10。

```powershell
git clone https://github.com/zzx-0717/RAGproject.git
cd RAGproject
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run src/app.py
```

如果 PowerShell 阻止激活脚本，可在当前窗口执行：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

课件放入 `data/raw/` 后，页面会递归读取课程子目录。新增或替换课件、修改解析规则后，可运行：

```powershell
.\.venv\Scripts\python.exe scripts\build_index.py
```

当前本机已保留 `data/chunks.json`、`data/index.faiss` 和 `model/` 下的本地模型；新克隆环境需要先准备这些缓存文件，再构建索引。

## 📊 评测结果

正式测试集包含 58 道人工构造的课程回归题，其中 51 道设置期望来源，7 道为资料外拒答题。测试题依据课程内容编写，用于检查当前课件范围内的检索、归因和拒答表现，不代表真实学生错题日志。

混合检索模式结果：

| 指标 | 结果 |
|---|---:|
| 首条来源命中率 | 39/51，76.5% |
| 前四条来源命中率 | 47/51，92.2% |
| 关键词覆盖率 | 27/29，93.1% |
| 标签覆盖率 | 42/59，71.2% |
| 归因准确率 | 53/58，91.4% |
| 正确拒答率 | 7/7，100% |
| 平均返回片段数 | 2.50 |

58 题人工复核已完成，评分覆盖检索相关性、回答正确性、引用支撑、归因合理性、建议可用性和拒答合理性。逐题评分与修改标记见 `data/human_review_assignments.csv`。

复现评测和测试：

```powershell
.\.venv\Scripts\python.exe src\evaluate.py
.\.venv\Scripts\python.exe src\plot_evaluation.py
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

评测结果写入 `docs/evaluation_summary.json`、`docs/混合.json`、`docs/关键词.json`、`docs/向量.json` 和 `docs/figures/`。

## ⚙️ 大模型接口

系统默认使用本地检索、原文摘录和规则诊断，不调用外部模型。需要生成自然语言回答时，先在当前 PowerShell 窗口配置 OpenAI 兼容接口：

```powershell
$env:LLM_BASE_URL="https://api.deepseek.com/v1"
$env:LLM_MODEL="deepseek-chat"
$env:LLM_API_KEY="你的 API Key"
.\.venv\Scripts\python.exe -m streamlit run src/app.py
```

接口配置完整后，页面中的“使用大模型生成回答”才可勾选。API Key 不要写入代码、截图、提交记录或报告。

## 🧩 技术栈

Python、Streamlit、PyMuPDF、python-docx、python-pptx、rank-bm25、FAISS、ONNX Runtime、Tokenizers、requests 和 matplotlib。第三方组件及模型适用各自许可证。
