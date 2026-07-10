"""
测验引擎 — 从 super_tutor/engine/quiz_engine.py 移植。

移除了 Streamlit 依赖，使用 backend/db/ 层的模块级函数。
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import aiosqlite

from backend.models.question import Question
from backend.models.practice import PracticeRecord

logger = logging.getLogger(__name__)

_PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
_QUIZ_GEN_PROMPT_PATH = _PROMPTS_DIR / "quiz_gen.md"
_GRADE_PROMPT_PATH = _PROMPTS_DIR / "grade.md"


async def generate_questions(
    db: aiosqlite.Connection,
    llm: Any,
    kp_ids: list[str],
    count: int = 5,
    difficulty: str | None = None,
) -> list[Question]:
    """根据知识点生成题目。

    Args:
        db: 数据库连接。
        llm: LLM 实例。
        kp_ids: 知识点 ID 列表。
        count: 题目数量。
        difficulty: 可选难度。

    Returns:
        list[Question]: 生成的问题列表。
    """
    if not kp_ids or count < 1:
        raise ValueError("kp_ids 不能为空，count 必须 >= 1")

    from backend.db.knowledge import get_kp as db_get_kp

    # -- 收集知识点数据 --
    kp_infos: list[dict] = []
    for kp_id in kp_ids:
        kp_row = await db_get_kp(db, kp_id)
        if kp_row is None:
            continue
        kp_infos.append({
            "kp_id": kp_id,
            "title": kp_row.get("title", ""),
            "content": kp_row.get("content", ""),
            "summary": kp_row.get("summary", ""),
            "difficulty": kp_row.get("difficulty", "medium"),
        })

    if not kp_infos:
        raise ValueError("指定的知识点在数据库中不存在")

    # -- 构建 prompt --
    kp_context = "\n---\n".join(
        f"## 知识点: {i['title']}\n- kp_id: {i['kp_id']}\n- difficulty: {i['difficulty']}\n- summary: {i['summary']}\n\n{i['content']}"
        for i in kp_infos
    )
    constraints = [f"请生成 {count} 道题目。"]
    if difficulty:
        constraints.append(f"所有题目难度统一为: {difficulty}")

    user_prompt = (
        f"## 知识点列表\n\n{kp_context}\n\n"
        f"## 出题要求\n\n" + "\n".join(f"- {c}" for c in constraints)
    )

    # -- 调用 LLM --
    try:
        system_prompt = _QUIZ_GEN_PROMPT_PATH.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(f"无法加载出题提示词: {exc}") from exc

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    logger.info("Generating %d questions for %d KPs", count, len(kp_infos))
    try:
        if hasattr(llm, "ainvoke"):
            response = await llm.ainvoke(messages)
            raw = response.content if hasattr(response, "content") else str(response)
        else:
            raw = await llm.chat(messages=messages)
    except Exception as exc:
        raise RuntimeError(f"LLM 出题失败: {exc}") from exc

    # -- 解析 JSON --
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        raw = "\n".join(lines)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        logger.error("出题 JSON 解析失败: %s", raw[:500])
        raise RuntimeError(f"题目生成结果不是有效 JSON: {exc}") from exc

    raw_questions = data.get("questions", [])
    if not raw_questions:
        raise RuntimeError("LLM 未生成任何题目")

    # -- 创建并持久化 --
    from backend.db.questions import insert_question

    created: list[Question] = []
    now = datetime.now(timezone.utc).isoformat()
    fallback_kp_id = kp_ids[0]

    for item in raw_questions:
        q = Question(
            question_id=str(uuid4()),
            type=item.get("type", "multiple_choice"),
            difficulty=item.get("difficulty", "medium"),
            stem=item.get("stem", ""),
            options=item.get("options", []),
            correct_answer=item.get("correct_answer", ""),
            explanation=item.get("explanation", ""),
            kp_id=item.get("kp_id", "").strip() or fallback_kp_id,
            estimated_seconds=item.get("estimated_seconds", 120),
            points=item.get("points", 1.0),
            tags=item.get("tags", []),
            created_at=now,
        )
        await insert_question(
            db,
            question_id=q.question_id,
            type=q.type,
            difficulty=q.difficulty,
            stem=q.stem,
            options=q.options,
            correct_answer=q.correct_answer,
            explanation=q.explanation,
            kp_id=q.kp_id,
            estimated_seconds=q.estimated_seconds,
            points=q.points,
            tags=q.tags,
        )
        created.append(q)

    logger.info("Generated %d questions", len(created))
    return created


async def grade_answer(
    db: aiosqlite.Connection,
    llm: Any,
    question_id: str,
    user_answer: str,
    session_id: str = "",
) -> PracticeRecord:
    """批改一道题目的答案。

    选择题/判断题直接比对答案，其他题型调用 LLM 语义批改。

    Args:
        db: 数据库连接。
        llm: LLM 实例。
        question_id: 题目 ID。
        user_answer: 用户答案。
        session_id: 可选会话 ID。

    Returns:
        PracticeRecord: 批改结果。
    """
    from backend.db.questions import get_question

    q_row = await get_question(db, question_id)
    if q_row is None:
        raise ValueError(f"题目不存在: {question_id}")

    q_type = q_row.get("type", "")
    correct_answer = str(q_row.get("correct_answer", ""))
    kp_id = q_row.get("kp_id", "")

    # 程序批改（选择题/判断题）
    if q_type in ("multiple_choice", "true_false"):
        is_correct = user_answer.strip().lower() == correct_answer.strip().lower()
        score = 1.0 if is_correct else 0.0
    else:
        # LLM 语义批改
        try:
            system_prompt = _GRADE_PROMPT_PATH.read_text(encoding="utf-8")
        except OSError:
            system_prompt = "你是一个严格的评分老师。请批改学生的答案。"

        messages = [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": (
                    f"## 题目\n{q_row.get('stem', '')}\n\n"
                    f"## 正确答案\n{correct_answer}\n\n"
                    f"## 学生答案\n{user_answer}\n\n"
                    f"请判断正误，返回 JSON: {{\"is_correct\": true/false, \"score\": 0.0-1.0}}"
                ),
            },
        ]

        try:
            if hasattr(llm, "ainvoke"):
                response = await llm.ainvoke(messages)
                raw = response.content if hasattr(response, "content") else str(response)
            else:
                raw = await llm.chat(messages=messages)
        except Exception as exc:
            raise RuntimeError(f"批改失败: {exc}") from exc

        raw = raw.strip()
        if raw.startswith("```"):
            lines = raw.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            raw = "\n".join(lines)

        try:
            result = json.loads(raw)
        except json.JSONDecodeError:
            result = {"is_correct": False, "score": 0.0}

        is_correct = result.get("is_correct", False)
        score = float(result.get("score", 0.0))

    # -- 持久化练习记录 --
    from backend.db.practice import insert_practice_record

    record = await insert_practice_record(
        db,
        question_id=question_id,
        kp_id=kp_id,
        user_answer=user_answer,
        is_correct=is_correct,
        score=score,
        session_id=session_id,
    )

    # -- 错题入库 / 答对则从错题本移除 --
    from backend.db.wrong_book import upsert_wrong, delete_by_wrong_id

    if not is_correct:
        await upsert_wrong(
            db,
            question_id=question_id,
            kp_id=kp_id,
            wrong_answer=user_answer.strip(),
            correct_answer=correct_answer,
        )
    else:
        # 答对 → 如果之前错过，从错题本移除
        try:
            cursor = await db.execute(
                "SELECT wrong_id FROM wrong_questions WHERE question_id = ?",
                (question_id,),
            )
            row = await cursor.fetchone()
            if row:
                await delete_by_wrong_id(db, row["wrong_id"])
        except Exception:
            pass  # 错题本删除失败不影响主流程

    return PracticeRecord(**record)
