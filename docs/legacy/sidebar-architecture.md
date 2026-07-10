# AI 侧栏助手 — 技术架构文档

**版本：** v2.0
**状态：** 设计中
**最后更新：** 2026-07-07
**配套文档：** [sidebar-requirements.md](sidebar-requirements.md)

---

## 第 1 章 · 总体架构

### 1.1 核心决策

| 决策 | 结论 | 理由 |
|------|------|------|
| 后端框架 | FastAPI | 异步原生，SSE 流式支持好 |
| Agent 框架 | LangChain `create_agent` + `astream_events` | 自动工具编排 + 流式事件，已有 AI_Anlyaze 代码 |
| 数据库 | MySQL + 裸 SQL（aiomysql 连接池） | 与现有风格一致，不用 ORM |
| 向量库 | FAISS + LangChain 封装 | 本地无服务，已有 AI_Anlyaze 代码 |
| LLM | DeepSeek API（OpenAI SDK） | 与 Super Tutor 一致 |
| 前端 | Vue 2.7 CDN + Element UI | 从 AI_Anlyaze 迁移，最小改动 |
| 做题 | 全部在对话弹窗内，Markdown 渲染 | 零前端做题组件开发 |
| Streamlit | 降级为只读看板 | 保留可视化能力，不参与交互 |
| 部署 | 单端口 9200（FastAPI 挂 Vue 静态文件） | 简单 |

### 1.2 系统全景图

```
┌── 用户浏览器 ────────────────────────────────────────┐
│                                                        │
│  访问 localhost:9200                                   │
│       │                                                │
│       ▼                                                │
│  ┌─ Vue 弹窗（主力交互界面）──────┐                    │
│  │  [💬 对话]  [📚 上传]          │                    │
│  │  ┌──────────────────────────┐  │                    │
│  │  │ Markdown 渲染的消息列表   │  │                    │
│  │  │  · AI 回复（流式）       │  │                    │
│  │  │  · 题目卡片              │  │                    │
│  │  │  · 批改结果              │  │                    │
│  │  │  [输入框]          发送  │  │                    │
│  │  └──────────────────────────┘  │                    │
│  │  ⚡ [出题] [答疑] [错题] [上传] │                    │
│  └───────────────────────────────┘                    │
│       │ SSE streaming                                 │
│       ▼                                               │
│  FastAPI :9200                                        │
│       │                                               │
│       ├── POST /api/ask    (SSE 流式 Agent 对话)      │
│       ├── POST /api/upload  (教材上传)                │
│       ├── GET  /api/sessions (历史会话)               │
│       └── GET  /            (Vue 静态文件)            │
│                                                        │
│  ── 需要看数据时才打开 ──                              │
│  Streamlit :8501  →  只读连接 MySQL →  4 个看板 Tab    │
└────────────────────────────────────────────────────────┘
         │
         ▼
┌── 后端服务层 ─────────────────────────────────────────┐
│                                                        │
│  api/chat.py ──→ agent/loop.py ──→ LangChain Agent    │
│                      │                                 │
│        ┌─────────────┼─────────────┬──────────────┐   │
│        ▼             ▼             ▼              ▼   │
│  tools/rag_tool  tools/quiz   tools/kb   tools/       │
│  (FAISS 检索)    _tool.py     _tool.py   socratic     │
│                  (出题+批改)   (查库)     _tool.py     │
│        │             │             │         │         │
│        └─────────────┴─────────────┴─────────┘         │
│                          │                             │
│              ┌───────────┴───────────┐                │
│              ▼                       ▼                │
│        db/ (aiomysql 裸 SQL)    rag/ (FAISS +         │
│        ├─ connection.py         LangChain)            │
│        ├─ materials.py          ├─ splitter.py       │
│        ├─ knowledge.py          ├─ embedder.py       │
│        ├─ questions.py          ├─ indexer.py        │
│        ├─ practice.py           └─ retriever.py      │
│        └─ chat.py                                     │
│              │                                        │
│              ▼                                        │
│         MySQL (6 表)                                  │
│                                                        │
│  llm/client.py  ──→  DeepSeek API（OpenAI SDK）       │
│  super_tutor/engine/ ──→ 复用 KP 解析 / 出题 Prompt   │
└────────────────────────────────────────────────────────┘
```

