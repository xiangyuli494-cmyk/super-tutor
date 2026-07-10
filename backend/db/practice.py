"""
练习记录 CRUD — practice_records 表操作。

契约：所有函数第一个参数为 db (aiosqlite.Connection)，由调用方传入。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

import aiosqlite


async def insert_practice_record(
    db: aiosqlite.Connection, **kwargs
) -> dict:
    """插入一条练习记录。

    Args:
        db: 数据库连接。
        **kwargs: 记录字段（question_id, kp_id, user_answer, is_correct, session_id 等）。

    Returns:
        dict: 新创建的练习记录。
    """
    now = datetime.now(timezone.utc).isoformat()
    record_id = str(uuid4())

    await db.execute(
        """INSERT INTO practice_records
           (record_id, question_id, kp_id, user_answer, is_correct, score, session_id, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            record_id,
            kwargs.get("question_id", ""),
            kwargs.get("kp_id", ""),
            kwargs.get("user_answer", ""),
            kwargs.get("is_correct"),
            kwargs.get("score"),
            kwargs.get("session_id", ""),
            now,
        ),
    )
    await db.commit()
    return {**kwargs, "record_id": record_id, "created_at": now}


async def list_wrong_records(
    db: aiosqlite.Connection,
    kp_id: Optional[str] = None,
    limit: int = 50,
) -> list[dict]:
    """列出错误记录。

    Args:
        db: 数据库连接。
        kp_id: 可选的知识点过滤。
        limit: 最大返回数量。

    Returns:
        list[dict]: 错误记录列表（含题目信息）。
    """
    query = """
        SELECT p.*, q.stem, q.type as question_type, q.correct_answer, q.explanation
        FROM practice_records p
        LEFT JOIN questions q ON p.question_id = q.question_id
        WHERE p.is_correct = 0
    """
    params: list = []
    if kp_id:
        query += " AND p.kp_id = ?"
        params.append(kp_id)
    query += " ORDER BY p.created_at DESC LIMIT ?"
    params.append(limit)

    cursor = await db.execute(query, params)
    rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def count_by_date(
    db: aiosqlite.Connection, days: int = 30
) -> list[dict]:
    """按日期统计每日做题量。

    Args:
        db: 数据库连接。
        days: 统计最近 N 天。

    Returns:
        list[dict]: 每日统计 [{"date": "2026-07-01", "count": 5}].
    """
    cursor = await db.execute(
        """SELECT DATE(created_at) as date, COUNT(*) as count
           FROM practice_records
           WHERE created_at >= DATE('now', ?)
           GROUP BY DATE(created_at)
           ORDER BY date ASC""",
        (f"-{days} days",),
    )
    rows = await cursor.fetchall()
    return [{"date": r["date"], "count": r["count"]} for r in rows]


async def get_practice_stats(db: aiosqlite.Connection) -> dict:
    """获取练习统计概况。

    Args:
        db: 数据库连接。

    Returns:
        dict: 统计信息（总题数、正确数、错误数、正确率）。
    """
    cursor = await db.execute("SELECT COUNT(*) FROM practice_records")
    total = (await cursor.fetchone())[0]

    cursor = await db.execute(
        "SELECT COUNT(*) FROM practice_records WHERE is_correct = 1"
    )
    correct = (await cursor.fetchone())[0]

    cursor = await db.execute(
        "SELECT COUNT(*) FROM practice_records WHERE is_correct = 0"
    )
    wrong = (await cursor.fetchone())[0]

    accuracy = correct / total if total > 0 else 0.0

    return {
        "total_attempts": total,
        "correct": correct,
        "wrong": wrong,
        "accuracy": accuracy,
    }
