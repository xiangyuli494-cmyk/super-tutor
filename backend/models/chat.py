"""
Pydantic 数据模型 — 聊天会话和消息的数据结构。
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class ChatSession(BaseModel):
    """聊天会话模型。

    对应 chat_sessions 表。
    """

    session_id: str = Field(default="", description="会话唯一标识")
    title: str = Field(default="", description="会话标题")
    created_at: str = Field(default="", description="创建时间")

    class Config:
        from_attributes = True


class ChatMessage(BaseModel):
    """聊天消息模型。

    对应 chat_messages 表。
    """

    message_id: str = Field(default="", description="消息唯一标识")
    session_id: str = Field(..., description="所属会话 ID")
    role: str = Field(..., description="角色（user / assistant）")
    content: str = Field(default="", description="消息内容")
    intent: Optional[str] = Field(default=None, description="消息意图")
    metadata: dict[str, Any] = Field(default_factory=dict, description="元数据")
    created_at: str = Field(default="", description="创建时间")

    class Config:
        from_attributes = True
