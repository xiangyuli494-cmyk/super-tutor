# 知识库查询功能说明

## 职责
查询学习进度、知识点掌握度、错题列表。

## 查询类型
| 查询 | 工具 | 数据源 |
|------|------|--------|
| 知识库概况 | get_kb_summary | materials + knowledge_points + practice_records |
| 知识点掌握度 | get_mastery(kp_name) | knowledge_points |
| 错题列表 | get_wrong_questions(kp_id, limit) | practice_records JOIN questions |

## 涉及文件
- `backend/tools/kb_tool.py` — 3 个 LangChain 工具
- `backend/db/knowledge.py` — KP 查询
- `backend/db/practice.py` — 错题查询
- `backend/db/materials.py` — 材料统计
