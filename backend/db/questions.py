"""
题目 CRUD — questions 表操作。

契约：所有函数第一个参数为 db (aiosqlite.Connection)，由调用方传入。
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

import aiosqlite


async def insert_question(db: aiosqlite.Connection, **kwargs) -> dict:
    """插入一道题目。

    Args:
        db: 数据库连接。
        **kwargs: 题目字段（type, stem, correct_answer, kp_id 等）。

    Returns:
        dict: 新创建的题目记录。
    """
    now = datetime.now(timezone.utc).isoformat()
    qid = str(uuid4())

    await db.execute(
        """INSERT INTO questions
           (question_id, type, difficulty, stem, options, correct_answer,
            explanation, kp_id, estimated_seconds, points, tags, metadata, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            qid,
            kwargs.get("type", "multiple_choice"),
            kwargs.get("difficulty", "medium"),
            kwargs.get("stem", ""),
            json.dumps(kwargs.get("options", []), ensure_ascii=False),
            str(kwargs.get("correct_answer", "")),
            kwargs.get("explanation", ""),
            kwargs.get("kp_id", ""),
            kwargs.get("estimated_seconds", 120),
            kwargs.get("points", 1.0),
            json.dumps(kwargs.get("tags", []), ensure_ascii=False),
            json.dumps(kwargs.get("metadata", {}), ensure_ascii=False),
            now,
        ),
    )
    await db.commit()
    return {**kwargs, "question_id": qid, "created_at": now}


async def get_question(
    db: aiosqlite.Connection, qid: str
) -> Optional[dict]:
    """按 ID 查询题目。

    Args:
        db: 数据库连接。
        qid: 题目 ID。

    Returns:
        dict | None: 题目记录或 None。
    """
    cursor = await db.execute(
        "SELECT * FROM questions WHERE question_id = ?", (qid,)
    )
    row = await cursor.fetchone()
    return dict(row) if row else None


async def list_questions_by_kp(
    db: aiosqlite.Connection, kp_id: str, limit: int = 20
) -> list[dict]:
    """查询某知识点的题目列表。

    Args:
        db: 数据库连接。
        kp_id: 知识点 ID。
        limit: 最大返回数量。

    Returns:
        list[dict]: 题目列表。
    """
    cursor = await db.execute(
        "SELECT * FROM questions WHERE kp_id = ? ORDER BY created_at DESC LIMIT ?",
        (kp_id, limit),
    )
    rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def list_questions_by_ids(
    db: aiosqlite.Connection, ids: list[str]
) -> list[dict]:
    """按 ID 列表批量查询题目。

    Args:
        db: 数据库连接。
        ids: 题目 ID 列表。

    Returns:
        list[dict]: 题目列表（保持传入顺序）。
    """
    if not ids:
        return []
    placeholders = ",".join("?" for _ in ids)
    cursor = await db.execute(
        f"SELECT * FROM questions WHERE question_id IN ({placeholders})",
        ids,
    )
    rows = await cursor.fetchall()
    row_map = {r["question_id"]: dict(r) for r in rows}
    return [row_map[qid] for qid in ids if qid in row_map]
