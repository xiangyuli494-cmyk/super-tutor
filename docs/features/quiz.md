# 出题练习功能说明

## 职责
根据知识点生成题目、批改学生答案。

## 出题流程
1. Agent 调用 generate_questions(kp_ids, count, difficulty)
2. 从 DB 获取知识点内容 + 前置知识摘要
3. 加载 prompts/quiz_gen.md，调用 LLM 生成题目
4. 题目持久化到 questions 表
5. 逐题呈现（一次一道，等用户回答后再出下一道）

## 批改流程
1. Agent 调用 grade_answer(question_id, user_answer)
2. 选择题/判断题 → 程序直接比对（零 LLM 成本）
3. 填空/简答/论述 → 调用 LLM 语义批改（prompts/grade.md）
4. 结果写入 practice_records 表

## 涉及文件
- `backend/engine/quiz.py` — 出题 + 批改逻辑
- `backend/tools/quiz_tool.py` — LangChain 工具封装
- `backend/db/questions.py` — 题目 CRUD
- `backend/db/practice.py` — 练习记录 CRUD
- `backend/prompts/quiz_gen.md` — 出题 prompt
- `backend/prompts/grade.md` — 批改 prompt
