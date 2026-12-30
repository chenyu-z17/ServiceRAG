"""PostgreSQL 异步引擎与 Session 工厂，由 FastAPI lifespan 管理生命周期。"""

from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

# 进程级引擎和 Session 工厂，应用启动时在 lifespan 中创建。
engine: AsyncEngine | None = None
AsyncSessionFactory: async_sessionmaker[AsyncSession] | None = None


class Base(DeclarativeBase):
    """SQLAlchemy 声明式模型基类，由入库与认证模型共享。"""


def init_database() -> None:
    """初始化 PostgreSQL 异步引擎和 Session 工厂。

    参数:
        无。

    返回值:
        无返回值。
    """
    global engine, AsyncSessionFactory
    # 1. 已初始化时直接复用，避免重复创建连接池。
    if engine is not None and AsyncSessionFactory is not None:
        return

    # 2. 读取连接配置并创建异步引擎与 Session 工厂。
    settings = get_settings()
    engine = create_async_engine(
        settings.postgres.async_dsn,
        pool_size=settings.postgres.pool_size,
        max_overflow=settings.postgres.max_overflow,
        echo=settings.postgres.echo,
        pool_pre_ping=True,
    )
    AsyncSessionFactory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """返回已初始化的数据库 Session 工厂。

    参数:
        无。

    返回值:
        异步 Session 工厂。

    异常:
        RuntimeError: 应用尚未调用 init_database()。
    """
    # 1. 确认数据库已在应用生命周期中初始化。
    if AsyncSessionFactory is None:
        raise RuntimeError("数据库尚未初始化，请先调用 init_database()")
    return AsyncSessionFactory


async def get_session() -> AsyncIterator[AsyncSession]:
    """为单次请求提供异步数据库 Session 依赖。

    参数:
        无。

    返回值:
        异步生成器，产出当前请求使用的 AsyncSession。
    """
    # 1. 从全局工厂创建会话，请求结束后自动关闭并归还连接。
    async with get_session_factory()() as session:
        yield session


async def close_database() -> None:
    """关闭数据库连接池并清空全局引用。

    参数:
        无。

    返回值:
        无返回值。
    """
    global engine, AsyncSessionFactory
    # 1. 释放连接池中的全部连接，并允许下次重新初始化。
    if engine is not None:
        await engine.dispose()
    engine = None
    AsyncSessionFactory = None
