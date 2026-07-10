"""
Super Tutor 配置管理模块。

从环境变量读取配置，被 backend/main.py 和 start.py 使用。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class AppConfig:
    """应用全局配置。"""

    # --- API 配置 ---
    api_host: str = field(default_factory=lambda: os.getenv("API_HOST", "0.0.0.0"))
    api_port: int = field(
        default_factory=lambda: int(os.getenv("API_PORT", "9200"))
    )

    # --- DeepSeek / LLM 配置 ---
    api_key: str = field(
        default_factory=lambda: os.getenv("DEEPSEEK_API_KEY")
        or os.getenv("TUTOR_API_KEY")
        or ""
    )
    api_base_url: str = field(
        default_factory=lambda: os.getenv("LLM_API_BASE")
        or os.getenv("TUTOR_API_BASE_URL")
        or "https://api.deepseek.com"
    )
    model: str = field(
        default_factory=lambda: os.getenv("TUTOR_MODEL")
        or os.getenv("LLM_MODEL")
        or "deepseek-chat"
    )

    # --- 数据库配置 ---
    db_path: str = field(
        default_factory=lambda: os.getenv("TUTOR_DB_PATH")
        or str(Path(__file__).resolve().parent.parent / "data" / "super_tutor.db")
    )

    # --- FAISS 索引配置 ---
    faiss_index_dir: str = field(default="faiss-index")
    faiss_index_name: str = field(default="default")
    faiss_allow_deserialization: bool = field(
        default_factory=lambda: os.getenv(
            "FAISS_ALLOW_DESERIALIZATION", "false"
        ).lower()
        in ("true", "1", "yes")
    )

    # --- Embedding 配置 ---
    embedding_model: str = field(
        default_factory=lambda: os.getenv("EMBEDDING_MODEL", "text-embedding-ada-002")
    )
    embedding_base_url: str = field(
        default_factory=lambda: os.getenv("EMBEDDING_BASE_URL", "https://api.deepseek.com")
    )

    @classmethod
    def load(cls) -> AppConfig:
        """加载配置实例。"""
        return cls()
