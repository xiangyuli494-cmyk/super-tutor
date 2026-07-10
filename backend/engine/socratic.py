"""
苏格拉底追问引擎 — 从 super_tutor/engine/socratic_engine.py 移植。

移除了 Streamlit 依赖，使用 backend/db/ 层的模块级函数。
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Optional
from uuid import uuid4

logger = logging.getLogger(__name__)

_PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
_SOCRATIC_PROMPT_PATH = _PROMPTS_DIR / "socratic.md"

_MAX_DIALOGUE_TURNS = 6

SHOW_ANSWER_TRIGGERS = [
    "显示答案", "告诉我答案", "直接说答案", "公布答案",
    "看答案", "给答案", "答案是什么", "正确答案是什么",
    "我不会", "完全不会", "太难了", "想不出来",
    "show answer", "tell me the answer", "give me the answer",
]


async def start_socratic(
    llm: Any,
    question_text: str,
    kp_ids: list[str],
    db: Any = None,
) -> dict:
    """启动苏格拉底引导。

    Args:
        llm: LLM 实例。
        question_text: 学生提出的问题或错题文本。
        kp_ids: 关联的知识点 ID 列表。
        db: 可选数据库连接（用于获取 KP 内容）。

    Returns:
        dict: {"turn_id": str, "level": "L1_GUIDING", "teacher_message": str, ...}
    """
    kp_context = ""
    if db and kp_ids:
        from backend.db.knowledge import get_kp
        kp_parts = []
        for kp_id in kp_ids[:3]:
            kp = await get_kp(db, kp_id)
            if kp:
                kp_parts.append(f"- {kp['title']}: {kp['summary']}")
        kp_context = "\n".join(kp_parts)

    try:
        system_prompt = _SOCRATIC_PROMPT_PATH.read_text(encoding="utf-8")
    except OSError as exc:
        system_prompt = "你是一个苏格拉底式教师，通过提问引导学生自己发现答案。"

    user_prompt = (
        f"## 学生问题\n{question_text}\n\n"
        f"## 相关知识点\n{kp_context or '（暂无）'}\n\n"
        f"请从 L1_GUIDING 层级开始引导。"
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    try:
        if hasattr(llm, "ainvoke"):
            response = await llm.ainvoke(messages)
            raw = response.content if hasattr(response, "content") else str(response)
        else:
            raw = await llm.chat(messages=messages)
    except Exception as exc:
        raise RuntimeError(f"苏格拉底追问失败: {exc}") from exc

    return _parse_socratic_response(raw)


async def continue_socratic(
    llm: Any,
    history: list[dict],
    user_response: str,
    db: Any = None,
) -> dict:
    """继续苏格拉底对话。

    Args:
        llm: LLM 实例。
        history: 对话历史（SocraticTurn dict 列表）。
        user_response: 学生本轮回答。
        db: 可选数据库连接。

    Returns:
        dict: 下一轮引导。
    """
    # 安全阀1：检测是否要求显示答案
    if _is_show_answer_request(user_response):
        return {
            "turn_id": str(uuid4()),
            "level": "SHOW_ANSWER",
            "teacher_message": (
                "好的，让我为你详细解析。请问你目前对这个知识点的理解是怎样的？\n\n"
                "（如果你希望直接看答案，请再次输入 **显示答案**。）"
            ),
            "resolved": False,
        }

    # 安全阀2：超过最大轮数
    if len(history) >= _MAX_DIALOGUE_TURNS:
        return {
            "turn_id": str(uuid4()),
            "level": "SHOW_ANSWER",
            "teacher_message": "我们已经讨论了几轮，现在让我来总结一下正确答案和解析。",
            "resolved": True,
        }

    # 构建历史 prompt
    history_text = "\n".join(
        f"教师: {h.get('teacher_message', '')}\n学生: {h.get('student_response', '')}"
        for h in history
    )

    try:
        system_prompt = _SOCRATIC_PROMPT_PATH.read_text(encoding="utf-8")
    except OSError:
        system_prompt = "你是一个苏格拉底式教师。"

    user_prompt = (
        f"## 对话历史\n{history_text}\n\n"
        f"## 学生本轮回应\n{user_response}\n\n"
        f"请根据学生的回应判断下一层级并生成引导内容。"
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    try:
        if hasattr(llm, "ainvoke"):
            response = await llm.ainvoke(messages)
            raw = response.content if hasattr(response, "content") else str(response)
        else:
            raw = await llm.chat(messages=messages)
    except Exception as exc:
        raise RuntimeError(f"苏格拉底追问失败: {exc}") from exc

    return _parse_socratic_response(raw)


def _parse_socratic_response(raw: str) -> dict:
    """解析 LLM 返回的苏格拉底响应。"""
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
    except json.JSONDecodeError:
        data = {"teacher_message": raw}

    return {
        "turn_id": str(uuid4()),
        "level": data.get("level", "L1_GUIDING"),
        "teacher_message": data.get("teacher_message", raw),
        "expected_concepts": data.get("expected_concepts", []),
        "resolved": data.get("resolved", False) or data.get("level") in ("RESOLVED", "SHOW_ANSWER"),
        "resolution_note": data.get("resolution_note", ""),
    }


def _is_show_answer_request(text: str) -> bool:
    """检测学生是否要求显示答案。"""
    lowered = text.strip().lower()
    return any(t.lower() in lowered for t in SHOW_ANSWER_TRIGGERS)
