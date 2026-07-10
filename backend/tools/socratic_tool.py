"""
工具：苏格拉底引导工具。

- start_socratic: 启动苏格拉底 L1 引导
- continue_socratic: 继续下一轮引导
"""

from __future__ import annotations

from typing import Any, Optional

from langchain_core.tools import tool


def start_socratic(db: Any = None, llm: Any = None) -> Any:
    """创建启动苏格拉底引导工具。"""
    from backend.engine.socratic import start_socratic as _start

    @tool
    async def start_socratic(question_text: str, kp_ids: str = "") -> str:
        """启动苏格拉底式引导教学。当学生答错题、说不懂或要求讲解时调用。
        通过提问引导学生自己发现答案，而不是直接给出答案。

        Args:
            question_text: 学生的问题或错题题干。
            kp_ids: 关联的知识点ID，逗号分隔。

        Returns:
            苏格拉底引导消息（第一轮）。
        """
        from backend.llm.client import create_llm_for_agent

        _llm = llm or create_llm_for_agent()
        kp_id_list = [k.strip() for k in kp_ids.split(",") if k.strip()] if kp_ids else []

        try:
            result = await _start(_llm, question_text, kp_id_list, db)
        except Exception as exc:
            return f"启动苏格拉底引导失败: {exc}"

        return (
            f"### 🧠 苏格拉底引导\n\n"
            f"_{result.get('teacher_message', '让我们一起来思考这个问题。')}_\n\n"
            f"（输入你的想法继续对话，或输入「显示答案」直接查看解析）"
        )

    return start_socratic


def continue_socratic(llm: Any = None, db: Any = None) -> Any:
    """创建继续苏格拉底引导工具。"""
    from backend.engine.socratic import continue_socratic as _continue

    @tool
    async def continue_socratic(user_response: str) -> str:
        """继续苏格拉底式引导的下一轮对话。在 start_socratic 之后调用。

        Args:
            user_response: 学生本轮的回答。

        Returns:
            下一轮引导消息。
        """
        from backend.llm.client import create_llm_for_agent

        _llm = llm or create_llm_for_agent()

        try:
            result = await _continue(_llm, [], user_response, db)
        except Exception as exc:
            return f"继续引导失败: {exc}"

        msg = result.get("teacher_message", "让我们继续思考。")
        resolved = result.get("resolved", False)

        if resolved:
            return f"### ✅ 引导完成\n\n{msg}"
        return f"### 🧠 继续引导\n\n_{msg}_\n\n（输入你的想法，或输入「显示答案」）"

    return continue_socratic
