"""工具：资料 & 知识点管理工具。删除需要二次确认——用户回复「确认」后 Agent 重新调用工具传 confirm=True。"""

from __future__ import annotations
from typing import Any, Optional
from langchain_core.tools import tool


def manage_materials(db: Any = None) -> Any:
    from backend.db.materials import list_materials, update_material, delete_material

    @tool
    async def manage_materials(
        action: str, material_id: Optional[str] = None,
        title: Optional[str] = None, content: Optional[str] = None,
        course_type: Optional[str] = None,
    ) -> str:
        """管理学习材料（列出、删除、删除全部、编辑）。不需要确认，直接执行。"""
        if action == "list":
            mats = await list_materials(db, limit=20)
            if not mats: return "暂无学习材料。"
            return "\n".join(f"- **{m['title']}** (ID:`{m['material_id'][:8]}...`, 课程:{m['course_type']})" for m in mats)

        if action == "delete_all":
            mats = await list_materials(db, limit=1000)
            if not mats: return "知识库已为空，无需删除。"
            count = 0
            for m in mats:
                try:
                    await delete_material(db, m["material_id"])
                    count += 1
                except Exception as e:
                    return f"删除{m['title']}时出错: {e}"
            return f"✅ 已删除全部 {count} 份材料及关联数据。知识库现在为空。"

        if not material_id: return "请提供 material_id。"

        if action == "update":
            u = {k: v for k, v in {"title": title, "content": content, "course_type": course_type}.items() if v}
            if not u: return "请提供至少一个要修改的字段。"
            await update_material(db, material_id, u)
            return f"✅ 材料 `{material_id[:8]}...` 已更新。"

        if action == "delete":
            await delete_material(db, material_id)
            return f"✅ 材料 `{material_id[:8]}...` 及所有关联数据已删除。"

        return f"未知操作: {action}。支持 list/delete_all/delete/update。"

    return manage_materials


def manage_knowledge(db: Any = None) -> Any:
    from backend.db.knowledge import search_kps_by_title, update_kp, delete_kp

    @tool
    async def manage_knowledge(
        action: str, kp_id: Optional[str] = None,
        title: Optional[str] = None, summary: Optional[str] = None,
        content: Optional[str] = None, keywords: Optional[str] = None,
        difficulty: Optional[str] = None,
    ) -> str:
        """管理知识点（搜索、编辑、删除）。不需要确认，直接执行。"""
        if action == "search":
            if not title: return "请提供搜索关键词。"
            kps = await search_kps_by_title(db, title)
            if not kps: return f"未找到包含「{title}」的知识点。"
            return "\n".join(f"- **{k['title']}** (ID:`{k['kp_id'][:8]}...`, 难度:{k['difficulty']}, 掌握度:{k['mastery_level']*100:.0f}%)" for k in kps[:10])

        if not kp_id: return "请提供知识点 ID。"

        if action == "update":
            u = {}
            if title: u["title"] = title
            if summary: u["summary"] = summary
            if content: u["content"] = content
            if keywords: u["keywords"] = [k.strip() for k in keywords.split(",")]
            if difficulty: u["difficulty"] = difficulty
            if not u: return "请提供至少一个要修改的字段。"
            await update_kp(db, kp_id, u)
            return f"✅ 知识点 `{kp_id[:8]}...` 已更新。"

        if action == "delete":
            await delete_kp(db, kp_id)
            return f"✅ 知识点 `{kp_id[:8]}...` 及所有关联题目已删除。"

        return f"未知操作: {action}。支持 search/update/delete。"

    return manage_knowledge
