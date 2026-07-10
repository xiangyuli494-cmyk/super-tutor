"""
FAISS 索引管理 — 初始构建和增量追加。

使用 LangChain FAISS 封装，支持通过 HF 的句子变换器或 DeepSeek Embedding API。
"""

from __future__ import annotations

import json
import logging
import os
import pickle
from pathlib import Path
from typing import Any

from langchain_community.vectorstores import FAISS
from langchain_core.embeddings import Embeddings

logger = logging.getLogger(__name__)


_embeddings = None


class _LocalEmbeddings(Embeddings):
    """LangChain Embeddings 适配器 — 使用本地 HuggingFace 模型。"""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        import os
        os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
        from sentence_transformers import SentenceTransformer
        # 本地有缓存就离线跑，没有就联网下载
        try:
            self._model = SentenceTransformer(model_name, local_files_only=True)
        except Exception:
            self._model = SentenceTransformer(model_name)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._model.encode(texts, normalize_embeddings=True).tolist()

    def embed_query(self, text: str) -> list[float]:
        return self._model.encode(text, normalize_embeddings=True).tolist()


def _get_embeddings() -> Embeddings:
    """获取 Embeddings 实例（全局单例）。"""
    global _embeddings
    if _embeddings is None:
        _embeddings = _LocalEmbeddings()
    return _embeddings


def build_index(
    texts: list[str],
    metadatas: list[dict] | None = None,
    index_dir: str = "faiss-index",
    index_name: str = "default",
) -> FAISS:
    """初始构建 FAISS 索引。

    使用当前激活的 Embedding 模型构建。

    Args:
        texts: 文本列表。
        metadatas: 对应的元数据列表（可选，长度需与 texts 一致）。
        index_dir: 索引存储目录。
        index_name: 索引名称。

    Returns:
        FAISS: 构建好的 LangChain FAISS vectorstore。
    """
    embeddings = _get_embeddings()

    if metadatas is None:
        metadatas = [{} for _ in texts]

    vectorstore = FAISS.from_texts(
        texts=texts,
        embedding=embeddings,
        metadatas=metadatas,
    )

    # 保存到磁盘
    save_index(vectorstore, index_dir, index_name)
    logger.info("Built FAISS index with %d documents", len(texts))
    return vectorstore


def add_to_index(
    vectorstore: FAISS,
    source_type: str,
    source_id: str,
    text: str,
    index_dir: str = "faiss-index",
    index_name: str = "default",
) -> FAISS:
    """增量追加文档到已有索引。

    Args:
        vectorstore: 已有 FAISS vectorstore。
        source_type: 来源类型（'kp' / 'question' / 'chat'）。
        source_id: 来源 ID。
        text: 文本内容。
        index_dir: 索引存储目录。
        index_name: 索引名称。

    Returns:
        FAISS: 追加后的 vectorstore。
    """
    embeddings = _get_embeddings()
    metadata = {"source_type": source_type, "source_id": source_id}

    vectorstore.add_texts(
        texts=[text],
        metadatas=[metadata],
        embedding=embeddings,
    )

    save_index(vectorstore, index_dir, index_name)
    return vectorstore


def load_index(
    index_dir: str = "faiss-index",
    index_name: str = "default",
) -> FAISS | None:
    """从磁盘加载 FAISS 索引。

    Args:
        index_dir: 索引存储目录。
        index_name: 索引名称。

    Returns:
        FAISS | None: 加载的 vectorstore，不存在时返回 None。
    """
    embeddings = _get_embeddings()
    save_path = Path(index_dir) / index_name

    if not (save_path / "index.faiss").exists():
        return None

    try:
        allow_deser = os.getenv("FAISS_ALLOW_DESERIALIZATION", "false").lower() in (
            "true", "1", "yes"
        )
        if allow_deser:
            logger.warning(
                "FAISS dangerous deserialization is ENABLED — "
                "only use with trusted index files"
            )
        vectorstore = FAISS.load_local(
            str(save_path),
            embeddings=embeddings,
            allow_dangerous_deserialization=allow_deser,
        )
        logger.info("Loaded FAISS index from %s", save_path)
        return vectorstore
    except Exception as exc:
        logger.warning("Failed to load FAISS index: %s", exc)
        return None


def save_index(
    vectorstore: FAISS,
    index_dir: str,
    index_name: str,
) -> None:
    """将 FAISS vectorstore 保存到磁盘。"""
    save_path = Path(index_dir) / index_name
    save_path.mkdir(parents=True, exist_ok=True)
    vectorstore.save_local(str(save_path))
    logger.debug("Saved FAISS index to %s", save_path)
