"""
Pydantic 数据模型 — 知识点的数据结构。
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class KnowledgePoint(BaseModel):
    """知识点模型。

    对应 knowledge_points 表。通过 prerequisite_ids 和 successor_ids
    形成双向依赖关系图（DAG）。
    """

    kp_id: str = Field(..., description="知识点唯一标识")
    material_id: str = Field(..., description="所属教材 ID")
    title: str = Field(..., min_length=1, description="知识点标题")
    summary: str = Field(default="", description="一句话摘要")
    content: str = Field(default="", description="知识点内容")
    keywords: list[str] = Field(default_factory=list, description="关键词")
    difficulty: str = Field(default="medium", description="难度")
    course_type: str = Field(default="", description="课程类型")
    chapter_index: int = Field(default=0, description="章节序号")
    prerequisite_ids: list[str] = Field(default_factory=list, description="前置知识点 ID")
    successor_ids: list[str] = Field(default_factory=list, description="后继知识点 ID")
    mastery_level: float = Field(default=0.0, ge=0.0, le=1.0, description="掌握度")
    assessment_count: int = Field(default=0, ge=0, description="评估次数")
    created_at: str = Field(default="", description="创建时间")
    updated_at: str = Field(default="", description="更新时间")

    class Config:
        from_attributes = True
