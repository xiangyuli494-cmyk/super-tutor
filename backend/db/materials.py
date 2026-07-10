"""
学习材料 CRUD — materials 表操作。

契约：所有函数第一个参数为 db (aiosqlite.Connection)，由调用方传入。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

import aiosqlite


async def insert_material(
    db: aiosqlite.Connection,
    title: str,
    content: str,
    course_type: str = "",
    source: str = "text",
) -> dict:
    """插入一条学习材料记录。

    Args:
        db: 数据库连接。
        title: 材料标题。
        content: 材料内容。
        course_type: 课程类型（如 'mathematics'）。
        source: 来源（'text' / 'pdf'）。

    Returns:
        dict: 新创建的材料记录。
    """
    now = datetime.now(timezone.utc).isoformat()
    material_id = str(uuid4())
    await db.execute(
        """INSERT INTO materials (material_id, title, content, course_type, source, status, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, 'active', ?, ?)""",
        (material_id, title, content, course_type, source, now, now),
    )
    await db.commit()
    return {
        "material_id": material_id,
        "title": title,
        "course_type": course_type,
        "source": source,
        "status": "active",
        "created_at": now,
        "updated_at": now,
    }


async def get_material(db: aiosqlite.Connection, material_id: str) -> Optional[dict]:
    """按 ID 查询学习材料。

    Args:
        db: 数据库连接。
        material_id: 材料 ID。

    Returns:
        dict | None: 材料记录或 None。
    """
    cursor = await db.execute(
        "SELECT * FROM materials WHERE material_id = ?", (material_id,)
    )
    row = await cursor.fetchone()
    return dict(row) if row else None


async def count_materials(db: aiosqlite.Connection) -> int:
    """统计学习材料总数。

    Args:
        db: 数据库连接。

    Returns:
        int: 材料总数。
    """
    cursor = await db.execute("SELECT COUNT(*) FROM materials")
    row = await cursor.fetchone()
    return row[0] if row else 0


async def update_material_status(
    db: aiosqlite.Connection, material_id: str, status: str
) -> None:
    """更新材料状态。

    Args:
        db: 数据库连接。
        material_id: 材料 ID。
        status: 新状态（'draft' / 'active' / 'archived'）。
    """
    now = datetime.now(timezone.utc).isoformat()
    await db.execute(
        "UPDATE materials SET status = ?, updated_at = ? WHERE material_id = ?",
        (status, now, material_id),
    )
    await db.commit()


async def update_material(
    db: aiosqlite.Connection, material_id: str, updates: dict
) -> None:
    """更新材料字段（标题/内容/课程类型）。

    Args:
        db: 数据库连接。
        material_id: 材料 ID。
        updates: 要更新的字段（白名单：title, content, course_type）。
    """
    allowed = {"title", "content", "course_type"}
    filtered = {k: v for k, v in updates.items() if k in allowed}
    if not filtered:
        return
    now = datetime.now(timezone.utc).isoformat()
    set_clause = ", ".join(f"{k} = ?" for k in filtered)
    values = list(filtered.values()) + [now, material_id]
    await db.execute(
        f"UPDATE materials SET {set_clause}, updated_at = ? WHERE material_id = ?",
        values,
    )
    await db.commit()


async def delete_material(db: aiosqlite.Connection, material_id: str) -> None:
    """删除材料及其关联知识点和题目（级联删除）。

    Args:
        db: 数据库连接。
        material_id: 材料 ID。
    """
    # 获取该材料下所有知识点
    cursor = await db.execute(
        "SELECT kp_id FROM knowledge_points WHERE material_id = ?", (material_id,)
    )
    kp_ids = [row["kp_id"] for row in await cursor.fetchall()]
    # 级联删除：子表 → 父表
    for kp_id in kp_ids:
        await db.execute(
            "DELETE FROM practice_records WHERE question_id IN (SELECT question_id FROM questions WHERE kp_id = ?)",
            (kp_id,),
        )
        await db.execute("DELETE FROM questions WHERE kp_id = ?", (kp_id,))
    # 删知识点
    await db.execute("DELETE FROM knowledge_points WHERE material_id = ?", (material_id,))
    # 删材料
    await db.execute("DELETE FROM materials WHERE material_id = ?", (material_id,))
    await db.commit()


async def list_materials(
    db: aiosqlite.Connection, limit: int = 50, course_type: str = ""
) -> list[dict]:
    """列出所有材料，支持按课程类型筛选。

    Args:
        db: 数据库连接。
        limit: 最大数量。
        course_type: 可选课程类型过滤（空=全部）。

    Returns:
        list[dict]: 材料列表。
    """
    if course_type:
        cursor = await db.execute(
            "SELECT * FROM materials WHERE course_type = ? ORDER BY created_at DESC LIMIT ?",
            (course_type, limit),
        )
    else:
        cursor = await db.execute(
            "SELECT * FROM materials ORDER BY created_at DESC LIMIT ?", (limit,)
        )
    return [dict(r) for r in await cursor.fetchall()]
