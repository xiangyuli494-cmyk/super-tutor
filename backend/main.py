"""
Super Tutor v4.0 — FastAPI 后端入口。

启动: uvicorn backend.main:app --host 0.0.0.0 --port 9200
"""

from __future__ import annotations

import logging
import os

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse

from backend.api.chat import router as chat_router
from backend.api.upload import router as upload_router
from backend.api.sessions import router as sessions_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

logger = logging.getLogger("super_tutor")

app = FastAPI(
    title="Super Tutor v4.0 API",
    description="AI 学习辅导助手后端 API",
    version="4.0.0",
)

# CORS — 允许前端跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Bearer token 认证中间件 ────────────────────────────────────────────
# 对 /api/* 路由（除了 /health 和 /）校验 Bearer token。
# 若 TUTOR_SECRET_TOKEN 环境变量未设置，则跳过认证（兼容开发环境）。

_TUTOR_SECRET_TOKEN: str = os.environ.get("TUTOR_SECRET_TOKEN", "").strip()

# 无需认证的路径前缀
_AUTH_EXEMPT_PREFIXES: tuple[str, ...] = ("/health", "/", "/css/", "/js/")

# 需要认证的路径前缀
_AUTH_REQUIRED_PREFIX: str = "/api/"


class BearerAuthMiddleware(BaseHTTPMiddleware):
    """对所有 /api/* 请求校验 Bearer token 的中间件。"""

    async def dispatch(self, request: Request, call_next):
        # 未配置 token → 跳过认证
        if not _TUTOR_SECRET_TOKEN:
            return await call_next(request)

        path = request.url.path

        # 豁免路径：/health、/ 不校验
        if path in _AUTH_EXEMPT_PREFIXES or not path.startswith(_AUTH_REQUIRED_PREFIX):
            return await call_next(request)

        auth_header = request.headers.get("authorization", "")

        if not auth_header:
            return JSONResponse(
                status_code=401, content={"detail": "缺少 Authorization 头"}
            )

        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return JSONResponse(
                status_code=401,
                content={"detail": "认证格式错误，请使用 Bearer <token>"},
            )

        if parts[1] != _TUTOR_SECRET_TOKEN:
            return JSONResponse(
                status_code=403, content={"detail": "Token 无效"}
            )

        return await call_next(request)


app.add_middleware(BearerAuthMiddleware)

# 注册路由
app.include_router(chat_router)
app.include_router(upload_router)
app.include_router(sessions_router)


@app.on_event("startup")
async def startup():
    """应用启动时初始化数据库。"""
    try:
        from backend.db.connection import get_connection, init_db
        db = await get_connection()
        await init_db(db)
        await db.close()
        logger.info("Database initialized on startup")
    except Exception as exc:
        logger.warning("Database init on startup failed: %s", exc)


# 挂载前端静态文件
_FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
if _FRONTEND_DIR.is_dir():
    app.mount("/css", StaticFiles(directory=str(_FRONTEND_DIR / "css")), name="css")
    app.mount("/js", StaticFiles(directory=str(_FRONTEND_DIR / "js")), name="js")


@app.get("/")
async def root():
    """返回前端界面。"""
    index_path = _FRONTEND_DIR / "index.html"
    if index_path.is_file():
        return FileResponse(str(index_path))
    return {"service": "Super Tutor v4.0", "status": "running"}


@app.get("/health")
async def health():
    return {"status": "ok"}
