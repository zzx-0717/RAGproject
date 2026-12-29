# 智学错题本：基于 RAG 的知识点复盘与错题归因系统

一个面向课程课件范围的本地 RAG 学习助手，支持课件检索、来源定位、术语扩展、错题归因、复习清单和历史记录。系统默认使用本地原文片段和规则诊断，不依赖远程大模型；也可以可选接入 OpenAI 兼容接口生成回答。

## 1. 项目简介

“智学错题本”用于把课程课件、错题或错误答案组织成可追溯的复习流程。用户输入问题后，系统先从本地课程资料中检索相关文本块，再展示原文来源、术语解释、结构化错因和复习动作，避免只返回一段没有依据的通用回答。

本项目主要用于课程实验和小组协作演示，不用于真实学生的长期学习数据采集。

## 2. 项目背景与解决的问题

普通问答系统容易出现以下问题：

- 回答内容超出课程课件范围，无法核对来源；
- 专业术语、英文缩写和别名无法匹配；
- 只给出答案，不说明错因、知识点和复习顺序；
- 错题记录分散，缺少后续复习清单和历史追踪；
- 资料不足时仍然编造答案。

本项目围绕“**课件范围内可追溯、错题归因可解释、复习动作可执行**”设计，重点不是做成通用作业帮，而是形成课程资料检索、术语证据链、错题诊断和复习记录的闭环。

## 3. 核心功能与亮点

- **递归解析课程资料**：支持 PDF、DOCX、PPTX、TXT、Markdown，并按课程目录分类。
- **文本分块与来源保留**：保留课程、文件名、章节、页码或幻灯片号，回答可回溯到原文。
- **关键词与向量混合检索**：BM25Plus 负责术语和精确词匹配，BGE 向量负责语义相似匹配。
- **术语与缩写扩展**：支持中文术语、英文缩写、别名和词边界匹配；自动术语均标记为候选，需要人工校对。
- **证据过滤与资料缺失拒答**：当课件中缺少足够证据时，返回明确的拒答提示，不强行生成结论。
- **结构化错题归因**：按概念理解、公式记忆、审题、计算、步骤缺失、方法选择、知识遗忘、迁移能力不足等类别诊断；缺少作答线索时返回“待确认”。
- **复习清单与历史记录**：支持查看复习优先级、自测题、历史筛选、CSV/Markdown 导出和本地复习进度。
- **可选远程大模型**：未配置 API 时使用本地检索结果和规则生成复习内容，配置完整后才启用远程回答。

## 4. 系统架构与处理流程

系统采用六层结构：

```text
资料导入层
  → 解析分块层
  → 索引与检索层
  → 错题归因层
  → 回答生成层
  → 页面展示层
```

离线阶段，程序读取 `data/raw/` 中的课件，提取正文、章节和位置信息，完成清洗、分块、术语统计、BGE 编码、BM25 索引和 FAISS 索引构建。

在线阶段，程序接收用户问题，进行术语扩展、关键词检索、向量检索、分数融合、证据过滤和来源整理，再结合错题线索生成结构化诊断、复习动作和页面展示。

![系统总体架构图](docs/figures/系统总体架构图.png)

## 5. 数据集说明

### 5.1 课程课件

课程资料按 7 个目录组织：

- 人工智能与机器学习；
- 大数据 Hadoop/Hive；
- 操作系统；
- 数据结构与算法；
- Java 与编程基础；
- Python 与数据分析；
- Linux 与工具。

早期课件审计结果为：

| 项目 | 数量 |
|---|---:|
| 可解析课程文件 | 75 份 |
| 课件总大小 | 约 340.4 MB |
| 解析文本块 | 14133 个 |
| 字符规模 | 约 386 万字符 |

当前运行索引还纳入了资料目录说明等 Markdown 文本，因此首页可能显示为 **76 个来源、14033 个文本块**。两组数字分别对应课件审计口径和当前索引口径，文本块数量会随分块参数和索引重建结果变化。

完整审计清单见 `data/material_audit.csv`。

### 5.2 测试集

正式评测集共 **58 题**：

- 50 道课程知识点回归题；
- 8 道跨课程定位题；
- 其中 51 题设置期望来源；
- 7 题为资料外问题，用于验证拒答能力。