---

## 第 2 章 · 项目结构

```
super-tutor-agent/
├── start.py                         # 一键启动（FastAPI + 可选 Streamlit）
├── requirements.txt                 # 依赖
├── .env                             # 环境变量
│
├── backend/                         # FastAPI 后端（核心）
│   ├── main.py                      # app 入口 + lifespan + 挂载静态文件
│   ├── config.py                    # 配置管理
│   │
│   ├── api/
│   │   ├── chat.py                  # POST /api/ask（SSE 流式）
│   │   ├── upload.py                # POST /api/upload
│   │   └── sessions.py              # CRUD /api/sessions
│   │
│   ├── agent/
│   │   ├── factory.py               # create_agent() — 工具 + system_prompt
│   │   └── prompts.py               # System prompt 模板
│   │
│   ├── tools/
│   │   ├── rag_tool.py              # FAISS 语义检索
│   │   ├── quiz_tool.py             # 出题 + 批改
│   │   ├── kb_tool.py              # 知识库查询 + 掌握度统计
│   │   └── socratic_tool.py         # 苏格拉底追问
│   │
│   ├── db/
│   │   ├── connection.py           # aiomysql 连接池创建
│   │   ├── schema.sql              # 6 张表 DDL
│   │   ├── materials.py            # 教材 CRUD
│   │   ├── knowledge.py            # KP CRUD
│   │   ├── questions.py            # 题目 CRUD
│   │   ├── practice.py             # 做题记录 CRUD
│   │   └── chat.py                 # 对话 session/message CRUD
│   │
│   ├── rag/
│   │   ├── splitter.py             # 文本切分（LangChain RecursiveCharacterTextSplitter）
│   │   ├── embedder.py            # Embedding（DeepSeek API / Ollama）
│   │   ├── indexer.py             # FAISS 索引构建 + 增量追加
│   │   └── retriever.py           # FAISS 检索封装
│   │
│   ├── llm/
│   │   └── client.py              # DeepSeek API 客户端（OpenAI SDK + 重试）
│   │
│   └── models/
│       ├── knowledge.py            # KnowledgePoint
│       ├── question.py             # Question
│       ├── practice.py             # PracticeRecord
│       └── chat.py                 # ChatSession / ChatMessage
│
├── frontend/                        # Vue 2 前端（从 AI_Anlyaze 迁移 + 扩展）
│   ├── index.html                   # 弹窗入口 + 上传 Tab
│   ├── css/style.css                # 样式
│   └── js/
│       ├── app.js                   # Vue 实例 + SSE 流式 + 状态管理
│       └── markdown-renderer.js     # marked + highlight.js 封装
│
├── dashboard/                       # Streamlit 只读看板
│   └── app.py                       # ~500 行，4 个 Tab，纯只读
│
├── super_tutor/                     # 保留（Engine 逻辑供 Agent 工具复用）
│   ├── engine/
│   │   ├── knowledge_engine.py      # KP 解析逻辑 → backend/tools/ 调用
│   │   ├── quiz_engine.py           # 出题/批改逻辑 → backend/tools/quiz_tool 调用
│   │   └── socratic_engine.py       # 追问逻辑 → backend/tools/socratic_tool 调用
│   └── prompts/                     # LLM Prompt 模板（复用）
│       ├── parse_knowledge.md
│       ├── quiz_gen.md
│       ├── grade.md
│       └── socratic.md
│
├── faiss-index/                     # FAISS 索引文件
│   └── default/
│       ├── index.faiss
│       └── index.pkl
│
└── docs/
    ├── requirements.md              # Super Tutor 原需求
    ├── architecture.md              # Super Tutor 原架构
    ├── sidebar-requirements.md      # 本文档需求篇
    └── sidebar-architecture.md      # 本文档
```

---

## 第 3 章 · 数据库设计

### 3.1 表总览

| 表名 | 用途 | 核心写入方 |
|------|------|-----------|
| `materials` | 学习材料 | 上传入口（PDF/文本/LLM生成） |
| `knowledge_points` | 知识点（核心实体） | KnowledgeEngine / LLM 生成 |
| `questions` | 题库 | Agent 出题 / 用户粘贴 |
| `practice_records` | 做题记录 | Agent 批改 |
| `chat_sessions` | 对话会话 | Agent 开场 |
| `chat_messages` | 对话消息 | 每轮对话 |

