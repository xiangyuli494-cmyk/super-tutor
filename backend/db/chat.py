"""
聊天会话和消息 CRUD — chat_sessions / chat_messages 表操作。

契约：所有函数第一个参数为 db (aiosqlite.Connection)，由调用方传入。
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

import aiosqlite


async def create_session(db: aiosqlite.Connection, title: str) -> str:
    """创建新的聊天会话。

    Args:
        db: 数据库连接。
        title: 会话标题（通常取用户首条消息前 50 字符）。

    Returns:
        str: 新创建的 session_id。
    """
    session_id = str(uuid4())
    now = datetime.now(timezone.utc).isoformat()
    await db.execute(
        "INSERT INTO chat_sessions (session_id, title, created_at) VALUES (?, ?, ?)",
        (session_id, title[:50], now),
    )
    await db.commit()
    return session_id


async def insert_message(
    db: aiosqlite.Connection,
    session_id: str,
    role: str,
    content: str,
    intent: Optional[str] = None,
    metadata: Optional[dict] = None,
) -> dict:
    """插入一条聊天消息。

    Args:
        db: 数据库连接。
        session_id: 所属会话 ID。
        role: 角色（'user' / 'assistant'）。
        content: 消息内容。
        intent: 可选的消息意图（如 'quiz'、'question'）。
        metadata: 可选元数据。

    Returns:
        dict: 新创建的消息记录。
    """
    message_id = str(uuid4())
    now = datetime.now(timezone.utc).isoformat()
    meta_json = json.dumps(metadata or {}, ensure_ascii=False)

    await db.execute(
        """INSERT INTO chat_messages
           (message_id, session_id, role, content, intent, metadata, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (message_id, session_id, role, content, intent, meta_json, now),
    )
    await db.commit()
    return {
        "message_id": message_id,
        "session_id": session_id,
        "role": role,
        "content": content,
        "intent": intent,
        "metadata": metadata or {},
        "created_at": now,
    }


async def list_sessions(
    db: aiosqlite.Connection, limit: int = 50
) -> list[dict]:
    """列出最近聊天会话。

    Args:
        db: 数据库连接。
        limit: 最大返回数量。

    Returns:
        list[dict]: 会话列表，按 created_at 降序。
    """
    cursor = await db.execute(
        "SELECT * FROM chat_sessions ORDER BY created_at DESC LIMIT ?",
        (limit,),
    )
    rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def list_messages(
    db: aiosqlite.Connection, session_id: str
) -> list[dict]:
    """列出某会话的全部消息。

    Args:
        db: 数据库连接。
        session_id: 会话 ID。

    Returns:
        list[dict]: 消息列表，按 created_at 升序。
    """
    cursor = await db.execute(
        "SELECT * FROM chat_messages WHERE session_id = ? ORDER BY created_at ASC",
        (session_id,),
    )
    rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def update_session_title(
    db: aiosqlite.Connection, session_id: str, title: str
) -> None:
    """更新会话标题。

    Args:
        db: 数据库连接。
        session_id: 会话 ID。
        title: 新标题。
    """
    await db.execute(
        "UPDATE chat_sessions SET title = ? WHERE session_id = ?",
        (title[:50], session_id),
    )
    await db.commit()


async def delete_session(
    db: aiosqlite.Connection, session_id: str
) -> None:
    """删除会话及其全部消息。

    Args:
        db: 数据库连接。
        session_id: 会话 ID。
    """
    await db.execute(
        "DELETE FROM chat_messages WHERE session_id = ?", (session_id,)
    )
    await db.execute(
        "DELETE FROM chat_sessions WHERE session_id = ?", (session_id,)
    )
    await db.commit()