测试题是根据课程内容人工构造的回归测试题，不是真实学生错题日志。自动生成但未完成人工核对的病句、填空、邮箱电话类题目只保留为草稿，不计入正式指标。

### 5.3 术语和人工复核数据

- `data/term_dictionary.json`：术语词典和候选扩展数据；
- `data/term_candidates.csv`：自动抽取的术语候选；
- `data/term_review_sample.csv`：120 条术语抽样校对表；
- `data/human_review_assignments.csv`：58 题人工复核分配表；
- `data/human_evaluation_template.csv`：人工评分模板。

自动抽取的术语、别名、知识关系和课件改写题均为**候选内容**，需要人工校对，不能表述为课程专家确认的标准术语表或真实文献检索结果。

### 5.4 运行包中的数据边界

为控制压缩包体积，本运行包默认不包含：

- `data/raw/` 原始课件（约 349 MB）；
- `.venv/` 虚拟环境；
- `.git/` 版本历史；
- 本机历史记录、练习记录和复习进度；
- 课程报告 Word、报告排版稿和报告截图。

运行包已包含 `data/chunks.json`、`data/index.faiss`、`model/` 和评测数据，因此在不重新解析原始课件的情况下可以直接启动和评测。若要新增课件、修改分块规则或重新构建索引，需要另行获取 `data/raw/` 原始资料。

## 6. 环境依赖

已验证的本地环境为 Windows、Python 3.10.21。建议使用 Python 3.10 或 3.11。

主要依赖：

- Streamlit：页面展示；
- PyMuPDF：PDF 解析；
- python-docx：DOCX 解析；
- python-pptx：PPTX 解析；
- rank-bm25：BM25Plus 关键词检索；
- faiss-cpu：向量索引；
- onnxruntime、tokenizers：本地 BGE 量化模型推理；
- requests：可选远程大模型接口调用；
- matplotlib：评测图表绘制。

依赖清单见 `requirements.txt`。

## 7. 快速开始

### 7.1 解压并创建虚拟环境

建议解压到路径不含特殊权限问题的目录，例如 `D:\RAGproject`。

```powershell
cd D:\RAGproject
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -r requirements.txt
```

如果 Windows 执行策略阻止脚本运行，可以先在当前终端执行：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### 7.2 启动系统

```powershell
.\.venv\Scripts\python -m streamlit run src/app.py --server.address 127.0.0.1
```

启动后浏览器会自动打开；如果没有打开，可复制终端中显示的本地地址。

若 8501 端口被占用，可以更换端口：

```powershell
.\.venv\Scripts\python -m streamlit run src/app.py --server.address 127.0.0.1 --server.port 8502
```

### 7.3 检查运行环境

```powershell
.\.venv\Scripts\python scripts\check_project.py
```

当前检查结果为：自动检查通过，0 个警告。

