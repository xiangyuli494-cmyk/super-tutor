# 数据看板功能说明

## 职责
Streamlit 只读看板，展示学习数据统计。不做任何写入操作。

## 页面结构
| Tab | 内容 | 数据来源 |
|-----|------|---------|
| 知识点总览 | st.dataframe 展示所有 KP | knowledge_points 表 |
| 掌握度分布 | st.metric + st.bar_chart | knowledge_points.mastery_level |
| 错题分析 | 错题列表 + 按 KP 统计 | practice_records JOIN questions |
| 学习日历 | 每日做题量 st.line_chart | practice_records.created_at |

## 涉及文件
- `dashboard/app.py` — Streamlit 应用
