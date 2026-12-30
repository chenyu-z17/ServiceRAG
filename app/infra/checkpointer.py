"""LangGraph PostgreSQL checkpointer 的创建与自动建表。"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.core.config import get_settings


@asynccontextmanager
async def open_checkpointer() -> AsyncIterator[AsyncPostgresSaver]:
    """打开 PostgreSQL checkpointer 并在应用生命周期内保持连接。

    参数:
        无。

    返回值:
        已执行 setup() 的 AsyncPostgresSaver 异步上下文。

    异常:
        连接失败或建表失败时由底层驱动抛出，交由 FastAPI 启动阶段终止进程。
    """
    # 1. checkpointer 使用 psycopg，需要单独的 psycopg DSN，退出上下文时自动关闭连接池。
    async with AsyncPostgresSaver.from_conn_string(
        get_settings().postgres.psycopg_dsn
    ) as checkpointer:
        # 2. 自动创建 checkpoints、checkpoint_blobs 等 LangGraph 会话快照表。
        await checkpointer.setup()
        yield checkpointer
