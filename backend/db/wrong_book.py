"""
错题本 CRUD — wrong_questions 表操作。

去重策略：同一 question_id 再次做错 → 递增 attempt_count + 更新 wrong_answer，不新建行。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

import aiosqlite


async def upsert_wrong(
    db: aiosqlite.Connection,
    question_id: str,
    kp_id: str = "",
    wrong_answer: str = "",
    correct_answer: str = "",
) -> dict:
    """记录一道错题。同题再错 → 递增 attempt_count 并更新答案。

    Args:
        db: 数据库连接。
        question_id: 题目 ID。
        kp_id: 关联知识点 ID。
        wrong_answer: 学生答案。
        correct_answer: 正确答案。

    Returns:
        dict: 错题记录 (wrong_id, attempt_count, ...).
    """
    now = datetime.now(timezone.utc).isoformat()

    # 尝试更新已有记录
    cursor = await db.execute(
        """UPDATE wrong_questions
           SET wrong_answer = ?, attempt_count = attempt_count + 1,
               resolution_status = 'unresolved', updated_at = ?
           WHERE question_id = ?""",
        (wrong_answer, now, question_id),
    )
    await db.commit()

    if cursor.rowcount and cursor.rowcount > 0:
        row = await db.execute(
            "SELECT * FROM wrong_questions WHERE question_id = ?", (question_id,)
        )
        return dict(await row.fetchone())

    # 新建
    wrong_id = str(uuid4())
    await db.execute(
        """INSERT INTO wrong_questions
           (wrong_id, question_id, kp_id, wrong_answer, correct_answer,
            attempt_count, resolution_status, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, 1, 'unresolved', ?, ?)""",
        (wrong_id, question_id, kp_id, wrong_answer, correct_answer, now, now),
    )
    await db.commit()

    return {
        "wrong_id": wrong_id,
        "question_id": question_id,
        "kp_id": kp_id,
        "wrong_answer": wrong_answer,
        "correct_answer": correct_answer,
        "attempt_count": 1,
        "resolution_status": "unresolved",
        "note": "",
        "created_at": now,
        "updated_at": now,
    }


async def get_wrong(db: aiosqlite.Connection, wrong_id: str) -> Optional[dict]:
    """按 ID 查错题。"""
    cursor = await db.execute(
        "SELECT * FROM wrong_questions WHERE wrong_id = ?", (wrong_id,)
    )
    row = await cursor.fetchone()
    return dict(row) if row else None


async def list_wrong(
    db: aiosqlite.Connection,
    kp_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
) -> list[dict]:
    """列出错题（含题目信息），支持按知识点和状态过滤。

    Args:
        db: 数据库连接。
        kp_id: 可选知识点过滤。
        status: 可选状态过滤（unresolved / reviewing / resolved）。
        limit: 最大条数。

    Returns:
        list[dict]: 错题列表，含 stem / type / explanation。
    """
    query = """
        SELECT w.*, q.stem, q.type AS question_type, q.explanation
        FROM wrong_questions w
        LEFT JOIN questions q ON w.question_id = q.question_id
        WHERE 1=1
    """
    params: list = []
    if kp_id:
        query += " AND w.kp_id = ?"
        params.append(kp_id)
    if status:
        query += " AND w.resolution_status = ?"
        params.append(status)
    query += " ORDER BY w.updated_at DESC LIMIT ?"
    params.append(limit)

    cursor = await db.execute(query, params)
    return [dict(r) for r in await cursor.fetchall()]


async def update_status(
    db: aiosqlite.Connection,
    wrong_id: str,
    status: str,
    note: str = "",
) -> None:
    """更新错题解决状态。

    Args:
        db: 数据库连接。
        wrong_id: 错题 ID。
        status: 新状态（unresolved / reviewing / resolved）。
        note: 可选备注。
    """
    now = datetime.now(timezone.utc).isoformat()
    await db.execute(
        "UPDATE wrong_questions SET resolution_status = ?, note = ?, updated_at = ? WHERE wrong_id = ?",
        (status, note, now, wrong_id),
    )
    await db.commit()


async def delete_by_wrong_id(db: aiosqlite.Connection, wrong_id: str) -> None:
    """删除单道错题（学生确认已掌握）。"""
    await db.execute("DELETE FROM wrong_questions WHERE wrong_id = ?", (wrong_id,))
    await db.commit()


async def get_wrong_stats(db: aiosqlite.Connection) -> dict:
    """获取错题本统计。

    Returns:
        dict: total / unresolved / reviewing / resolved / by_kp (list of {kp_id, title, count}).
    """
    cursor = await db.execute("SELECT COUNT(*) FROM wrong_questions")
    total = (await cursor.fetchone())[0]

    cursor = await db.execute(
        """SELECT resolution_status, COUNT(*)
           FROM wrong_questions GROUP BY resolution_status"""
    )
    by_status = dict(await cursor.fetchall())

    cursor = await db.execute(
        """SELECT w.kp_id, k.title, COUNT(*) AS cnt
           FROM wrong_questions w
           LEFT JOIN knowledge_points k ON w.kp_id = k.kp_id
           GROUP BY w.kp_id ORDER BY cnt DESC LIMIT 10"""
    )
    by_kp = [dict(r) for r in await cursor.fetchall()]

    return {
        "total": total,
        "unresolved": by_status.get("unresolved", 0),
        "reviewing": by_status.get("reviewing", 0),
        "resolved": by_status.get("resolved", 0),
        "by_kp": by_kp,
    }
