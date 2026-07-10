"""
Embedding 调用封装 — DeepSeek Embedding API（OpenAI SDK 兼容接口）。
"""

from __future__ import annotations

import os
from typing import Any

from openai import OpenAI


def get_embedding(text: str, model: str = "text-embedding-ada-002") -> list[float]:
    """获取文本的 embedding 向量。

    Args:
        text: 输入文本。
        model: 模型名称。DeepSeek 兼容 OpenAI Embedding API。

    Returns:
        list[float]: embedding 向量。

    Raises:
        RuntimeError: API 调用失败或返回空向量。
    """
    api_key = os.getenv("DEEPSEEK_API_KEY", os.getenv("TUTOR_API_KEY", ""))
    base_url = os.getenv("EMBEDDING_BASE_URL", "https://api.deepseek.com")

    client = OpenAI(api_key=api_key, base_url=base_url)

    text = text.replace("\n", " ").strip()
    if not text:
        raise ValueError("Input text is empty")

    resp = client.embeddings.create(input=[text], model=model)
    if not resp.data:
        raise RuntimeError("Embedding API returned empty data")

    return resp.data[0].embedding


def get_embeddings_batch(
    texts: list[str], model: str = "text-embedding-ada-002"
) -> list[list[float]]:
    """批量获取文本的 embedding 向量。

    Args:
        texts: 输入文本列表。
        model: 模型名称。

    Returns:
        list[list[float]]: embedding 向量列表。
    """
    api_key = os.getenv("DEEPSEEK_API_KEY", os.getenv("TUTOR_API_KEY", ""))
    base_url = os.getenv("EMBEDDING_BASE_URL", "https://api.deepseek.com")

    client = OpenAI(api_key=api_key, base_url=base_url)

    cleaned = [t.replace("\n", " ").strip() for t in texts]
    cleaned = [t for t in cleaned if t]

    if not cleaned:
        return []

    resp = client.embeddings.create(input=cleaned, model=model)
    return [d.embedding for d in resp.data]
