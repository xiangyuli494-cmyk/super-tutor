"""
知识点引擎 — 从 super_tutor/engine/knowledge_engine.py 移植。

移除了 Streamlit 依赖，使用 backend/db/ 层的模块级函数。
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from uuid import uuid4

import aiosqlite

from backend.db.knowledge import insert_kp
from backend.models.knowledge import KnowledgePoint

logger = logging.getLogger(__name__)

# 默认 prompt 路径 — 相对于项目根目录
_PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
_PARSE_PROMPT_PATH = _PROMPTS_DIR / "parse_knowledge.md"


async def parse_knowledge(
    db: aiosqlite.Connection,
    llm: Any,
    content: str,
    course_type: str,
    material_id: str,
) -> list[KnowledgePoint]:
    """将教材原文解析为结构化知识点列表。

    流程：
    1. 加载系统提示词
    2. 构建消息 → 调用 LLM
    3. 解析 JSON
    4. 逐条写入 DB
    5. 建立前置/后继双向关系

    Args:
        db: 数据库连接。
        llm: LangChain BaseChatModel 实例。
        content: 教材原文。
        course_type: 课程类型。
        material_id: 材料 ID。

    Returns:
        list[KnowledgePoint]: 解析后的知识点列表。
    """
    # -- 第 1 步：加载提示词 --
    try:
        system_prompt = _PARSE_PROMPT_PATH.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(f"无法加载知识点解析提示词: {exc}") from exc

    # -- 第 2 步：调用 LLM --
    user_prompt = (
        f"## 教材内容\n\n课程类型: {course_type}\n\n"
        f"{content}\n\n"
        f"请按 JSON 格式输出所有知识点的解析结果。"
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    logger.info("开始解析教材 %s (course_type=%s)", material_id, course_type)
    try:
        if hasattr(llm, "invoke"):
            response = await llm.ainvoke(messages)
            raw = response.content if hasattr(response, "content") else str(response)
        else:
            raw = await llm.chat(messages=messages)
    except Exception as exc:
        raise RuntimeError(f"LLM 调用失败: {exc}") from exc

    # -- 第 3 步：解析 JSON --
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        raw = "\n".join(lines).strip()

    if not raw:
        logger.error("LLM 返回了空内容 | API Key: %s... | Model: %s",
                     os.environ.get("DEEPSEEK_API_KEY","")[:8],
                     os.environ.get("TUTOR_MODEL","deepseek-chat"))
        raise RuntimeError("LLM 返回空内容，请检查 DEEPSEEK_API_KEY 是否有效")

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        logger.error("LLM JSON 解析失败，原始返回: %s", raw[:800])
        raise RuntimeError(f"知识点解析结果不是有效 JSON。LLM 返回: {raw[:200]}...") from exc

    raw_kps = data.get("knowledge_points", [])
    if not raw_kps:
        raise RuntimeError("LLM 未返回任何知识点")

    # -- 第 4 步：逐条写入 DB --
    index_to_kp_id: dict[int, str] = {}
    created: list[KnowledgePoint] = []
    now = datetime.now(timezone.utc).isoformat()

    for item in raw_kps:
        kp_id = str(uuid4())
        idx = item.get("index", len(created))
        index_to_kp_id[idx] = kp_id

        kp = KnowledgePoint(
            kp_id=kp_id,
            material_id=material_id,
            title=item.get("title", ""),
            summary=item.get("summary", ""),
            content=item.get("content", ""),
            keywords=item.get("keywords", []),
            difficulty=item.get("difficulty", "medium"),
            course_type=course_type,
            chapter_index=item.get("chapter_index", idx),
            prerequisite_ids=[],
            successor_ids=[],
            created_at=now,
            updated_at=now,
        )

        await insert_kp(
            db,
            kp_id=kp_id,
            material_id=material_id,
            title=kp.title,
            summary=kp.summary,
            content=kp.content,
            keywords=kp.keywords,
            difficulty=kp.difficulty,
            course_type=course_type,
            chapter_index=kp.chapter_index,
            mastery_level=0.0,
            assessment_count=0,
        )
        created.append(kp)

    # -- 第 5 步：建立双向关系 --
    for item in raw_kps:
        idx = item.get("index", 0)
        kp_id = index_to_kp_id.get(idx)
        if kp_id is None:
            continue

        prereq_indices: list[int] = item.get("prerequisite_indices", [])
        prerequisite_ids: list[str] = []
        for pi in prereq_indices:
            prereq_kp_id = index_to_kp_id.get(pi)
            if prereq_kp_id and prereq_kp_id != kp_id:
                prerequisite_ids.append(prereq_kp_id)

        # 更新当前 KP
        from backend.db.knowledge import get_kp as db_get_kp

        if prerequisite_ids:
            now = datetime.now(timezone.utc).isoformat()
            await db.execute(
                "UPDATE knowledge_points SET prerequisite_ids = ?, updated_at = ? WHERE kp_id = ?",
                (json.dumps(prerequisite_ids, ensure_ascii=False), now, kp_id),
            )
            await db.commit()

        # 为每个前置 KP 追加 successor_ids
        for prereq_kp_id in prerequisite_ids:
            prereq = await db_get_kp(db, prereq_kp_id)
            if prereq is None:
                continue
            successors = _parse_json_list(prereq.get("successor_ids", "[]"))
            if kp_id not in successors:
                successors.append(kp_id)
                now = datetime.now(timezone.utc).isoformat()
                await db.execute(
                    "UPDATE knowledge_points SET successor_ids = ?, updated_at = ? WHERE kp_id = ?",
                    (json.dumps(successors, ensure_ascii=False), now, prereq_kp_id),
                )
                await db.commit()

        # 同步内存模型
        for kp in created:
            if kp.kp_id == kp_id:
                kp.prerequisite_ids = prerequisite_ids
            if kp.kp_id in prerequisite_ids and kp_id not in kp.successor_ids:
                kp.successor_ids.append(kp_id)

    logger.info("解析完成: %d 个知识点", len(created))
    return created


def _parse_json_list(raw: str | list) -> list[str]:
    """将 JSON 字符串或列表统一解析为字符串列表。"""
    if isinstance(raw, list):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [str(item) for item in parsed]
        except json.JSONDecodeError:
            pass
    return []
