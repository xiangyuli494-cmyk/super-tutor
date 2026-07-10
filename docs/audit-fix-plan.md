# Super Tutor v4.0 — 审计修复规划书

**审计来源：** Claude Code  
**日期：** 2026-07-09  
**发现问题：** 30 项（3 Critical / 4 High / 23 Medium）

---

## 修复策略

**分三轮，每轮独立可验证：**

| 轮次 | 范围 | 修复项 | 预计工作量 |
|------|------|--------|-----------|
| Round 1 | Critical 3 项 | asyncio.run 修复 + embedder API 修复 + CORS | 1h |
| Round 2 | High 4 项 | 认证 + 上传限制 + FAISS 安全 + 代码清理 | 2h |
| Round 3 | Medium 23 项重点 | 测试、速率限制、配置统一、质量 | 3h |

---

## Round 1 — Critical Fixes（阻塞性问题）

### Fix 1.1: `asyncio.run()` 在 event loop 内调用

**问题：** `backend/tools/*.py` 全部 8 个工具都用 `asyncio.run()` 调用异步 DB 函数，但 Agent 通过 `agent.astream_events()` 运行在 asyncio event loop 内。

**方案：** 工具函数改为 async + 使用 `asyncio.get_event_loop().run_until_complete()` 或者 hack 用 `nest_asyncio.apply()`。

**更优方案（推荐）：** 所有 `@tool` 改为 `async def`，LangChain 1.3+ 原生支持 async tool：

```python
# Before (broken)
@tool
def grade_answer(question_id: str, user_answer: str) -> str:
    record = asyncio.run(_grade_answer(db, _llm, question_id, user_answer))
    ...

# After (fixed)
@tool
async def grade_answer(question_id: str, user_answer: str) -> str:
    record = await _grade_answer(db, _llm, question_id, user_answer)
    ...
```

**影响文件：**
- `backend/tools/quiz_tool.py` — `generate_questions`, `grade_answer`
- `backend/tools/kb_tool.py` — `get_kb_summary`, `get_mastery`, `get_wrong_questions`
- `backend/tools/socratic_tool.py` — `start_socratic`, `continue_socratic`
- `backend/tools/rag_tool.py` — `retrieve_context`（同步调用 FAISS，可能不需要改）

**风险：** 低。LangChain `create_agent` 原生支持 async tool。

### Fix 1.2: `embedder.py` API 方法名错误

**问题：** `get_embeddings_batch()` 第 65 行写了 `client.embeddings.input(...)`，正确方法名是 `client.embeddings.create(...)`。

**方案：** 直接改方法名 + 检查返回值字段名是否一致。

**影响文件：** `backend/rag/embedder.py:65`

**风险：** 零。纯 typo 修复。

### Fix 1.3: CORS 配置违反协议

**问题：** `allow_credentials=True` + `allow_origins=["*"]` 浏览器直接拒绝。

**方案：** 去掉 `allow_credentials=True`（当前无认证需求，不需要 credentials）。

**影响文件：** `backend/main.py:36`

**风险：** 零。

---

## Round 2 — High-Impact Issues

### Fix 2.1: 上传文件大小限制

**方案：** 
- FastAPI 层：`UploadFile` 加 `max_size` 校验
- `start.py` / `backend/main.py` 配置 `MAX_UPLOAD_SIZE` 环境变量（默认 10MB）

**影响文件：** `backend/api/upload.py`, `backend/config.py`

### Fix 2.2: FAISS pickle 安全

**方案：** 
- 加文档注释警告
- 配置项 `FAISS_ALLOW_DESERIALIZATION` 默认为 False

**影响文件：** `backend/rag/indexer.py`

### Fix 2.3: 无认证保护

**方案（轻量）：** 
- 环境变量 `TUTOR_SECRET_TOKEN` 做 Bearer token 验证
- `start.py` 启动时随机生成 token 并打印
- API 层加 `Depends(verify_token)` 中间件

**影响文件：** `backend/main.py`, `backend/api/*.py`

### Fix 2.4: 代码清理 — 标记 legacy 代码

**方案：** 
- `super_tutor/` 目录下加 `DEPRECATED.md`
- `app.py` 顶部加注释声明已迁移到 `backend/`
- 将来不删（保留作为 prompts 引用源），但明确标记

**影响文件：** `super_tutor/DEPRECATED.md`（新建）, `app.py`

---

## Round 3 — Medium Issues（重点项）

### Fix 3.1: 新 backend 代码零测试

**方案：**
- 新建 `tests/backend/` 目录
- `test_db_crud.py` — 测试 6 表 CRUD
- `test_rag_splitter.py` — 测试文本切分
- `test_models.py` — 测试 Pydantic 模型
- 约 20-30 个测试用例

### Fix 3.2: 速率限制

**方案：**
- 用 `slowapi` 库（轻量，FastAPI 原生兼容）
- `/api/ask` 限制 30 req/min（会话 IP）
- `/api/upload` 限制 10 req/min

### Fix 3.3: 配置统一

**方案：**
- 所有 `os.getenv()` 调用统一走到 `config.py` 的 `AppConfig`
- `backend/llm/client.py` 从 `AppConfig` 读配置
- `backend/main.py` 实例化 `AppConfig` 并注入

### Fix 3.4: `init_db()` 每次请求都跑

**方案：**
- `startup` 事件中初始化一次
- 各 API 端点去掉 `init_db()` 调用
- 用模块级 `_db_initialized` flag

### Fix 3.5: 前端 API 地址可配置

**方案：**
- `frontend/js/config.js` 新建，放 `API_BASE` 常量
- `app.js` 从 config.js 读取

### Fix 3.6: SSE 格式规范化

**方案：**
- 每个 event 加 `data:` 前缀
- 前端解析兼容新旧格式

---

## 执行顺序 & 分工

```
Round 1 (Critical)
├── Fix 1.1 asyncio.run 改写    ← 我（Flash）→ 改完后 delegate_task(V4 Pro) 复查
├── Fix 1.2 embedder typo      ← 我（Flash）→ 一条 patch
└── Fix 1.3 CORS               ← 我（Flash）→ 一条 patch

Round 2 (High)
├── Fix 2.1 上传大小限制        ← Claude Code
├── Fix 2.2 FAISS 安全          ← Claude Code
├── Fix 2.3 认证保护            ← delegate_task(V4 Pro)
└── Fix 2.4 Legacy 标记         ← 我（Flash）

Round 3 (Medium)
├── Fix 3.1 测试               ← Claude Code
├── Fix 3.2 速率限制           ← Claude Code
├── Fix 3.3 配置统一           ← 我（Flash）
├── Fix 3.4 init_db 优化       ← 我（Flash）
├── Fix 3.5 前端可配置          ← Claude Code
└── Fix 3.6 SSE 规范           ← 我（Flash）
```

---

## 验证标准

每轮修复完成后：
1. `pytest tests/` 全部通过
2. `curl /health` 正常
3. `curl /api/ask` SSE 流式正常
4. 前端 `file://` 打开无 JS 报错
