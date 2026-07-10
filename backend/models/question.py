"""
Pydantic 数据模型 — 题目的数据结构。

Question 类型枚举使用字符串，避免跨模块导入依赖。
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Question(BaseModel):
    """题目模型。

    对应 questions 表。支持 6 种题型：multiple_choice, true_false,
    fill_in_blank, short_answer, essay, coding。
    """

    question_id: str = Field(default="", description="题目唯一标识")
    type: str = Field(default="multiple_choice", description="题目类型")
    difficulty: str = Field(default="medium", description="难度")
    stem: str = Field(default="", description="题干")
    options: list[dict[str, Any]] = Field(default_factory=list, description="选项")
    correct_answer: Any = Field(default="", description="正确答案")
    explanation: str = Field(default="", description="解析")
    kp_id: str = Field(default="", description="关联知识点 ID")
    estimated_seconds: int = Field(default=120, ge=0, description="预计用时")
    points: float = Field(default=1.0, ge=0.0, description="分值")
    tags: list[str] = Field(default_factory=list, description="标签")
    metadata: dict[str, Any] = Field(default_factory=dict, description="扩展元数据")
    created_at: str = Field(default="", description="创建时间")

    class Config:
        from_attributes = True
