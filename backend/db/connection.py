"""
aiosqlite 连接管理 — Super Tutor 数据库连接工具。

复用 super_tutor/core/database.py 的模式，但简化为模块级函数。
所有 db/ 层函数第一个参数为 db (aiosqlite.Connection)，由调用方传入。
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import aiosqlite


async def get_connection(db_path: str | None = None) -> aiosqlite.Connection:
    """获取数据库连接，启用 WAL 模式和外键约束。

    Args:
        db_path: 数据库文件路径。None 时从环境变量 TUTOR_DB_PATH 读取，
                 默认 ~/.super-tutor/super_tutor.db。

    Returns:
        aiosqlite.Connection: 配置好的异步数据库连接。
    """
    if db_path is None:
        db_path = os.getenv("TUTOR_DB_PATH", "")
    if not db_path:
        db_path = str(Path(__file__).resolve().parent.parent.parent / "data" / "super_tutor.db")

    resolved = str(Path(db_path).expanduser().resolve())
    Path(resolved).parent.mkdir(parents=True, exist_ok=True)

    conn = await aiosqlite.connect(resolved)
    conn.row_factory = aiosqlite.Row
    await conn.execute("PRAGMA journal_mode=WAL;")
    await conn.execute("PRAGMA foreign_keys=ON;")
    return conn


async def init_db(conn: aiosqlite.Connection) -> None:
    """运行 schema.sql 初始化所有表。

    Args:
        conn: 数据库连接。
    """
    schema_path = Path(__file__).resolve().parent / "schema.sql"
    schema = schema_path.read_text(encoding="utf-8")
    await conn.executescript(schema)
    await conn.commit()
