"""
工具：知识库查询工具。

- get_kb_summary: 知识库概况
- get_mastery: 知识点掌握度查询
- get_wrong_questions: 错题列表查询
"""

from __future__ import annotations

from typing import Any, Optional

from langchain_core.tools import tool


def get_kb_summary(db: Any = None) -> Any:
    """创建知识库概况工具。"""
    from backend.db.knowledge import get_kp_stats
    from backend.db.practice import get_practice_stats
    from backend.db.materials import count_materials

    @tool
    async def get_kb_summary() -> str:
        """获取知识库概况。学生问"有哪些知识点""学习进度如何"时调用此工具。

        Returns:
            知识库统计概况。
        """
        try:
            kp_stats = await get_kp_stats(db)
            practice_stats = await get_practice_stats(db)
            material_count = await count_materials(db)
        except Exception as exc:
            return f"查询失败: {exc}"

        dist = kp_stats.get("mastery_distribution", {})
        return (
            f"## 📊 知识库概况\n\n"
            f"**教材数:** {material_count}\n"
            f"**知识点总数:** {kp_stats.get('total_kps', 0)}\n"
            f"**掌握分布:** 已掌握 {dist.get('mastered', 0)} | "
            f"学习中 {dist.get('learning', 0)} | "
            f"需复习 {dist.get('need_review', 0)}\n"
            f"**练习统计:** 共 {practice_stats.get('total_attempts', 0)} 题, "
            f"正确率 {practice_stats.get('accuracy', 0)*100:.1f}%\n"
        )

    return get_kb_summary


def get_mastery(db: Any = None) -> Any:
    """创建知识点掌握度查询工具。"""
    from backend.db.knowledge import search_kps_by_title

    @tool
    async def get_mastery(kp_name: str) -> str:
        """查询某个知识点的掌握度。当学生问"我某个知识点学得怎么样"时调用。

        Args:
            kp_name: 知识点名称关键词。

        Returns:
            掌握度详情。
        """
        try:
            kps = await search_kps_by_title(db, kp_name)
        except Exception as exc:
            return f"查询失败: {exc}"

        if not kps:
            return f"未找到包含「{kp_name}」的知识点。"

        lines = [f"## 📈 知识点掌握度 — {kp_name}\n"]
        for kp in kps[:5]:
            mastery = kp.get("mastery_level", 0)
            bar = "█" * int(mastery * 10) + "░" * (10 - int(mastery * 10))
            lines.append(
                f"**{kp['title']}** — {mastery*100:.0f}%\n"
                f"{bar} 难度: {kp.get('difficulty', 'medium')}\n"
            )

        return "\n".join(lines)

    return get_mastery


def get_wrong_questions(db: Any = None) -> Any:
    """创建错题列表查询工具（从 wrong_questions 表）。"""
    from backend.db.wrong_book import list_wrong

    @tool
    async def get_wrong_questions(
        kp_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 20,
    ) -> str:
        """查询错题本。学生问"我的错题""做错的题""有哪些没解决的错题"时调用。

        Args:
            kp_id: 可选的知识点 ID，只查询该知识点的错题。
            status: 可选状态过滤（unresolved / reviewing / resolved）。
            limit: 最大返回数量。

        Returns:
            错题列表，含题目、答案、错误次数、解决状态。
        """
        try:
            records = await list_wrong(db, kp_id=kp_id, status=status, limit=limit)
        except Exception as exc:
            return f"查询失败: {exc}"

        if not records:
            return "🎉 错题本为空！继续保持。"

        status_label = {"unresolved": "❌ 未解决", "reviewing": "🔄 复习中", "resolved": "✅ 已解决"}
        lines = [f"## 📖 错题本（共 {len(records)} 道）\n"]
        for i, r in enumerate(records, 1):
            stem = (r.get("stem") or r.get("question_id", ""))[:100]
            sl = status_label.get(r.get("resolution_status", ""), r.get("resolution_status", "未知"))
            lines.append(
                f"**{i}.** {stem}\n"
                f"    ❌ 你的答案: {r.get('wrong_answer', '')}\n"
                f"    ✅ 正确答案: {r.get('correct_answer', '')}\n"
                f"    ⚡ 错误 {r.get('attempt_count', 1)} 次 | {sl}\n"
            )

        return "\n".join(lines)

    return get_wrong_questions
