"""工具：出题和批改工具。grade_answer 无需 question_id 参数——自动匹配最近生成的题目。"""

from __future__ import annotations
from typing import Any, Optional
from langchain_core.tools import tool


def generate_questions(db: Any = None) -> Any:
    from backend.engine.quiz import generate_questions as _gen

    @tool
    async def generate_questions(kp_ids: str, count: int = 1, difficulty: Optional[str] = None) -> str:
        """根据知识点生成练习题。学生要求出题时调用。参数: kp_ids=知识点ID, count=题目数, difficulty=难度。"""
        from backend.llm.client import create_llm_for_agent
        kp_list = [k.strip() for k in kp_ids.split(",") if k.strip()]
        if not kp_list: return "请提供至少一个知识点 ID。"
        try:
            qs = await _gen(db, create_llm_for_agent(), kp_list, count, difficulty)
        except Exception as e: return f"出题失败: {e}"
        if not qs: return "未能生成题目。"
        lines = [f"已生成 {len(qs)} 道题，请逐题回答：\n"]
        for i, q in enumerate(qs, 1):
            opts = "\n".join(f"{o.get('key','')}. {o.get('text','')}" for o in q.options)
            lines.append(f"**第{i}题** [{q.question_id}] | {q.type} | {q.difficulty}")
            lines.append(f"{q.stem}")
            if opts: lines.append(opts)
            lines.append("")
        return "\n".join(lines)
    return generate_questions


def grade_answer(db: Any = None, llm: Any = None) -> Any:
    from backend.engine.quiz import grade_answer as _grade

    @tool
    async def grade_answer(user_answer: str, question_id: str = "") -> str:
        """批改学生的答案并持久化到错题记录。学生提交答案后必须调用此工具。
        question_id 可选——留空时自动匹配最近生成的题目。"""
        from backend.llm.client import create_llm_for_agent
        _llm = llm or create_llm_for_agent()

        # 未提供 question_id：自动查最近的一道题
        if not question_id:
            cursor = await db.execute(
                "SELECT question_id FROM questions ORDER BY created_at DESC LIMIT 1"
            )
            row = await cursor.fetchone()
            if row: question_id = row[0]
            else: return "⚠️ 数据库中没有题目记录。请先调用 generate_questions 工具出题，等学生回答后再调用本工具批改。"
            await db.commit()

        try:
            record = await _grade(db, _llm, question_id, user_answer)
        except Exception as e: return f"批改失败: {e}"

        correct = "✅ 正确！" if record.is_correct else "❌ 做错了"
        return (
            f"### 批改结果\n\n{correct}\n得分: {record.score:.1f} 分\n"
            f"（错题已自动记录到错题本）" if not record.is_correct else
            f"### 批改结果\n\n{correct}\n得分: {record.score:.1f} 分"
        )
    return grade_answer