### 3.2 DDL

```sql
-- 1. 学习材料
CREATE TABLE materials (
    id          VARCHAR(36)  PRIMARY KEY,
    title       VARCHAR(500) NOT NULL,
    content     LONGTEXT     NOT NULL,
    course_type VARCHAR(50)  NOT NULL DEFAULT '',
    source      VARCHAR(20)  NOT NULL DEFAULT 'upload',  -- upload / llm_generated / user_pasted
    status      VARCHAR(20)  NOT NULL DEFAULT 'draft',   -- draft / processing / ready / error
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    INDEX idx_mat_source (source),
    INDEX idx_mat_course (course_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 2. 知识点
CREATE TABLE knowledge_points (
    id               VARCHAR(36)  PRIMARY KEY,
    material_id      VARCHAR(36)  NOT NULL,
    title            VARCHAR(500) NOT NULL,
    summary          VARCHAR(256) NOT NULL DEFAULT '',
    content          TEXT         NOT NULL,
    keywords         JSON         NOT NULL,
    difficulty       VARCHAR(20)  NOT NULL DEFAULT 'medium',
    course_type      VARCHAR(50)  NOT NULL DEFAULT '',
    chapter_index    INT          NOT NULL DEFAULT 0,
    prerequisite_ids JSON         NOT NULL,
    successor_ids    JSON         NOT NULL,
    mastery_level    FLOAT        NOT NULL DEFAULT 0.0,
    vector_id        VARCHAR(36)  DEFAULT NULL,
    created_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    INDEX idx_kp_material (material_id),
    INDEX idx_kp_title (title),
    INDEX idx_kp_difficulty (difficulty),
    INDEX idx_kp_vector (vector_id),
    CONSTRAINT fk_kp_material FOREIGN KEY (material_id) REFERENCES materials(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 3. 题库
CREATE TABLE questions (
    id               VARCHAR(36)  PRIMARY KEY,
    kp_id            VARCHAR(36)  NOT NULL DEFAULT '',
    type             VARCHAR(30)  NOT NULL,
    difficulty       VARCHAR(20)  NOT NULL DEFAULT 'medium',
    stem             LONGTEXT     NOT NULL,
    options          JSON         NOT NULL,
    correct_answer   TEXT         NOT NULL,
    explanation      TEXT         NOT NULL DEFAULT '',
    kp_context       TEXT         NOT NULL DEFAULT '',
    source           VARCHAR(20)  NOT NULL DEFAULT 'generated',  -- generated / user_pasted
    vector_id        VARCHAR(36)  DEFAULT NULL,
    metadata         JSON         NOT NULL DEFAULT '{}',
    created_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_q_kp (kp_id),
    INDEX idx_q_type (type),
    INDEX idx_q_source (source),
    INDEX idx_q_vector (vector_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 4. 做题记录
CREATE TABLE practice_records (
    id                VARCHAR(36) PRIMARY KEY,
    question_id       VARCHAR(36) NOT NULL,
    user_answer       TEXT        DEFAULT NULL,
    is_correct        TINYINT(1)  DEFAULT NULL,       -- NULL=未批改, 0=错, 1=对
    score             FLOAT       DEFAULT NULL,
    time_spent_seconds INT        NOT NULL DEFAULT 0,
    attempt_number    INT         NOT NULL DEFAULT 1,
    note              TEXT        NOT NULL DEFAULT '',
    created_at        DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_pr_question (question_id),
    INDEX idx_pr_correct (is_correct),
    INDEX idx_pr_created (created_at),
    CONSTRAINT fk_pr_question FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 5. 对话会话
CREATE TABLE chat_sessions (
    id          VARCHAR(36)  PRIMARY KEY,
    title       VARCHAR(500) NOT NULL DEFAULT '',
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 6. 对话消息
CREATE TABLE chat_messages (
    id          VARCHAR(36) PRIMARY KEY,
    session_id  VARCHAR(36) NOT NULL,
    role        VARCHAR(10) NOT NULL,                   -- user / assistant / tool
    content     LONGTEXT    NOT NULL,
    intent      VARCHAR(30) DEFAULT NULL,               -- quiz / help / query / review / upload / chat
    metadata    JSON        NOT NULL DEFAULT '{}',
    vector_id   VARCHAR(36) DEFAULT NULL,
    created_at  DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_cm_session (session_id),
    INDEX idx_cm_role (role),
    INDEX idx_cm_vector (vector_id),
    CONSTRAINT fk_cm_session FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

### 3.3 数据流

```
上传教材                        LLM 直接生成主题            用户粘贴题目
    │                                │                        │
    ▼                                ▼                        ▼
