"""
API 认证 — Bearer token 验证。

从环境变量 `TUTOR_SECRET_TOKEN` 读取 token。
未设置时跳过认证（兼容开发环境）。
"""

from __future__ import annotations

import logging
import os

from fastapi import Header, HTTPException

logger = logging.getLogger(__name__)

# 从环境变量读取 secret token；为空时跳过认证
TUTOR_SECRET_TOKEN: str = os.environ.get("TUTOR_SECRET_TOKEN", "").strip()


async def verify_token(authorization: str = Header(None)) -> str | None:
    """FastAPI 依赖注入 — 验证 Bearer token。

    若 TUTOR_SECRET_TOKEN 未设置，直接放行（开发模式）。
    否则要求请求携带 Authorization: Bearer <token> 头。
    """
    # 未配置 token → 跳过认证
    if not TUTOR_SECRET_TOKEN:
        return None

    if not authorization:
        raise HTTPException(status_code=401, detail="缺少 Authorization 头")

    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="认证格式错误，请使用 Bearer <token>",
        )

    if parts[1] != TUTOR_SECRET_TOKEN:
        raise HTTPException(status_code=403, detail="Token 无效")

    return parts[1]
