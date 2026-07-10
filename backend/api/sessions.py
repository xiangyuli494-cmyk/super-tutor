"""
API: /api/sessions — 会话管理接口。

- GET /api/sessions — 历史会话列表
- GET /api/sessions/{id}/messages — 某会话消息
- DELETE /api/sessions/{id} — 删除会话
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException

from backend.api.auth import verify_token

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/api/sessions", dependencies=[Depends(verify_token)])
async def list_sessions():
    """获取历史会话列表。"""
    from backend.db.connection import get_connection
    from backend.db.chat import list_sessions

    db = await get_connection()
    try:
        sessions = await list_sessions(db, limit=50)
        return [
            {
                "id": s["session_id"],
                "title": s["title"],
                "created_at": s["created_at"],
            }
            for s in sessions
        ]
    finally:
        await db.close()


@router.get("/api/sessions/{session_id}/messages", dependencies=[Depends(verify_token)])
async def get_session_messages(session_id: str):
    """获取某会话的全部消息。"""
    from backend.db.connection import get_connection
    from backend.db.chat import list_messages

    db = await get_connection()
    try:
        messages = await list_messages(db, session_id)
        return [
            {
                "id": m["message_id"],
                "session_id": m["session_id"],
                "role": m["role"],
                "content": m["content"],
                "intent": m.get("intent"),
                "created_at": m["created_at"],
            }
            for m in messages
        ]
    finally:
        await db.close()


@router.delete("/api/sessions/{session_id}", dependencies=[Depends(verify_token)])
async def delete_session(session_id: str):
    """删除会话及其全部消息。"""
    from backend.db.connection import get_connection
    from backend.db.chat import delete_session as _delete

    db = await get_connection()
    try:
        await _delete(db, session_id)
        return {"ok": True, "session_id": session_id}
    finally:
        await db.close()