materials (1 row)              materials (1 row)         questions (1 row)
source='upload'                source='llm_generated'    source='user_pasted'
    │                                │                        │
    ▼                                ▼                        ├─→ FAISS
KnowledgeEngine ─────────→ knowledge_points (N rows) ←── 自动匹配/创建
    │                                │
    ▼                                ▼
FAISS 向量化                    FAISS 向量化

Agent 出题
    │
    ▼
questions (N rows) ──→ FAISS 向量化
    │
    ▼
Agent 批改
    │
    ▼
practice_records (N rows)

对话交互
    │
    ▼
chat_sessions (1 row) → chat_messages (N rows) ──→ FAISS 向量化（异步）
```

---

## 第 4 章 · LangChain Agent 设计

### 4.1 工具清单

```python
# tools/rag_tool.py
@tool
async def retrieve_context(query: str) -> str:
    """在向量知识库中语义检索与用户问题最相关的知识点、题目和历史对话。
    当用户提到某个概念、题目类型或历史讨论时优先使用。"""

# tools/quiz_tool.py
@tool
async def generate_questions(
    kp_ids: Annotated[list[str], "知识点 ID 列表"],
    count: Annotated[int, "出题数量 1-20"] = 5,
    difficulty: Annotated[str | None, "难度：beginner/easy/medium/hard/expert"] = None,
    qtype: Annotated[str | None, "题型：multiple_choice/true_false/fill_in_blank/short_answer/essay/coding"] = None,
) -> str:
    """为用户生成指定知识点的练习题，返回 JSON 格式题目列表。"""

@tool
async def grade_answer(
    question_id: Annotated[str, "题目 ID"],
    user_answer: Annotated[str, "用户的答案"],
) -> str:
    """批改用户对某道题的答案，返回是否正确、详细解析和得分。"""

# tools/kb_tool.py
@tool
async def get_kb_summary() -> str:
    """返回知识库概况：教材数、KP 数量、题目数、掌握度分布、错题统计。"""

@tool
async def get_mastery(kp_name: Annotated[str | None, "知识点名称关键词，留空返回全部"] = None) -> str:
    """查询知识点的掌握度，返回 JSON 格式的掌握度列表。"""

@tool
async def get_wrong_questions(kp_id: Annotated[str | None, "知识点 ID，留空返回全部"] = None, limit: int = 10) -> str:
    """查询用户做错的题目列表。"""

# tools/socratic_tool.py
@tool
async def start_socratic(
    question_text: Annotated[str, "题目的完整文本"],
    kp_ids: Annotated[list[str] | None, "相关知识点 ID"] = None,
) -> str:
    """对一道用户不会的题目启动苏格拉底式引导对话。从 L1 笼统引导开始，不直接给答案。"""

@tool
async def continue_socratic(
    user_response: Annotated[str, "用户对上一轮引导的回应"],
) -> str:
    """继续苏格拉底对话的下一轮引导。根据用户表现决定升级(L2→L3)、降级、解决或显示答案。"""
```

### 4.2 Agent 创建

```python
# agent/factory.py

from langchain.agents import create_agent
from langchain_openai import ChatOpenAI

from tools.rag_tool import retrieve_context
from tools.quiz_tool import generate_questions, grade_answer
from tools.kb_tool import get_kb_summary, get_mastery, get_wrong_questions
from tools.socratic_tool import start_socratic, continue_socratic

