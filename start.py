"""
Super Tutor v4.0 — 启动脚本。

提供两种启动方式：

1. 启动后端 API 服务:
   python start.py api

2. 启动 Streamlit 看板:
   python start.py dashboard

3. 初始化数据库:
   python start.py init-db
"""

from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys
from pathlib import Path

# 确保项目根目录在 sys.path 上
_PROJECT_ROOT = Path(__file__).resolve().parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s %(message)s")
logger = logging.getLogger("start")


def main():
    parser = argparse.ArgumentParser(description="Super Tutor v4.0 — 启动脚本")
    parser.add_argument(
        "command",
        nargs="?",
        default="api",
        choices=["api", "dashboard", "init-db", "mock-sse"],
        help="启动命令: api (默认), dashboard, init-db, mock-sse",
    )
    parser.add_argument("--host", default="0.0.0.0", help="服务监听地址")
    parser.add_argument("--port", type=int, default=9200, help="API 服务端口")
    parser.add_argument("--dashboard-port", type=int, default=8501, help="看板端口")

    args = parser.parse_args()

    if args.command == "api":
        start_api(args.host, args.port)
    elif args.command == "dashboard":
        start_dashboard(args.dashboard_port)
    elif args.command == "init-db":
        init_database()
    elif args.command == "mock-sse":
        start_mock_sse(args.host, args.port)


def start_api(host: str, port: int):
    """启动 FastAPI 后端服务。"""
    logger.info("Starting Super Tutor API on %s:%s...", host, port)
    import uvicorn
    from backend.main import app
    uvicorn.run(app, host=host, port=port)


def start_dashboard(port: int):
    """启动 Streamlit 看板。"""
    logger.info("Starting Streamlit dashboard on port %s...", port)
    dashboard_path = str(_PROJECT_ROOT / "app.py")
    cmd = [
        sys.executable, "-m", "streamlit", "run", dashboard_path,
        "--server.port", str(port),
        "--server.headless", "true",
    ]
    subprocess.run(cmd)


def init_database():
    """初始化数据库（创建所有表）。"""
    import asyncio

    async def _init():
        from backend.db.connection import get_connection, init_db
        conn = await get_connection()
        await init_db(conn)
        await conn.close()
        logger.info("Database initialized successfully.")

    asyncio.run(_init())


def start_mock_sse(host: str, port: int):
    """启动 Mock SSE 服务器（用于前端开发）。"""
    logger.info("Starting Mock SSE server on %s:%s...", host, port)

    import asyncio
    import json
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import StreamingResponse
    import uvicorn

    mock_app = FastAPI()
    mock_app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    from pydantic import BaseModel

    class AskRequest(BaseModel):
        question: str
        session_id: str | None = None

    @mock_app.post("/api/ask")
    async def mock_ask(req: AskRequest):
        async def fake_stream():
            yield json.dumps({"t": "tool_start", "name": "retrieve_context"}) + "\n"
            await asyncio.sleep(0.8)
            yield json.dumps({"t": "tool_end", "name": "retrieve_context"}) + "\n"

            words = ["好的！", "从知识库中", "找到3道", "导数选择题：", "\n\n",
                     "**第1题**（选择题）\n", "f(x)=x^2 的导数是？\n",
                     "A. x  B. 2x  C. x^2  D. 2"]
            for w in words:
                yield json.dumps({"t": "text", "c": w}) + "\n"
                await asyncio.sleep(0.05)

            yield json.dumps({"t": "done", "session_id": "mock-session-001"}) + "\n"

        return StreamingResponse(fake_stream(), media_type="text/event-stream")

    @mock_app.post("/api/upload")
    async def mock_upload():
        return {
            "material_id": "mock-mat-001",
            "title": "Mock教材",
            "knowledge_points": [
                {"id": "kp_001", "title": "函数与极限", "difficulty": "medium"},
                {"id": "kp_002", "title": "导数概念", "difficulty": "medium"},
            ],
            "total_kps": 2,
        }

    @mock_app.get("/api/sessions")
    async def mock_sessions():
        return [
            {"id": "mock-session-001", "title": "导数练习", "created_at": "2026-07-07T10:00:00"},
        ]

    uvicorn.run(mock_app, host=host, port=port)


if __name__ == "__main__":
    main()
