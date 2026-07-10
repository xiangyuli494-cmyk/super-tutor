"""
工具：检索工具 — 在 FAISS 中语义检索知识点、题目和历史对话。

当用户提到具体概念、题型或历史讨论时优先调用。
"""

from __future__ import annotations

from typing import Any

from langchain_core.tools import tool


def retrieve_context(vectorstore: Any = None) -> Any:
    """创建检索上下文工具。

    Args:
        vectorstore: FAISS vectorstore 实例。

    Returns:
        Callable: 被 @tool 装饰的检索函数。
    """
    from backend.rag.retriever import search as faiss_search

    @tool
    def retrieve_context(query: str) -> str:
        """在知识库中语义检索相关信息。当学生提到某个概念、题型或知识点时调用此工具。

        Args:
            query: 搜索关键词或问题描述。

        Returns:
            检索到的相关文本摘要。
        """
        results = faiss_search(
            vectorstore=vectorstore,
            query=query,
            top_k=5,
        )
        if not results:
            return "未找到相关知识点。"

        lines = ["找到以下相关内容：\n"]
        for i, r in enumerate(results, 1):
            content = r["content"][:200]
            meta = r["metadata"]
            source = meta.get("source_type", "unknown")
            score = r["score"]
            lines.append(f"{i}. [{source}] (相似度: {score:.3f})\n   {content}\n")

        return "\n".join(lines)

    return retrieve_context