def create_tutor_agent(llm: ChatOpenAI):
    return create_agent(
        llm=llm,
        tools=[
            retrieve_context,
            generate_questions,
            grade_answer,
            get_kb_summary,
            get_mastery,
            get_wrong_questions,
            start_socratic,
            continue_socratic,
        ],
        system_prompt=(
            "你是一个专业的 AI 学习助手，帮助用户通过练习和答疑掌握知识。\n"
            "\n"
            "## 核心能力\n"
            "1. 出题练习：从知识库中检索知识点并生成练习题\n"
            "2. 批改解析：批改用户的答案并给出详细解析\n"
            "3. 知识检索：搜索知识库回答用户关于知识点和掌握度的疑问\n"
            "4. 错题复习：帮用户回顾错题并针对性出题\n"
            "5. 苏格拉底引导：对用户不会的题目逐步引导，不直接给答案\n"
            "\n"
            "## 行为准则\n"
            "- 用户说"出题""练习""来几道"→ 先用 retrieve_context 检索知识点，再调用 generate_questions\n"
            "- 用户粘贴一道题并问"怎么做""帮我看看"→ 用 start_socratic 引导，不直接给答案\n"
            "- 用户问"学得怎么样""掌握度""薄弱项"→ 调用 get_kb_summary 或 get_mastery\n"
            "- 用户说"错题""复习"→ 调用 get_wrong_questions 了解情况，然后 generate_questions\n"
            "- **逐题呈现**：一次只在对话中展示一道题，等用户回答后再展示下一道\n"
            "- 每道题批改后给出简洁解析，三题结束后给出小结\n"
            "- 回答简洁、结构化，用 Markdown 排版\n"
            "- 全程使用中文\n"
            "\n"
            "## 知识库概况\n"
            "首次对话时，调用 get_kb_summary 了解知识库状态。"
            "如果知识库为空，引导用户通过三种方式开始：直接说想练的主题、粘贴一道题、或上传教材。"
        ),
    )
```

### 4.3 API 层调用

```python
# api/chat.py

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import json

router = APIRouter()

class AskRequest(BaseModel):
    question: str
    session_id: str | None = None

@router.post("/api/ask")
async def ask(req: AskRequest, request: Request):
    pool = request.app.state.db_pool
    agent = request.app.state.agent

    # 处理 session
    session_id = req.session_id or await create_session(pool, req.question)

    async def event_stream():
        async for event in agent.astream_events(
            {"messages": [
                *await load_chat_history(pool, session_id),
                {"role": "user", "content": req.question},
            ]},
            version="v2",
        ):
            kind = event["event"]

            if kind == "on_chat_model_stream":
                content = event["data"]["chunk"].content
                if content:
                    yield f'{{"t":"text","c":{json.dumps(content)}}}\n'

            elif kind == "on_tool_start":
                name = event["name"]
                yield f'{{"t":"tool_start","name":{json.dumps(name)}}}\n'

            elif kind == "on_tool_end":
                name = event["name"]
                output = str(event["data"].get("output", ""))[:200]
                yield f'{{"t":"tool_end","name":{json.dumps(name)},"output":{json.dumps(output)}}}\n'

        yield f'{{"t":"done","session_id":{json.dumps(session_id)}}}\n'

    return StreamingResponse(event_stream(), media_type="text/event-stream")
```

---

## 第 5 章 · RAG / FAISS 设计

### 5.1 索引内容

| 来源 | 向量化文本 | source_type | source_id |
|------|-----------|-------------|-----------|
| knowledge_points | `title + "\n\n" + summary + "\n\n" + content` | `kp` | kp.id |
| questions | `stem + "\n\n" + explanation` | `question` | question.id |
| chat_messages(user) | `content` | `chat_user` | message.id |
| chat_messages(assistant) | `content` | `chat_assistant` | message.id |

### 5.2 索引构建

```python
# rag/indexer.py

from langchain_community.vectorstores import FAISS
from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag.embedder import get_embedder
from rag.splitter import split_text

