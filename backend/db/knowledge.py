"""
知识点 CRUD — knowledge_points 表操作。

契约：所有函数第一个参数为 db (aiosqlite.Connection)，由调用方传入。
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

import aiosqlite


def _to_json(val: Any) -> str:
    """将列表/字典序列化为 JSON 字符串。"""
    if isinstance(val, (list, dict)):
        return json.dumps(val, ensure_ascii=False)
    return str(val) if val else "[]"


def _parse_json(raw: str) -> Any:
    """解析 JSON 字符串，失败返回默认值。"""
    if not raw or not raw.strip():
        return []
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return []


async def insert_kp(db: aiosqlite.Connection, **kwargs) -> dict:
    """插入一条知识点记录。

    Args:
        db: 数据库连接。
        **kwargs: 知识点字段（title, content, material_id 等）。

    Returns:
        dict: 新创建的知识点记录。
    """
    now = datetime.now(timezone.utc).isoformat()
    kp_id = str(uuid4())

    await db.execute(
        """INSERT INTO knowledge_points
           (kp_id, material_id, title, summary, content, keywords,
            difficulty, course_type, chapter_index, prerequisite_ids,
            successor_ids, mastery_level, assessment_count, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            kp_id,
            kwargs.get("material_id", ""),
            kwargs.get("title", ""),
            kwargs.get("summary", ""),
            kwargs.get("content", ""),
            _to_json(kwargs.get("keywords", [])),
            kwargs.get("difficulty", "medium"),
            kwargs.get("course_type", ""),
            kwargs.get("chapter_index", 0),
            _to_json(kwargs.get("prerequisite_ids", [])),
            _to_json(kwargs.get("successor_ids", [])),
            kwargs.get("mastery_level", 0.0),
            kwargs.get("assessment_count", 0),
            now,
            now,
        ),
    )
    await db.commit()
    return {**kwargs, "kp_id": kp_id, "created_at": now, "updated_at": now}


async def get_kp(db: aiosqlite.Connection, kp_id: str) -> Optional[dict]:
    """按 ID 查询知识点。

    Args:
        db: 数据库连接。
        kp_id: 知识点 ID。

    Returns:
        dict | None: 知识点记录或 None。
    """
    cursor = await db.execute(
        "SELECT * FROM knowledge_points WHERE kp_id = ?", (kp_id,)
    )
    row = await cursor.fetchone()
    return dict(row) if row else None


async def list_kps_by_material(
    db: aiosqlite.Connection, material_id: str
) -> list[dict]:
    """列出某教材的所有知识点。

    Args:
        db: 数据库连接。
        material_id: 教材 ID。

    Returns:
        list[dict]: 知识点列表。
    """
    cursor = await db.execute(
        "SELECT * FROM knowledge_points WHERE material_id = ? ORDER BY chapter_index ASC, created_at ASC",
        (material_id,),
    )
    rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def search_kps_by_title(
    db: aiosqlite.Connection, keyword: str
) -> list[dict]:
    """按标题关键词搜索知识点。

    Args:
        db: 数据库连接。
        keyword: 搜索关键词。

    Returns:
        list[dict]: 匹配的知识点列表。
    """
    cursor = await db.execute(
        "SELECT * FROM knowledge_points WHERE title LIKE ?",
        (f"%{keyword}%",),
    )
    rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def update_mastery(
    db: aiosqlite.Connection, kp_id: str, mastery: float
) -> None:
    """更新知识点掌握度。

    Args:
        db: 数据库连接。
        kp_id: 知识点 ID。
        mastery: 掌握度 (0.0–1.0)。
    """
    now = datetime.now(timezone.utc).isoformat()
    clamped = max(0.0, min(1.0, mastery))
    await db.execute(
        "UPDATE knowledge_points SET mastery_level = ?, updated_at = ? WHERE kp_id = ?",
        (clamped, now, kp_id),
    )
    await db.commit()


async def get_kp_stats(db: aiosqlite.Connection, course_type: str = "") -> dict:
    """获取知识点统计概况，支持按课程类型筛选。

    Args:
        db: 数据库连接。
        course_type: 可选课程类型过滤。

    Returns:
        dict: 统计信息。
    """
    where = ("WHERE course_type = ?", (course_type,)) if course_type else ("", ())
    cursor = await db.execute(f"SELECT COUNT(*) FROM knowledge_points {where[0]}", where[1])
    total = (await cursor.fetchone())[0]

    cursor = await db.execute(
        f"SELECT difficulty, COUNT(*) FROM knowledge_points {where[0]} GROUP BY difficulty", where[1]
    )
    by_difficulty = dict(await cursor.fetchall())

    cursor = await db.execute(
        f"""SELECT
            SUM(CASE WHEN mastery_level >= 0.8 THEN 1 ELSE 0 END) as mastered,
            SUM(CASE WHEN mastery_level >= 0.4 AND mastery_level < 0.8 THEN 1 ELSE 0 END) as learning,
            SUM(CASE WHEN mastery_level < 0.4 THEN 1 ELSE 0 END) as need_review
           FROM knowledge_points {where[0]}""", where[1]
    )
    row = await cursor.fetchone()
    mastery_dist = dict(row) if row else {"mastered": 0, "learning": 0, "need_review": 0}

    return {"total_kps": total, "by_difficulty": by_difficulty, "mastery_distribution": mastery_dist}


async def list_kps(
    db: aiosqlite.Connection, limit: int = 100, course_type: str = ""
) -> list[dict]:
    """列出知识点，支持按课程类型筛选。

    Args:
        db: 数据库连接。
        limit: 最大数量。
        course_type: 可选课程类型过滤。

    Returns:
        list[dict]: 知识点列表。
    """
    if course_type:
        cursor = await db.execute(
            "SELECT * FROM knowledge_points WHERE course_type = ? ORDER BY chapter_index ASC LIMIT ?",
            (course_type, limit),
        )
    else:
        cursor = await db.execute(
            "SELECT * FROM knowledge_points ORDER BY chapter_index ASC LIMIT ?", (limit,)
        )
    return [dict(r) for r in await cursor.fetchall()]


async def update_kp(
    db: aiosqlite.Connection, kp_id: str, updates: dict
) -> None:
    """更新知识点字段（标题/内容/摘要/关键词/难度）。

    Args:
        db: 数据库连接。
        kp_id: 知识点 ID。
        updates: 要更新的字段字典（只更新白名单字段）。
    """
    allowed = {"title", "summary", "content", "keywords", "difficulty", "course_type"}
    filtered = {k: v for k, v in updates.items() if k in allowed}
    if not filtered:
        return
    now = datetime.now(timezone.utc).isoformat()
    set_clause = ", ".join(f"{k} = ?" for k in filtered)
    values = list(filtered.values()) + [now, kp_id]
    await db.execute(
        f"UPDATE knowledge_points SET {set_clause}, updated_at = ? WHERE kp_id = ?",
        values,
    )
    await db.commit()


async def delete_kp(db: aiosqlite.Connection, kp_id: str) -> None:
    """删除知识点及其关联题目。

    Args:
        db: 数据库连接。
        kp_id: 知识点 ID。
    """
    await db.execute(
        "DELETE FROM practice_records WHERE question_id IN (SELECT question_id FROM questions WHERE kp_id = ?)",
        (kp_id,),
    )
    await db.execute("DELETE FROM questions WHERE kp_id = ?", (kp_id,))
    await db.execute("DELETE FROM knowledge_points WHERE kp_id = ?", (kp_id,))
    await db.commit()