### 7.4 运行单元测试

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
```

当前共 9 个测试，覆盖英文缩写词边界、精确时间答案、资料缺失拒答、旧历史格式兼容、错题诊断、练习生成和复习优先级等逻辑。

### 7.5 运行评测

```powershell
.\.venv\Scripts\python src/evaluate.py
```

评测结果写入：

- `docs/evaluation_summary.json`；
- `docs/混合.json`；
- `docs/关键词.json`；
- `docs/向量.json`；
- `docs/figures/`。

如果要重新生成图表：

```powershell
.\.venv\Scripts\python src/plot_evaluation.py
```

### 7.6 重新构建索引

只有在新增或替换课件、修改解析/分块规则、删除 `data/chunks.json` 或 `data/index.faiss` 后才需要重建：

```powershell
.\.venv\Scripts\python scripts/build_index.py
```

重建前请确认 `data/raw/` 中已经放入课程资料。课件按课程建立子目录，支持 PDF、PPTX、DOCX、TXT 和 Markdown。

### 7.7 可选：配置远程大模型

未配置 API 时，系统使用本地原文摘录和规则诊断。只有需要远程生成回答时，才配置环境变量：

```powershell
$env:LLM_BASE_URL="https://api.deepseek.com/v1"
$env:LLM_MODEL="deepseek-chat"
$env:LLM_API_KEY="你的密钥"
```

密钥不要写入代码、README、截图、Git 提交、报告或聊天记录。若密钥曾在明文截图或终端中暴露，应立即在模型平台轮换。

## 8. 实验结果与评估指标

在 58 道正式测试题上，混合检索模式结果如下：

| 指标 | 结果 |
|---|---:|
| 首条来源命中率 | 39/51，76.5% |
| 前四条来源命中率 | 47/51，92.2% |
| 关键词覆盖率 | 27/29，93.1% |
| 标签覆盖率 | 42/59，71.2% |
| 归因准确率 | 53/58，91.4% |
| 资料缺失正确拒答率 | 7/7，100% |
| 平均返回片段数 | 2.50 |

三种检索模式的对比如下：

| 模式 | 首条来源 | 前四条来源 | 关键词覆盖 | 归因准确率 | 正确拒答 |
|---|---:|---:|---:|---:|---:|
| 关键词 | 34/51，66.7% | 46/51，90.2% | 25/29，86.2% | 53/58，91.4% | 7/7，100% |
| 向量 | 34/51，66.7% | 36/51，70.6% | 22/29，75.9% | 52/58，89.7% | 6/7，85.7% |
| 混合 | 39/51，76.5% | 47/51，92.2% | 27/29，93.1% | 53/58，91.4% | 7/7，100% |

这些结果来自人工构造的课程回归题和自动评测脚本，不等同于真实学生使用后的学习效果。人工评分、术语校对和远程大模型回答质量仍需组员按实际完成情况补充。

## 9. 目录结构

```text
智学错题本/
├─ src/
│  ├─ app.py                 Streamlit 主页面
│  ├─ core.py                解析、分块、检索、证据过滤和拒答
│  ├─ learning.py            错因诊断、复习优先级和练习生成
│  ├─ learning_ui.py         诊断结果与复习界面
│  ├─ ui_pages.py            复习清单、复习计划等页面
│  ├─ ui_records.py          历史记录和来源展示
│  ├─ term_dictionary.py     术语候选抽取
│  ├─ knowledge_graph.py      离线候选关系生成
│  ├─ evaluate.py            评测脚本
│  ├─ audit_materials.py      课件审计
│  └─ plot_evaluation.py     评测图表绘制
├─ scripts/
│  ├─ build_index.py         重建文本块和索引
│  ├─ check_project.py       项目完整性和密钥检查
│  ├─ make_review_assignment.py
│  └─ make_term_review_sample.py
├─ tests/
│  ├─ test_core.py
│  └─ test_learning.py
├─ data/
│  ├─ chunks.json            当前文本块
│  ├─ index.faiss            当前 FAISS 索引
│  ├─ test_questions.json    测试题
│  ├─ evaluation/            跨课程题等评测数据
│  ├─ term_dictionary.json    术语词典
│  ├─ term_candidates.csv    术语候选
│  ├─ human_review_assignments.csv
│  └─ material_audit.csv
├─ model/
│  ├─ model_quantized.onnx   BGE 量化模型
│  └─ tokenizer.json
├─ docs/
│  ├─ evaluation_summary.json
│  ├─ 混合.json、关键词.json、向量.json
│  └─ figures/               评测图和系统架构图
├─ requirements.txt
└─ README.md
```

## 10. 后续改进方向

- 增加真实错题日志和人工评分，替换或补充人工构造测试集；
- 改进计算失误、步骤缺失和多因混合题的诊断规则；
- 增加查询改写、多轮对话和更细粒度的章节定位；
- 完善扫描件 OCR、公式、复杂表格和代码块解析；
- 用真实自评和复习记录校准掌握度、优先级与间隔复习时间；
- 对术语和知识关系完成人工校对后，再决定是否重新开放图谱页面；
- 对远程大模型回答进行独立人工评分，不把模型生成内容视为已验证结论。

## 11. 引用、致谢与使用说明

本项目是课程学习用途的教学实验项目，课件、教材和课程资料的版权归原作者及课程方所有。项目使用的 Streamlit、PyMuPDF、python-docx、python-pptx、rank-bm25、FAISS、ONNX Runtime、Tokenizers 等开源工具，版权归各自开发者和维护者所有。

本 README 中的自动术语、候选关系、测试题和复习建议均需结合课程资料与人工复核结果使用。生成式 AI 可用于代码框架、文档初稿和文字润色，但代码运行、调试、实验分析、结果核对和最终提交应由小组成员独立理解并完成；每位成员的实际贡献、工时和提交记录应按真实情况填写。