async def build_index(materials: list[dict], kps: list[dict]) -> FAISS:
    """从教材和 KP 构建初始 FAISS 索引"""
    documents = []

    for kp in kps:
        text = f"{kp['title']}\n\n{kp['summary']}\n\n{kp['content']}"
        chunks = split_text(text, chunk_size=300, overlap=30)
        for i, chunk in enumerate(chunks):
            documents.append({
                "content": chunk,
                "metadata": {
                    "source_type": "kp",
                    "source_id": kp["id"],
                    "title": kp["title"],
                    "chunk_index": i,
                }
            })

    # LangChain 封装：从文本列表 + metadata 列表构建
    texts = [d["content"] for d in documents]
    metadatas = [d["metadata"] for d in documents]

    embedder = get_embedder()
    vectorstore = FAISS.from_texts(texts, embedder, metadatas=metadatas)
    return vectorstore

async def add_to_index(vectorstore: FAISS, source_type: str,
                        source_id: str, text: str, **extra_meta):
    """增量追加一条记录到 FAISS"""
    chunks = split_text(text, chunk_size=300, overlap=30)
    metadatas = [{
        "source_type": source_type,
        "source_id": source_id,
        "chunk_index": i,
        **extra_meta,
    } for i in range(len(chunks))]

    vectorstore.add_texts(chunks, metadatas=metadatas)
```

### 5.3 检索接口

```python
# rag/retriever.py

async def search(vectorstore: FAISS, query: str, top_k: int = 5,
                  source_type: str = None) -> list[dict]:
    """语义搜索，可选按 source_type 过滤"""
    if source_type:
        docs = vectorstore.similarity_search(
            query, k=top_k,
            filter={"source_type": source_type}
        )
    else:
        docs = vectorstore.similarity_search(query, k=top_k)

    return [
        {"content": d.page_content, "metadata": d.metadata}
        for d in docs
    ]
```

---

## 第 6 章 · LLM 客户端与 Embedding

### 6.1 LLM 客户端

```python
# llm/client.py

from langchain_openai import ChatOpenAI
from openai import AsyncOpenAI
import os

def get_llm() -> ChatOpenAI:
    """创建 LangChain 兼容的 LLM 实例"""
    return ChatOpenAI(
        model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        temperature=0.7,
        max_tokens=4096,
    )

def get_raw_client() -> AsyncOpenAI:
    """创建原始 OpenAI SDK 客户端（用于直接调用）"""
    return AsyncOpenAI(
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    )
```

### 6.2 Embedding

```python
# rag/embedder.py

from langchain_openai import OpenAIEmbeddings
import os

def get_embedder() -> OpenAIEmbeddings:
    """创建 Embedding 实例。
    支持 DeepSeek Embedding API 和本地 Ollama。
    """
    return OpenAIEmbeddings(
        model=os.getenv("DEEPSEEK_EMBEDDING_MODEL", "text-embedding-3-small"),
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    )
```

---

## 第 7 章 · 数据库连接层

### 7.1 连接池

```python
# db/connection.py

import aiomysql
import os

async def create_pool():
    return await aiomysql.create_pool(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        db=os.getenv("DB_NAME", "super_tutor"),
        minsize=2,
        maxsize=10,
        autocommit=True,
        cursorclass=aiomysql.DictCursor,
    )
```

### 7.2 CRUD 示例

```python
# db/questions.py

import uuid
from datetime import datetime

