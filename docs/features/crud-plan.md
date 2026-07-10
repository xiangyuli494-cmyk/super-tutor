# 资料 & 知识点删改功能 — 规划书

**日期：** 2026-07-10

---

## 现状

### 已有的 `db/` 层函数

| 表 | 增 | 查 | 改 | 删 |
|----|-----|-----|-----|-----|
| materials | `insert_material` | `get_material`, `count_materials` | `update_material_status`（仅状态） | ❌ 无 |
| knowledge_points | `insert_kp` | `get_kp`, `list_kps_by_material`, `search_kps_by_title`, `get_kp_stats` | `update_mastery`（仅掌握度） | ❌ 无 |
| questions | `insert_question` | `get_question`, `list_questions_by_kp`, `list_questions_by_ids` | ❌ 无 | ❌ 无 |
| practice_records | `insert_practice_record` | `list_wrong_records`, `count_by_date`, `get_practice_stats` | ❌ 无 | ❌ 无 |
| chat_sessions | `create_session` | `list_sessions`, `list_messages` | `update_session_title` | `delete_session` ✅ |

### 已有的 API 端点

| 端点 | 方法 |
|------|------|
| `/api/sessions/{id}` | DELETE ✅ |
| 其他 | 全 GET/POST，零 PUT/PATCH/DELETE |

---

## 需要补的

### 1. DB 层 — 补 4 个改/删函数

```python
# backend/db/materials.py
async def update_material(db, material_id: str, updates: dict) -> None   # 改标题/内容/课程
async def delete_material(db, material_id: str) -> None                    # 删材料+级联删 KP/题

# backend/db/knowledge.py
async def update_kp(db, kp_id: str, updates: dict) -> None                # 改标题/内容/摘要/关键词/难度
async def delete_kp(db, kp_id: str) -> None                                # 删 KP + 级联删关联题目

# backend/db/questions.py
async def update_question(db, qid: str, updates: dict) -> None            # 改题干/答案/解析
async def delete_question(db, qid: str) -> None                            # 删题目 + 关联练习记录

# backend/db/practice.py
async def delete_practice_record(db, record_id: str) -> None               # 删单条练习记录
```

### 2. API 层 — 补 7 个端点

```
PUT    /api/materials/{id}         → 修改材料
DELETE /api/materials/{id}         → 删除材料（级联删 KP + 题目）

PUT    /api/knowledge-points/{id}  → 修改知识点
DELETE /api/knowledge-points/{id}  → 删除知识点（级联删题目）

PUT    /api/questions/{id}         → 修改题目
DELETE /api/questions/{id}         → 删除题目

DELETE /api/practice-records/{id}  → 删除练习记录
```

### 3. 前端 Streamlit — 管理面板

在侧栏底部加一个「⚙️ 管理」展开区：

```
⚙️ 管理
├── 📚 资料管理
│   ├── [资料列表] ← 每行：标题 + 课程 + 状态
│   ├── [编辑] → modal 弹窗改标题/内容/课程
│   └── [删除] → 确认对话框
│
└── 📋 知识点管理
    ├── [知识点列表] ← 每行：标题 + 难度 + 掌握度
    ├── [编辑] → modal 改标题/摘要/关键词/难度
    └── [删除] → 确认对话框
```

同时在主看板的知识点表格每一行加操作列：
- 知识点总览 Tab → 每行右侧加「✏️ 编辑」「🗑 删除」

---

## 分工预估

| 层次 | 文件 | 工作量 | 谁做 |
|------|------|--------|------|
| DB | `materials.py` +2 函数 | 简单 | 我（Flash） |
| DB | `knowledge.py` +2 函数 | 简单 | 我 |
| DB | `questions.py` +2 函数 | 简单 | 我 |
| DB | `practice.py` +1 函数 | 简单 | 我 |
| API | 新建 `backend/api/materials.py` | 中等 | V4 Pro |
| API | 新建 `backend/api/knowledge_api.py` | 中等 | V4 Pro |
| API | 新建 `backend/api/questions_api.py` | 中等 | V4 Pro |
| 前端 | `app.py` 侧栏 + 看板列 | 中等 | Claude Code |

---

## 执行顺序

1. **先 DB**（无依赖）→ 我直接写
2. **再 API**（依赖 DB）→ V4 Pro
3. **最后前端**（依赖 API）→ Claude Code

---

## 修改文件清单

```
backend/db/materials.py     ← +2 函数
backend/db/knowledge.py     ← +2 函数
backend/db/questions.py     ← +2 函数
backend/db/practice.py      ← +1 函数
backend/api/materials.py    ← 新建，PUT + DELETE
backend/api/knowledge_api.py← 新建，PUT + DELETE
backend/api/questions_api.py← 新建，PUT + DELETE
backend/main.py             ← +3 条 app.include_router
app.py                      ← 侧栏管理面板 + 表格操作列
```
