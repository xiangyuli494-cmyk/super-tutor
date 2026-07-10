"""
文本切分工具 — 按段落和句子长度切分文本块。

规则：
- chunk_size=300, overlap=30
- 优先按段落断（双换行），再按句子断（句号/问号/感叹号）
"""

from __future__ import annotations

import re
from typing import Iterator


def split_text(
    text: str,
    chunk_size: int = 300,
    overlap: int = 30,
) -> list[dict]:
    """将长文本切分为重叠的块。

    Args:
        text: 原始文本。
        chunk_size: 每块最大字符数。
        overlap: 块间重叠字符数。

    Returns:
        list[dict]: [{"content": "...", "metadata": {"chunk_index": 0}}, ...]
    """
    if not text.strip():
        return []

    # 优先按段落分割
    paragraphs = re.split(r"\n\s*\n", text)
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        if len(current) + len(para) + 2 <= chunk_size:
            current = (current + "\n\n" + para).strip()
        else:
            if current:
                chunks.append(current)
            # 如果一段太长，按句子分割
            if len(para) > chunk_size:
                sub_chunks = _split_by_sentences(para, chunk_size)
                # 最后一个子块作为 current 继续
                for sc in sub_chunks[:-1]:
                    chunks.append(sc)
                current = sub_chunks[-1]
            else:
                current = para

    if current:
        chunks.append(current)

    # 如果只有一个块，直接返回
    if len(chunks) <= 1:
        return [{"content": chunks[0], "metadata": {"chunk_index": 0}}]

    # 应用重叠：在每个相邻块之间插入重叠内容
    result: list[dict] = []
    for i, chunk in enumerate(chunks):
        if i > 0 and overlap > 0:
            # 从上一个块末尾取 overlap 字符
            prev = chunks[i - 1]
            overlap_text = prev[-overlap:] if len(prev) > overlap else prev
            chunk = overlap_text + "\n" + chunk
        result.append({"content": chunk, "metadata": {"chunk_index": i}})

    return result


def _split_by_sentences(text: str, chunk_size: int) -> list[str]:
    """按句子边界分割长文本。"""
    # 以句号、问号、感叹号、换行分割
    sentences = re.split(r"(?<=[。！？.!?\n])\s*", text)
    sentences = [s.strip() for s in sentences if s.strip()]
    # 如果没有找到合适的分割点，按硬切分
    if len(sentences) <= 1:
        return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]

    chunks: list[str] = []
    current = ""
    for sent in sentences:
        if len(current) + len(sent) + 1 <= chunk_size:
            current = (current + " " + sent).strip()
        else:
            if current:
                chunks.append(current)
            current = sent
    if current:
        chunks.append(current)
    return chunks or [text]


def split_into_chunks(
    text: str,
    metadata: dict | None = None,
    chunk_size: int = 300,
    overlap: int = 30,
) -> list[dict]:
    """便捷包装：切分文本并附加固定 metadata。

    Args:
        text: 原始文本。
        metadata: 附加到每个块的元数据。
        chunk_size: 每块大小。
        overlap: 重叠大小。

    Returns:
        list[dict]: 每项含 content + metadata。
    """
    meta = metadata or {}
    chunks = split_text(text, chunk_size, overlap)
    for c in chunks:
        c["metadata"] = {**c["metadata"], **meta}
    return chunks