async def insert_question(pool, **kwargs) -> dict:
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            qid = kwargs.get("id") or str(uuid.uuid4())
            await cur.execute(
                """INSERT INTO questions (id, kp_id, type, difficulty, stem,
                   options, correct_answer, explanation, source, created_at)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (qid, kwargs["kp_id"], kwargs["type"], kwargs.get("difficulty", "medium"),
                 kwargs["stem"], kwargs.get("options", "[]"), kwargs["correct_answer"],
                 kwargs.get("explanation", ""), kwargs.get("source", "generated"),
                 datetime.now().isoformat())
            )
            return {"id": qid}

async def get_question(pool, qid: str) -> dict | None:
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT * FROM questions WHERE id = %s", (qid,))
            return await cur.fetchone()

async def list_questions_by_kp(pool, kp_id: str, limit: int = 20) -> list[dict]:
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT * FROM questions WHERE kp_id = %s ORDER BY created_at DESC LIMIT %s",
                (kp_id, limit)
            )
            return await cur.fetchall()
```

---

## 第 8 章 · FastAPI 应用入口

### 8.1 main.py

```python
# backend/main.py

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
import os

from db.connection import create_pool
from db.schema import init_db
from llm.client import get_llm
from agent.factory import create_tutor_agent
from api.chat import router as chat_router
from api.upload import router as upload_router
from api.sessions import router as sessions_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动
    app.state.db_pool = await create_pool()
    await init_db(app.state.db_pool)
    app.state.llm = get_llm()
    app.state.agent = create_tutor_agent(app.state.llm)

    yield

    # 关闭
    app.state.db_pool.close()
    await app.state.db_pool.wait_closed()

app = FastAPI(title="Super Tutor AI Assistant", lifespan=lifespan)

app.include_router(chat_router)
app.include_router(upload_router)
app.include_router(sessions_router)

# 挂载 Vue 前端静态文件（必须放最后）
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
```

### 8.2 启动

```bash
# 初始化数据库
mysql -u root -e "CREATE DATABASE IF NOT EXISTS super_tutor"
mysql -u root super_tutor < backend/db/schema.sql

# 启动
python start.py
# → FastAPI  : http://localhost:9200  (Vue 前端 + API)
# → Streamlit: http://localhost:8501  (可选，加 --dashboard 才启动)
```

---

## 第 9 章 · Vue 前端设计

### 9.1 整体结构

从 AI_Anlyaze 迁移，改动点：

```
frontend/
├── index.html          # 弹窗入口 + 上传 Tab
│   · 右上角悬浮竖排按钮 "AI 学习助手"
│   · 弹窗顶部: [💬 对话] [📚 上传] 两个 Tab
│   · 对话 Tab: 聊天界面（原有，基本不变）
│   · 上传 Tab: 文件拖拽 + 文本粘贴 + 课程类型选择
│   · 底部: 快捷按钮行
├── css/style.css       # 新增上传 Tab 样式
└── js/
    ├── app.js           # Vue 实例，新增 tab 切换 + 上传逻辑
    └── markdown-renderer.js  # marked + hljs 封装
```

### 9.2 弹窗结构

```html
<div class="dialog-box" style="width:520px; height:560px;">
    <!-- 顶部 Tab -->
    <div class="dialog-header">
        <span class="tab" :class="{active: activeTab==='chat'}" @click="activeTab='chat'">💬 对话</span>
        <span class="tab" :class="{active: activeTab==='upload'}" @click="activeTab='upload'">📚 上传</span>
        <span class="dialog-close" @click="closeDialog">✕</span>
    </div>

    <!-- 对话 Tab -->
    <div class="dialog-body" v-show="activeTab==='chat'">
        <!-- 原有聊天界面 -->
    </div>

    <!-- 上传 Tab -->
    <div class="dialog-body" v-show="activeTab==='upload'">
        <!-- 上传界面 -->
    </div>
</div>
```

### 9.3 SSE 消息处理

```javascript
// 处理 SSE 事件类型
function handleSSEEvent(data) {
    switch (data.t) {
        case 'text':
            appendToCurrentMessage(data.c);    // 流式追加文本
            break;
        case 'tool_start':
            showToolStatus(`正在${data.name}...`);
            break;
        case 'tool_end':
            hideToolStatus();
            break;
        case 'done':
            finishMessage(data.session_id);
            break;
        case 'error':
            showError(data.c);
            break;
    }
}
```

### 9.4 知识库为空时的引导

```javascript
// Vue data
kbEmpty: true,  // 从 GET /api/sessions/summary 获取

// 模板
<div v-if="kbEmpty" class="onboarding">
    <p>欢迎！想怎么开始？</p>
    <div class="onboarding-cards">
        <div class="card" @click="quickAction('我想练...')">🎯 直接练一个主题</div>
        <div class="card" @click="quickAction('这道题帮我看看：')">📋 粘贴一道题</div>
        <div class="card" @click="activeTab='upload'">📚 上传教材</div>
    </div>
</div>
<div v-else>
    <!-- 正常对话输入框 -->
</div>
```

---

## 第 10 章 · Streamlit 只读看板

### 10.1 定位

纯只读数据看板，不做任何写入。用户平时不需要打开。

### 10.2 代码结构 (~500行)

```python
# dashboard/app.py
import streamlit as st
import pymysql
import os

st.set_page_config(layout="wide", page_title="Super Tutor 学习看板")

@st.cache_resource
def get_conn():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "super_tutor"),
        cursorclass=pymysql.cursors.DictCursor,
    )

conn = get_conn()

tab1, tab2, tab3, tab4 = st.tabs([
    "📋 知识点总览", "📊 掌握度分布", "📕 错题分析", "📅 学习日历"
])

with tab1:
    # st.dataframe 展示 knowledge_points 表
    ...

with tab2:
    # st.bar_chart + st.metric 掌握度
    ...

with tab3:
    # practice_records JOIN questions，按 KP 分组
    ...

with tab4:
    # st.line_chart 每日做题量
    ...
```

---

## 第 11 章 · 配置与启动

### 11.1 .env

```bash
# LLM
DEEPSEEK_API_KEY=sk-xxx
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
DEEPSEEK_EMBEDDING_MODEL=text-embedding-3-small

# MySQL
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=
DB_NAME=super_tutor

# FAISS
FAISS_INDEX_PATH=./faiss-index/default
```

### 11.2 requirements.txt

```
# Web 框架
fastapi>=0.115.0
uvicorn[standard]>=0.30.0
python-multipart>=0.0.9
python-dotenv>=1.0.0

# 数据库
aiomysql>=0.2.0
pymysql>=1.1.0              # Streamlit 看板用

# LLM Agent
langchain>=0.3.0
langchain-openai>=0.2.0
langchain-community>=0.3.0
langchain-text-splitters>=0.3.0
openai>=1.0.0

# RAG
faiss-cpu>=1.8.0
numpy>=1.26.0

# PDF 解析
PyPDF2>=3.0.0

# 数据校验
pydantic>=2.0.0

# 看板（可选）
streamlit>=1.35

# 测试
pytest>=8.0.0
pytest-asyncio>=0.24.0
```

### 11.3 启动

```bash
# 1. 初始化
pip install -r requirements.txt
mysql -u root -e "CREATE DATABASE IF NOT EXISTS super_tutor"
mysql -u root super_tutor < backend/db/schema.sql
cp .env.example .env  # 填上 API Key

# 2. 启动
python start.py
# → http://localhost:9200  Vue 前端 + API
# → python start.py --dashboard  加 Streamlit 看板
```

---

## 附录 A · 迁移路线图

| 阶段 | 内容 | 预估 |
|------|------|------|
| **Phase 1** | MySQL 建表 + `db/` 层 CRUD（6 张表） | 1-2 天 |
| **Phase 2** | RAG 层（Splitter / Embedder / Indexer / Retriever） | 1 天 |
| **Phase 3** | LLM Client + LangChain Agent 工厂 + 8 个 Tool | 2 天 |
| **Phase 4** | FastAPI endpoint（/api/ask SSE + /api/upload + /api/sessions） | 1.5 天 |
| **Phase 5** | Vue 前端（迁移 + Tab + 上传面板 + SSE 适配） | 1.5 天 |
| **Phase 6** | Streamlit 只读看板（4 个 Tab） | 0.5 天 |
| **Phase 7** | 对接 Super Tutor Engine（KP 解析 + 出题 Prompt 复用） | 1 天 |
| **Phase 8** | 测试 + 调试 | 2 天 |

## 附录 B · 与 Super Tutor v3.2 差异总览

| 维度 | v3.2 | v4.0 |
|------|------|------|
| 后端框架 | Streamlit 内建 | FastAPI |
| 数据库 | SQLite + aiosqlite | MySQL + aiomysql |
| Agent | 无（按钮驱动） | LangChain `create_agent` + 8 个 Tool |
| RAG | 无 | FAISS + LangChain 封装 |
| 做题 | Streamlit 页面表单控件 | **对话消息里**，Markdown 渲染，打字答题 |
| 上传 | Streamlit Tab | **Vue 弹窗内 Tab** |
| 对话持久化 | session_state（易失） | MySQL chat_sessions + chat_messages |
| Streamlit | 全部功能 | 降级为只读看板（4 Tab） |
| 部署端口 | 8501 | 9200（Vue 前端 + API 同端口） |
