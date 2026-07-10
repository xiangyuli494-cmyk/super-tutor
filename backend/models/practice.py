"""
Pydantic 数据模型 — 练习记录的数据结构。
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class PracticeRecord(BaseModel):
    """练习记录模型。

    对应 practice_records 表。记录用户对一道题的作答和批改结果。
    """

    record_id: str = Field(default="", description="记录唯一标识")
    question_id: str = Field(..., description="题目 ID")
    kp_id: str = Field(default="", description="知识点 ID")
    user_answer: Any = Field(default=None, description="用户答案")
    is_correct: Optional[bool] = Field(default=None, description="是否正确")
    score: Optional[float] = Field(default=None, description="得分")
    session_id: str = Field(default="", description="所属会话 ID")
    created_at: str = Field(default="", description="创建时间")

    class Config:
        from_attributes = True
