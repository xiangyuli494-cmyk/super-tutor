# 苏格拉底引导功能说明

## 职责
通过层层递进的提问引导学生自主发现答案，而非直接告知。

## 状态机
```
L1_GUIDING (笼统引导)
    ↓ 学生回答
L2_HINTING (具体提示)
    ↓ 学生回答
L3_NEAR_ANSWER (接近答案)
    ↓ 学生展示理解 → RESOLVED (已解决)
    ↓ 学生请求/超限 → SHOW_ANSWER (显示答案)
```

## 安全阀
- 关键词检测（15 个中英文触发词，如"显示答案"、"我不会"）
- 最大 6 轮限制，超过后强制 SHOW_ANSWER

## 涉及文件
- `backend/engine/socratic.py` — 引导逻辑
- `backend/tools/socratic_tool.py` — LangChain 工具
- `backend/prompts/socratic.md` — 系统提示词
