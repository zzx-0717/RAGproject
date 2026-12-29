# 课件资料目录

本目录按课程分类存放原始课件。课件总体积较大，默认不提交到 Git；提交前请使用 `data/material_audit.csv` 核对文件清单，并通过网盘、U 盘或课程资料包另行分发。

新增或替换课件后，删除旧索引并重建：

```powershell
cd D:\RAGproject
.\.venv\Scripts\python scripts\build_index.py
```

当前审计结果为 75 份可解析文件。扫描版 PDF、图片型 PPT 若没有文字层，需要先 OCR；当前项目不包含 OCR 流程。
