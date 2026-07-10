# 教材上传功能说明

## 职责
接收 PDF 文件或粘贴文本 → 提取内容 → LLM 解析为知识点 → 入库。

## 交互流程
1. 用户选择文件/粘贴文本 + 课程类型
2. POST /api/upload (multipart/form-data)
3. PDF 用 PyPDF2 提取文本
4. LLM 调用 parse_knowledge.md prompt 拆分为知识点
5. 知识点写入 knowledge_points 表
6. 返回 material_id + 知识点列表

## 知识点解析流程
1. 加载 prompts/parse_knowledge.md
2. 调用 LLM 拆分内容为知识点列表
3. 每条含 title, summary, content, keywords, difficulty, prerequisite_indices
4. 生成 UUID，写入 DB
5. 根据 prerequisite_indices 建立 prerequisite_ids / successor_ids 双向关系

## 涉及文件
- `backend/api/upload.py` — 上传端点
- `backend/engine/knowledge.py` — 解析逻辑
- `backend/prompts/parse_knowledge.md` — LLM prompt
- `frontend/index.html` — 上传 Tab
