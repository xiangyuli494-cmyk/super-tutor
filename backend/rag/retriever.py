"""
FAISS 检索 — 基于语义相似度搜索。

支持按 source_type 过滤，返回统一格式的检索结果。
"""

from __future__ import annotations

from typing import Any

from langchain_community.vectorstores import FAISS

from backend.rag.indexer import load_index


def search(
    vectorstore: FAISS | None = None,
    query: str = "",
    top_k: int = 5,
    source_type: str | None = None,
    index_dir: str = "faiss-index",
    index_name: str = "default",
) -> list[dict]:
    """在 FAISS 中执行语义检索。

    Args:
        vectorstore: 可选的已有 FAISS vectorstore。None 时从磁盘加载。
        query: 检索查询。
        top_k: 返回最大结果数。
        source_type: 可选的来源类型过滤（'kp' / 'question' / 'chat'）。
        index_dir: 索引存储目录。
        index_name: 索引名称。

    Returns:
        list[dict]: 检索结果列表。每项包含：
            - content: 文本内容
            - metadata: 元数据 dict
            - score: 相似度分数
    """
    if vectorstore is None:
        vectorstore = load_index(index_dir, index_name)
        if vectorstore is None:
            return []

    if not query.strip():
        return []

    # 执行检索
    results = vectorstore.similarity_search_with_score(query, k=top_k)

    items: list[dict] = []
    for doc, score in results:
        meta = doc.metadata or {}

        # 按 source_type 过滤
        if source_type and meta.get("source_type") != source_type:
            continue

        items.append({
            "content": doc.page_content,
            "metadata": meta,
            "score": float(score),
        })

    return items


def search_with_retriever(
    query: str,
    top_k: int = 5,
    index_dir: str = "faiss-index",
    index_name: str = "default",
) -> list[dict]:
    """利用 FAISS 的 retriever 接口进行检索（支持更多高级参数）。

    Args:
        query: 检索查询。
        top_k: 返回最大结果数。
        index_dir: 索引存储目录。
        index_name: 索引名称。

    Returns:
        list[dict]: 检索结果列表。
    """
    return search(
        vectorstore=None,
        query=query,
        top_k=top_k,
        index_dir=index_dir,
        index_name=index_name,
    )
