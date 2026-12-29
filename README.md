# 智学错题本：基于 RAG 的知识点复盘与错题归因系统

智学错题本是面向课程课件范围的本地 RAG 学习助手，支持课件解析、来源定位、术语扩展、错题归因、复习清单和历史记录。系统默认使用本地原文摘录与规则诊断，不依赖远程大模型；也可选择性接入 OpenAI 兼容接口。

![系统总体架构图](docs/figures/系统总体架构图.png)

## 功能

- 读取 PDF、DOCX、PPTX、TXT 和 Markdown 课件，按课程目录分类，保留文件名、章节、页码或幻灯片号。
- 使用 BM25Plus、BGE 向量检索和 FAISS 完成混合检索，并支持中文术语、英文缩写、别名和词边界匹配。
- 对检索结果进行证据过滤、低质片段过滤和资料不足拒答；回答中的编号可回溯到具体课件原文。
- 根据题面、学生作答、参考答案和知识点线索生成结构化错因；线索不足时保留“待确认”。
- 生成结合作答、题面线索、错因和课件原文的复习建议，支持复习清单、复习计划、历史筛选、CSV/Markdown 导出和本地进度保存。
- 术语、别名和知识关系由课件文本自动提取，页面标注为“课程资料自动提取，仅供复习参考”。

## 运行环境

推荐 Windows 10/11 64 位和 Python 3.10。CPU 即可运行本地检索、规则诊断和评测；远程大模型为可选能力。

```powershell
cd D:\RAGproject
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run src/app.py
```

若 PowerShell 阻止脚本运行，可先执行：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

项目已包含 `data/chunks.json`、`data/index.faiss` 和本地 BGE 模型，可直接启动。新增或替换课件后，可在页面中加入资料库；修改解析、分块规则或删除索引缓存后再运行：

```powershell
.\.venv\Scripts\python.exe scripts\build_index.py
```

需要远程生成回答时，再配置 `LLM_BASE_URL`、`LLM_MODEL` 和 `LLM_API_KEY`。密钥不要写入代码、截图、Git 提交或报告。

## 复现实验

在仓库根目录运行：

```powershell
.\.venv\Scripts\python.exe src\evaluate.py
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe src\plot_evaluation.py
```

评测结果写入 `docs/evaluation_summary.json`、`docs/混合.json`、`docs/关键词.json`、`docs/向量.json` 和 `docs/figures/`。

正式测试集共 58 题，其中 50 道课程知识点回归题、8 道跨课程来源定位题；51 题设置期望来源，7 题为资料外拒答题。测试题依据课程内容人工构造。

混合模式结果：

| 指标 | 结果 |
|---|---:|
| 首条来源命中率 | 39/51，76.5% |
| 前四条来源命中率 | 47/51，92.2% |
| 关键词覆盖率 | 27/29，93.1% |
| 标签覆盖率 | 42/59，71.2% |
| 归因准确率 | 53/58，91.4% |
| 正确拒答率 | 7/7，100% |
| 平均返回片段数 | 2.50 |

58 题人工复核与分项评分结果见 `data/human_review_assignments.csv`。

## 代码结构

| 文件或目录 | 职责 |
|---|---|
| `src/app.py` | Streamlit 页面入口、资料上传、课程范围、检索方式和模型开关 |
| `src/core.py` | 课件解析、清洗分块、BM25/BGE/FAISS 检索、术语扩展、证据过滤和拒答 |
| `src/learning.py` | 错因诊断、复习建议、复习优先级、间隔安排和引用一致性检查 |
| `src/learning_ui.py` | 结构化诊断、引用检查、复习计划等页面组件 |
| `src/ui_pages.py` | 复习清单、历史记录、筛选和 CSV/Markdown 导出 |
| `src/ui_records.py` | 历史记录归一化、来源展示和错因名称兼容 |
| `src/styles.py` | 页面样式、术语卡、回答区和来源区渲染 |
| `src/term_dictionary.py` | 术语、别名、缩写和候选定义抽取 |
| `src/knowledge_graph.py` | 术语关系数据生成 |
| `src/evaluate.py` | 58 题自动评测、结果保存和图表数据生成 |
| `src/plot_evaluation.py` | 评测对比图绘制 |
| `src/audit_materials.py` | 课件数量、大小、文本块和字符规模审计 |
| `scripts/` | 索引构建、项目检查、复核表和术语抽样表生成 |
| `tests/` | 9 个单元测试，覆盖缩写边界、精确事实、拒答、历史兼容、诊断和优先级 |
| `data/` | 测试题、人工复核表、术语数据、文本块、FAISS 索引和课件审计结果 |
| `docs/` | 评测 JSON、图表、架构图和报告过程材料 |

## 数据说明

课件按 7 个课程目录组织，早期审计口径为 75 份可解析文件、约 340.4 MB、14133 个文本块和约 386 万字符。仓库包含文本块、FAISS 索引、本地模型和评测数据，可直接运行评测。

## 项目实现与依赖

项目使用 Streamlit、PyMuPDF、python-docx、python-pptx、rank-bm25、FAISS、ONNX Runtime、Tokenizers、requests 和 matplotlib 等组件。第三方组件及模型适用各自许可证。
