"""
LLM 客户端 — LangChain ChatOpenAI 封装（DeepSeek API）。

支持 3 次指数退避重试（1s → 2s → 4s）。
"""

from __future__ import annotations

import logging
import os

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI

from backend.config import AppConfig

logger = logging.getLogger(__name__)


def create_llm(
    model: str | None = None,
    temperature: float = 0.7,
    max_tokens: int = 4096,
    timeout: int = 120,
) -> BaseChatModel:
    """创建 LangChain ChatOpenAI 实例（连接 DeepSeek API）。

    从环境变量或 AppConfig 读取配置。

    Args:
        model: 模型名称。
        temperature: 采样温度 (0.0–2.0)。
        max_tokens: 最大生成 token 数。
        timeout: 超时秒数。

    Returns:
        BaseChatModel: LangChain ChatOpenAI 实例。
    """
    cfg = AppConfig.load()
    model_name = model or cfg.model

    return ChatOpenAI(
        model=model_name,
        temperature=temperature,
        max_tokens=max_tokens,
        timeout=timeout,
        api_key=cfg.api_key,
        base_url=cfg.api_base_url,
        max_retries=3,
        request_timeout=timeout,
    )


def create_llm_for_agent(
    model: str | None = None,
    temperature: float = 0.7,
    max_tokens: int = 8192,
) -> BaseChatModel:
    """创建用于 Agent 的 LLM 实例（较大 token 预算）。"""
    return create_llm(
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        timeout=180,
    )
